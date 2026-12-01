#include "Foundation/Components/ARMovementControlComponent.h"

#include "GameFramework/Character.h"
#include "GameFramework/RootMotionSource.h"
#include "Foundation/Components/ARActionComponent.h"
#include "Foundation/Core/ARLogChannels.h"

UARMovementControlComponent::UARMovementControlComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UARMovementControlComponent::BeginPlay()
{
	Super::BeginPlay();
	CharacterOwner = Cast<ACharacter>(GetOwner());
	CharacterMovement = CharacterOwner ? CharacterOwner->GetCharacterMovement() : nullptr;
	ActionComponent = GetOwner() ? GetOwner()->FindComponentByClass<UARActionComponent>() : nullptr;
	if (!CharacterOwner || !CharacterMovement)
	{
		UE_LOG(LogARFoundation, Error, TEXT("MovementControlComponent requires an ACharacter owner: %s"), *GetNameSafe(GetOwner()));
	}
	if (ActionComponent)
	{
		ActionComponent->OnActionEnded.AddUniqueDynamic(this, &UARMovementControlComponent::HandleOwnerActionEnded);
		ActionComponent->OnActionCancelled.AddUniqueDynamic(this, &UARMovementControlComponent::HandleOwnerActionCancelled);
	}
}

bool UARMovementControlComponent::RequestBasicMove(FVector Direction, float Scale)
{
	if (!CharacterOwner || !CanBasicMove() || Direction.IsNearlyZero() || FMath::IsNearlyZero(Scale))
	{
		return false;
	}
	Direction.Z = 0.0f;
	CharacterOwner->AddMovementInput(Direction.GetSafeNormal(), Scale);
	return true;
}

bool UARMovementControlComponent::RequestActionMove(FARActionHandle ActionHandle, FVector Direction, float Scale)
{
	if (!IsActiveOwnedAction(ActionHandle) || !CharacterOwner || !CanMoveAtAll() || Direction.IsNearlyZero() || FMath::IsNearlyZero(Scale))
	{
		return false;
	}
	Direction.Z = 0.0f;
	CharacterOwner->AddMovementInput(Direction.GetSafeNormal(), Scale, true);
	return true;
}

bool UARMovementControlComponent::RequestActionVelocity(FARActionHandle ActionHandle, FVector Direction, float Speed)
{
	if (!IsActiveOwnedAction(ActionHandle) || !CharacterMovement || !CanMoveAtAll() || Direction.IsNearlyZero() || !FMath::IsFinite(Speed) || Speed <= 0.0f)
	{
		return false;
	}
	Direction.Z = 0.0f;
	CharacterMovement->Velocity = Direction.GetSafeNormal() * Speed;
	return true;
}

bool UARMovementControlComponent::RequestActionDisplacement(FARActionHandle ActionHandle, FVector Direction, float Distance, float Duration)
{
	if (!IsActiveOwnedAction(ActionHandle) || !CharacterMovement || !CanMoveAtAll() || Direction.IsNearlyZero()
		|| !FMath::IsFinite(Distance) || !FMath::IsFinite(Duration) || Distance <= 0.0f || Duration <= 0.0f)
	{
		return false;
	}
	Direction.Z = 0.0f;
	Direction = Direction.GetSafeNormal();
	if (Direction.IsNearlyZero())
	{
		return false;
	}
	ClearDisplacement();
	TSharedPtr<FRootMotionSource_ConstantForce> Motion = MakeShared<FRootMotionSource_ConstantForce>();
	Motion->InstanceName = TEXT("AR.ActionDisplacement");
	Motion->Priority = 900;
	Motion->AccumulateMode = ERootMotionAccumulateMode::Override;
	Motion->Duration = Duration;
	// Keep only the remaining travel on the final tick so the distance does not depend on frame time.
	Motion->Settings.UnSetFlag(ERootMotionSourceSettingsFlags::DisablePartialEndTick);
	Motion->Force = Direction * (Distance / Duration);
	Motion->FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::SetVelocity;
	Motion->FinishVelocityParams.SetVelocity = FVector::ZeroVector;
	DisplacementRootMotionId = CharacterMovement->ApplyRootMotionSource(Motion);
	if (DisplacementRootMotionId == 0)
	{
		return false;
	}
	DisplacementHandle = ActionHandle;
	return true;
}

bool UARMovementControlComponent::CancelActionDisplacement(FARActionHandle ActionHandle)
{
	if (!ActionHandle.IsValid() || !(ActionHandle == DisplacementHandle) || DisplacementRootMotionId == 0)
	{
		return false;
	}
	const bool bWasActive = IsActionDisplacementActive(ActionHandle);
	ClearDisplacement();
	return bWasActive;
}

bool UARMovementControlComponent::IsActionDisplacementActive(FARActionHandle ActionHandle) const
{
	return CharacterMovement && DisplacementRootMotionId != 0 && ActionHandle.IsValid() && ActionHandle == DisplacementHandle
		&& CharacterMovement->GetRootMotionSourceByID(DisplacementRootMotionId).IsValid();
}

void UARMovementControlComponent::ClearDisplacement()
{
	if (CharacterMovement && DisplacementRootMotionId != 0)
	{
		CharacterMovement->RemoveRootMotionSourceByID(DisplacementRootMotionId);
	}
	DisplacementRootMotionId = 0;
	DisplacementHandle = FARActionHandle();
}

void UARMovementControlComponent::HandleOwnerActionEnded(FARActionHandle Handle)
{
	if (DisplacementRootMotionId != 0 && Handle == DisplacementHandle)
	{
		ClearDisplacement();
	}
}

void UARMovementControlComponent::HandleOwnerActionCancelled(FARActionHandle Handle, EARActionCancelReason Reason)
{
	HandleOwnerActionEnded(Handle);
}

bool UARMovementControlComponent::IsActiveOwnedAction(FARActionHandle ActionHandle) const
{
	return ActionComponent
		&& ActionHandle.IsValid()
		&& ActionHandle.Owner == ActionComponent
		&& ActionComponent->IsActionActive(ActionHandle);
}

FARMovementLockHandle UARMovementControlComponent::AcquireMovementLock(FName SourceId, EARMovementLockType LockType)
{
	const bool bWasPhysicallyLocked = HasPhysicalMovementLock();
	FARMovementLockHandle Handle;
	Handle.Id = FGuid::NewGuid();
	FARActiveMovementLock& Lock = ActiveLocks.AddDefaulted_GetRef();
	Lock.Handle = Handle;
	Lock.SourceId = SourceId;
	Lock.LockType = LockType;
	RefreshMovementMode(bWasPhysicallyLocked);
	OnMovementLockChangedNative.Broadcast(GetOwner(), CanBasicMove(), CanMoveAtAll());
	OnMovementLockChanged.Broadcast(GetOwner(), CanBasicMove(), CanMoveAtAll());
	return Handle;
}

bool UARMovementControlComponent::ReleaseMovementLock(FARMovementLockHandle Handle)
{
	const bool bWasPhysicallyLocked = HasPhysicalMovementLock();
	const int32 Removed = ActiveLocks.RemoveAll([&Handle](const FARActiveMovementLock& Lock)
	{
		return Lock.Handle == Handle;
	});
	if (Removed > 0)
	{
		RefreshMovementMode(bWasPhysicallyLocked);
		OnMovementLockChangedNative.Broadcast(GetOwner(), CanBasicMove(), CanMoveAtAll());
		OnMovementLockChanged.Broadcast(GetOwner(), CanBasicMove(), CanMoveAtAll());
	}
	return Removed > 0;
}

int32 UARMovementControlComponent::ReleaseMovementLocksBySource(FName SourceId)
{
	const bool bWasPhysicallyLocked = HasPhysicalMovementLock();
	const int32 Removed = ActiveLocks.RemoveAll([SourceId](const FARActiveMovementLock& Lock)
	{
		return SourceId.IsNone() || Lock.SourceId == SourceId;
	});
	if (Removed > 0)
	{
		RefreshMovementMode(bWasPhysicallyLocked);
		OnMovementLockChangedNative.Broadcast(GetOwner(), CanBasicMove(), CanMoveAtAll());
		OnMovementLockChanged.Broadcast(GetOwner(), CanBasicMove(), CanMoveAtAll());
	}
	return Removed;
}

bool UARMovementControlComponent::CanBasicMove() const
{
	return ActiveLocks.IsEmpty();
}

bool UARMovementControlComponent::CanMoveAtAll() const
{
	return !ActiveLocks.ContainsByPredicate([](const FARActiveMovementLock& Lock)
	{
		return Lock.LockType == EARMovementLockType::AllMovement || Lock.LockType == EARMovementLockType::VoluntaryMovementOnly;
	});
}

void UARMovementControlComponent::StopMovementImmediately()
{
	if (CharacterMovement)
	{
		CharacterMovement->StopMovementImmediately();
	}
}

bool UARMovementControlComponent::HasPhysicalMovementLock() const
{
	return ActiveLocks.ContainsByPredicate([](const FARActiveMovementLock& Lock)
	{
		return Lock.LockType == EARMovementLockType::AllMovement;
	});
}

void UARMovementControlComponent::RefreshMovementMode(bool bWasPhysicallyLocked)
{
	if (!CharacterMovement)
	{
		return;
	}
	const bool bPhysicallyLockedNow = HasPhysicalMovementLock();
	if (!bWasPhysicallyLocked && bPhysicallyLockedNow)
	{
		SavedMovementMode = CharacterMovement->MovementMode;
		SavedCustomMovementMode = CharacterMovement->CustomMovementMode;
		CharacterMovement->StopMovementImmediately();
		CharacterMovement->DisableMovement();
	}
	else if (bWasPhysicallyLocked && !bPhysicallyLockedNow)
	{
		const EMovementMode RestoreMode = SavedMovementMode == MOVE_None ? MOVE_Walking : SavedMovementMode;
		CharacterMovement->SetMovementMode(RestoreMode, SavedCustomMovementMode);
	}
}
