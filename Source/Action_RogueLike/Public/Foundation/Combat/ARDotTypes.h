#pragma once

#include "CoreMinimal.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "Foundation/Combat/ARStaggerTypes.h"
#include "ARDotTypes.generated.h"

/** Opt-in reapplication policies. Legacy EARDotStackPolicy and Spec stay serialized unchanged. */
UENUM(BlueprintType)
enum class EARDotReapplyPolicy : uint8
{
	Independent,
	RefreshDuration,
	StackAndRefreshDuration
};

/** Used only by Apply Damage Over Time (Options), never implicitly by legacy nodes. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARDotApplyOptions
{
	GENERATED_BODY()

	/** Overrides Spec.StackPolicy on the options node. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) EARDotReapplyPolicy ReapplyPolicy = EARDotReapplyPolicy::RefreshDuration;
	/** False preserves existing scheduled damage. New independent stacks always start their own clock. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(EditCondition="ReapplyPolicy != EARDotReapplyPolicy::Independent", DisplayName="Reset Damage Tick On Refresh"))
	bool bResetTickOnRefresh = false;
	/** At the cap, reapplication refreshes existing stacks without adding or replacing a stack. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(ClampMin="1", EditCondition="ReapplyPolicy == EARDotReapplyPolicy::StackAndRefreshDuration"))
	int32 MaxStacks = 1;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARDamageOverTimeSpec
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite) FARCombatDamageRequest DamageRequest;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(ClampMin="0.001")) float Duration = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(ClampMin="0.001")) float TickInterval = 0.25f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FName DotName = NAME_None;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) EARDotStackPolicy StackPolicy = EARDotStackPolicy::Independent;
	/** Legacy serialized name retained. Controls stagger only; groggy uses DamageRequest.ApplyGroggyDamage. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="Apply Stagger Each Tick")) bool bApplyStaggerAndGroggyEachTick = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(EditCondition="bApplyStaggerAndGroggyEachTick")) FARStaggerRequestTemplate StaggerTemplate;
};
