#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapRoomHostComponent.h"
#include "Map/ARMapEncounterComponent.h"
#include "Map/ARMapGenerationTask.h"
#include "ARMapLegacyBridge.h"
#include "Components/InputComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARMovementControlComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Engine/World.h"
#include "TimerManager.h"

namespace
{
const FIntPoint Offsets[] = {{0,1},{0,-1},{-1,0},{1,0}};
uint8 Opposite(uint8 D) { return D < 4 ? (D ^ 1) : 4; }
}

FARMapRequestResult UARMapRuntimeComponent::Reject(FName Code,const TCHAR* Text) const
{ FARMapRequestResult R; R.Failure = FARMapFailure::Make(Code,Text); return R; }
bool UARMapRuntimeComponent::CanRequest(FARMapFailure& F) const
{
	if (bEnding || IsBusy()) { F = FARMapFailure::Make(TEXT("Busy"),TEXT("맵 이동이 진행 중입니다.")); return false; }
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
	PendingRecord.Key = PendingContext.RoomKey; StageRoom();
}

FARMapRequestResult UARMapRuntimeComponent::RequestAdjacentRoom(FGuid RoomId,uint8 Direction)
{
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	if (!CurrentHost || CurrentContext.RoomInstanceId != RoomId || Direction >= 4 || CurrentContext.RoomKey.bCheckpoint) return Reject(TEXT("StaleContext"),TEXT("원래 방 문맥 또는 방향이 올바르지 않습니다."));
	if (const auto* E = CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>(); E && E->IsDoorLocked()) return Reject(TEXT("DoorLocked"),TEXT("전투 또는 별도 요청으로 문이 잠겨 있습니다."));
	const auto Coord = CurrentContext.RoomKey.Coord + Offsets[Direction];
	if (!CurrentLayout.IsConnected(CurrentContext.RoomKey.Coord,Coord)) return Reject(TEXT("NotConnected"),TEXT("실제 문으로 연결된 방이 아닙니다."));
	const auto* Slot = CurrentLayout.Rooms.FindByPredicate([&](const auto& R) { return R.Coord == Coord; });
	if (!Slot || !Variants.IsValidIndex(Slot->VariantIndex)) return Reject(TEXT("MissingRoom"),TEXT("목적 방 설정을 찾을 수 없습니다."));
	auto Result = Accept(); bFloorChange = false; PendingFloor = CurrentFloor; PendingFloorNumber = FloorNumber;
	PendingContext = CurrentContext; PendingContext.RoomKey.Coord = Coord; PendingContext.RoomInstanceId = FGuid::NewGuid(); PendingContext.EncounterId = FGuid::NewGuid(); PendingContext.WaveId = NAME_None;
	PendingRecord = Records.FindRef(PendingContext.RoomKey.ToName()); PendingRecord.Key = PendingContext.RoomKey; PendingRecord.Definition = Variants[Slot->VariantIndex];
	EntryDirection = Opposite(Direction); const FGuid Id = RequestId;
	GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,[this,Id]() { if (RequestId == Id) StageRoom(); })); return Result;
}

FARMapRequestResult UARMapRuntimeComponent::RequestCheckpointRoom(FGuid RoomId)
{
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	const auto* Record = FindCurrentRecord();
	if (!Record || RoomId != CurrentContext.RoomInstanceId || !Record->bCleared || Record->Definition->RoomKind != EARMapRoomKind::Boss || CurrentContext.RoomKey.bCheckpoint) return Reject(TEXT("BossNotCleared"),TEXT("보스방 전투를 모두 완료해야 합니다."));
	if (!CurrentFloor->CheckpointRoom) return Reject(TEXT("MissingCheckpoint"),TEXT("중간 점검방 설정이 없습니다."));
	auto Result = Accept(); bFloorChange = false; PendingFloor = CurrentFloor; PendingFloorNumber = FloorNumber;
	PendingContext = CurrentContext; PendingContext.RoomKey.bCheckpoint = true; PendingContext.RoomKey.CheckpointId = CurrentFloor->CheckpointRoom->VariantId;
	PendingContext.RoomInstanceId = FGuid::NewGuid(); PendingContext.EncounterId = FGuid::NewGuid(); PendingContext.WaveId = NAME_None;
	PendingRecord = Records.FindRef(PendingContext.RoomKey.ToName()); PendingRecord.Key = PendingContext.RoomKey; PendingRecord.Definition = CurrentFloor->CheckpointRoom;
	EntryDirection = 4; const FGuid Id = RequestId;
	GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,[this,Id]() { if (RequestId == Id) StageRoom(); })); return Result;
}
FARMapRequestResult UARMapRuntimeComponent::RequestNextFloor(FGuid RoomId)
{
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	if (RoomId != CurrentContext.RoomInstanceId || !CurrentContext.RoomKey.bCheckpoint || !CurrentFloor) return Reject(TEXT("NotCheckpoint"),TEXT("중간 점검방에서 다음 계층으로 이동하세요."));
	if (!CurrentFloor->NextFloor) return Reject(TEXT("MissingNextFloor"),TEXT("다음 계층 설정이 없습니다. 자동 엔딩은 실행하지 않습니다."));
	auto Result = Accept(); GenerateFloor(CurrentFloor->NextFloor,FloorNumber + 1); return Result;
}
bool UARMapRuntimeComponent::CancelMapRequest(FGuid Id)
{
	if (!IsBusy() || Id != RequestId || TransitionState == EARMapTransitionState::Committing || TransitionState == EARMapTransitionState::Dispatching) return false;
	if (Generation) Generation->Cancel(); Finish(false,FARMapFailure::Make(TEXT("Cancelled"),TEXT("이동 요청을 취소했습니다."))); return true;
}

void UARMapRuntimeComponent::StageRoom()
{
	if (bEnding) return;
	if (UGameplayStatics::IsGamePaused(this)) { Finish(false,FARMapFailure::Make(TEXT("Paused"),TEXT("방 교체 전에 일시정지가 시작됐습니다."))); return; }
	auto* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this,0));
	if (!Player || (Player->GetUIManagerComponent() && Player->GetUIManagerComponent()->IsScreenOpen()))
	{ Finish(false,FARMapFailure::Make(TEXT("UIContextBusy"),TEXT("플레이어 또는 화면 문맥이 바뀌었습니다."))); return; }
	TransitionState = EARMapTransitionState::Preparing; SetInputGuard(true);
	FARMapFailure Failure;
	if (!PendingRecord.Definition || !PendingRecord.Definition->ValidateDefinition(Failure)) { Finish(false,Failure); return; }
	PendingCaptured.Empty();
	if (CurrentHost && !CurrentHost->Capture(PendingCaptured,Failure)) { Finish(false,Failure); return; }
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
	if (!Host->Prepare(this,PendingRecord.Definition,PendingContext,Mask,PendingRecord,Failure)) { Finish(false,Failure); return; }
	FVector Destination;
	if (!Host->EntryLocation(EntryDirection,Destination)) { Finish(false,FARMapFailure::Make(TEXT("MissingEntry"),TEXT("방 진입점 계약이 없습니다."))); return; }
	Host->ActivateTerrainOnly(); // NPC/environment callbacks remain inactive until the commit.
	const FTransform OldTransform = Player->GetActorTransform();
	const FVector OldPlane = Player->GetCharacterMovement()->GetPlaneConstraintOrigin();
	// Reuse the original placement path (capsule plane, floor height and camera snap).
	ARMapLegacy::Object(GetOwner(),TEXT("CurrentRoom"),Candidate);
	ARMapLegacy::FCall Place(GetOwner(),TEXT("PlaceTeamPlayerInRoom")); Place.Byte(TEXT("EnterFrom"),EntryDirection);
	const bool bPlaced = Place.Invoke();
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
	CurrentFloor = PendingFloor; FloorNumber = PendingFloorNumber; CurrentContext = PendingContext; CurrentHost = Host;
	Records.Add(CurrentContext.RoomKey.ToName(),PendingRecord); Candidate = nullptr;
	if (!PendingRecord.Definition->bUseCombat) Records.FindChecked(CurrentContext.RoomKey.ToName()).bCleared = true;
	if (Records.FindChecked(CurrentContext.RoomKey.ToName()).bCleared && !CurrentContext.RoomKey.bCheckpoint) LastSafeCoord = CurrentContext.RoomKey.Coord;
	SyncLegacyView();
	if (auto* Encounter = Host->GetOwner()->FindComponentByClass<UARMapEncounterComponent>())
		if (!Encounter->PrepareEncounter(this,Host,Failure)) { Encounter->SetFault(Failure); }
	Host->SetRoomActive(true);
	TransitionState = EARMapTransitionState::Dispatching;
	const FGuid Id = RequestId, RoomId = CurrentContext.RoomInstanceId;
	OnRoomEntered.Broadcast(CurrentContext,PendingRecord.Definition);
	if (bEnding || RequestId != Id) return;
	if (bFloorChange) OnFloorChanged.Broadcast(FloorNumber,CurrentFloor);
	if (bEnding || RequestId != Id) return;
	GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,[this,RoomId]() { StartPreparedEncounter(RoomId); }));
	Finish(true,{});
}
void UARMapRuntimeComponent::Finish(bool bSuccess,FARMapFailure F)
{
	if (Candidate)
	{
		if (auto* Host = Candidate->FindComponentByClass<UARMapRoomHostComponent>()) Host->Cleanup(TEXT("Rollback"));
		Candidate->Destroy(); Candidate = nullptr;
	}
	if (!bSuccess && CurrentHost) { CurrentHost->SetRoomActive(true); ARMapLegacy::Object(GetOwner(),TEXT("CurrentRoom"),CurrentHost->GetOwner()); }
	const FGuid FinishedId = RequestId;
	Generation = nullptr; PendingFloor = nullptr; PendingVariants.Empty(); PendingCaptured.Empty(); PendingRecord = {};
	PendingLayout = {}; PendingContext = {}; RequestId.Invalidate(); TransitionState = EARMapTransitionState::Idle; SetInputGuard(false);
	ARMapLegacy::Bool(GetOwner(),TEXT("blsChangingRoom"),false);
	if (!bEnding) OnRequestFinished.Broadcast(FinishedId,bSuccess,F); // Last external call; callbacks may start the next request.
}
void UARMapRuntimeComponent::SetInputGuard(bool bEnabled)
{
	if (bEnabled && !InputGuard)
	{
		auto* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this,0));
		auto* PC = Player ? Cast<APlayerController>(Player->GetController()) : nullptr;
		if (!PC) return;
		GuardedPlayer = Player; MovementGuard = Player->GetMovementControlComponent()->AcquireMovementLock(TEXT("MapTransition"),EARMovementLockType::AllMovement);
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
		InputGuard->DestroyComponent(); InputGuard = nullptr; GuardedPlayer.Reset(); MovementGuard = {};
	}
}
void UARMapRuntimeComponent::StartPreparedEncounter(FGuid RoomId)
{
	if (!bEnding && CurrentHost && CurrentContext.RoomInstanceId == RoomId)
		if (auto* E = CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>()) E->ActivateEncounter();
}
bool UARMapRuntimeComponent::IsCurrent(const FARMapContext& C) const
{ return !bEnding && C.RunId == CurrentContext.RunId && C.FloorRunId == CurrentContext.FloorRunId && C.RoomInstanceId == CurrentContext.RoomInstanceId && C.EncounterId == CurrentContext.EncounterId; }
FARMapRoomRecord* UARMapRuntimeComponent::FindCurrentRecord() { return Records.Find(CurrentContext.RoomKey.ToName()); }
void UARMapRuntimeComponent::NotifyCleared(const FARMapContext& C)
{
	if (!IsCurrent(C)) return;
	auto* R = FindCurrentRecord(); if (!R || R->bCleared) return;
	R->bCleared = true; if (!C.RoomKey.bCheckpoint) LastSafeCoord = C.RoomKey.Coord;
	if (!R->bRewardRolled)
	{
		R->bRewardRolled = true;
		// Stable per-room chance, independent of frame order and revisit count.
		FARMapRandom Random(FARMapRandom::Mix(uint64(MasterSeed) ^ uint64(FloorNumber) ^ uint64(uint32(C.RoomKey.Coord.X))*0xD1B54A32D192ED03ULL ^ uint64(uint32(C.RoomKey.Coord.Y))));
		R->bRewardSelected = Random.Unit() < R->Definition->ClearReward.SpawnChance;
	}
	FARMapFailure F; if (!CurrentHost->SpawnClearReward(*R,F)) UE_LOG(LogTemp,Warning,TEXT("Map reward: %s"),*F.Message.ToString());
	OnRoomCleared.Broadcast(C,R->Definition);
}
FARMapRequestResult UARMapRuntimeComponent::RequestSafeReturn(FGuid RoomId)
{
	// Explicit exception path: reset encounter execution; frozen plans and reward history stay in Records.
	FARMapFailure F; if (!CanRequest(F)) { FARMapRequestResult R; R.Failure = F; return R; }
	if (!CurrentHost || RoomId != CurrentContext.RoomInstanceId) return Reject(TEXT("StaleContext"),TEXT("원래 방 문맥이 아닙니다."));
	const auto* Slot = CurrentLayout.Rooms.FindByPredicate([&](const auto& R) { return R.Coord == LastSafeCoord; });
	if (!Slot) return Reject(TEXT("MissingSafeRoom"),TEXT("안전 복귀방이 없습니다."));
	auto Result = Accept(); bFloorChange = false; PendingFloor = CurrentFloor; PendingFloorNumber = FloorNumber;
	PendingContext = CurrentContext; PendingContext.RoomKey = {}; PendingContext.RoomKey.Coord = LastSafeCoord;
	PendingContext.RoomInstanceId = FGuid::NewGuid(); PendingContext.EncounterId = FGuid::NewGuid(); PendingContext.WaveId = NAME_None;
	PendingRecord = Records.FindRef(PendingContext.RoomKey.ToName()); PendingRecord.Key = PendingContext.RoomKey; PendingRecord.Definition = Variants[Slot->VariantIndex];
	EntryDirection = 4; const FGuid Id = RequestId;
	GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,[this,Id]() { if (Id == RequestId) StageRoom(); })); return Result;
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
	PendingCaptured.Empty(); if (!CurrentHost->Capture(PendingCaptured,F)) { PendingCaptured.Empty(); return false; }
	if (auto* R = FindCurrentRecord()) for (const auto& S : PendingCaptured)
	{
		if (auto* Old = R->Actors.FindByPredicate([&](const auto& A) { return A.LogicalId == S.LogicalId; })) *Old = S;
		else R->Actors.Add(S);
	}
	PendingCaptured.Empty(); return true;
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
	GetWorld()->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this,[this,Id]() { if (Id == RequestId) StageRoom(); })); return Result;
}
bool UARMapRuntimeComponent::ReportRewardOutcome(FGuid Id,bool bApplied,bool bKnown)
{
	const auto* Found = Deliveries.Find(Id); if (!Found) return false;
	if (auto* R = Records.Find(Found->Room)) { if (bApplied) R->DeliveredRewards.Add(Found->Reward); else if (!bKnown) R->UnknownRewards.Add(Found->Reward); }
	Deliveries.Remove(Id); return true;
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
void UARMapRuntimeComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	bEnding = true; if (Generation) Generation->Cancel(); SetInputGuard(false);
	if (CurrentHost) { if (auto* E = CurrentHost->GetOwner()->FindComponentByClass<UARMapEncounterComponent>()) E->Shutdown(); CurrentHost->Cleanup(TEXT("MapEnded")); }
	if (Candidate) { if (auto* H = Candidate->FindComponentByClass<UARMapRoomHostComponent>()) H->Cleanup(TEXT("MapEnded")); Candidate->Destroy(); }
	Super::EndPlay(Reason);
}
