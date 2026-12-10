#include "Foundation/Blueprint/ARStatsBlueprintLibrary.h"

namespace
{
	UARStatsComponent* FindStats(AActor* Target)
	{
		return IsValid(Target) ? Target->FindComponentByClass<UARStatsComponent>() : nullptr;
	}
}

float UARStatsBlueprintLibrary::CalculateSkillCooldown(AActor* Target, float BaseCooldown, float MinimumCooldown,
	bool& bSuccess, bool bScaleWithAttackSpeed, bool bApplyCooldownReduction)
{
	bSuccess = false;
	if (!FMath::IsFinite(BaseCooldown) || !FMath::IsFinite(MinimumCooldown) || BaseCooldown < 0.0f || MinimumCooldown < 0.0f) return 0.0f;
	double Seconds = BaseCooldown;
	if (bScaleWithAttackSpeed || bApplyCooldownReduction)
	{
		const UARStatsComponent* Stats = FindStats(Target);
		if (!Stats || Target->IsActorBeingDestroyed()) return 0.0f;
		if (bScaleWithAttackSpeed)
		{
			const float AttackSpeed = Stats->GetFinalStat(EARStatType::AttackSpeed);
			if (!FMath::IsFinite(AttackSpeed)) return 0.0f;
			Seconds *= 100.0 / FMath::Max(1.0f, AttackSpeed);
		}
		if (bApplyCooldownReduction)
		{
			const float Reduction = Stats->GetFinalStat(EARStatType::CooldownReduction);
			if (!FMath::IsFinite(Reduction)) return 0.0f;
			// Keep the existing float factor for unchanged skills; double time avoids intermediate overflow.
			Seconds *= (1.0f - FMath::Clamp(Reduction, 0.0f, 100.0f) / 100.0f);
		}
	}
	Seconds = FMath::Max(static_cast<double>(MinimumCooldown), Seconds);
	if (!FMath::IsFinite(Seconds) || Seconds > MAX_flt) return 0.0f;
	bSuccess = true;
	return static_cast<float>(Seconds);
}

FARStatModifierHandle UARStatsBlueprintLibrary::ApplyStatModifier(AActor* Target, const FARStatModifierSpec& Spec, bool& bSuccess)
{
	bSuccess = false;
	if (UARStatsComponent* Stats = FindStats(Target))
	{
		if (Spec.Operation == EARStatModifierOperation::PermanentFlat)
		{
			if (!Spec.bStackOnly && !Spec.bGuaranteeInvulnerability && !Spec.bGuaranteeEvasion)
			{
				const UARStatsComponent::FScopedNotifications Notifications(Stats);
				const float OldMaximum = Stats->GetFinalStat(EARStatType::MaxHealth);
				bSuccess = Stats->ApplyPermanentFlat(Spec.StatType, Spec.Value);
				if (bSuccess && Spec.bRecoverMaxHealthIncrease && Spec.StatType == EARStatType::MaxHealth)
					Stats->QueueMaxHealthRecovery(Stats->GetFinalStat(EARStatType::MaxHealth) - OldMaximum, Spec.Source);
			}
			return FARStatModifierHandle();
		}
		return Stats->AddStatModifier(Spec, bSuccess, true);
	}
	return FARStatModifierHandle();
}

bool UARStatsBlueprintLibrary::RemoveStatModifier(AActor* Target, FARStatModifierHandle Handle)
{
	if (UARStatsComponent* Stats = FindStats(Target)) return Stats->RemoveStatModifier(Handle);
	return false;
}

int32 UARStatsBlueprintLibrary::RemoveStatModifiersBySource(AActor* Target, EARModifierSourceCategory Category, FName SourceId)
{
	if (UARStatsComponent* Stats = FindStats(Target)) return Stats->RemoveModifiers(Category, SourceId);
	return 0;
}

int32 UARStatsBlueprintLibrary::ClearStatModifiers(AActor* Target, EARModifierSourceCategory Category)
{
	if (UARStatsComponent* Stats = FindStats(Target)) return Stats->ClearModifiers(Category);
	return 0;
}

bool UARStatsBlueprintLibrary::RemoveStatModifierStacks(AActor* Target, EARModifierSourceCategory Category, FName SourceId, int32 Count, int32& RemovedCount, EARModifierStackRemovalPolicy Policy, bool bRequireFullCount)
{
	RemovedCount = 0;
	TArray<FARStatModifierHandle> RemovedHandles;
	if (UARStatsComponent* Stats = FindStats(Target)) return Stats->RemoveModifierStacks(Category, SourceId, Count, RemovedCount, RemovedHandles, Policy, bRequireFullCount);
	return false;
}

bool UARStatsBlueprintLibrary::RemoveOneStatModifierStack(AActor* Target, EARModifierSourceCategory Category, FName SourceId, EARModifierStackRemovalPolicy Policy, FARStatModifierHandle& RemovedHandle)
{
	RemovedHandle = FARStatModifierHandle();
	if (UARStatsComponent* Stats = FindStats(Target)) return Stats->RemoveOneModifierStack(Category, SourceId, Policy, RemovedHandle);
	return false;
}

float UARStatsBlueprintLibrary::GetFinalStat(AActor* Target, EARStatType StatType)
{
	if (const UARStatsComponent* Stats = FindStats(Target)) return Stats->GetFinalStat(StatType);
	return 0.0f;
}

FARStatBreakdown UARStatsBlueprintLibrary::GetStatBreakdown(AActor* Target, EARStatType StatType)
{
	if (const UARStatsComponent* Stats = FindStats(Target)) return Stats->GetStatBreakdown(StatType);
	return FARStatBreakdown();
}

float UARStatsBlueprintLibrary::GetConversionInputStat(AActor* Target, EARStatType StatType)
{
	if (const UARStatsComponent* Stats = FindStats(Target)) return Stats->GetConversionInputValue(StatType);
	return 0.0f;
}

TArray<FARFinalStatView> UARStatsBlueprintLibrary::GetAllFinalStatViews(AActor* Target)
{
	if (const UARStatsComponent* Stats = FindStats(Target)) return Stats->GetAllFinalStatViews();
	return TArray<FARFinalStatView>();
}

FARStatModifierQueryResult UARStatsBlueprintLibrary::GetStatModifiersBySource(AActor* Target, EARModifierSourceCategory Category, FName SourceId)
{
	if (const UARStatsComponent* Stats = FindStats(Target)) return Stats->GetModifiersBySource(Category, SourceId);
	return FARStatModifierQueryResult();
}
