#pragma once

#include "CoreMinimal.h"
#include "Foundation/Core/ARFoundationTypes.h"
#include "Foundation/Time/ARTimeSubsystem.h"
#include "ARActionTypes.generated.h"

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARActionCancelRules
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bCancelOnStagger = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bCancelOnStun = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bCancelOnRoll = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bCancelOnBasicMovementInput = false;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARActionRequest
{
	GENERATED_BODY()

	// Actions are identified by their handle, not by a mandatory classification tag.
	UPROPERTY(EditAnywhere, BlueprintReadWrite) EARTimeGroup TimeGroup = EARTimeGroup::World;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FARActionCancelRules CancelRules;
	/** Controls later registered item-skill groups, not roll or native helper actions. False preserves existing skill assets. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bAllowOtherSkillActionsWhileActive = false;
	/** Cancel this action only after another skill group commits successfully. Ignored while Allow is false. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(EditCondition="bAllowOtherSkillActionsWhileActive", HideEditConditionToggle)) bool bCancelOnOtherSkillAction = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bBlockRollWhileActive = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bBlockBasicMovementWhileActive = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bIsRollAction = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FARSkillGroupHandle SkillGroupHandle;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FGuid OwningItemInstanceId;
};
