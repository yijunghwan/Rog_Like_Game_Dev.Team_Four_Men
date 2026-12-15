#include "Foundation/Combat/ARCombatSubsystem.h"

#include "Foundation/Combat/ARDamageResolver.h"
#include "Foundation/Components/ARCombatSourceComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARStaggerComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Core/ARLogChannels.h"
#include "Foundation/Interfaces/ARCombatTargetInterface.h"
#include "Relics/ARRelicCombatHub.h"

namespace
{
	bool IsDamageNameIntervalValid(const FARCombatDamageRequest& Request)
	{
		return Request.bIgnoreDamageNameInterval || Request.DamageName.IsNone()
			|| (FMath::IsFinite(Request.DamageNameInterval) && Request.DamageNameInterval >= 0.0f);
	}
}

void UARCombatSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	CombatRandomStream.Initialize(FMath::Rand());
}

void UARCombatSubsystem::Tick(float DeltaTime)
{
	struct FARDueDotTick
	{
		FARCombatDamageRequest Request;
		bool bApplyStaggerAndGroggy = false;
		FARStaggerRequestTemplate StaggerTemplate;
		bool bSourceAlreadyValidated = false;
		double ScheduledAt = 0.0;
	};

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	TArray<FARDueDotTick> DueTicks;
	for (int32 Index = ActiveDots.Num() - 1; Index >= 0; --Index)
	{
		FARActiveDotInstance& Dot = ActiveDots[Index];
		if (!Dot.Target.IsValid())
		{
			ActiveDots.RemoveAt(Index);
			continue;
		}

		int32 CatchUpCount = 0;
		while (Dot.NextTickAt <= Now && Dot.NextTickAt <= Dot.ExpireAt)
		{
			FARDueDotTick& Due = DueTicks.AddDefaulted_GetRef();
			Due.ScheduledAt = Dot.NextTickAt;
			Due.Request = Dot.Spec.DamageRequest;
			Due.Request.Delivery = EARDamageDelivery::DamageOverTime;
			Due.Request.bApplyEvasion = false;
			Due.Request.Target = Dot.Target.Get();
			Due.bApplyStaggerAndGroggy = Dot.Spec.bApplyStaggerAndGroggyEachTick;
			Due.StaggerTemplate = Dot.Spec.StaggerTemplate;
			if (Dot.Attacker.IsValid())
			{
				Due.Request.Attacker = Dot.Attacker.Get();
				Dot.LastOffensiveSnapshot = CaptureOffensiveSnapshot(Dot.Attacker.Get(), Due.Request.Delivery, Due.Request.Attribute);
			}
			else
			{
				Due.Request.Attacker = nullptr;
				Due.Request.bUseOffensiveSnapshot = true;
				Due.Request.OffensiveSnapshot = Dot.LastOffensiveSnapshot;
				Due.bSourceAlreadyValidated = true;
			}
			Dot.NextTickAt += Dot.Spec.TickInterval;
			++CatchUpCount;
		}
		if (CatchUpCount > CatchUpTickWarningThreshold)
		{
			UE_LOG(LogARCombat, Warning, TEXT("DOT %s caught up %d ticks in one frame."), *Dot.Spec.DotName.ToString(), CatchUpCount);
		}
		if (Now >= Dot.ExpireAt && Dot.NextTickAt > Dot.ExpireAt)
		{
			ActiveDots.RemoveAt(Index);
		}
	}

	// Named interval checks must see chronological tick times, not one shared catch-up frame time.
	DueTicks.StableSort([](const FARDueDotTick& A, const FARDueDotTick& B) { return A.ScheduledAt < B.ScheduledAt; });
	for (const FARDueDotTick& Due : DueTicks)
	{
		const FARCombatDamageResult DamageResult = ProcessDamageRequest(Due.Request, Due.bSourceAlreadyValidated, Due.ScheduledAt);
		if (Due.bApplyStaggerAndGroggy && DamageResult.WasApplied() && DamageResult.HitContext.IsUsable())
		{
			if (UARStaggerComponent* Stagger = DamageResult.HitContext.Target->FindComponentByClass<UARStaggerComponent>())
			{
				FARStaggerRequest StaggerRequest;
				StaggerRequest.HitContext = DamageResult.HitContext;
				StaggerRequest.Template = Due.StaggerTemplate;
				Stagger->ApplyStaggerAndGroggyDamage(StaggerRequest);
			}
		}
	}
	// Prune after catch-up so earlier scheduled ticks still see preceding accepted hits.
	PruneDamageNameIntervals(Now);
}

void UARCombatSubsystem::Deinitialize()
{
	DamageNameIntervals.Reset();
	Super::Deinitialize();
}

void UARCombatSubsystem::PruneDamageNameIntervals(double Now)
{
	for (auto TargetIt = DamageNameIntervals.CreateIterator(); TargetIt; ++TargetIt)
	{
		if (!TargetIt.Key().IsValid())
		{
			TargetIt.RemoveCurrent();
			continue;
		}
		for (auto NameIt = TargetIt.Value().CreateIterator(); NameIt; ++NameIt)
		{
			if (NameIt.Value() <= Now) NameIt.RemoveCurrent();
		}
		if (TargetIt.Value().IsEmpty()) TargetIt.RemoveCurrent();
	}
}

TStatId UARCombatSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UARCombatSubsystem, STATGROUP_Tickables);
}

bool UARCombatSubsystem::CanDamageTarget(AActor* Attacker, AActor* Target, EARRequestResult& FailureReason) const
{
	FailureReason = EARRequestResult::Rejected;
	if (!IsValid(Attacker))
	{
		FailureReason = EARRequestResult::InvalidSource;
		return false;
	}
	if (!IsValid(Target) || Attacker == Target)
	{
		FailureReason = EARRequestResult::InvalidTarget;
		return false;
	}

	EARCombatTeam AttackerTeam = EARCombatTeam::Environment;
	EARCombatTeam TargetTeam = EARCombatTeam::Environment;
	bool bAttackerCanBeTarget = false;
	bool bTargetCanBeTarget = false;
	if (!TryGetCombatTeam(Attacker, AttackerTeam, bAttackerCanBeTarget))
	{
		FailureReason = EARRequestResult::InvalidSource;
		return false;
	}
	if (!TryGetCombatTeam(Target, TargetTeam, bTargetCanBeTarget) || !bTargetCanBeTarget || TargetTeam == EARCombatTeam::Environment)
	{
		FailureReason = EARRequestResult::ForbiddenTarget;
		return false;
	}
	if (AttackerTeam == TargetTeam)
	{
		FailureReason = EARRequestResult::SameTeam;
		return false;
	}
	if (!((AttackerTeam == EARCombatTeam::Player && TargetTeam == EARCombatTeam::Enemy)
		|| (AttackerTeam == EARCombatTeam::Enemy && TargetTeam == EARCombatTeam::Player)
		|| AttackerTeam == EARCombatTeam::Environment))
	{
		FailureReason = EARRequestResult::ForbiddenTarget;
		return false;
	}

	const UARHealthComponent* Health = Target->FindComponentByClass<UARHealthComponent>();
	if (!Health)
	{
		FailureReason = EARRequestResult::InvalidTarget;
		return false;
	}
	if (!Health->CanAcceptResolvedDamage())
	{
		FailureReason = Health->IsDead() ? EARRequestResult::Dead : EARRequestResult::Blocked;
		return false;
	}
	FailureReason = EARRequestResult::Success;
	return true;
}

FARCombatDamageResult UARCombatSubsystem::ApplyCombatDamage(const FARCombatDamageRequest& Request)
{
	FARCombatDamageRequest ScopedRequest = Request;
	if (Request.Source.Category == EARModifierSourceCategory::Relic)
	{
		if (const UARRelicCombatHub* RelicHub = GetWorld() ? GetWorld()->GetSubsystem<UARRelicCombatHub>() : nullptr)
		{
			// Snapshot the triggering hit's scale before a nested request is queued.
			RelicHub->ApplyOnHitDamageScale(ScopedRequest);
		}
	}
	if (bProcessingDamage)
	{
		FARCombatDamageResult QueuedResult;
		if (QueuedDamageRequests.Num() >= MaxQueuedRequestsPerChain)
		{
			QueuedResult.Outcome = EARDamageOutcome::Blocked;
			QueuedResult.FailureReason = EARRequestResult::Blocked;
			UE_LOG(LogARCombat, Error, TEXT("Damage request chain limit reached. Request from %s was rejected."), *GetNameSafe(Request.Attacker));
			return QueuedResult;
		}
		QueuedDamageRequests.Add(ScopedRequest);
		QueuedResult.Outcome = EARDamageOutcome::Queued;
		QueuedResult.FailureReason = EARRequestResult::Success;
		return QueuedResult;
	}

	bProcessingDamage = true;
	FARCombatDamageResult RootResult = ProcessDamageRequest(ScopedRequest);
	int32 ProcessedQueuedRequests = 0;
	while (!QueuedDamageRequests.IsEmpty() && ProcessedQueuedRequests < MaxQueuedRequestsPerChain)
	{
		const FARCombatDamageRequest QueuedRequest = QueuedDamageRequests[0];
		QueuedDamageRequests.RemoveAt(0, 1, EAllowShrinking::No);
		ProcessDamageRequest(QueuedRequest);
		++ProcessedQueuedRequests;
	}
	if (!QueuedDamageRequests.IsEmpty())
	{
		UE_LOG(LogARCombat, Error, TEXT("Discarded %d excessive chained damage requests."), QueuedDamageRequests.Num());
		QueuedDamageRequests.Reset();
	}
	bProcessingDamage = false;
	return RootResult;
}

FARDotHandle UARCombatSubsystem::ApplyDamageOverTime(const FARDamageOverTimeSpec& Spec, bool& bSuccess, EARRequestResult& FailureReason)
{
	bSuccess = false;
	FARDotHandle Handle;
	FailureReason = EARRequestResult::Rejected;
	if (!FMath::IsFinite(Spec.Duration) || !FMath::IsFinite(Spec.TickInterval) || Spec.Duration <= 0.0f || Spec.TickInterval <= 0.0f
		|| !IsDamageNameIntervalValid(Spec.DamageRequest))
	{
		FailureReason = EARRequestResult::InvalidDefinition;
		return Handle;
	}
	if (!CanDamageTarget(Spec.DamageRequest.Attacker, Spec.DamageRequest.Target, FailureReason))
	{
		return Handle;
	}

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	if (Spec.StackPolicy == EARDotStackPolicy::RefreshSameName)
	{
		if (Spec.DotName.IsNone())
		{
			FailureReason = EARRequestResult::InvalidDefinition;
			return Handle;
		}
		FARActiveDotInstance* Existing = ActiveDots.FindByPredicate([&Spec](const FARActiveDotInstance& Dot)
		{
			return !Dot.bUsesApplyOptions && Dot.Target.Get() == Spec.DamageRequest.Target && Dot.Spec.DotName == Spec.DotName;
		});
		if (Existing)
		{
			if (!IsRefreshDotDefinitionEqual(Existing->Spec, Spec))
			{
				UE_LOG(LogARCombat, Warning, TEXT("Refresh DOT %s has mismatched damage, duration, or interval. Existing DOT was kept."), *Spec.DotName.ToString());
				FailureReason = EARRequestResult::InvalidDefinition;
				return Handle;
			}
			Existing->ExpireAt = Now + Spec.Duration;
			Existing->NextTickAt = Now + Spec.TickInterval;
			bSuccess = true;
			FailureReason = EARRequestResult::Success;
			return Existing->Handle;
		}
	}

	Handle.Id = FGuid::NewGuid();
	FARActiveDotInstance& Dot = ActiveDots.AddDefaulted_GetRef();
	Dot.Handle = Handle;
	Dot.Spec = Spec;
	if (Dot.Spec.DamageRequest.Source.Category == EARModifierSourceCategory::Relic)
	{
		if (const UARRelicCombatHub* RelicHub = GetWorld() ? GetWorld()->GetSubsystem<UARRelicCombatHub>() : nullptr)
		{
			RelicHub->ApplyOnHitDamageScale(Dot.Spec.DamageRequest);
		}
	}
	Dot.Spec.DamageRequest.Delivery = EARDamageDelivery::DamageOverTime;
	Dot.Spec.DamageRequest.bApplyEvasion = false;
	Dot.Attacker = Spec.DamageRequest.Attacker;
	Dot.Target = Spec.DamageRequest.Target;
	Dot.LastOffensiveSnapshot = CaptureOffensiveSnapshot(Dot.Attacker.Get(), EARDamageDelivery::DamageOverTime, Spec.DamageRequest.Attribute);
	Dot.ExpireAt = Now + Spec.Duration;
	Dot.NextTickAt = Now + Spec.TickInterval;
	if (ActiveDots.Num() > ActiveDotWarningThreshold)
	{
		UE_LOG(LogARCombat, Warning, TEXT("Active DOT count is %d (warning threshold %d)."), ActiveDots.Num(), ActiveDotWarningThreshold);
	}
	bSuccess = true;
	FailureReason = EARRequestResult::Success;
	return Handle;
}

FARDotHandle UARCombatSubsystem::ApplyDamageOverTimeWithOptions(const FARDamageOverTimeSpec& Spec, const FARDotApplyOptions& Options, bool& bSuccess, EARRequestResult& FailureReason)
{
	bSuccess = false;
	FailureReason = EARRequestResult::InvalidDefinition;
	const bool bIndependent = Options.ReapplyPolicy == EARDotReapplyPolicy::Independent;
	const bool bStacking = Options.ReapplyPolicy == EARDotReapplyPolicy::StackAndRefreshDuration;
	if ((!bIndependent && !bStacking && Options.ReapplyPolicy != EARDotReapplyPolicy::RefreshDuration)
		|| (!bIndependent && Spec.DotName.IsNone()) || (bStacking && Options.MaxStacks < 1)
		|| !FMath::IsFinite(Spec.Duration) || !FMath::IsFinite(Spec.TickInterval)
		|| Spec.Duration <= 0.0f || Spec.TickInterval <= 0.0f || !IsDamageNameIntervalValid(Spec.DamageRequest))
	{
		return FARDotHandle();
	}
	if (!CanDamageTarget(Spec.DamageRequest.Attacker, Spec.DamageRequest.Target, FailureReason)) return FARDotHandle();

	// Normalize exactly as the scheduler does. Callers may pass a Direct request in a DOT Spec.
	FARDamageOverTimeSpec SafeSpec = Spec;
	SafeSpec.StackPolicy = EARDotStackPolicy::Independent;
	SafeSpec.DamageRequest.Delivery = EARDamageDelivery::DamageOverTime;
	SafeSpec.DamageRequest.bApplyEvasion = false;
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	TArray<int32> Matching;
	if (!bIndependent)
	{
		for (int32 Index = 0; Index < ActiveDots.Num(); ++Index)
		{
			const FARActiveDotInstance& Dot = ActiveDots[Index];
			if (!Dot.bUsesApplyOptions || Dot.ApplyOptions.ReapplyPolicy != Options.ReapplyPolicy
				|| Dot.Target.Get() != SafeSpec.DamageRequest.Target || Dot.Attacker.Get() != SafeSpec.DamageRequest.Attacker
				|| Dot.Spec.DotName != SafeSpec.DotName || Dot.Spec.DamageRequest.Source.Category != SafeSpec.DamageRequest.Source.Category
				|| Dot.Spec.DamageRequest.Source.SourceId != SafeSpec.DamageRequest.Source.SourceId || Dot.ExpireAt < Now) continue;
			// Validate the entire group before refreshing any member; rejected calls have no partial side effects.
			if (!IsRefreshDotDefinitionEqual(Dot.Spec, SafeSpec)
				|| Dot.Spec.DamageRequest.bApplyOnHitEffects != SafeSpec.DamageRequest.bApplyOnHitEffects
				|| Dot.Spec.DamageRequest.bGuaranteedHit != SafeSpec.DamageRequest.bGuaranteedHit
				|| Dot.Spec.DamageRequest.bApplyAbsorption != SafeSpec.DamageRequest.bApplyAbsorption
				|| Dot.ApplyOptions.bResetTickOnRefresh != Options.bResetTickOnRefresh
				|| (bStacking && Dot.ApplyOptions.MaxStacks != Options.MaxStacks))
			{
				UE_LOG(LogARCombat, Warning, TEXT("Configured DOT %s has mismatched refresh definition. Existing DOTs were kept."), *Spec.DotName.ToString());
				FailureReason = EARRequestResult::InvalidDefinition;
				return FARDotHandle();
			}
			Matching.Add(Index);
		}
	}
	const bool bAddStack = Matching.IsEmpty() || (bStacking && Matching.Num() < Options.MaxStacks);
	FARDotHandle Result;
	if (bAddStack)
	{
		// Reuse unchanged validation/creation. Independent policy cannot refresh a legacy instance.
		Result = ApplyDamageOverTime(SafeSpec, bSuccess, FailureReason);
		if (!bSuccess) return Result;
		FARActiveDotInstance& NewDot = ActiveDots.Last();
		NewDot.bUsesApplyOptions = true;
		NewDot.ApplyOptions = Options;
	}
	else
	{
		Result = ActiveDots[Matching[0]].Handle;
	}
	for (const int32 Index : Matching)
	{
		FARActiveDotInstance& Dot = ActiveDots[Index];
		Dot.ExpireAt = Now + SafeSpec.Duration;
		if (Options.bResetTickOnRefresh) Dot.NextTickAt = Now + SafeSpec.TickInterval;
	}
	bSuccess = true;
	FailureReason = EARRequestResult::Success;
	return Result;
}

bool UARCombatSubsystem::RemoveDamageOverTime(FARDotHandle Handle)
{
	const int32 Removed = ActiveDots.RemoveAll([&Handle](const FARActiveDotInstance& Dot)
	{
		return Dot.Handle == Handle;
	});
	return Removed > 0;
}

int32 UARCombatSubsystem::RemoveDamageOverTimeBySource(AActor* Target, EARModifierSourceCategory Category, FName SourceId, FName DotName)
{
	return ActiveDots.RemoveAll([Target, Category, SourceId, DotName](const FARActiveDotInstance& Dot)
	{
		const FARSourceInfo& Source = Dot.Spec.DamageRequest.Source;
		return Dot.Target.Get() == Target
			&& (Category == EARModifierSourceCategory::All || Source.Category == Category)
			&& (SourceId.IsNone() || Source.SourceId == SourceId)
			&& (DotName.IsNone() || Dot.Spec.DotName == DotName);
	});
}

int32 UARCombatSubsystem::RemoveAllDamageOverTimeFromTarget(AActor* Target)
{
	return ActiveDots.RemoveAll([Target](const FARActiveDotInstance& Dot)
	{
		return Dot.Target.Get() == Target;
	});
}

int32 UARCombatSubsystem::GetActiveDamageOverTimeCount(AActor* Target) const
{
	int32 Count = 0;
	for (const FARActiveDotInstance& Dot : ActiveDots)
	{
		if (Dot.Target.Get() == Target)
		{
			++Count;
		}
	}
	return Count;
}

FARCombatDamageResult UARCombatSubsystem::ProcessDamageRequest(const FARCombatDamageRequest& InRequest, bool bSourceAlreadyValidated, double DamageTime)
{
	// 유물 재설계 v6 훅(2026-11-29, 사용자 허락): 훅이 없으면 InRequest와 같다
	FARCombatDamageRequest Request = InRequest;
	OnModifyDamageRequest.Broadcast(Request);
	FARCombatDamageResult Result;
	if (!IsDamageNameIntervalValid(Request))
	{
		Result.FailureReason = EARRequestResult::InvalidDefinition;
		return Result;
	}
	EARRequestResult FailureReason = EARRequestResult::Rejected;
	if (!bSourceAlreadyValidated && !CanDamageTarget(Request.Attacker, Request.Target, FailureReason))
	{
		Result.FailureReason = FailureReason;
		return Result;
	}
	if (bSourceAlreadyValidated)
	{
		if (!IsValid(Request.Target))
		{
			Result.FailureReason = EARRequestResult::InvalidTarget;
			return Result;
		}
		const UARHealthComponent* ExistingHealth = Request.Target->FindComponentByClass<UARHealthComponent>();
		if (!ExistingHealth || !ExistingHealth->CanAcceptResolvedDamage())
		{
			Result.FailureReason = ExistingHealth && ExistingHealth->IsDead() ? EARRequestResult::Dead : EARRequestResult::Blocked;
			return Result;
		}
	}

	UARHealthComponent* TargetHealth = Request.Target->FindComponentByClass<UARHealthComponent>();
	const UARStatsComponent* TargetStats = Request.Target->FindComponentByClass<UARStatsComponent>();
	if (!TargetHealth || !TargetStats)
	{
		Result.FailureReason = EARRequestResult::InvalidTarget;
		return Result;
	}

	const double Now = DamageTime >= 0.0 ? DamageTime : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
	const bool bUseDamageNameInterval = !Request.bIgnoreDamageNameInterval && !Request.DamageName.IsNone() && Request.DamageNameInterval > 0.0f;
	if (bUseDamageNameInterval)
	{
		if (const TMap<FName, double>* Names = DamageNameIntervals.Find(Request.Target.Get()))
		{
			if (const double* NextAllowed = Names->Find(Request.DamageName); NextAllowed && Now < *NextAllowed)
			{
				Result.Outcome = EARDamageOutcome::Blocked;
				Result.FailureReason = EARRequestResult::Cooldown;
				Result.HitContext.Attacker = Request.Attacker;
				Result.HitContext.Target = Request.Target;
				Result.HitContext.Delivery = Request.Delivery;
				Result.HitContext.Attribute = Request.Attribute;
				Result.HitContext.SourceSnapshot = Request.Source;
				Result.HitContext.DamageNameSnapshot = Request.DamageName;
				Result.HitContext.AttackTagSnapshot = Request.AttackTag;
				Result.HitContext.CaptureSpatialSnapshots();
				OnDamageBlocked.Broadcast(Request.Target, Result);
				return Result;
			}
		}
	}

	const FAROffensiveStatSnapshot Offense = Request.bUseOffensiveSnapshot
		? Request.OffensiveSnapshot
		: CaptureOffensiveSnapshot(Request.Attacker, Request.Delivery, Request.Attribute);

	FARDefensiveStatSnapshot Defense;
	Defense.Evasion = TargetStats->GetFinalStat(EARStatType::Evasion);
	Defense.bGuaranteedEvasion = TargetStats->HasGuaranteedEvasion();
	Defense.bGuaranteedInvulnerability = TargetStats->HasGuaranteedInvulnerability();
	Defense.OverallDamageTakenIncrease = TargetStats->GetFinalStat(EARStatType::OverallDamageTakenIncrease);
	Defense.DeliveryDamageTakenIncrease = TargetStats->GetFinalStat(Request.Delivery == EARDamageDelivery::Direct
		? EARStatType::DirectDamageTakenIncrease : EARStatType::DamageOverTimeTakenIncrease);
	if (Request.Attribute == EARDamageAttribute::Physical)
	{
		Defense.AttributeDefense = TargetStats->GetFinalStat(EARStatType::PhysicalDefense);
		Defense.AttributeDamageTakenIncrease = TargetStats->GetFinalStat(EARStatType::PhysicalDamageTakenIncrease);
		Defense.AttributeRemainingDamageMultiplier = TargetStats->GetDamageRemainingMultiplier(EARStatType::PhysicalDamageReduction);
	}
	else if (Request.Attribute == EARDamageAttribute::Fire)
	{
		Defense.AttributeDefense = TargetStats->GetFinalStat(EARStatType::FireDefense);
		Defense.AttributeDamageTakenIncrease = TargetStats->GetFinalStat(EARStatType::FireDamageTakenIncrease);
		Defense.AttributeRemainingDamageMultiplier = TargetStats->GetDamageRemainingMultiplier(EARStatType::FireDamageReduction);
	}
	else if (Request.Attribute == EARDamageAttribute::Magic)
	{
		Defense.AttributeDefense = TargetStats->GetFinalStat(EARStatType::MagicDefense);
		Defense.AttributeDamageTakenIncrease = TargetStats->GetFinalStat(EARStatType::MagicDamageTakenIncrease);
		Defense.AttributeRemainingDamageMultiplier = TargetStats->GetDamageRemainingMultiplier(EARStatType::MagicDamageReduction);
	}
	Defense.OverallRemainingDamageMultiplier = TargetStats->GetDamageRemainingMultiplier(EARStatType::OverallDamageReduction);
	Defense.DeliveryRemainingDamageMultiplier = TargetStats->GetDamageRemainingMultiplier(Request.Delivery == EARDamageDelivery::Direct
		? EARStatType::DirectDamageReduction : EARStatType::DamageOverTimeReduction);

	Result = FARDamageResolver::Resolve(Request, Offense, Defense, CombatRandomStream);
	Result.HitContext.HitId = FGuid::NewGuid();
	Result.HitContext.Attacker = Request.Attacker;
	Result.HitContext.Target = Request.Target;
	Result.HitContext.Delivery = Request.Delivery;
	Result.HitContext.Attribute = Request.Attribute;
	Result.HitContext.SourceSnapshot = Request.Source;
	Result.HitContext.DamageNameSnapshot = Request.DamageName;
	Result.HitContext.AttackTagSnapshot = Request.AttackTag;
	Result.HitContext.CaptureSpatialSnapshots();
	Result.HitContext.StaggerPowerSnapshot = Offense.StaggerPower;
	Result.HitContext.GroggyDamageAmplificationSnapshot = Offense.GroggyDamageAmplification;
	Result.HitContext.GroggyDamageResistanceSnapshot = TargetStats->GetFinalStat(EARStatType::GroggyDamageResistance);
	// 유물 재설계 v6 훅(2026-11-29, 사용자 허락): 추가 배율(기본 1·0이면 그대로) → 적용 직전 훅
	Result.HitContext.GroggyDamageAmplificationSnapshot += Request.ExtraGroggyAmplification;
	if (Result.Outcome == EARDamageOutcome::Applied && !FMath::IsNearlyEqual(Request.ExtraDamageMultiplier, 1.0f) && FMath::IsFinite(Request.ExtraDamageMultiplier))
		Result.FinalDamage = FMath::Max(0, FMath::RoundToInt(Result.FinalDamage * FMath::Max(0.0f, Request.ExtraDamageMultiplier)));
	if (Result.Outcome == EARDamageOutcome::Applied)
	{
		OnPreApplyDamage.Broadcast(Request, Result);
		if (Result.FinalDamage <= 0) { Result.Outcome = EARDamageOutcome::Blocked; Result.FailureReason = EARRequestResult::Blocked; }
	}

	if (Result.Outcome == EARDamageOutcome::Evaded)
	{
		OnDamageEvaded.Broadcast(Request.Target, Result);
		return Result;
	}
	if (Result.Outcome == EARDamageOutcome::Blocked)
	{
		OnDamageBlocked.Broadcast(Request.Target, Result);
		return Result;
	}
	if (Result.Outcome != EARDamageOutcome::Applied)
	{
		return Result;
	}

	// Commit before Health/Combat callbacks so re-entrant hits cannot pass the same named window.
	if (bUseDamageNameInterval)
	{
		DamageNameIntervals.FindOrAdd(Request.Target.Get()).Add(Request.DamageName, Now + Request.DamageNameInterval);
	}
	TargetHealth->PreviewDamageAllocation(Result.FinalDamage, Request.bIgnoreShield, Result.ShieldDamage, Result.HealthDamage);
	Result.HitContext.bValidHit = true;
	Result.bOnHitEffectsTriggered = Request.bApplyOnHitEffects && Request.Delivery == EARDamageDelivery::Direct;
	// Health callbacks can destroy the target. Capture a weak component reference before them.
	const TWeakObjectPtr<UARStaggerComponent> TargetStagger = Request.Target->FindComponentByClass<UARStaggerComponent>();
	const bool bDamageCommitted = TargetHealth->ApplyResolvedDamage(Result);
	if (Request.bApplyGroggyDamage && TargetStagger.IsValid() && IsValid(Request.Target.Get()))
	{
		TargetStagger->ApplyGroggyFromHealthDamage(Result);
	}
	OnDamageReceived.Broadcast(Request.Target, Result);
	if (Result.bOnHitEffectsTriggered)
	{
		if (UARRelicCombatHub* RelicHub = GetWorld() ? GetWorld()->GetSubsystem<UARRelicCombatHub>() : nullptr)
		{
			RelicHub->DispatchCombatHit(*this, Request.Attacker, Result);
		}
		else
		{
			OnDamageHit.Broadcast(Request.Attacker, Result);
		}
	}
	// ApplyResolvedDamage rewrote Shield/Health/FinalDamage to what was actually removed; nothing committed, nothing absorbed.
	if (bDamageCommitted)
	{
		ApplyAbsorption(Request, Result, Offense);
	}
	return Result;
}

FAROffensiveStatSnapshot UARCombatSubsystem::CaptureOffensiveSnapshot(const AActor* Attacker, EARDamageDelivery Delivery, EARDamageAttribute Attribute) const
{
	FAROffensiveStatSnapshot Snapshot;
	const UARStatsComponent* Stats = Attacker ? Attacker->FindComponentByClass<UARStatsComponent>() : nullptr;
	if (!Stats)
	{
		return Snapshot;
	}
	Snapshot.AttackPower = Stats->GetFinalStat(EARStatType::AttackPower);
	Snapshot.SpellPower = Stats->GetFinalStat(EARStatType::SpellPower);
	Snapshot.StaggerPower = Stats->GetFinalStat(EARStatType::StaggerPower);
	Snapshot.GroggyDamageAmplification = Stats->GetFinalStat(EARStatType::GroggyDamageAmplification);
	Snapshot.CriticalChance = Stats->GetFinalStat(EARStatType::CriticalChance);
	Snapshot.CriticalDamage = Stats->GetFinalStat(EARStatType::CriticalDamage);
	Snapshot.DefensePenetration = Stats->GetFinalStat(EARStatType::DefensePenetration);
	Snapshot.Absorption = Stats->GetFinalStat(EARStatType::Absorption);
	Snapshot.OverallAmplification = Stats->GetFinalStat(EARStatType::OverallDamageAmplification);
	Snapshot.DeliveryAmplification = Stats->GetFinalStat(Delivery == EARDamageDelivery::Direct
		? EARStatType::DirectDamageAmplification
		: EARStatType::DamageOverTimeAmplification);
	if (Attribute == EARDamageAttribute::Physical)
	{
		Snapshot.AttributeAmplification = Stats->GetFinalStat(EARStatType::PhysicalDamageAmplification);
	}
	else if (Attribute == EARDamageAttribute::Fire)
	{
		Snapshot.AttributeAmplification = Stats->GetFinalStat(EARStatType::FireDamageAmplification);
	}
	else if (Attribute == EARDamageAttribute::Magic)
	{
		Snapshot.AttributeAmplification = Stats->GetFinalStat(EARStatType::MagicDamageAmplification);
	}
	return Snapshot;
}

bool UARCombatSubsystem::TryGetCombatTeam(const AActor* Actor, EARCombatTeam& OutTeam, bool& bOutCanBeTarget) const
{
	bOutCanBeTarget = false;
	if (!IsValid(Actor))
	{
		return false;
	}
	if (const IARCombatTargetInterface* CombatTarget = Cast<IARCombatTargetInterface>(Actor))
	{
		OutTeam = CombatTarget->GetCombatTeam();
		bOutCanBeTarget = CombatTarget->CanBeCombatTarget();
		return true;
	}
	if (const UARCombatSourceComponent* Source = Actor->FindComponentByClass<UARCombatSourceComponent>())
	{
		OutTeam = Source->GetCombatTeam();
		return true;
	}
	return false;
}

void UARCombatSubsystem::ApplyAbsorption(const FARCombatDamageRequest& Request, const FARCombatDamageResult& Result, const FAROffensiveStatSnapshot& Offense)
{
	// 0.10.0.7: absorb only what was actually removed (shield + health), never overkill or a rejected commit.
	const int32 DealtDamage = FMath::Max(0, Result.ShieldDamage) + FMath::Max(0, Result.HealthDamage);
	if (!Request.bApplyAbsorption || DealtDamage <= 0 || Offense.Absorption <= 0.0f || !IsValid(Request.Attacker))
	{
		return;
	}
	UARHealthComponent* AttackerHealth = Request.Attacker->FindComponentByClass<UARHealthComponent>();
	if (!AttackerHealth || AttackerHealth->IsDead())
	{
		return;
	}
	double& Remainder = AbsorptionRemainders.FindOrAdd(Request.Attacker);
	Remainder += static_cast<double>(DealtDamage) * static_cast<double>(Offense.Absorption) / 1000.0;
	const int32 WholeHealing = FMath::FloorToInt(Remainder);
	if (WholeHealing > 0)
	{
		FARSourceInfo Source = Request.Source;
		AttackerHealth->RestoreHealthWithCause(static_cast<float>(WholeHealing), Source, EARHealthRestoreCause::Absorption);
		Remainder -= WholeHealing;
	}
}

bool UARCombatSubsystem::IsRefreshDotDefinitionEqual(const FARDamageOverTimeSpec& A, const FARDamageOverTimeSpec& B) const
{
	return FMath::IsNearlyEqual(A.Duration, B.Duration)
		&& FMath::IsNearlyEqual(A.TickInterval, B.TickInterval)
		&& FMath::IsNearlyEqual(A.DamageRequest.BaseDamage, B.DamageRequest.BaseDamage)
		&& FMath::IsNearlyEqual(A.DamageRequest.AttackPowerCoefficient, B.DamageRequest.AttackPowerCoefficient)
		&& FMath::IsNearlyEqual(A.DamageRequest.SpellPowerCoefficient, B.DamageRequest.SpellPowerCoefficient)
		&& A.DamageRequest.Attribute == B.DamageRequest.Attribute
		&& A.DamageRequest.bCanCrit == B.DamageRequest.bCanCrit
		&& A.DamageRequest.bGuaranteedCritical == B.DamageRequest.bGuaranteedCritical
		&& A.DamageRequest.bApplyAmplification == B.DamageRequest.bApplyAmplification
		&& A.DamageRequest.bApplyGroggyDamage == B.DamageRequest.bApplyGroggyDamage
		&& A.bApplyStaggerAndGroggyEachTick == B.bApplyStaggerAndGroggyEachTick
		&& (!A.bApplyStaggerAndGroggyEachTick || (FMath::IsNearlyEqual(A.StaggerTemplate.BaseStaggerDamage, B.StaggerTemplate.BaseStaggerDamage)
			&& FMath::IsNearlyEqual(A.StaggerTemplate.StaggerMultiplier, B.StaggerTemplate.StaggerMultiplier)
			&& A.StaggerTemplate.Source.Category == B.StaggerTemplate.Source.Category
			&& A.StaggerTemplate.Source.SourceId == B.StaggerTemplate.Source.SourceId
			&& A.StaggerTemplate.EffectName == B.StaggerTemplate.EffectName))
		&& A.DamageRequest.bIgnoreDefense == B.DamageRequest.bIgnoreDefense
		&& A.DamageRequest.DamageName == B.DamageRequest.DamageName
		&& A.DamageRequest.bIgnoreDamageNameInterval == B.DamageRequest.bIgnoreDamageNameInterval
		&& (A.DamageRequest.bIgnoreDamageNameInterval || FMath::IsNearlyEqual(A.DamageRequest.DamageNameInterval, B.DamageRequest.DamageNameInterval))
		&& A.DamageRequest.bIgnoreShield == B.DamageRequest.bIgnoreShield;
}
