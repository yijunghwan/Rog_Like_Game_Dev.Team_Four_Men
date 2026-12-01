#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Foundation/Core/ARFoundationTypes.h"
#include "ARMovementControlComponent.generated.h"

class ACharacter;
class UARActionComponent;

USTRUCT()
struct FARActiveMovementLock
{
	GENERATED_BODY()

	UPROPERTY() FARMovementLockHandle Handle;
	UPROPERTY() FName SourceId = NAME_None;
	UPROPERTY() EARMovementLockType LockType = EARMovementLockType::BasicMovementOnly;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FARMovementLockChangedSignature, AActor*, Target, bool, bCanBasicMove, bool, bCanMoveAtAll);
DECLARE_MULTICAST_DELEGATE_ThreeParams(FARMovementLockChangedNativeSignature, AActor*, bool, bool);

UCLASS(ClassGroup=(ARFoundation), meta=(BlueprintSpawnableComponent))
class ACTION_ROGUELIKE_API UARMovementControlComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UARMovementControlComponent();

	virtual void BeginPlay() override;

	UFUNCTION(BlueprintCallable, Category="AR|Movement")
	bool RequestBasicMove(FVector Direction, float Scale = 1.0f);

	UFUNCTION(BlueprintCallable, Category="AR|Movement")
	bool RequestActionMove(FARActionHandle ActionHandle, FVector Direction, float Scale = 1.0f);

	UFUNCTION(BlueprintCallable, Category="AR|Movement")
	bool RequestActionVelocity(FARActionHandle ActionHandle, FVector Direction, float Speed);

	/** Moves the owner an exact XY distance over Duration (seconds of the owner's movement clock) with a root motion
	 * source owned by the action. Frame-rate independent like the roll; collision still stops it early. Replaces any
	 * previous displacement and is removed automatically when that action ends or is cancelled. */
	UFUNCTION(BlueprintCallable, Category="AR|Movement", meta=(DisplayName="Request Action Displacement"))
	bool RequestActionDisplacement(FARActionHandle ActionHandle, FVector Direction, float Distance, float Duration);

	/** Removes the displacement started by this action. Returns false if it was not active. */
	UFUNCTION(BlueprintCallable, Category="AR|Movement", meta=(DisplayName="Cancel Action Displacement"))
	bool CancelActionDisplacement(FARActionHandle ActionHandle);

	UFUNCTION(BlueprintPure, Category="AR|Movement", meta=(DisplayName="Is Action Displacement Active"))
	bool IsActionDisplacementActive(FARActionHandle ActionHandle) const;

	UFUNCTION(BlueprintCallable, Category="AR|Movement")
	FARMovementLockHandle AcquireMovementLock(FName SourceId, EARMovementLockType LockType);

	UFUNCTION(BlueprintCallable, Category="AR|Movement")
	bool ReleaseMovementLock(FARMovementLockHandle Handle);

	UFUNCTION(BlueprintCallable, Category="AR|Movement")
	int32 ReleaseMovementLocksBySource(FName SourceId);

	UFUNCTION(BlueprintPure, Category="AR|Movement")
	bool CanBasicMove() const;

	/** Permission for voluntary action movement; false does not imply external physics/forces are frozen. */
	UFUNCTION(BlueprintPure, Category="AR|Movement")
	bool CanMoveAtAll() const;

	UFUNCTION(BlueprintCallable, Category="AR|Movement")
	void StopMovementImmediately();

	UPROPERTY(BlueprintAssignable, Category="AR|Movement") FARMovementLockChangedSignature OnMovementLockChanged;
	FARMovementLockChangedNativeSignature OnMovementLockChangedNative;

private:
	bool IsActiveOwnedAction(FARActionHandle ActionHandle) const;
	void ClearDisplacement();
	UFUNCTION() void HandleOwnerActionEnded(FARActionHandle Handle);
	UFUNCTION() void HandleOwnerActionCancelled(FARActionHandle Handle, EARActionCancelReason Reason);
	bool HasPhysicalMovementLock() const;
	void RefreshMovementMode(bool bWasPhysicallyLocked);

	UPROPERTY(Transient) TObjectPtr<ACharacter> CharacterOwner;
	UPROPERTY(Transient) TObjectPtr<UCharacterMovementComponent> CharacterMovement;
	UPROPERTY(Transient) TObjectPtr<UARActionComponent> ActionComponent;
	UPROPERTY(Transient) TArray<FARActiveMovementLock> ActiveLocks;
	UPROPERTY(Transient) FARActionHandle DisplacementHandle;
	uint16 DisplacementRootMotionId = 0;
	EMovementMode SavedMovementMode = MOVE_Walking;
	uint8 SavedCustomMovementMode = 0;
};
