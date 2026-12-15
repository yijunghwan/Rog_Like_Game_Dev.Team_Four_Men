#if WITH_DEV_AUTOMATION_TESTS
// 0.11.0.1 S-B 후속: 방 진입점 막힘 검사. 실제 방 준비(Prepare)와 같은 진입 계산·캡슐 검사를 방 DA마다 돌린다. 게임 코드는 바꾸지 않는다.
// 판정 1 "이동 실패" — 런타임과 같게 지형만 켠 상태(ActivateTerrainOnly)에서 OverlapBlockingTestByChannel(ECC_Pawn) → 걸리면 PlacementFailed.
// 판정 2 "켜진 뒤 겹침" — 방 전체를 켠 뒤 같은 캡슐에 Pawn 채널을 막는 물체(시설 NPC·배치 BP 등) → 이동은 되지만 끼일 수 있다.
#include "Misc/AutomationTest.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapRoomHostComponent.h"
#include "Map/ARMapRuntimeComponent.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Components/CapsuleComponent.h"
#include "Components/PrimitiveComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameModeBase.h"
#include "Misc/ConfigCacheIni.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "Engine/OverlapResult.h"

namespace ARPatch01101Entry
{
double ReadNumber(UObject* Object, FName Name)
{
	if (const auto* D = FindFProperty<FDoubleProperty>(Object->GetClass(), Name)) return D->GetPropertyValue_InContainer(Object);
	if (const auto* F = FindFProperty<FFloatProperty>(Object->GetClass(), Name)) return F->GetPropertyValue_InContainer(Object);
	return -1;
}
UPrimitiveComponent* ReadComponent(UObject* Object, FName Name)
{
	const auto* P = FindFProperty<FObjectProperty>(Object->GetClass(), Name);
	return P ? Cast<UPrimitiveComponent>(P->GetObjectPropertyValue_InContainer(Object)) : nullptr;
}
FString Blockers(UWorld* World, const FVector& At, float Radius, float Half)
{
	TArray<FOverlapResult> Hits; FCollisionQueryParams Query(SCENE_QUERY_STAT(EntryCheck), false);
	World->OverlapMultiByChannel(Hits, At, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(Radius, Half), Query);
	TSet<FString> Names;
	for (const auto& Hit : Hits)
	{
		const UPrimitiveComponent* C = Hit.GetComponent();
		if (!C || C->GetCollisionResponseToChannel(ECC_Pawn) != ECR_Block) continue;
		const AActor* A = C->GetOwner();
		Names.Add(FString::Printf(TEXT("%s/%s"), A ? *A->GetClass()->GetName() : TEXT("?"), *C->GetName()));
	}
	return FString::Join(Names.Array(), TEXT(","));
}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPatch01101EntryTest, "AR.Map.Patch01101.EntryBlock", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPatch01101EntryTest::RunTest(const FString& Parameters)
{
	using namespace ARPatch01101Entry;
	static const TCHAR* DirName[] = {TEXT("Up(0,+1)"), TEXT("Down(0,-1)"), TEXT("Left(-1,0)"), TEXT("Right(+1,0)")};
	// 플레이어 캡슐: 기본 게임 모드의 기본 폰
	float Radius = 0, Half = 0;
	{
		FString ModePath; GConfig->GetString(TEXT("/Script/EngineSettings.GameMapsSettings"), TEXT("GlobalDefaultGameMode"), ModePath, GEngineIni);
		UClass* ModeClass = LoadClass<AGameModeBase>(nullptr, *ModePath);
		const AGameModeBase* Mode = ModeClass ? ModeClass->GetDefaultObject<AGameModeBase>() : nullptr;
		const ACharacter* Pawn = Mode && Mode->DefaultPawnClass ? Cast<ACharacter>(Mode->DefaultPawnClass->GetDefaultObject()) : nullptr;
		if (!TestNotNull(TEXT("기본 플레이어 캐릭터"), Pawn)) return false;
		Radius = Pawn->GetCapsuleComponent()->GetScaledCapsuleRadius(); Half = Pawn->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		AddInfo(FString::Printf(TEXT("ENTRYINFO pawn %s radius %.1f half %.1f"), *Mode->DefaultPawnClass->GetName(), Radius, Half));
	}
	TArray<FAssetData> Assets;
	FModuleManager::LoadModuleChecked<FAssetRegistryModule>("AssetRegistry").Get().GetAssetsByPath(TEXT("/Game/Game/Maps/RoomArt/Rooms"), Assets, true);
	Assets.Sort([](const FAssetData& A, const FAssetData& B) { return A.PackageName.LexicalLess(B.PackageName); });
	int32 Rooms = 0, Fails = 0, Stuck = 0;
	for (const FAssetData& Data : Assets)
	{
		auto* Def = Cast<UARMapRoomDefinition>(Data.GetAsset());
		if (!Def || (!Parameters.IsEmpty() && !Data.AssetName.ToString().Contains(Parameters))) continue;
		UClass* HostClass = Def->RoomHostClass.LoadSynchronous();
		if (!HostClass) { AddWarning(Data.AssetName.ToString() + TEXT(" 호스트 없음")); continue; }
		UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, FName(*(TEXT("ARPatch01101Entry_") + FGuid::NewGuid().ToString(EGuidFormats::Digits))), GetTransientPackage());
		World->AddToRoot(); FWorldContext& Ctx = GEngine->CreateNewWorldContext(EWorldType::Game); Ctx.SetCurrentWorld(World);
		World->InitializeActorsForPlay(FURL()); // 이게 없으면 BP 함수(방 크기·진입점·타일)가 실행되지 않는다
		FActorSpawnParameters Params; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		// 방 BP의 StageExitManager 변수가 BP_RoomManager 형이라 실제 관리자 BP를 띄운다(BeginPlay 없음)
		UClass* ManagerClass = LoadClass<AActor>(nullptr, TEXT("/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C"));
		AActor* ManagerActor = ManagerClass ? World->SpawnActor<AActor>(ManagerClass, FTransform::Identity, Params) : nullptr;
		UARMapRuntimeComponent* Runtime = ManagerActor ? ManagerActor->FindComponentByClass<UARMapRuntimeComponent>() : nullptr;
		if (!Runtime && ManagerActor) Runtime = NewObject<UARMapRuntimeComponent>(ManagerActor);
		AActor* Room = World->SpawnActor<AActor>(HostClass, FTransform::Identity, Params);
		if (Room) Room->DispatchBeginPlay(); // 런타임 방은 플레이 중인 월드에 생겨 BeginPlay가 돈다(크기·HalfWidth 설정)
		auto* Host = Room ? Room->FindComponentByClass<UARMapRoomHostComponent>() : nullptr;
		FARMapFailure Failure; FARMapContext Context; FARMapRoomRecord Record;
		const int32 Mask = Def->AllowedEntrances;
		if (!Runtime || !Host || !Host->Prepare(Runtime, Def, Context, Mask, Record, Failure))
		{
			AddWarning(FString::Printf(TEXT("ENTRYCHECK %s 준비 실패: %s"), *Data.AssetName.ToString(), *Failure.Message.ToString()));
		}
		else
		{
			++Rooms;
			const UPrimitiveComponent* Nav = ReadComponent(Room, TEXT("NavFloor"));
			const double HalfWidth = ReadNumber(Room, TEXT("HalfWidth")), HalfHeight = ReadNumber(Room, TEXT("HalfHeight"));
			for (uint8 Dir = 0; Dir < 4; ++Dir)
			{
				if (!(Mask & (1 << Dir))) continue;
				FVector Spawn;
				if (!Host->EntryLocation(Dir, Spawn)) { AddError(Data.AssetName.ToString() + TEXT(" 진입점 없음")); continue; }
				// PlaceTeamPlayerInRoom(BP_RoomManager)와 같은 계산
				const double LimX = FMath::Max(HalfWidth - Radius - 156.25, 0.0), LimY = FMath::Max(HalfHeight - Radius - 156.25, 0.0);
				FVector P(FMath::Clamp(Spawn.X, -LimX, LimX), FMath::Clamp(Spawn.Y, -LimY, LimY),
					Nav ? Nav->Bounds.Origin.Z + Nav->Bounds.BoxExtent.Z + Half + 2 : Spawn.Z);
				// 런타임: 지형만 켠 상태에서 바닥 맞춤 → 캡슐 검사
				Host->ActivateTerrainOnly();
				FHitResult Ground; FCollisionQueryParams GroundQuery(SCENE_QUERY_STAT(EntryGround), false);
				const bool bFloor = World->LineTraceSingleByChannel(Ground, P + FVector(0, 0, 200), P - FVector(0, 0, 1000), ECC_Pawn, GroundQuery);
				if (bFloor) P.Z = Ground.ImpactPoint.Z + Half + 2.15f;
				const FVector At = P + FVector(0, 0, 1);
				const float R = FMath::Max(1.0f, Radius - 1), H = FMath::Max(1.0f, Half - 1);
				const bool bBlocked = World->OverlapBlockingTestByChannel(At, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(R, H), FCollisionQueryParams(SCENE_QUERY_STAT(EntryBlock), false));
				const FString TerrainBy = bBlocked ? Blockers(World, At, R, H) : FString();
				Host->SetRoomActive(true);
				const FString ActiveBy = Blockers(World, At, R, H);
				Host->SetRoomActive(false);
				if (bBlocked || !bFloor) ++Fails; else if (!ActiveBy.IsEmpty()) ++Stuck;
				AddInfo(FString::Printf(TEXT("ENTRYCHECK %s dir %d %s spawn (%.0f,%.0f) placed (%.0f,%.0f,%.0f) floor %d 이동실패 %d [%s] 켜진뒤 [%s]"),
					*Data.AssetName.ToString(), Dir, DirName[Dir], Spawn.X, Spawn.Y, P.X, P.Y, P.Z, bFloor ? 1 : 0, bBlocked ? 1 : 0, *TerrainBy, *ActiveBy));
			}
		}
		GEngine->DestroyWorldContext(World); World->DestroyWorld(false); World->RemoveFromRoot();
	}
	AddInfo(FString::Printf(TEXT("ENTRYSUMMARY 방 %d, 이동 실패 방향 %d, 켜진 뒤 겹침 방향 %d"), Rooms, Fails, Stuck));
	return true;
}
#endif
