#pragma once

#include "CoreMinimal.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "Foundation/Combat/ARStaggerTypes.h"
#include "ARDotTypes.generated.h"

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
