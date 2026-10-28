#include "Map/ARMapEncounterComponent.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapRoomHostComponent.h"
#include "Map/ARMapLayoutGenerator.h"
#include "Foundation/Characters/ARBaseEnemy.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Time/ARTimeSubsystem.h"
#include "NavigationSystem.h"
#include "Engine/World.h"
#include "Components/CapsuleComponent.h"
#include "ARMapPlacement.h"
#include "Kismet/GameplayStatics.h"

UARMapEncounterComponent::UARMapEncounterComponent() { PrimaryComponentTick.bCanEverTick = true; }
double UARMapEncounterComponent::Now() const { return UARTimeSubsystem::Now(this,EARTimeGroup::World); }
const FARMapSpawnRule* UARMapEncounterComponent::Rule(FName Id) const { return Rules.FindByPredicate([&](const auto& R) { return R.RuleId == Id; }); }
FARMapSpawnPlan* UARMapEncounterComponent::Plan(FName Id)
{
	auto* Record = Runtime ? Runtime->FindCurrentRecord() : nullptr;
	return Record ? Record->SpawnPlans.FindByPredicate([&](const auto& P) { return P.PlanKey == Id; }) : nullptr;
}
bool UARMapEncounterComponent::ValidContext(const FARMapContext& Given,FARMapFailure& F) const
{
	if (!Runtime || !Runtime->IsCurrent(Given) || Given.EncounterId != Context.EncounterId || bStopping || State == EARMapRoomState::Cleared || State == EARMapRoomState::Error)
	{ F = FARMapFailure::Make(TEXT("StaleContext"),TEXT("이미 끝났거나 다른 방의 전투 문맥입니다.")); return false; }
	if (!Runtime->AllowsEncounterCallbacks()) { F = FARMapFailure::Make(TEXT("Busy"),TEXT("물리 방 준비 중에는 전투 요청을 처리하지 않습니다.")); return false; }
	return true;
}
bool UARMapEncounterComponent::PrepareEncounter(UARMapRuntimeComponent* InRuntime,UARMapRoomHostComponent* InHost,FARMapFailure& F)
{
	Runtime = InRuntime; Host = InHost; Context = Host->GetContext();
	auto* Record = Runtime->FindCurrentRecord(); Definition = Record ? Record->Definition : nullptr;
	if (!Definition || !Definition->CollectRules(Rules,F)) return false;
	State = Record->bCleared || !Definition->bUseCombat ? EARMapRoomState::Cleared : EARMapRoomState::Preparing;
	if (State == EARMapRoomState::Cleared) { UpdateDoors(); return true; }
	Waves.SetNum(Definition->Waves.Num());
	for (const auto& W : Definition->Waves) for (FName R : W.SpawnRuleIds)
	{
		const FName Key(*FString::Printf(TEXT("Wave/%s/%s"),*W.WaveId.ToString(),*R.ToString()));
		FARMapSpawnPlan P; if (!MakePlan(Key,R,W.WaveId,P,F)) return false;
	}
	UpdateDoors(); return true;
}
void UARMapEncounterComponent::ActivateEncounter()
{
	if (State != EARMapRoomState::Preparing || bStopping) return;
	State = EARMapRoomState::Combat; bActive = true; StartedAt = Now(); UpdateDoors();
}
bool UARMapEncounterComponent::MakePlan(FName Key,FName RuleId,FName Wave,FARMapSpawnPlan& Out,FARMapFailure& F,bool bExternal)
{
	if (const auto* Existing = Plan(Key))
	{
		if (Existing->RuleId != RuleId || Existing->WaveId != Wave || Existing->bExternalGeneration != bExternal) { F = FARMapFailure::Make(TEXT("PlanConflict"),TEXT("같은 논리 요청 ID를 다른 소환 규칙이나 생성 방식에 사용할 수 없습니다."),Key); return false; }
		Out = *Existing; return true;
	}
	const auto* R = Rule(RuleId);
	if (!R || Key.IsNone()) { F = FARMapFailure::Make(TEXT("MissingRule"),TEXT("소환 규칙 또는 논리 요청 ID가 없습니다."),RuleId); return false; }
	Out = {}; Out.PlanKey = Key; Out.RuleId = RuleId; Out.WaveId = Wave; Out.bExternalGeneration = bExternal;
	// Hash characters explicitly: no process-dependent FName index or UObject hash.
	uint64 Hash = uint64(Runtime->GetLayout().AttemptSeed);
	for (TCHAR C : Key.ToString()) Hash = FARMapRandom::Mix(Hash ^ uint64(C));
	FARMapRandom Random(Hash);
	TArray<FName> Markers = R->MarkerIds.IsEmpty() ? Host->FindMarkers(RuleId) : R->MarkerIds;
	if (bExternal && Markers.IsEmpty()) Markers.Add(TEXT("External"));
	Markers.Sort(FNameLexicalLess());
	if (R->RequestedCount > 0 && Markers.IsEmpty()) { F = FARMapFailure::Make(TEXT("MissingMarker"),TEXT("이 규칙에 사용할 소환점이 없습니다."),RuleId); return false; }
	if (!bExternal) for (FName M : Markers) { FTransform T; if (!Host->GetMarker(M,T)) { F = FARMapFailure::Make(TEXT("MissingMarker"),TEXT("지정한 소환점 ID가 없습니다."),M); return false; } }
	TArray<double> Weights; for (const auto& C : R->Candidates) Weights.Add(C.Weight);
	const int32 Batches = R->bChancePerMarker ? Markers.Num() : 1;
	for (int32 Batch = 0; Batch < Batches; ++Batch)
	{
		if (Random.Unit() >= R->SpawnChance) continue;
		Out.bPassedChance = true; Out.Minimum += R->MinimumCount;
		for (int32 I = 0; I < R->RequestedCount; ++I)
		{
			if (Out.Enemies.Num() >= 4096) { F = FARMapFailure::Make(TEXT("SpawnPlanBudgetExceeded"),TEXT("소환 결정 한 묶음의 안전 한도 4096개를 넘었습니다."),RuleId); return false; }
			const int32 Pick = Random.Weighted(Weights);
			if (Pick == INDEX_NONE) { F = FARMapFailure::Make(TEXT("NoEnemyCandidate"),TEXT("소환 후보의 양수 가중치가 없습니다."),RuleId); return false; }
			FARMapPlannedEnemy E; E.EnemyClass = R->Candidates[Pick].EnemyClass;
			E.MarkerId = Markers[R->bChancePerMarker ? Batch : I % Markers.Num()];
			E.LogicalId = FName(*FString::Printf(TEXT("%s/%d"),*Key.ToString(),Out.Enemies.Num())); Out.Enemies.Add(E);
		}
	}
	Runtime->FindCurrentRecord()->SpawnPlans.Add(Out); return true;
}
bool UARMapEncounterComponent::RequestWaveStart(const FARMapContext& C,FName Id,FARMapFailure& F)
{
	if (!ValidContext(C,F)) return false;
	const int32 Index = Definition->Waves.IndexOfByPredicate([&](const auto& W) { return W.WaveId == Id; });
	if (!Waves.IsValidIndex(Index) || Definition->Waves[Index].StartCondition != EARMapWaveStart::External)
	{ F = FARMapFailure::Make(TEXT("InvalidWave"),TEXT("외부 시작 웨이브가 아닙니다."),Id); return false; }
	Waves[Index].bRequested = true; return true;
}
bool UARMapEncounterComponent::ResolveMapSpawnPlan(const FARMapExternalSpawnSpec& Spec,FARMapSpawnPlan& Out,FARMapFailure& F)
{
	if (!ValidContext(Spec.Context,F)) return false;
	const int32 WaveIndex = Definition->Waves.IndexOfByPredicate([&](const auto& W) { return W.WaveId == Spec.Context.WaveId; });
	if (Spec.Context.WaveId.IsNone() || !Waves.IsValidIndex(WaveIndex) || !Waves[WaveIndex].bStarted || Waves[WaveIndex].bComplete)
	{ F = FARMapFailure::Make(TEXT("AmbiguousWave"),TEXT("소환자의 원래 웨이브 문맥이 필요합니다.")); return false; }
	if (Spec.Pattern)
	{
		TArray<FARMapSpawnRule> CandidateRules = Rules;
		for (const auto& New : Spec.Pattern->Rules)
		{
			const auto* Old = Rule(New.RuleId);
			if (Old)
			{
				if (!FARMapSpawnRule::StaticStruct()->CompareScriptStruct(Old,&New,PPF_None))
				{ F = FARMapFailure::Make(TEXT("RuleConflict"),TEXT("같은 소환 규칙 ID의 정의가 다릅니다."),New.RuleId); return false; }
			}
			else CandidateRules.Add(New);
		}
		UARMapRoomDefinition* Validation = DuplicateObject<UARMapRoomDefinition>(Definition,this);
		Validation->SharedPatterns.Empty(); Validation->SpawnRules = CandidateRules;
		if (!Validation->ValidateDefinition(F)) return false;
		Rules = MoveTemp(CandidateRules);
	}
	return MakePlan(Spec.PlanKey,Spec.RuleId,Spec.Context.WaveId,Out,F,true);
}
bool UARMapEncounterComponent::RequestMapEnemySpawn(const FARMapContext& C,FName RuleId,FName Key,FARMapFailure& F)
{
	if (!ValidContext(C,F)) return false;
	const int32 Wave = Definition->Waves.IndexOfByPredicate([&](const auto& W) { return W.WaveId == C.WaveId; });
	if (!Waves.IsValidIndex(Wave) || !Waves[Wave].bStarted || Waves[Wave].bComplete)
	{ F = FARMapFailure::Make(TEXT("InvalidWave"),TEXT("진행 중인 원래 웨이브 문맥이 필요합니다.")); return false; }
	FARMapSpawnPlan P; if (!MakePlan(Key,RuleId,C.WaveId,P,F)) return false;
	for (const auto& W : Waiting) if (W.Plan == Key) return true;
	for (const auto& E : Enemies) if (E.Plan == Key) return true;
	IssuedPlans.Add(P.PlanKey);
	for (int32 I = 0; I < P.Enemies.Num(); ++I) Waiting.Add({P.PlanKey,I,C.SourceLogicalId,0});
	return true;
}
bool UARMapEncounterComponent::QuotaKeys(const FARMapSpawnRule& R,FName Wave,FName Source,TArray<TPair<FString,FARMapQuotaDefinition>>& Out,FARMapFailure& F) const
{
	Out.Empty();
	auto Add = [&](FString Id,const FARMapQuotaDefinition& Q)
	{
		if (Q.Scope == EARMapQuotaScope::Wave) Id += TEXT("/Wave/") + Wave.ToString();
		if (Q.Scope == EARMapQuotaScope::Summoner) Id += TEXT("/Source/") + Source.ToString();
		Out.Add({Id,Q});
	};
	Add(TEXT("Rule/") + R.RuleId.ToString(),R.Limit);
	for (FName Id : R.SharedQuotaIds)
	{
		const auto* Q = Definition->Quotas.FindByPredicate([&](const auto& Item) { return Item.QuotaId == Id; });
		if (!Q) { F = FARMapFailure::Make(TEXT("MissingQuota"),TEXT("공유 제한 정의가 없습니다."),Id); return false; }
		Add(TEXT("Shared/") + Id.ToString(),*Q);
	}
	return true;
}
bool UARMapEncounterComponent::Reserve(FName Key,const TArray<int32>& Items,FName Source,FGuid& Id,FARMapFailure& F,bool bRepair)
{
	Id.Invalidate(); const auto* P = Plan(Key); const auto* R = P ? Rule(P->RuleId) : nullptr;
	if (!P || !R) return false;
	TArray<TPair<FString,FARMapQuotaDefinition>> Quotas;
	if (!QuotaKeys(*R,P->WaveId,Source,Quotas,F)) return false;
	for (int32 Item : Items)
	{
		if (!P->Enemies.IsValidIndex(Item)) return false;
		for (const auto& Entry : Reservations) if (Entry.Value.Plan == Key && Entry.Value.Pending.Contains(Item))
		{ F = FARMapFailure::Make(TEXT("AlreadyReserved"),TEXT("이미 예약된 소환 항목입니다.")); return false; }
		if (Enemies.ContainsByPredicate([&](const auto& E) { return (E.bAlive || !bRepair) && E.LogicalId == P->Enemies[Item].LogicalId; }))
		{ F = FARMapFailure::Make(TEXT("AlreadyRegistered"),TEXT("이미 살아 있는 소환 항목입니다.")); return false; }
	}
	for (const auto& Q : Quotas)
	{
		const auto& C = Counts.FindOrAdd(Q.Key); int32 NewCount = 0;
		for (int32 Item : Items) NewCount += !C.Credited.Contains(P->Enemies[Item].LogicalId);
		if (Q.Value.bUseMaxTotal && C.Total + C.ReservedNew + NewCount > Q.Value.MaxTotal)
		{ F = FARMapFailure::Make(TEXT("TotalCapacityExhausted"),TEXT("누적 소환 최대 수를 모두 사용했습니다."),R->RuleId); return false; }
		if (Q.Value.bUseMaxAlive && C.Alive + C.Reserved + Items.Num() > Q.Value.MaxAlive)
		{ F = FARMapFailure::Make(Q.Value.MaxAlive == 0 ? TEXT("ZeroCapacity") : TEXT("AtCapacity"),TEXT("동시 생존 수의 여유가 없습니다."),R->RuleId); return false; }
	}
	FReservation Reservation; Reservation.Plan = Key; Reservation.Wave = P->WaveId; Reservation.SourceId = Source;
	Reservation.ExpiresAt = Now() + 5; Reservation.Minimum = Items.Num();
	for (int32 Item : Items) Reservation.Pending.Add(Item);
	for (const auto& Q : Quotas)
	{
		auto& C = Counts.FindOrAdd(Q.Key); C.Reserved += Items.Num();
		for (int32 Item : Items) C.ReservedNew += !C.Credited.Contains(P->Enemies[Item].LogicalId);
		Reservation.Keys.Add(Q.Key);
	}
	Id = FGuid::NewGuid(); Reservations.Add(Id,MoveTemp(Reservation)); return true;
}
bool UARMapEncounterComponent::BeginExternalSpawn(const FARMapExternalSpawnSpec& Spec,FGuid& Id,FARMapSpawnPlan& Out,FARMapFailure& F)
{
	Id.Invalidate();
	if (!ResolveMapSpawnPlan(Spec,Out,F)) return false;
	// Own death BP runs before our multicast. Reconcile health first to release cap=1 once.
	ReconcileDeaths();
	if (!Spec.Context.SourceLogicalId.IsNone())
	{
		const auto* Source = Enemies.FindByPredicate([&](const auto& E) { return E.LogicalId == Spec.Context.SourceLogicalId && E.Identity == FObjectKey(Spec.Source); });
		if (!Source || (!Spec.bDeathTriggered && !Source->bAlive) || (Spec.bDeathTriggered && (Source->bAlive || ClosedDeathSources.Contains(Source->LogicalId))))
		{ F = FARMapFailure::Make(TEXT("InvalidSource"),TEXT("원래 소환자 또는 현재 사망 발동 시점이 아닙니다.")); return false; }
	}
	if (!FMath::IsFinite(Spec.ReservationSeconds) || Spec.ReservationSeconds <= 0)
	{ F = FARMapFailure::Make(TEXT("InvalidDelay"),TEXT("예약 대기 한도는 양수여야 합니다.")); return false; }
	TArray<int32> Items; for (int32 I = 0; I < Out.Enemies.Num(); ++I) Items.Add(I);
	if (!Reserve(Out.PlanKey,Items,Spec.Context.SourceLogicalId,Id,F)) return false;
	auto& R = Reservations.FindChecked(Id); R.Source = Spec.Source; R.bDeath = Spec.bDeathTriggered;
	R.ExpiresAt = Now() + Spec.ReservationSeconds; R.Minimum = Out.Minimum; return true;
}
bool UARMapEncounterComponent::RegisterExternalEnemy(FGuid Id,AARBaseEnemy* Enemy,int32 Item,FARMapFailure& F)
{
	auto* Reservation = Reservations.Find(Id);
	if (!Reservation || !IsValid(Enemy) || Enemy->GetHealthComponent()->IsDead() ||
		(Enemy->HasActorBegunPlay() && Enemy->GetHealthComponent()->GetCurrentHealth() <= 0) || bStopping || !Runtime || !Runtime->IsCurrent(Context) || !Runtime->AllowsEncounterCallbacks())
	{ F = FARMapFailure::Make(TEXT("InvalidReservation"),TEXT("유효한 예약과 살아 있는 적이 필요합니다.")); return false; }
	const auto* P = Plan(Reservation->Plan);
	if (!P || !P->Enemies.IsValidIndex(Item)) return false;
	const auto& Planned = P->Enemies[Item];
	if (!Reservation->Pending.Contains(Item)) return Enemies.ContainsByPredicate([&](const auto& E) { return E.Actor == Enemy && E.LogicalId == Planned.LogicalId; });
	if (Enemy->GetClass() != Planned.EnemyClass.Get() || Enemies.ContainsByPredicate([&](const auto& E) { return E.Actor == Enemy; }))
	{ F = FARMapFailure::Make(TEXT("EnemyMismatch"),TEXT("확정된 클래스와 실제 생성 적이 다르거나 중복 등록됐습니다.")); return false; }
	FName HostId = Planned.LogicalId;
	if (!Host->RegisterActor(Enemy,HostId,EARMapActorRole::Combat,false,F)) return false;
	FEnemy Record; Record.Actor = Enemy; Record.Identity = FObjectKey(Enemy); Record.LogicalId = HostId; Record.Plan = P->PlanKey; Record.Wave = P->WaveId;
	Record.Source = Reservation->SourceId; Record.Item = Item; Record.Keys = Reservation->Keys;
	Record.bInitializing = !Enemy->HasActorBegunPlay(); Record.SpawnTransform = Enemy->GetActorTransform();
	const auto* R = Rule(P->RuleId); Record.bBlocks = R->bBlocksClear;
	for (const auto& Key : Record.Keys)
	{
		auto& Count = Counts.FindChecked(Key); --Count.Reserved; ++Count.Alive;
		if (!Count.Credited.Contains(HostId)) { --Count.ReservedNew; ++Count.Total; Count.Credited.Add(HostId); }
	}
	Reservation->Pending.Remove(Item); ++Reservation->Registered;
	Enemies.Add(Record);
	SuccessfulItems.FindOrAdd(P->PlanKey).Add(Item);
	auto* ActorContext = Enemy->FindComponentByClass<UARMapActorContextComponent>();
	ActorContext->Context = Context; ActorContext->Context.WaveId = P->WaveId; ActorContext->Context.SourceLogicalId = HostId;
	Enemy->OnCharacterDeath.AddUniqueDynamic(this,&ThisClass::EnemyDied); Enemy->OnDestroyed.AddUniqueDynamic(this,&ThisClass::EnemyDestroyed);
	return true;
}
bool UARMapEncounterComponent::SpawnReservedEnemy(FGuid Id,int32 Item,const FTransform& Transform,AARBaseEnemy*& Enemy,FARMapFailure& F)
{
	Enemy = nullptr;
	const auto* Reservation = Reservations.Find(Id);
	const auto* P = Reservation ? Plan(Reservation->Plan) : nullptr;
	const auto* R = P ? Rule(P->RuleId) : nullptr;
	if (!P || !R || !P->Enemies.IsValidIndex(Item) || !Reservation->Pending.Contains(Item) || bStopping || State != EARMapRoomState::Combat || !Runtime->IsCurrent(Context))
	{ F = FARMapFailure::Make(TEXT("InvalidReservation"),TEXT("현재 전투의 미사용 예약 순번이 필요합니다.")); return false; }
	const auto Planned = P->Enemies[Item]; const auto Safety = R->Safety;
	Enemy = Cast<AARBaseEnemy>(ARMapPlacement::SpawnDeferred(GetWorld(),Planned.EnemyClass.LoadSynchronous(),Transform,GetOwner(),Safety,F));
	if (!Enemy) return false;
	if (!RegisterExternalEnemy(Id,Enemy,Item,F)) { Enemy->Destroy(); Enemy = nullptr; return false; }
	TWeakObjectPtr<AARBaseEnemy> Weak(Enemy);
	UGameplayStatics::FinishSpawningActor(Enemy,Enemy->GetActorTransform());
	ReconcileDeaths(); Enemy = Weak.Get(); return true;
}
void UARMapEncounterComponent::ReleasePending(FReservation& R)
{
	const auto* P = Plan(R.Plan); if (!P) return;
	for (const auto& Key : R.Keys)
	{
		auto& C = Counts.FindChecked(Key); C.Reserved -= R.Pending.Num();
		for (int32 I : R.Pending) C.ReservedNew -= !C.Credited.Contains(P->Enemies[I].LogicalId);
	}
	R.Pending.Empty();
}
bool UARMapEncounterComponent::CompleteExternalSpawn(FGuid Id,FARMapFailure& F)
{
	auto* R = Reservations.Find(Id); if (!R) return false;
	const bool Success = R->Registered >= R->Minimum; ReleasePending(*R); Reservations.Remove(Id);
	if (!Success) { F = FARMapFailure::Make(TEXT("SpawnMinimumFailed"),TEXT("승인된 소환의 최소 성공 수를 채우지 못했습니다.")); SetFault(F); }
	return Success;
}
bool UARMapEncounterComponent::CancelExternalSpawn(FGuid Id)
{
	auto* R = Reservations.Find(Id); if (!R) return false; ReleasePending(*R); Reservations.Remove(Id); return true;
}
void UARMapEncounterComponent::ProcessWaiting()
{
	int32 Inspected = 0;
	for (int32 I = 0; I < Waiting.Num() && State == EARMapRoomState::Combat && Inspected++ < 64;)
	{
		const FWaiting W = Waiting[I]; FGuid Id; FARMapFailure F;
		if (Now() < W.RetryAt) { ++I; continue; }
		if (!Reserve(W.Plan,{W.Item},W.Source,Id,F,W.Repairs > 0))
		{
			if (F.Code == TEXT("AtCapacity"))
			{
				if (GetAliveEnemyCount() == 0 && Reservations.IsEmpty()) { SetFault(FARMapFailure::Make(TEXT("CapacityStalled"),TEXT("소환 자리를 반환할 적이나 예약이 없습니다."))); return; }
				++I; continue; // No reservation timeout while waiting for a living enemy.
			}
			if (F.Code == TEXT("TotalCapacityExhausted") && !SuccessfulItems.FindOrAdd(W.Plan).Contains(W.Item)) { Waiting.RemoveAt(I); continue; }
			SetFault(F); return;
		}
		const auto* P = Plan(W.Plan); const auto Planned = P->Enemies[W.Item]; const FARMapSpawnRule RuleCopy = *Rule(P->RuleId); const auto* R = &RuleCopy;
		FTransform Transform;
		if (W.bUseTransform) Transform = W.Transform;
		else if (!Host->GetMarker(Planned.MarkerId,Transform)) { CancelExternalSpawn(Id); SetFault(FARMapFailure::Make(TEXT("MissingMarker"),TEXT("실행 시 소환점이 사라졌습니다."),Planned.MarkerId)); return; }
		UClass* Class = Planned.EnemyClass.LoadSynchronous();
		bool bTemporarilyBlocked = false;
		AARBaseEnemy* Enemy = Cast<AARBaseEnemy>(ARMapPlacement::SpawnDeferred(GetWorld(),Class,Transform,GetOwner(),R->Safety,F,&bTemporarilyBlocked));
		if (!Enemy || !RegisterExternalEnemy(Id,Enemy,W.Item,F))
		{
			if (Enemy) Enemy->Destroy(); CancelExternalSpawn(Id);
			if (bTemporarilyBlocked) { Waiting[I].RetryAt = Now() + 0.2; ++I; continue; }
			if (R->Safety.bRequireNavigation && Now() - StartedAt < 3) { ++I; continue; }
			if (Waiting[I].Repairs++ < 2) { ++I; continue; }
			UE_LOG(LogTemp,Warning,TEXT("Map spawn failed: plan=%s marker=%s code=%s detail=%s"),*W.Plan.ToString(),*Planned.MarkerId.ToString(),*F.Code.ToString(),*F.Message.ToString());
			if (SuccessfulItems.FindOrAdd(W.Plan).Contains(W.Item)) { SetFault(FARMapFailure::Make(TEXT("SpawnFailed"),TEXT("살아 있던 적의 대체 생성이 3회 실패했습니다."),Planned.LogicalId)); return; }
			Waiting.RemoveAt(I); continue;
		}
		for (auto& E : Enemies) if (E.Actor == Enemy) E.Repairs = W.Repairs;
		const FTransform SpawnTransform = Enemy->GetActorTransform();
		UGameplayStatics::FinishSpawningActor(Enemy,SpawnTransform);
		ReconcileDeaths();
		CompleteExternalSpawn(Id,F); Waiting.RemoveAt(I);
	}
	for (FName Key : IssuedPlans)
	{
		bool Pending = Waiting.ContainsByPredicate([&](const auto& W) { return W.Plan == Key; });
		for (const auto& Pair : Reservations) Pending |= Pair.Value.Plan == Key;
		if (Pending) continue;
		const auto* P = Plan(Key);
		if (P && SuccessfulItems.FindOrAdd(Key).Num() < P->Minimum)
		{ SetFault(FARMapFailure::Make(TEXT("SpawnMinimumFailed"),TEXT("제한된 생성 시도 후 최소 성공 수를 채우지 못했습니다."),Key)); return; }
	}
}
void UARMapEncounterComponent::MarkDead(FEnemy& E,bool bAwardReward,bool bRecordDeath)
{
	if (!E.bAlive) return;
	E.bAlive = false; for (const auto& K : E.Keys) --Counts.FindChecked(K).Alive;
	// Keep death visuals, but a tracked corpse must not block later waves at the same marker.
	if (AARBaseEnemy* Actor = E.Actor.Get()) Actor->SetActorEnableCollision(false);
	if (bRecordDeath) DeathSources.Add(E.LogicalId);
	const auto* P = Plan(E.Plan); const auto* R = P ? Rule(P->RuleId) : nullptr;
	if (bAwardReward && R && R->DeathRewardMode == EARMapDeathRewardMode::Override)
	{
		FARMapContext C = Context; C.WaveId = E.Wave; C.SourceLogicalId = E.LogicalId;
		FARMapFailure F; const auto Transform = E.Actor.IsValid() ? E.Actor->GetActorTransform() : E.SpawnTransform;
		if (!Runtime->QueueEnemyDeathReward(C,R->DeathReward,Transform,F)) UE_LOG(LogTemp,Warning,TEXT("Map death reward: %s"),*F.Message.ToString());
	}
}
void UARMapEncounterComponent::ReconcileDeaths()
{
	for (auto& E : Enemies) if (E.bAlive && E.Actor.IsValid() &&
		(E.Actor->GetHealthComponent()->IsDead() || (!E.bInitializing && E.Actor->GetHealthComponent()->GetCurrentHealth() <= 0))) MarkDead(E);
}
void UARMapEncounterComponent::NoteEnemyBeginPlay(AActor* Actor)
{
	for (auto& E : Enemies) if (E.Identity == FObjectKey(Actor)) E.bInitializing = false;
}
void UARMapEncounterComponent::EnemyDied(AARBaseCharacter* Actor,const FARCombatDamageResult&)
{
	for (auto& E : Enemies) if (E.Identity == FObjectKey(Actor)) MarkDead(E);
	// No completion test here: source BP and other death callbacks may reserve reinforcements.
}
void UARMapEncounterComponent::EnemyDestroyed(AActor* Actor)
{
	if (bStopping) return;
	for (auto& E : Enemies) if (E.Identity == FObjectKey(Actor) && E.bAlive)
	{
		const auto* Character = Cast<AARBaseEnemy>(Actor);
		// Content may destroy itself in OnDamageApplied, before Health broadcasts OnDeath.
		const bool Dead = Character && (Character->GetHealthComponent()->IsDead() || (!E.bInitializing && Character->GetHealthComponent()->GetCurrentHealth() <= 0));
		MarkDead(E,Dead,Dead); // A repaired live removal is not a death-trigger event.
		if (!Dead)
		{
			if (E.Repairs >= 3) { SetFault(FARMapFailure::Make(TEXT("UnexpectedRemoval"),TEXT("살아 있는 적이 반복 제거됐습니다."),E.LogicalId)); return; }
			FWaiting Repair; Repair.Plan = E.Plan; Repair.Item = E.Item; Repair.Source = E.Source; Repair.Repairs = E.Repairs + 1;
			Repair.bUseTransform = true; Repair.Transform = E.SpawnTransform; Waiting.Add(Repair);
		}
	}
}
void UARMapEncounterComponent::EvaluateWaves()
{
	for (int32 I = 0; I < Waves.Num(); ++I)
	{
		auto& W = Waves[I]; const auto& D = Definition->Waves[I];
		if (!W.bStarted)
		{
			bool Eligible = D.StartCondition == EARMapWaveStart::RoomReady || (D.StartCondition == EARMapWaveStart::External && W.bRequested) ||
				(D.StartCondition == EARMapWaveStart::Elapsed && Now() - StartedAt >= D.StartOffsetSeconds);
			if (D.StartCondition == EARMapWaveStart::PreviousWave)
			{
				const int32 P = Definition->Waves.IndexOfByPredicate([&](const auto& X) { return X.WaveId == D.PreviousWaveId; });
				Eligible = Waves.IsValidIndex(P) && Waves[P].bComplete;
			}
			if (Eligible && W.EligibleAt < 0) W.EligibleAt = Now() + D.DelaySeconds;
			if (W.EligibleAt >= 0 && Now() >= W.EligibleAt)
			{
				W.bStarted = true;
				for (FName R : D.SpawnRuleIds)
				{
					const FName Key(*FString::Printf(TEXT("Wave/%s/%s"),*D.WaveId.ToString(),*R.ToString()));
					const auto* P = Plan(Key);
					IssuedPlans.Add(Key);
					for (int32 Item = 0; P && Item < P->Enemies.Num(); ++Item) Waiting.Add({Key,Item,NAME_None,0});
				}
			}
		}
		if (W.bStarted && !W.bComplete)
		{
			bool Pending = Enemies.ContainsByPredicate([&](const auto& E) { return E.Wave == D.WaveId && E.bAlive && E.bBlocks; });
			for (const auto& Wait : Waiting) { const auto* P = Plan(Wait.Plan); const auto* R = P ? Rule(P->RuleId) : nullptr; Pending |= P && R && R->bBlocksClear && P->WaveId == D.WaveId; }
			for (const auto& Pair : Reservations) { const auto* P = Plan(Pair.Value.Plan); const auto* R = P ? Rule(P->RuleId) : nullptr; Pending |= R && R->bBlocksClear && Pair.Value.Wave == D.WaveId; }
			if (!Pending) W.bComplete = true;
		}
	}
}
void UARMapEncounterComponent::TickComponent(float DT,ELevelTick Type,FActorComponentTickFunction* Tick)
{
	Super::TickComponent(DT,Type,Tick);
	if (!bActive || bStopping || State != EARMapRoomState::Combat || !Runtime->IsCurrent(Context)) return;
	ReconcileDeaths();
	ClosedDeathSources.Append(DeathSources);
	TArray<TWeakObjectPtr<AARBaseEnemy>> RemoveChildren;
	for (auto& E : Enemies) if (E.bAlive && DeathSources.Contains(E.Source))
	{
		const auto* P = Plan(E.Plan); const auto* R = P ? Rule(P->RuleId) : nullptr;
		if (R && R->bRemoveOnSourceDeath) { MarkDead(E,false); RemoveChildren.Add(E.Actor); }
	}
	for (const auto& Weak : RemoveChildren) if (AARBaseEnemy* Actor = Weak.Get())
	{
		if (Actor->Implements<UARMapActorContract>()) IARMapActorContract::Execute_BeginMapCleanup(Actor,TEXT("SourceDied"));
		Actor->Destroy();
	}
	bool ExpiredRequired = false;
	for (auto It = Reservations.CreateIterator(); It; ++It)
	{
		auto& R = It.Value(); const auto* P = Plan(R.Plan); const auto* DefinitionRule = P ? Rule(P->RuleId) : nullptr;
		const bool SourceCancelled = !R.bDeath && DefinitionRule && DefinitionRule->bCancelOnSourceDeath && DeathSources.Contains(R.SourceId);
		if (SourceCancelled || Now() >= R.ExpiresAt)
		{
			ExpiredRequired |= !SourceCancelled && R.Registered < R.Minimum;
			ReleasePending(R); It.RemoveCurrent();
		}
	}
	if (ExpiredRequired) { SetFault(FARMapFailure::Make(TEXT("ReservationExpired"),TEXT("외부 소환 예약이 최소 성공 수를 채우지 못한 채 만료됐습니다."))); return; }
	for (auto It = Locks.CreateIterator(); It; ++It) if (!It.Value().Owner.IsValid()) It.RemoveCurrent();
	EvaluateWaves(); ProcessWaiting(); if (State != EARMapRoomState::Combat) return;
	EvaluateWaves(); Runtime->ProcessPendingEnemyRewards(); bool Complete = true;
	for (int32 I = 0; I < Waves.Num(); ++I) if (Definition->Waves[I].bRequiredForClear && !Waves[I].bComplete) Complete = false;
	for (const auto& E : Enemies) if (E.bAlive && E.bBlocks) Complete = false;
	for (const auto& W : Waiting) { const auto* P = Plan(W.Plan); const auto* R = P ? Rule(P->RuleId) : nullptr; if (R && R->bBlocksClear) Complete = false; }
	for (const auto& Pair : Reservations) { const auto* P = Plan(Pair.Value.Plan); const auto* R = P ? Rule(P->RuleId) : nullptr; if (R && R->bBlocksClear) Complete = false; }
	if (Complete)
	{
		State = EARMapRoomState::Cleared; bActive = false;
		Waiting.Empty(); for (auto& Pair : Reservations) ReleasePending(Pair.Value); Reservations.Empty();
		for (auto& E : Enemies) if (E.bAlive) MarkDead(E,false);
		{ TGuardValue<bool> CleanupGuard(bStopping,true); Host->CombatCleanup(); }
		UpdateDoors(); Runtime->NotifyCleared(Context);
	}
	else UpdateDoors();
}
void UARMapEncounterComponent::SetFault(const FARMapFailure& F)
{
	LastFailure = F; State = EARMapRoomState::Error; bActive = false; UpdateDoors();
	UE_LOG(LogTemp,Warning,TEXT("Map encounter %s [%s]: %s"),*F.Code.ToString(),*F.Subject.ToString(),*F.Message.ToString());
	OnEncounterFault.Broadcast(F);
}
bool UARMapEncounterComponent::IsDoorLocked() const { return State == EARMapRoomState::Preparing || State == EARMapRoomState::Combat || State == EARMapRoomState::Error || !Locks.IsEmpty(); }
int32 UARMapEncounterComponent::GetAliveEnemyCount() const
{
	int32 Count = 0; for (const auto& E : Enemies) Count += E.bAlive; return Count;
}
int32 UARMapEncounterComponent::GetPendingSpawnCount() const
{
	int32 Count = Waiting.Num(); for (const auto& R : Reservations) Count += R.Value.Pending.Num(); return Count;
}
bool UARMapEncounterComponent::GetEnemyDeathRewardPolicy(const FARMapContext& C,EARMapDeathRewardMode& Mode,FName& Key) const
{
	Mode = EARMapDeathRewardMode::None; Key = NAME_None;
	if (!Runtime || !Runtime->IsCurrent(C) || C.SourceLogicalId.IsNone()) return false;
	const auto* E = Enemies.FindByPredicate([&](const auto& Item) { return Item.LogicalId == C.SourceLogicalId; });
	if (!E) return false;
	const auto* Record = Runtime->FindCurrentRecord();
	const auto* P = Record ? Record->SpawnPlans.FindByPredicate([&](const auto& Plan) { return Plan.PlanKey == E->Plan; }) : nullptr;
	const auto* R = P ? Rule(P->RuleId) : nullptr; if (!R) return false;
	Mode = R->DeathRewardMode; Key = FName(*(TEXT("KillDefault/") + C.SourceLogicalId.ToString())); return true;
}
void UARMapEncounterComponent::UpdateDoors() { if (Host) Host->SetLocked(IsDoorLocked()); }
FGuid UARMapEncounterComponent::AcquireRoomDoorLock(AActor* Owner,FName Reason)
{
	if (!IsValid(Owner) || bStopping) return {};
	const FGuid Id = FGuid::NewGuid(); Locks.Add(Id,{Owner,Reason}); UpdateDoors(); return Id;
}
bool UARMapEncounterComponent::ReleaseRoomDoorLock(AActor* Owner,FGuid Id)
{
	const auto* Lock = Locks.Find(Id); if (!Lock || Lock->Owner != Owner) return false;
	Locks.Remove(Id); UpdateDoors(); return true;
}
bool UARMapEncounterComponent::RegisterCombatCleanupActor(const FARMapContext& C,AActor* Actor,FName Id,FARMapFailure& F)
{
	return ValidContext(C,F) && Host->RegisterActor(Actor,Id,EARMapActorRole::Transient,false,F);
}
void UARMapEncounterComponent::Shutdown()
{
	bStopping = true; bActive = false;
	for (auto& E : Enemies) if (auto* Actor = E.Actor.Get())
	{ Actor->OnCharacterDeath.RemoveDynamic(this,&ThisClass::EnemyDied); Actor->OnDestroyed.RemoveDynamic(this,&ThisClass::EnemyDestroyed); }
	Waiting.Empty(); Reservations.Empty(); Locks.Empty();
}
void UARMapEncounterComponent::EndPlay(const EEndPlayReason::Type Reason) { Shutdown(); Super::EndPlay(Reason); }
