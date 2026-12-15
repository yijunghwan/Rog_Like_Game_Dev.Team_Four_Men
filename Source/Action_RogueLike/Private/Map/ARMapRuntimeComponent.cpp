#include "Map/ARMapRuntimeComponent.h"

UARMapRoomDefinition* UARMapRuntimeComponent::GetRoomDefinitionAt(FIntPoint Coordinate) const
{
	const auto* Room=CurrentLayout.Rooms.FindByPredicate([&](const auto& R){return R.Coord==Coordinate;});
	return Room && Variants.IsValidIndex(Room->VariantIndex)?Variants[Room->VariantIndex].Get():nullptr;
}
#include "Map/ARMapRoomHostComponent.h"
#include "Map/ARMapRoomArt.h"
#include "Map/ARMapEncounterComponent.h"
#include "Map/ARMapGenerationTask.h"
#include "Map/ARMapRoomPreloader.h"
#include "Map/ARRoomTransitionSubsystem.h"
#include "HAL/PlatformTime.h"
#include "ARMapLegacyBridge.h"
#include "Components/InputComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARMovementControlComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARStaminaComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Components/ARCameraFollowComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Camera/ARCameraBoundsComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Engine/World.h"
#include "TimerManager.h"
#include "Misc/Crc.h"

bool UARMapRuntimeComponent::GetRunSeed(int64& Seed) const
{
	Seed = 0;
	if (bEnding || !CurrentFloor || !RunId.IsValid() || CurrentContext.RunId != RunId || !CurrentContext.RoomInstanceId.IsValid()) return false;
	Seed = MasterSeed;
	return true;
}

bool UARMapRuntimeComponent::GetRoomRandomSeed(const FARMapContext& C,FName Purpose,int32& Seed) const
{
	Seed=0;
	if (bEnding || C.RunId!=RunId || !C.RoomInstanceId.IsValid() || Purpose.IsNone()) return false;
	const bool Current=C.RoomInstanceId==CurrentContext.RoomInstanceId && C.FloorRunId==CurrentContext.FloorRunId && C.RoomKey.ToName()==CurrentContext.RoomKey.ToName();
	const bool Pending=TransitionState==EARMapTransitionState::Preparing && C.RoomInstanceId==PendingContext.RoomInstanceId && C.FloorRunId==PendingContext.FloorRunId && C.RoomKey.ToName()==PendingContext.RoomKey.ToName();
	if (!Current && !Pending) return false;
	const int32 Number=Pending && !Current && bFloorChange?PendingFloorNumber:FloorNumber;
	const FString Key=FString::Printf(TEXT("%lld/%d/%s/%s"),MasterSeed,Number,*C.RoomKey.ToName().ToString(),*Purpose.ToString());
	Seed=int32(FCrc::StrCrc32(*Key)); return true;
}

namespace
{
const FIntPoint MapRuntimeNeighborOffsets[] = {{0,1},{0,-1},{-1,0},{1,0}};
uint8 Opposite(uint8 D) { return D < 4 ? (D ^ 1) : 4; }
}

FARMapRequestResult UARMapRuntimeComponent::Reject(FName Code,const TCHAR* Text) const
{ FARMapRequestResult R; R.Failure = FARMapFailure::Make(Code,Text); return R; }
bool UARMapRuntimeComponent::CanRequest(FARMapFailure& F) const
{
	if (bEnding || IsBusy() || bPresenting) { F = FARMapFailure::Make(TEXT("Busy"),TEXT("맵 이동이 진행 중입니다.")); return false; }
	if (!GetWorld() || UGameplayStatics::IsGamePaused(this)) { F = FARMapFailure::Make(TEXT("Paused"),TEXT("일시정지를 정상 종료한 뒤 이동하세요.")); return false; }
	const auto* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this,0));
	if (!Player) { F = FARMapFailure::Make(TEXT("PlayerUnavailable"),TEXT("기존 플레이어를 찾을 수 없습니다.")); return false; }
	if (Player->GetUIManagerComponent() && Player->GetUIManagerComponent()->IsScreenOpen())
	{ F = FARMapFailure::Make(TEXT("UIContextBusy"),TEXT("현재 화면을 정상적으로 닫은 뒤 이동하세요.")); return false; }
	return true;
}
FARMapRequestResult UARMapRuntimeComponent::Accept()
{
	RequestId = FGuid::NewGuid(); TransitionState = EARMapTransitionState::Preparing;
	FARMapRequestResult R; R.bAccepted = true; R.RequestId = RequestId; return R;
}
FARMapRequestResult UARMapRuntimeComponent::StartMapRun(UARMapFloorDefinition* Floor,int64 Seed)
{
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	if (CurrentFloor) return Reject(TEXT("AlreadyStarted"),TEXT("맵 실행이 이미 시작됐습니다."));
	if (!Floor) return Reject(TEXT("InputInvalid"),TEXT("시작 층 설정이 없습니다."));
	auto Result = Accept(); RunId = FGuid::NewGuid(); MasterSeed = Seed;
	bFloorChange = true; PendingFloorNumber = 1; BeginPresentation(true); // First room: start black, fade in when ready.
	GenerateFloor(Floor,1); return Result;
}
void UARMapRuntimeComponent::GenerateFloor(UARMapFloorDefinition* Floor,int32 Number)
{
	PendingFloor = Floor; PendingFloorNumber = Number; bFloorChange = true; EntryDirection = 4;
	TransitionState = EARMapTransitionState::Generating;
	FARMapGenerationInput Input; TArray<UARMapRoomDefinition*> Assets; FARMapFailure F;
	if (!FARMapLayoutGenerator::MakeInput(Floor,int64(FARMapRandom::Mix(uint64(MasterSeed) ^ uint64(Number))),Input,Assets,F))
	{
		const FGuid Id = RequestId;
		GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,[this,Id,F]() { if (RequestId == Id) Finish(false,F); })); return;
	}
	PendingVariants.Empty(); for (auto* Asset : Assets) PendingVariants.Add(Asset);
	RequestFloorPreload(Floor,Assets);
	Generation = NewObject<UARMapGenerationTask>(this);
	Generation->Start(RequestId,MoveTemp(Input),FARMapGenerationCompleted::CreateUObject(this,&ThisClass::GenerationFinished));
}
void UARMapRuntimeComponent::GenerationFinished(FGuid Id,FARMapLayoutResult Result)
{
	if (Id != RequestId || bEnding) return;
	if (!Result.bSuccess) { Finish(false,Result.Failure); return; }
	PendingLayout = MoveTemp(Result); PendingRecord = {}; PendingRecord.Definition = PendingFloor->StartRoom;
	PendingContext = {}; PendingContext.RunId = RunId; PendingContext.FloorRunId = FGuid::NewGuid();
	PendingContext.RoomInstanceId = FGuid::NewGuid(); PendingContext.EncounterId = FGuid::NewGuid();
	PendingRecord.Key = PendingContext.RoomKey; TryStage();
}

FARMapRequestResult UARMapRuntimeComponent::RequestAdjacentRoom(FGuid RoomId,uint8 Direction)
{
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	if (!CurrentHost || CurrentContext.RoomInstanceId != RoomId || Direction >= 4 || CurrentContext.RoomKey.bCheckpoint) return Reject(TEXT("StaleContext"),TEXT("원래 방 문맥 또는 방향이 올바르지 않습니다."));
	if (const auto* E = CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>(); E && E->IsDoorLocked()) return Reject(TEXT("DoorLocked"),TEXT("전투 또는 별도 요청으로 문이 잠겨 있습니다."));
	const auto Coord = CurrentContext.RoomKey.Coord + MapRuntimeNeighborOffsets[Direction];
	if (!CurrentLayout.IsConnected(CurrentContext.RoomKey.Coord,Coord)) return Reject(TEXT("NotConnected"),TEXT("실제 문으로 연결된 방이 아닙니다."));
	auto* Definition = GetRoomDefinitionAt(Coord);
	if (!Definition) return Reject(TEXT("MissingRoom"),TEXT("목적 방 설정을 찾을 수 없습니다."));
	return StageFloorRoom(Coord,Definition,Opposite(Direction));
}

bool UARMapRuntimeComponent::CanTravelToVisitedRoom(const FARMapContext& From,FIntPoint Coordinate,FARMapFailure& Failure) const
{
	if (bEnding || IsBusy() || bPresenting)
	{
		Failure = FARMapFailure::Make(TEXT("Busy"),TEXT("맵 이동이 진행 중입니다."));
		return false;
	}
	if (!IsValid(CurrentHost) || !IsCurrent(From) || CurrentContext.RoomKey.bCheckpoint)
	{
		Failure = FARMapFailure::Make(TEXT("StaleContext"),TEXT("원래 방 문맥이 아닙니다."));
		return false;
	}
	const auto* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this,0));
	if (!Player || Player->GetHealthComponent()->IsDead())
	{
		Failure = FARMapFailure::Make(TEXT("PlayerUnavailable"),TEXT("이동할 수 있는 플레이어가 없습니다."));
		return false;
	}
	if (const auto* Encounter = CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>(); Encounter && Encounter->IsDoorLocked())
	{
		Failure = FARMapFailure::Make(TEXT("DoorLocked"),TEXT("전투 또는 별도 요청으로 문이 잠겨 있습니다."));
		return false;
	}
	FARMapRoomKey Key;
	Key.Coord = Coordinate;
	const auto* Record = Records.Find(Key.ToName()); // Records are added only after a room is committed, and reset on a floor change.
	if (Coordinate == CurrentContext.RoomKey.Coord || !Record || !Record->Definition
		|| (Record->Definition->RoomKind == EARMapRoomKind::Boss && !Record->bCleared))
	{
		Failure = FARMapFailure::Make(TEXT("UnavailableDestination"),TEXT("순간이동할 수 있는 방문 방이 아닙니다."));
		return false;
	}
	return true;
}

FARMapRequestResult UARMapRuntimeComponent::RequestVisitedRoom(const FARMapContext& From,FIntPoint Coordinate)
{
	FARMapRequestResult Result;
	if (!CanRequest(Result.Failure) || !CanTravelToVisitedRoom(From,Coordinate,Result.Failure)) return Result;
	FARMapRoomKey Key;
	Key.Coord = Coordinate;
	return StageFloorRoom(Coordinate,Records.FindChecked(Key.ToName()).Definition,4);
}

FARMapRequestResult UARMapRuntimeComponent::StageFloorRoom(FIntPoint Coordinate,UARMapRoomDefinition* Definition,uint8 Direction)
{
	auto Result = Accept(); bFloorChange = false; PendingFloor = CurrentFloor; PendingFloorNumber = FloorNumber;
	PendingContext = CurrentContext; PendingContext.RoomKey.Coord = Coordinate; PendingContext.RoomInstanceId = FGuid::NewGuid(); PendingContext.EncounterId = FGuid::NewGuid(); PendingContext.WaveId = NAME_None;
	PendingRecord = Records.FindRef(PendingContext.RoomKey.ToName()); PendingRecord.Key = PendingContext.RoomKey; PendingRecord.Definition = Definition;
	EntryDirection = Direction;
	QueueStage(RequestId);
	return Result;
}

FARMapRequestResult UARMapRuntimeComponent::RequestCheckpointRoom(FGuid RoomId)
{
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	const auto* Record = FindCurrentRecord();
	if (!Record || RoomId != CurrentContext.RoomInstanceId || !Record->bCleared || Record->Definition->RoomKind != EARMapRoomKind::Boss || CurrentContext.RoomKey.bCheckpoint) return Reject(TEXT("BossNotCleared"),TEXT("보스방 전투를 모두 완료해야 합니다."));
	// 2026-12-12 "3.5층 삭제": 중간 점검방이 없는 층은 보스방(클리어)에서 바로 다음 계층으로 간다.
	if (!CurrentFloor->CheckpointRoom && CurrentFloor->NextFloor)
	{
		auto Result = Accept(); bFloorChange = true; PendingFloorNumber = FloorNumber + 1; BeginPresentation(false);
		GenerateFloor(CurrentFloor->NextFloor,FloorNumber + 1); return Result;
	}
	if (!CurrentFloor->CheckpointRoom) return Reject(TEXT("MissingCheckpoint"),TEXT("중간 점검방 설정이 없습니다."));
	auto Result = Accept(); bFloorChange = false; PendingFloor = CurrentFloor; PendingFloorNumber = FloorNumber;
	PendingContext = CurrentContext; PendingContext.RoomKey.bCheckpoint = true; PendingContext.RoomKey.CheckpointId = CurrentFloor->CheckpointRoom->VariantId;
	PendingContext.RoomInstanceId = FGuid::NewGuid(); PendingContext.EncounterId = FGuid::NewGuid(); PendingContext.WaveId = NAME_None;
	PendingRecord = Records.FindRef(PendingContext.RoomKey.ToName()); PendingRecord.Key = PendingContext.RoomKey; PendingRecord.Definition = CurrentFloor->CheckpointRoom;
	EntryDirection = 4; const FGuid Id = RequestId;
	QueueStage(Id); return Result;
}
FARMapRequestResult UARMapRuntimeComponent::RequestNextFloor(FGuid RoomId)
{
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	if (RoomId != CurrentContext.RoomInstanceId || !CurrentContext.RoomKey.bCheckpoint || !CurrentFloor) return Reject(TEXT("NotCheckpoint"),TEXT("중간 점검방에서 다음 계층으로 이동하세요."));
	if (!CurrentFloor->NextFloor) return Reject(TEXT("MissingNextFloor"),TEXT("다음 계층 설정이 없습니다. 자동 엔딩은 실행하지 않습니다."));
	auto Result = Accept(); bFloorChange = true; PendingFloorNumber = FloorNumber + 1; BeginPresentation(false);
	GenerateFloor(CurrentFloor->NextFloor,FloorNumber + 1); return Result;
}
bool UARMapRuntimeComponent::CancelMapRequest(FGuid Id)
{
	if (!IsBusy() || bStaging || Id != RequestId || TransitionState == EARMapTransitionState::Committing || TransitionState == EARMapTransitionState::Dispatching) return false;
	if (Generation) Generation->Cancel(); Finish(false,FARMapFailure::Make(TEXT("Cancelled"),TEXT("이동 요청을 취소했습니다."))); return true;
}

void UARMapRuntimeComponent::StageRoom()
{
	if (bEnding) return;
	TGuardValue<bool> StagingGuard(bStaging,true);
	const bool HadOldRoom = CurrentHost != nullptr;
	if (bPresenting) if (auto* Transition = UARRoomTransitionSubsystem::Get(this)) Transition->NotifyStageStarted(RequestId);
	if (UGameplayStatics::IsGamePaused(this)) { Finish(false,FARMapFailure::Make(TEXT("Paused"),TEXT("방 교체 전에 일시정지가 시작됐습니다."))); return; }
	auto* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this,0));
	if (!Player || (Player->GetUIManagerComponent() && Player->GetUIManagerComponent()->IsScreenOpen()))
	{ Finish(false,FARMapFailure::Make(TEXT("UIContextBusy"),TEXT("플레이어 또는 화면 문맥이 바뀌었습니다."))); return; }
	TransitionState = EARMapTransitionState::Preparing; SetInputGuard(true);
	FARMapFailure Failure;
	if (!PendingRecord.Definition || !PendingRecord.Definition->ValidateDefinition(Failure)) { Finish(false,Failure); return; }
	PendingCaptured.Empty();
	if (CurrentHost && !CurrentHost->Capture(PendingCaptured,Failure)) { Finish(false,Failure); return; }
	// 0.8.0.2: finish this room's background load (only the remainder blocks; same as the old synchronous path).
	if (Preloader) AssetWaitSeconds += Preloader->WaitForRoom(PendingRecord.Definition);
	UClass* Class = PendingRecord.Definition->RoomHostClass.LoadSynchronous();
	if (!Class) { Finish(false,FARMapFailure::Make(TEXT("MissingRoomHost"),TEXT("방 호스트 클래스를 불러올 수 없습니다."))); return; }
	Candidate = GetWorld()->SpawnActorDeferred<AActor>(Class,FTransform::Identity,GetOwner(),nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Candidate) { Finish(false,FARMapFailure::Make(TEXT("SpawnFailed"),TEXT("방 호스트 생성에 실패했습니다."))); return; }
	Candidate->SetActorHiddenInGame(true); Candidate->SetActorEnableCollision(false);
	UGameplayStatics::FinishSpawningActor(Candidate,FTransform::Identity);
	auto* Host = Candidate->FindComponentByClass<UARMapRoomHostComponent>();
	if (!Host) { Finish(false,FARMapFailure::Make(TEXT("MissingHostComponent"),TEXT("방 BP에 맵 방 호스트 컴포넌트가 없습니다."))); return; }
	int32 Mask = 0;
	if (!PendingContext.RoomKey.bCheckpoint)
	{
		const auto& Map = bFloorChange ? PendingLayout : CurrentLayout;
		const auto* R = Map.Rooms.FindByPredicate([&](const auto& Item) { return Item.Coord == PendingContext.RoomKey.Coord; });
		if (!R) { Finish(false,FARMapFailure::Make(TEXT("MissingRoom"),TEXT("생성한 지도에서 방을 찾지 못했습니다."))); return; }
		Mask = R->EntranceMask;
	}
	if (CurrentHost) CurrentHost->SetRoomActive(false);
	// 0.10.0.7: a room without combat (treasure room) rolls its clear reward on first entry; the host spawns it in Prepare.
	if (!PendingRecord.Definition->bUseCombat && !PendingRecord.bRewardRolled && !PendingContext.RoomKey.bCheckpoint)
	{
		PendingRecord.bRewardRolled = true;
		PendingRecord.bRewardSelected = RollClearReward(bFloorChange ? PendingFloorNumber : FloorNumber,PendingContext.RoomKey.Coord,PendingRecord.Definition->ClearReward.SpawnChance);
	}
	if (!Host->Prepare(this,PendingRecord.Definition,PendingContext,Mask,PendingRecord,Failure)) { Finish(false,Failure); return; }
	// 2026-12-12 보스방 전용 문(지침 4-17): 보스방과 이어진 문 = 이 방이 보스방이면 연결된 모든 문, 아니면 이웃이 보스방인 문.
	if (PendingFloor && PendingFloor->BossDoorArt && Host->GetRoomArt() && !PendingContext.RoomKey.bCheckpoint)
	{
		const auto& Map = bFloorChange ? PendingLayout : CurrentLayout;
		const auto& Kinds = bFloorChange ? PendingVariants : Variants;
		auto IsBoss = [&](FIntPoint C)
		{
			const auto* R = Map.Rooms.FindByPredicate([&](const auto& Item) { return Item.Coord == C; });
			return R && Kinds.IsValidIndex(R->VariantIndex) && Kinds[R->VariantIndex] && Kinds[R->VariantIndex]->RoomKind == EARMapRoomKind::Boss;
		};
		const FIntPoint Here = PendingContext.RoomKey.Coord;
		const bool bHereBoss = PendingRecord.Definition && PendingRecord.Definition->RoomKind == EARMapRoomKind::Boss;
		int32 BossMask = 0;
		for (int32 D = 0; D < 4; ++D)
			if ((Mask & (1 << D)) && (bHereBoss || IsBoss(Here + MapRuntimeNeighborOffsets[D]))) BossMask |= 1 << D;
		Host->GetRoomArt()->SetBossDoors(PendingFloor->BossDoorArt,BossMask);
	}
	if (!IsValid(Candidate) || !IsValid(Host) || (HadOldRoom && (!IsValid(CurrentHost) || !IsValid(CurrentHost->GetOwner()))))
	{ Finish(false,FARMapFailure::Make(TEXT("RollbackFailed"),TEXT("준비 콜백 중 방 객체가 제거됐습니다. 기록을 유지하며 안전 복귀가 필요합니다."))); return; }
	FVector Destination;
	if (!Host->EntryLocation(EntryDirection,Destination)) { Finish(false,FARMapFailure::Make(TEXT("MissingEntry"),TEXT("방 진입점 계약이 없습니다."))); return; }
	Host->ActivateTerrainOnly(); // NPC/environment callbacks remain inactive until the commit.
	const FTransform OldTransform = Player->GetActorTransform();
	const FVector OldPlane = Player->GetCharacterMovement()->GetPlaneConstraintOrigin();
	// Reuse the original placement path (capsule plane, floor height and camera snap).
	ARMapLegacy::Object(GetOwner(),TEXT("CurrentRoom"),Candidate);
	ARMapLegacy::FCall Place(GetOwner(),TEXT("PlaceTeamPlayerInRoom")); Place.Byte(TEXT("EnterFrom"),EntryDirection);
	const bool bPlaced = Place.Invoke();
	// A fixed XY plane above the actual floor leaves CharacterMovement falling forever.
	// Derive the standing height from this room's collision before committing the move.
	if (bPlaced)
	{
		FHitResult Ground; const FVector Position = Player->GetActorLocation();
		FCollisionQueryParams GroundQuery(SCENE_QUERY_STAT(MapPlayerGround),false,Player);
		if (!GetWorld()->LineTraceSingleByChannel(Ground,Position+FVector(0,0,200),Position-FVector(0,0,1000),ECC_Pawn,GroundQuery) || !Player->GetCharacterMovement()->IsWalkable(Ground))
		{ Finish(false,FARMapFailure::Make(TEXT("MissingWalkableFloor"),TEXT("방 진입 위치 아래에 걸을 수 있는 바닥이 없습니다."))); return; }
		FVector Standing = Position; Standing.Z = Ground.ImpactPoint.Z + Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.15f;
		FVector Plane = Player->GetCharacterMovement()->GetPlaneConstraintOrigin(); Plane.Z = Standing.Z;
		Player->GetCharacterMovement()->SetPlaneConstraintOrigin(Plane);
		Player->SetActorLocation(Standing,false,nullptr,ETeleportType::TeleportPhysics);
		bGroundedPlacement = true;
	}
	const auto* Capsule = Player->GetCapsuleComponent(); FCollisionQueryParams Query(SCENE_QUERY_STAT(MapRoomEntry),false,Player);
	const bool bBlocked = bPlaced && GetWorld()->OverlapBlockingTestByChannel(Player->GetActorLocation()+FVector(0,0,1),FQuat::Identity,ECC_Pawn,
		FCollisionShape::MakeCapsule(FMath::Max(1.0f,Capsule->GetScaledCapsuleRadius()-1),FMath::Max(1.0f,Capsule->GetScaledCapsuleHalfHeight()-1)),Query);
	if (!bPlaced || bBlocked)
	{
		Player->SetActorTransform(OldTransform,false,nullptr,ETeleportType::TeleportPhysics);
		Player->GetCharacterMovement()->SetPlaneConstraintOrigin(OldPlane);
		Finish(false,FARMapFailure::Make(TEXT("PlacementFailed"),TEXT("플레이어 배치 함수 또는 진입점의 충돌 검사를 통과하지 못했습니다."))); return;
	}
	TransitionState = EARMapTransitionState::Committing;
	if (CurrentHost)
	{
		if (auto* Record = FindCurrentRecord())
			for (const auto& Saved : PendingCaptured)
			{
				if (auto* Previous = Record->Actors.FindByPredicate([&](const auto& S) { return S.LogicalId == Saved.LogicalId; })) *Previous = Saved;
				else Record->Actors.Add(Saved);
			}
		if (auto* Encounter = CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>()) Encounter->Shutdown();
		CurrentHost->Cleanup(TEXT("RoomUnloaded")); CurrentHost->GetOwner()->Destroy();
	}
	if (bFloorChange) { Records.Empty(); CurrentLayout = PendingLayout; Variants = PendingVariants; LastSafeCoord = FIntPoint::ZeroValue; Deliveries.Empty(); }
	if (bFloorChange && Preloader && PendingFloorTag != 0) { Preloader->ReleaseOtherFloors(PendingFloorTag); CurrentFloorTag = PendingFloorTag; }
	CurrentFloor = PendingFloor; FloorNumber = PendingFloorNumber; CurrentContext = PendingContext; CurrentHost = Host;
	if (auto* Follow = Player->FindComponentByClass<UARCameraFollowComponent>())
		Follow->SetCameraBounds(Host->GetOwner()->FindComponentByClass<UARCameraBoundsComponent>());
	Records.Add(CurrentContext.RoomKey.ToName(),PendingRecord); Candidate = nullptr;
	if (!PendingRecord.Definition->bUseCombat) Records.FindChecked(CurrentContext.RoomKey.ToName()).bCleared = true;
	if (Records.FindChecked(CurrentContext.RoomKey.ToName()).bCleared && !CurrentContext.RoomKey.bCheckpoint) LastSafeCoord = CurrentContext.RoomKey.Coord;
	SyncLegacyView();
	if (auto* Encounter = Host->GetOwner()->FindComponentByClass<UARMapEncounterComponent>())
	{
		if (!Encounter->PrepareEncounter(this,Host,Failure)) { Encounter->SetFault(Failure); }
		// 1.0.2: 본편 시작방엔 아직 무기가 없다(1.0.1.1.4 예정) → 시작방 무기 잠금은 1자 레벨 층(DA_Floor_Linear_*)에서만.
		UpdateStartWeaponLock(Player,Encounter,CurrentFloor && PendingRecord.Definition == CurrentFloor->StartRoom && CurrentFloor->GetName().StartsWith(TEXT("DA_Floor_Linear")));
	}
	else ReleaseStartWeaponLock();
	Host->SetRoomActive(true);
	// 2026-12-12 보물방 장식(지침 4-15): 전투 없는 방(보물방)의 클리어 보상은 처음 들어올 때 한 번 추첨해 놓는다.
	// 클리어 알림(OnRoomCleared)·자원 회복은 하지 않는다. 다시 들어오면 기록(bRewardSelected)으로 방 준비 때 다시 놓인다.
	if (!PendingRecord.Definition->bUseCombat && PendingRecord.Definition->ClearReward.SpawnChance > 0)
		if (auto* R = FindCurrentRecord(); R && !R->bRewardRolled)
		{
			R->bRewardRolled = true;
			FARMapRandom Random(FARMapRandom::Mix(uint64(MasterSeed) ^ uint64(FloorNumber) ^ uint64(uint32(CurrentContext.RoomKey.Coord.X))*0xD1B54A32D192ED03ULL ^ uint64(uint32(CurrentContext.RoomKey.Coord.Y))));
			R->bRewardSelected = Random.Unit() < R->Definition->ClearReward.SpawnChance;
			FARMapFailure RewardFailure;
			if (!Host->SpawnClearReward(*R,RewardFailure)) UE_LOG(LogTemp,Warning,TEXT("Map reward: %s"),*RewardFailure.Message.ToString());
		}
	TransitionState = EARMapTransitionState::Dispatching;
	const FGuid Id = RequestId, RoomId = CurrentContext.RoomInstanceId;
	OnRoomEntered.Broadcast(CurrentContext,PendingRecord.Definition);
	if (bEnding || RequestId != Id) return;
	if (bFloorChange) OnFloorChanged.Broadcast(FloorNumber,CurrentFloor);
	if (bEnding || RequestId != Id) return;
	// 0.8.0.2: with the fade, the first wave starts when the fade-in starts (room ready); the DA wave delay counts from then.
	if (bPresenting) bEncounterDeferred = true;
	else GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,[this,RoomId]() { StartPreparedEncounter(RoomId); }));
	Finish(true,{});
}
void UARMapRuntimeComponent::Finish(bool bSuccess,FARMapFailure F)
{
	if (!bSuccess) UE_LOG(LogTemp, Warning, TEXT("Map transition failed: code=%s message=%s subject=%s attempts=%d"), *F.Code.ToString(), *F.Message.ToString(), *F.Subject.ToString(), F.Attempts);
	if (Candidate)
	{
		if (auto* Host = Candidate->FindComponentByClass<UARMapRoomHostComponent>()) Host->Cleanup(TEXT("Rollback"));
		Candidate->Destroy(); Candidate = nullptr;
	}
	if (!bSuccess && CurrentHost)
	{
		if (IsValid(CurrentHost) && IsValid(CurrentHost->GetOwner())) { CurrentHost->SetRoomActive(true); ARMapLegacy::Object(GetOwner(),TEXT("CurrentRoom"),CurrentHost->GetOwner()); }
		else
		{
			F = FARMapFailure::Make(TEXT("RollbackFailed"),TEXT("기존 물리 방이 제거돼 복원하지 못했습니다. 층 기록은 유지하며 안전 복귀를 요청할 수 있습니다."));
			if (auto* Record = FindCurrentRecord()) for (const auto& S : PendingCaptured) { Record->Actors.RemoveAll([&](const auto& Old) { return Old.LogicalId == S.LogicalId; }); Record->Actors.Add(S); }
			CurrentHost = nullptr; ARMapLegacy::Object(GetOwner(),TEXT("CurrentRoom"),nullptr);
		}
	}
	if (!bSuccess && InputGuard) if (auto* Player = GuardedPlayer.Get())
	{
		Player->SetActorTransform(GuardTransform,false,nullptr,ETeleportType::TeleportPhysics);
		Player->GetCharacterMovement()->SetPlaneConstraintOrigin(GuardPlane); Player->GetCharacterMovement()->Velocity = GuardVelocity;
		if (GuardViewTarget.IsValid() && GuardViewTarget != Player) GuardViewTarget->SetActorTransform(GuardViewTransform,false,nullptr,ETeleportType::TeleportPhysics);
	}
	const FGuid FinishedId = RequestId;
	if (!bSuccess && bFloorChange && Preloader && PendingFloorTag != 0 && PendingFloorTag != CurrentFloorTag) Preloader->ReleaseFloor(PendingFloorTag);
	const FARMapRoomRecord* StagedRecord = bSuccess ? FindCurrentRecord() : nullptr;
	const FString StagedRoom = StagedRecord && StagedRecord->Definition ? StagedRecord->Definition->GetName() : FString();
	Generation = nullptr; PendingFloor = nullptr; PendingVariants.Empty(); PendingCaptured.Empty(); PendingRecord = {};
	const TWeakObjectPtr<AARPlayerCharacter> GroundedPlayer = GuardedPlayer;
	auto* Transition = bPresenting ? UARRoomTransitionSubsystem::Get(this) : nullptr;
	if (bPresenting && (!Transition || bEnding)) bPresenting = false; // No presenter left: never leave input locked.
	const bool bKeepGuard = bSuccess && bPresenting; // 0.8.0.2: input stays locked until the fade-in ends.
	PendingLayout = {}; PendingContext = {}; RequestId.Invalidate(); TransitionState = EARMapTransitionState::Idle;
	if (!bKeepGuard) SetInputGuard(false);
	if (bSuccess && bGroundedPlacement)
	{
		if (bKeepGuard) bGroundedPending = true;
		else if (auto* Player = GroundedPlayer.Get())
			if (Player->GetMovementControlComponent()->CanMoveAtAll()) { Player->GetCharacterMovement()->StopMovementImmediately(); Player->GetCharacterMovement()->SetMovementMode(MOVE_Walking); }
	}
	bGroundedPlacement = false; bAwaitingCover = false; bStageRequested = false; AssetWaitStart = 0;
	if (!bSuccess) bEncounterDeferred = false;
	const double AssetWait = AssetWaitSeconds; AssetWaitSeconds = 0;
	ARMapLegacy::Bool(GetOwner(),TEXT("blsChangingRoom"),false);
	if (Transition && bPresenting)
	{
		if (bSuccess) Transition->NotifyStaged(FinishedId,true,StagedRoom,AssetWait);
		else Transition->NotifyRequestFinished(FinishedId,false);
	}
	else if (bSuccess && !bEnding)
		if (auto* Record = FindCurrentRecord())
		{
			const FARMapContext Ctx = CurrentContext; UARMapRoomDefinition* Room = Record->Definition;
			OnRoomReady.Broadcast(Ctx,Room); if (IsCurrent(Ctx)) OnRoomRevealed.Broadcast(Ctx,Room);
		}
	if (!bEnding) OnRequestFinished.Broadcast(FinishedId,bSuccess,F); // Last external call; callbacks may start the next request.
}
void UARMapRuntimeComponent::SetInputGuard(bool bEnabled)
{
	if (bEnabled && !InputGuard)
	{
		bGroundedPlacement = false;
		auto* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this,0));
		auto* PC = Player ? Cast<APlayerController>(Player->GetController()) : nullptr;
		if (!PC) return;
		GuardedPlayer = Player; GuardTransform = Player->GetActorTransform(); GuardVelocity = Player->GetVelocity(); GuardPlane = Player->GetCharacterMovement()->GetPlaneConstraintOrigin();
		GuardViewTarget = PC->GetViewTarget(); if (GuardViewTarget.IsValid()) GuardViewTransform = GuardViewTarget->GetActorTransform();
		MovementGuard = Player->GetMovementControlComponent()->AcquireMovementLock(TEXT("MapTransition"),EARMovementLockType::AllMovement);
		Player->GetMovementControlComponent()->StopMovementImmediately();
		InputGuard = NewObject<UInputComponent>(GetOwner()); InputGuard->bBlockInput = true; InputGuard->Priority = MAX_int32;
		InputGuard->RegisterComponent(); PC->PushInputComponent(InputGuard);
	}
	else if (!bEnabled && InputGuard)
	{
		if (auto* Player = GuardedPlayer.Get())
		{
			if (auto* PC = Cast<APlayerController>(Player->GetController())) PC->PopInputComponent(InputGuard);
			Player->GetMovementControlComponent()->ReleaseMovementLock(MovementGuard);
		}
		InputGuard->DestroyComponent(); InputGuard = nullptr; GuardedPlayer.Reset(); GuardViewTarget.Reset(); MovementGuard = {};
	}
}
bool UARMapRuntimeComponent::BeginPresentation(bool bInstant)
{
	auto* Transition = UARRoomTransitionSubsystem::Get(this);
	if (bEnding || !Transition || !Transition->CanPresent()) return false;
	bPresenting = true; bAwaitingCover = true; bStageRequested = false; bEncounterDeferred = false; bGroundedPending = false;
	PresentationId = RequestId; AssetWaitStart = 0; AssetWaitSeconds = 0;
	SetInputGuard(true); // Lock from acceptance: the player stops at the door while the screen fades out.
	Transition->BeginTransition(this,RequestId,bFloorChange ? PendingFloorNumber : FloorNumber,bInstant,bFloorChange);
	return true;
}
void UARMapRuntimeComponent::QueueStage(FGuid Id)
{
	if (BeginPresentation(false)) { bStageRequested = true; return; }
	GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,[this,Id]() { if (RequestId == Id) StageRoom(); }));
}
void UARMapRuntimeComponent::TryStage()
{
	if (bPresenting && bAwaitingCover) { bStageRequested = true; return; }
	if (bPresenting) StageWhenAssetsReady(RequestId); else StageRoom();
}
void UARMapRuntimeComponent::NotifyScreenCovered(FGuid Id)
{
	if (!bPresenting || Id != PresentationId || Id != RequestId) return;
	bAwaitingCover = false;
	if (bStageRequested) StageWhenAssetsReady(Id);
}
void UARMapRuntimeComponent::StageWhenAssetsReady(FGuid Id)
{
	if (bEnding || Id != RequestId) return;
	bStageRequested = false;
	// While the screen is black, wait for this room's background load without blocking (the moving screen can animate).
	// After the configured wait the remainder is loaded synchronously inside StageRoom, as before.
	UARMapRoomDefinition* Definition = PendingRecord.Definition;
	const double Now = FPlatformTime::Seconds();
	// Floor entry (first floor, next floor): wait until every room of the new floor is loaded, so rooms inside the floor
	// become ready without loading (2026-11-27 user decision). Other moves wait only for the target room, briefly.
	const auto* Settings = GetDefault<UARRoomTransitionSettings>();
	const bool bWholeFloor = bFloorChange && Settings->bWaitWholeFloorOnEntry;
	const bool bPending = Preloader && (bWholeFloor ? Preloader->GetPendingCount() > 0 : (Definition && Preloader->IsRoomPending(Definition)));
	if (bPending)
	{
		if (AssetWaitStart <= 0) AssetWaitStart = Now;
		if (Now - AssetWaitStart < (bWholeFloor ? Settings->FloorEntryWaitMaxSeconds : Settings->PreloadWaitMaxSeconds))
		{
			GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,[this,Id]() { StageWhenAssetsReady(Id); }));
			return;
		}
	}
	if (AssetWaitStart > 0) AssetWaitSeconds += Now - AssetWaitStart;
	AssetWaitStart = 0;
	StageRoom();
}
void UARMapRuntimeComponent::NotifyPresentationReady(FGuid Id)
{
	if (Id != PresentationId || bEnding) return;
	if (bEncounterDeferred) { bEncounterDeferred = false; StartPreparedEncounter(CurrentContext.RoomInstanceId); }
	if (auto* Record = FindCurrentRecord()) OnRoomReady.Broadcast(CurrentContext,Record->Definition);
}
void UARMapRuntimeComponent::NotifyPresentationRevealed(FGuid Id,bool bSucceeded)
{
	if (Id != PresentationId) return;
	bPresenting = false; PresentationId.Invalidate();
	ReleasePresentationGuard();
	if (bSucceeded && !bEnding) if (auto* Record = FindCurrentRecord()) OnRoomRevealed.Broadcast(CurrentContext,Record->Definition);
}
void UARMapRuntimeComponent::ReleasePresentationGuard()
{
	const TWeakObjectPtr<AARPlayerCharacter> Player = GuardedPlayer;
	SetInputGuard(false);
	if (bGroundedPending) if (auto* P = Player.Get())
		if (P->GetMovementControlComponent()->CanMoveAtAll()) { P->GetCharacterMovement()->StopMovementImmediately(); P->GetCharacterMovement()->SetMovementMode(MOVE_Walking); }
	bGroundedPending = false;
}
int32 UARMapRuntimeComponent::GetPendingPreloadCount() const { return Preloader ? Preloader->GetPendingCount() : 0; }
void UARMapRuntimeComponent::RequestFloorPreload(UARMapFloorDefinition* Floor,const TArray<UARMapRoomDefinition*>& Rooms)
{
	if (!Floor || !GetDefault<UARRoomTransitionSettings>()->bPreloadFloorRooms) return;
	if (!Preloader) Preloader = NewObject<UARMapRoomPreloader>(this);
	TArray<UARMapRoomDefinition*> Ordered; Ordered.Add(Floor->StartRoom);
	for (auto* Room : Rooms) Ordered.AddUnique(Room);
	Ordered.AddUnique(Floor->CheckpointRoom);
	PendingFloorTag = ++FloorTag;
	Preloader->RequestRooms(Ordered,PendingFloorTag);
}
void UARMapRuntimeComponent::StartPreparedEncounter(FGuid RoomId)
{
	if (!bEnding && CurrentHost && CurrentContext.RoomInstanceId == RoomId)
		if (auto* E = CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>()) E->ActivateEncounter();
}
bool UARMapRuntimeComponent::IsCurrent(const FARMapContext& C) const
{ return !bEnding && C.RunId == CurrentContext.RunId && C.FloorRunId == CurrentContext.FloorRunId && C.RoomInstanceId == CurrentContext.RoomInstanceId && C.EncounterId == CurrentContext.EncounterId && C.RoomKey.ToName() == CurrentContext.RoomKey.ToName(); }
bool UARMapRuntimeComponent::CanUseMapContext(const FARMapContext& C) const
{
	if (!IsCurrent(C) || !AllowsEncounterCallbacks() || !IsValid(CurrentHost)) return false;
	if (C.SourceLogicalId.IsNone()) return true;
	const auto* Encounter = CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>();
	return Encounter && Encounter->GetEncounterState() == EARMapRoomState::Combat;
}
bool UARMapRuntimeComponent::RollClearReward(int32 Floor,FIntPoint Coord,double Chance) const
{
	// Stable per-room chance, independent of frame order and revisit count.
	FARMapRandom Random(FARMapRandom::Mix(uint64(MasterSeed) ^ uint64(Floor) ^ uint64(uint32(Coord.X))*0xD1B54A32D192ED03ULL ^ uint64(uint32(Coord.Y))));
	return Random.Unit() < Chance;
}
FARMapRoomRecord* UARMapRuntimeComponent::FindCurrentRecord() { return Records.Find(CurrentContext.RoomKey.ToName()); }
bool UARMapRuntimeComponent::IsCurrentRoomUnclearedCombat() const
{
	const FARMapRoomRecord* R = Records.Find(CurrentContext.RoomKey.ToName());
	return R && R->Definition && R->Definition->bUseCombat && !R->bCleared;
}
void UARMapRuntimeComponent::NotifyCleared(const FARMapContext& C)
{
	if (!IsCurrent(C)) return;
	auto* R = FindCurrentRecord(); if (!R || R->bCleared) return;
	R->bCleared = true; if (!C.RoomKey.bCheckpoint) LastSafeCoord = C.RoomKey.Coord;
	if (!R->bRewardRolled)
	{
		R->bRewardRolled = true;
		R->bRewardSelected = RollClearReward(FloorNumber,C.RoomKey.Coord,R->Definition->ClearReward.SpawnChance);
	}
	auto* Definition = R->Definition.Get();
	FARMapFailure F; if (!CurrentHost->SpawnClearReward(*R,F)) UE_LOG(LogTemp,Warning,TEXT("Map reward: %s"),*F.Message.ToString());
	if (!IsCurrent(C)) return;
	auto* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (Definition->bUseCombat && IsValid(Player) && !Player->IsActorBeingDestroyed() && !Player->GetHealthComponent()->IsDead())
	{
		const auto* Stats = Player->GetStatsComponent();
		const bool bFillMana = Stats->GetFinalStat(EARStatType::ManaRecoveryPerSecond) >= 1.0f;
		const bool bFillStamina = Stats->GetFinalStat(EARStatType::StaminaRecoveryPerSecond) >= 1.0f;
		FARSourceInfo Source;
		Source.SourceId = TEXT("CombatRoomClear");
		if (bFillMana)
		{
			auto* Mana = Player->GetManaComponent();
			Mana->Restore(Mana->GetMax() - Mana->GetCurrent(), Source);
		}
		if (bFillStamina && IsCurrent(C) && IsValid(Player) && !Player->IsActorBeingDestroyed()
			&& !Player->GetHealthComponent()->IsDead())
		{
			auto* Stamina = Player->GetStaminaComponent();
			Stamina->Restore(Stamina->GetMax() - Stamina->GetCurrent(), Source);
		}
	}
	if (IsCurrent(C)) OnRoomCleared.Broadcast(C, Definition);
}
FARMapRequestResult UARMapRuntimeComponent::RequestSafeReturn(FGuid RoomId)
{
	// Explicit exception path: reset encounter execution; frozen plans and reward history stay in Records.
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	if (!CurrentFloor || RoomId != CurrentContext.RoomInstanceId) return Reject(TEXT("StaleContext"),TEXT("원래 방 문맥이 아닙니다."));
	const auto* Slot = CurrentLayout.Rooms.FindByPredicate([&](const auto& R) { return R.Coord == LastSafeCoord; });
	if (!Slot) return Reject(TEXT("MissingSafeRoom"),TEXT("안전 복귀방이 없습니다."));
	auto Result = Accept(); bFloorChange = false; PendingFloor = CurrentFloor; PendingFloorNumber = FloorNumber;
	PendingContext = CurrentContext; PendingContext.RoomKey = {}; PendingContext.RoomKey.Coord = LastSafeCoord;
	PendingContext.RoomInstanceId = FGuid::NewGuid(); PendingContext.EncounterId = FGuid::NewGuid(); PendingContext.WaveId = NAME_None;
	PendingRecord = Records.FindRef(PendingContext.RoomKey.ToName()); PendingRecord.Key = PendingContext.RoomKey; PendingRecord.Definition = Variants[Slot->VariantIndex];
	EntryDirection = 4; const FGuid Id = RequestId;
	QueueStage(Id); return Result;
}
bool UARMapRuntimeComponent::TryBeginRewardDelivery(const FARMapContext& C,FName Reward,FGuid& Id)
{
	Id.Invalidate(); auto* R = FindCurrentRecord();
	if (!IsCurrent(C) || !R || Reward.IsNone() || R->DeliveredRewards.Contains(Reward) || R->UnknownRewards.Contains(Reward)) return false;
	for (const auto& Pair : Deliveries) if (Pair.Value.Room == C.RoomKey.ToName() && Pair.Value.Reward == Reward) return false;
	Id = FGuid::NewGuid(); Deliveries.Add(Id,{C.RoomKey.ToName(),Reward}); return true;
}
bool UARMapRuntimeComponent::RecordActorStateChanged(const FARMapContext& C,FARMapFailure& F)
{
	if (!IsCurrent(C) || IsBusy() || !CurrentHost) { F = FARMapFailure::Make(TEXT("StaleContext"),TEXT("현재 방의 상태 기록 요청이 아닙니다.")); return false; }
	// Host checks reentrancy before clearing its output. A nested rejected capture must
	// not erase the outer operation's rooted snapshots.
	if (!CurrentHost->Capture(PendingCaptured,F)) { if (F.Code != TEXT("CaptureInProgress")) PendingCaptured.Empty(); return false; }
	if (auto* R = FindCurrentRecord()) for (const auto& S : PendingCaptured)
	{
		if (auto* Old = R->Actors.FindByPredicate([&](const auto& A) { return A.LogicalId == S.LogicalId; })) *Old = S;
		else R->Actors.Add(S);
	}
	PendingCaptured.Empty(); return true;
}
bool UARMapRuntimeComponent::RegisterRoomActor(const FARMapContext& C,AActor* Actor,FName Id,EARMapActorRole Role,bool bSave,FARMapFailure& F)
{
	if (!IsCurrent(C) || IsBusy() || !CurrentHost) { F = FARMapFailure::Make(TEXT("StaleContext"),TEXT("원래 방의 현재 등록 요청이 아닙니다."),Id); return false; }
	if (Role == EARMapActorRole::Combat) { F = FARMapFailure::Make(TEXT("ReservationRequired"),TEXT("적은 소환 예약과 외부 생성 적 등록 노드를 사용하세요."),Id); return false; }
	return CurrentHost->RegisterActor(Actor,Id,Role,bSave,F);
}
bool UARMapRuntimeComponent::UnregisterRoomActor(const FARMapContext& C,AActor* Actor,FName Id,AActor* NewOwner,FARMapFailure& F)
{
	if (!IsCurrent(C) || IsBusy() || !CurrentHost) { F = FARMapFailure::Make(TEXT("StaleContext"),TEXT("원래 방의 현재 이관 요청이 아닙니다."),Id); return false; }
	if (!CurrentHost->UnregisterActor(Actor,Id,NewOwner,F)) return false;
	if (auto* Record = FindCurrentRecord())
	{
		auto* Saved = Record->Actors.FindByPredicate([&](const auto& S) { return S.LogicalId == Id; });
		if (!Saved) { FARMapSavedActor Item; Item.LogicalId = Id; Item.bRemoved = true; Record->Actors.Add(Item); }
		else Saved->bRemoved = true;
	}
	return true;
}
FARMapRequestResult UARMapRuntimeComponent::RequestEncounterRetry(FGuid RoomId)
{
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	auto* Encounter = CurrentHost ? CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>() : nullptr;
	if (!Encounter || Encounter->GetEncounterState() != EARMapRoomState::Error || RoomId != CurrentContext.RoomInstanceId)
		return Reject(TEXT("NotFaulted"),TEXT("현재 오류가 난 방 전투만 재시도할 수 있습니다."));
	auto Result = Accept(); bFloorChange = false; PendingFloor = CurrentFloor; PendingFloorNumber = FloorNumber;
	PendingContext = CurrentContext; PendingContext.RoomInstanceId = FGuid::NewGuid(); PendingContext.EncounterId = FGuid::NewGuid(); PendingContext.WaveId = NAME_None;
	PendingRecord = *FindCurrentRecord(); EntryDirection = 4; const FGuid Id = RequestId;
	QueueStage(Id); return Result;
}
bool UARMapRuntimeComponent::ReportRewardOutcome(FGuid Id,bool bApplied,bool bKnown)
{
	const auto* Found = Deliveries.Find(Id); if (!Found) return false;
	if (auto* R = Records.Find(Found->Room)) { if (bApplied) R->DeliveredRewards.Add(Found->Reward); else if (!bKnown) R->UnknownRewards.Add(Found->Reward); }
	Deliveries.Remove(Id); return true;
}
bool UARMapRuntimeComponent::QueueEnemyDeathReward(const FARMapContext& C,const FARMapRewardDefinition& D,const FTransform& Transform,FARMapFailure& F)
{
	if (!IsCurrent(C) || C.SourceLogicalId.IsNone()) { F = FARMapFailure::Make(TEXT("StaleContext"),TEXT("원래 처치 대상의 방/논리 ID가 필요합니다.")); return false; }
	if (!FMath::IsFinite(D.SpawnChance) || D.SpawnChance < 0 || D.SpawnChance > 1 || (D.SpawnChance > 0 && D.ActorClass.IsNull()))
	{ F = FARMapFailure::Make(TEXT("InvalidReward"),TEXT("보상 클래스와 생성 확률을 확인하세요.")); return false; }
	auto* Record = FindCurrentRecord(); if (!Record) return false;
	const FName Key(*(TEXT("KillReward/") + C.SourceLogicalId.ToString()));
	if (Record->KillRewards.ContainsByPredicate([&](const auto& R) { return R.Key == Key; })) return true;
	uint64 Seed = FARMapRandom::Mix(uint64(MasterSeed) ^ uint64(FloorNumber));
	for (TCHAR Character : (C.RoomKey.ToName().ToString() + TEXT("/") + Key.ToString())) Seed = FARMapRandom::Mix(Seed ^ uint64(Character));
	FARMapRandom Random(Seed); FARMapSavedReward Saved;
	Saved.Key = Key; Saved.Definition = D; Saved.Transform = Transform; Saved.bSelected = Random.Unit() < D.SpawnChance;
	Record->KillRewards.Add(Saved); return true;
}
bool UARMapRuntimeComponent::RequestEnemyRewardSpawn(const FARMapContext& C,const FARMapRewardDefinition& D,const FTransform& Transform,FARMapFailure& F)
{
	if (IsBusy()) { F = FARMapFailure::Make(TEXT("Busy"),TEXT("물리 방 전환 중에는 새 보상을 생성할 수 없습니다.")); return false; }
	if (!QueueEnemyDeathReward(C,D,Transform,F)) return false;
	const auto* Record = FindCurrentRecord(); const FName Key(*(TEXT("KillReward/") + C.SourceLogicalId.ToString()));
	const auto* Saved = Record->KillRewards.FindByPredicate([&](const auto& R) { return R.Key == Key; });
	return CurrentHost && Saved && CurrentHost->SpawnManagedReward(*Saved,*Record,F);
}
void UARMapRuntimeComponent::ProcessPendingEnemyRewards()
{
	if (!CurrentHost || IsBusy()) return;
	const auto* Record = FindCurrentRecord(); if (!Record) return;
	// Snapshot keys before content callbacks; those callbacks may add other reward records.
	TArray<FName> Keys; for (const auto& R : Record->KillRewards) if (R.bSelected && !CurrentHost->HasAttemptedReward(R.Key)) Keys.Add(R.Key);
	for (FName Key : Keys)
	{
		Record = FindCurrentRecord(); if (!Record || !CurrentHost || IsBusy()) break;
		const auto* Saved = Record->KillRewards.FindByPredicate([&](const auto& R) { return R.Key == Key; });
		if (!Saved) continue;
		const FARMapSavedReward Copy = *Saved; FARMapFailure F;
		if (!CurrentHost->SpawnManagedReward(Copy,*Record,F)) UE_LOG(LogTemp,Warning,TEXT("Map kill reward %s: %s"),*Key.ToString(),*F.Message.ToString());
	}
}
void UARMapRuntimeComponent::SyncLegacyView()
{
	ARMapLegacy::Object(GetOwner(),TEXT("CurrentRoom"),CurrentHost ? CurrentHost->GetOwner() : nullptr);
	ARMapLegacy::Object(GetOwner(),TEXT("PlayerRef"),UGameplayStatics::GetPlayerPawn(this,0));
	ARMapLegacy::Set(GetOwner(),TEXT("CurrentRoomCoord"),CurrentContext.RoomKey.Coord);
	if (auto* P = FindFProperty<FArrayProperty>(GetOwner()->GetClass(),TEXT("RoomCoords")))
	{
		FScriptArrayHelper H(P,P->ContainerPtrToValuePtr<void>(GetOwner())); H.Resize(CurrentLayout.Rooms.Num());
		for (int32 I = 0; I < H.Num(); ++I) *reinterpret_cast<FIntPoint*>(H.GetRawPtr(I)) = CurrentLayout.Rooms[I].Coord;
	}
	if (auto* P = FindFProperty<FArrayProperty>(GetOwner()->GetClass(),TEXT("RoomTypes")))
	{
		FScriptArrayHelper H(P,P->ContainerPtrToValuePtr<void>(GetOwner())); H.Resize(CurrentLayout.Rooms.Num());
		for (int32 I = 0; I < H.Num(); ++I) if (Variants.IsValidIndex(CurrentLayout.Rooms[I].VariantIndex)) *H.GetRawPtr(I) = uint8(Variants[CurrentLayout.Rooms[I].VariantIndex]->RoomKind);
	}
}
bool UARMapRuntimeComponent::ShouldLockStartRoomForWeapon(int32 InFloorNumber,bool bStartRoom,bool bCheckpointRoom,const UARLoadoutComponent* Loadout)
{
	return InFloorNumber == 1 && bStartRoom && !bCheckpointRoom && Loadout && !Loadout->GetEquippedWeapon();
}
void UARMapRuntimeComponent::UpdateStartWeaponLock(AARPlayerCharacter* Player,UARMapEncounterComponent* Encounter,bool bStartRoom)
{
	ReleaseStartWeaponLock(); // 이전 방의 잠금은 그 방과 함께 사라졌다
	UARLoadoutComponent* Loadout = Player ? Player->GetLoadoutComponent() : nullptr;
	if (!Encounter || !ShouldLockStartRoomForWeapon(FloorNumber,bStartRoom,CurrentContext.RoomKey.bCheckpoint,Loadout)) return;
	StartWeaponLock = Encounter->AcquireRoomDoorLock(GetOwner(),TEXT("StartRoomWeapon"));
	if (!StartWeaponLock.IsValid()) return;
	StartWeaponLockRoom = Encounter; StartWeaponLoadout = Loadout;
	Loadout->OnLoadoutChanged.AddUniqueDynamic(this,&UARMapRuntimeComponent::HandleStartWeaponLoadoutChanged);
}
void UARMapRuntimeComponent::ReleaseStartWeaponLock()
{
	if (UARMapEncounterComponent* E = StartWeaponLockRoom.Get(); E && StartWeaponLock.IsValid()) E->ReleaseRoomDoorLock(GetOwner(),StartWeaponLock);
	if (UARLoadoutComponent* L = StartWeaponLoadout.Get()) L->OnLoadoutChanged.RemoveDynamic(this,&UARMapRuntimeComponent::HandleStartWeaponLoadoutChanged);
	StartWeaponLock.Invalidate(); StartWeaponLockRoom.Reset(); StartWeaponLoadout.Reset();
}
void UARMapRuntimeComponent::HandleStartWeaponLoadoutChanged(int32 Revision)
{
	const UARLoadoutComponent* L = StartWeaponLoadout.Get();
	if (!L || L->GetEquippedWeapon()) ReleaseStartWeaponLock(); // 무기를 들면 문이 열린다
}
void UARMapRuntimeComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	ReleaseStartWeaponLock();
	bEnding = true; if (Generation) Generation->Cancel(); SetInputGuard(false); bPresenting = false;
	if (Preloader) Preloader->ReleaseAll();
	if (CurrentHost) { if (auto* E = CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>()) E->Shutdown(); CurrentHost->Cleanup(TEXT("MapEnded")); }
	if (Candidate) { if (auto* H = Candidate->FindComponentByClass<UARMapRoomHostComponent>()) H->Cleanup(TEXT("MapEnded")); Candidate->Destroy(); }
	Super::EndPlay(Reason);
}
