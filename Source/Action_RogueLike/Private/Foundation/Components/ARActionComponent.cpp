#include "Foundation/Components/ARActionComponent.h"
#include "UObject/StrongObjectPtr.h"

#include "Foundation/Components/ARMovementControlComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARStaggerComponent.h"
#include "Foundation/Components/ARStatusEffectComponent.h"
#include "Foundation/Core/ARLogChannels.h"
#include "Foundation/Actions/ARLifetimeTimer.h"

UARActionComponent::UARActionComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UARActionComponent::BeginPlay()
{
	Super::BeginPlay();
	StatsComponent = GetOwner() ? GetOwner()->FindComponentByClass<UARStatsComponent>() : nullptr;
	StaggerComponent = GetOwner() ? GetOwner()->FindComponentByClass<UARStaggerComponent>() : nullptr;
	StatusEffectComponent = GetOwner() ? GetOwner()->FindComponentByClass<UARStatusEffectComponent>() : nullptr;
	MovementComponent = GetOwner() ? GetOwner()->FindComponentByClass<UARMovementControlComponent>() : nullptr;
}

void UARActionComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	bEndingPlay = true;
	CancelAllActions(EARActionCancelReason::Manual);
	Super::EndPlay(EndPlayReason);
}

FARRequestStatus UARActionComponent::CanStartAction(const FARActionRequest& Request) const
{
	FARRequestStatus Status;
	if (Request.TimeGroup != EARTimeGroup::World && Request.TimeGroup != EARTimeGroup::Player)
	{
		Status.Result = EARRequestResult::InvalidDefinition;
		return Status;
	}
	if (bEndingPlay || !IsValid(GetOwner()) || GetOwner()->IsActorBeingDestroyed())
	{
		Status.Result = EARRequestResult::InvalidOwner;
		return Status;
	}
	if (const UARHealthComponent* Health = GetOwner()->FindComponentByClass<UARHealthComponent>(); Health && Health->IsDead())
	{
		Status.Result = EARRequestResult::Dead;
		return Status;
	}
	if ((StaggerComponent && StaggerComponent->IsStaggered())
		|| ActiveActions.ContainsByPredicate([](const FARActiveAction& Action) { return Action.Request.bIsRollAction; }))
	{
		Status.Result = EARRequestResult::Blocked;
		return Status;
	}
	if (const UARStatusEffectComponent* StatusComponent = GetOwner()->FindComponentByClass<UARStatusEffectComponent>())
	{
		if (StatusComponent->BlocksSkillGroups() || (Request.bIsRollAction && StatusComponent->BlocksRoll()))
		{
			Status.Result = EARRequestResult::Blocked;
			return Status;
		}
	}
	if (Request.bIsRollAction && IsRollBlocked())
	{
		Status.Result = EARRequestResult::Blocked;
		return Status;
	}
	if (!Request.bIsRollAction && Request.SkillGroupHandle.IsValid()
		&& ActiveActions.ContainsByPredicate([&Request](const FARActiveAction& Action)
		{
			return !Action.Request.bIsRollAction && Action.Request.SkillGroupHandle.IsValid()
				&& Action.Request.SkillGroupHandle.Id != Request.SkillGroupHandle.Id
				&& !Action.Request.bAllowOtherSkillActionsWhileActive;
		}))
	{
		Status.Result = EARRequestResult::Blocked;
		return Status;
	}
	Status.Result = EARRequestResult::Success;
	return Status;
}

FARActionHandle UARActionComponent::TryStartAction(const FARActionRequest& Request, FARRequestStatus& Status)
{
	const TStrongObjectPtr<UARActionComponent> OperationOwner(this);
	Status = CanStartAction(Request);
	if (!Status.IsSuccess()) return FARActionHandle();
	FARActionHandle Handle;
	Handle.Id = FGuid::NewGuid();
	Handle.Owner = this;
	Handle.Serial = NextActionSerial++;
	FARActiveAction& Action = ActiveActions.AddDefaulted_GetRef();
	Action.Handle = Handle;
	Action.Request = Request;
	// Acquisition broadcasts synchronously. Never retain an array reference across it.
	if (Request.bBlockBasicMovementWhileActive && MovementComponent)
	{
		SetActionBasicMovementBlocked(Handle, true);
	}
	if (!IsActionActive(Handle))
	{
		Status.Result = EARRequestResult::Rejected;
		return FARActionHandle();
	}
	return Handle;
}

bool UARActionComponent::EndAction(FARActionHandle Handle)
{
	const int32 Index = ActiveActions.IndexOfByPredicate([&Handle](const FARActiveAction& Action) { return Action.Handle == Handle; });
	if (Index == INDEX_NONE)
	{
		UE_LOG(LogARAction, Warning, TEXT("EndAction received a stale or foreign handle."));
		return false;
	}
	FARActiveAction Action = MoveTemp(ActiveActions[Index]);
	ActiveActions.RemoveAt(Index);
	CleanupAction(Action);
	OnActionEnded.Broadcast(Handle);
	return true;
}

bool UARActionComponent::CancelAction(FARActionHandle Handle, EARActionCancelReason Reason)
{
	const int32 Index = ActiveActions.IndexOfByPredicate([&Handle](const FARActiveAction& Action) { return Action.Handle == Handle; });
	if (Index == INDEX_NONE)
	{
		return false;
	}
	FARActiveAction Action = MoveTemp(ActiveActions[Index]);
	ActiveActions.RemoveAt(Index);
	CleanupAction(Action);
	OnActionCancelled.Broadcast(Handle, Reason);
	return true;
}

int32 UARActionComponent::CancelActionsByReason(EARActionCancelReason Reason)
{
	TArray<FARActionHandle> Handles;
	for (const FARActiveAction& Action : ActiveActions)
	{
		if (ShouldCancelForReason(Action, Reason))
		{
			Handles.Add(Action.Handle);
		}
	}
	for (const FARActionHandle& Handle : Handles)
	{
		CancelAction(Handle, Reason);
	}
	return Handles.Num();
}

int32 UARActionComponent::CancelRollActions(EARActionCancelReason Reason)
{
	TArray<FARActionHandle> Handles;
	for (const FARActiveAction& Action : ActiveActions)
	{
		if (Action.Request.bIsRollAction)
		{
			Handles.Add(Action.Handle);
		}
	}
	for (const FARActionHandle& Handle : Handles)
	{
		CancelAction(Handle, Reason);
	}
	return Handles.Num();
}

int32 UARActionComponent::CancelAllActions(EARActionCancelReason Reason)
{
	TArray<FARActionHandle> Handles;
	for (const FARActiveAction& Action : ActiveActions)
	{
		Handles.Add(Action.Handle);
	}
	for (const FARActionHandle& Handle : Handles)
	{
		CancelAction(Handle, Reason);
	}
	return Handles.Num();
}

int32 UARActionComponent::CancelActionsByItemInstance(FGuid ItemInstanceId, EARActionCancelReason Reason)
{
	TArray<FARActionHandle> Handles;
	for (const FARActiveAction& Action : ActiveActions)
	{
		if (Action.Request.OwningItemInstanceId == ItemInstanceId)
		{
			Handles.Add(Action.Handle);
		}
	}
	for (const FARActionHandle& Handle : Handles)
	{
		CancelAction(Handle, Reason);
	}
	return Handles.Num();
}

bool UARActionComponent::SetActionCancelRules(FARActionHandle Handle, const FARActionCancelRules& Rules)
{
	if (FARActiveAction* Action = FindActiveAction(Handle))
	{
		Action->Request.CancelRules = Rules;
		return true;
	}
	return false;
}

bool UARActionComponent::SetActionOtherSkillRules(FARActionHandle Handle, bool bAllowOtherSkillActions, bool bCancelOnOtherSkillAction)
{
	if (FARActiveAction* Action = FindActiveAction(Handle))
	{
		Action->Request.bAllowOtherSkillActionsWhileActive = bAllowOtherSkillActions;
		Action->Request.bCancelOnOtherSkillAction = bCancelOnOtherSkillAction;
		return true;
	}
	return false;
}

bool UARActionComponent::IsOtherSkillActionBlocked() const
{
	return ActiveActions.ContainsByPredicate([](const FARActiveAction& Action)
	{
		return !Action.Request.bIsRollAction && Action.Request.SkillGroupHandle.IsValid()
			&& !Action.Request.bAllowOtherSkillActionsWhileActive;
	});
}

int32 UARActionComponent::CancelActionsOnOtherSkillStart(FARSkillGroupHandle NewGroup)
{
	if (!NewGroup.IsValid()) return 0;
	TArray<FARActionHandle> Handles;
	for (const FARActiveAction& Action : ActiveActions)
	{
		if (Action.Request.SkillGroupHandle.Id != NewGroup.Id
			&& ShouldCancelForReason(Action, EARActionCancelReason::OtherSkill)) Handles.Add(Action.Handle);
	}
	int32 Cancelled = 0;
	// Cancellation callbacks may mutate active actions or remove the incoming item.
	for (const FARActionHandle& Handle : Handles)
	{
		if (CancelAction(Handle, EARActionCancelReason::OtherSkill)) ++Cancelled;
	}
	return Cancelled;
}

bool UARActionComponent::SetActionRollBlocked(FARActionHandle Handle, bool bBlocked)
{
	if (FARActiveAction* Action = FindActiveAction(Handle))
	{
		Action->Request.bBlockRollWhileActive = bBlocked;
		return true;
	}
	return false;
}

bool UARActionComponent::SetActionBasicMovementBlocked(FARActionHandle Handle, bool bBlocked)
{
	const TStrongObjectPtr<UARActionComponent> OperationOwner(this);
	FARActiveAction* Action = FindActiveAction(Handle);
	if (!Action || !MovementComponent) return Action != nullptr;
	if (Action->Request.bBlockBasicMovementWhileActive == bBlocked
		&& (!bBlocked || !Action->MovementLockHandles.IsEmpty())) return true;
	Action->Request.bBlockBasicMovementWhileActive = bBlocked;
	if (bBlocked)
	{
		const FARMovementLockHandle Lock = MovementComponent->AcquireMovementLock(
			*FString::Printf(TEXT("Action.%lld"), Handle.Serial), EARMovementLockType::BasicMovementOnly);
		Action = FindActiveAction(Handle);
		if (Action && Action->Request.bBlockBasicMovementWhileActive)
		{
			Action->MovementLockHandles.Add(Lock);
		}
		else
		{
			// The callback cancelled the action or changed its movement policy.
			MovementComponent->ReleaseMovementLock(Lock);
		}
	}
	else
	{
		// Detach before releasing: callbacks may remove/grow ActiveActions or re-block this action.
		const TArray<FARMovementLockHandle> Locks = MoveTemp(Action->MovementLockHandles);
		for (const FARMovementLockHandle& Lock : Locks) MovementComponent->ReleaseMovementLock(Lock);
	}
	Action = FindActiveAction(Handle);
	return Action && Action->Request.bBlockBasicMovementWhileActive == bBlocked;
}

bool UARActionComponent::RegisterActionHitbox(FARActionHandle Handle, AActor* HitboxActor)
{
	if (!IsValid(HitboxActor))
	{
		return false;
	}
	if (FARActiveAction* Action = FindActiveAction(Handle))
	{
		Action->HitboxActors.Add(HitboxActor);
		return true;
	}
	return false;
}

FARStatModifierHandle UARActionComponent::ApplyActionStatModifier(FARActionHandle Handle, const FARStatModifierSpec& Spec, bool& bSuccess)
{
	bSuccess = false;
	if (!FindActiveAction(Handle) || !IsValid(StatsComponent))
	{
		return FARStatModifierHandle();
	}
	// Record ownership before stat events can cancel this action or grow ActiveActions.
	const UARStatsComponent::FScopedNotifications Notifications(StatsComponent);
	FARStatModifierHandle Modifier = StatsComponent->AddStatModifier(Spec, bSuccess);
	if (bSuccess)
	{
		if (FARActiveAction* Action = FindActiveAction(Handle)) Action->StatModifiers.Add(Modifier);
	}
	return Modifier;
}

FARSuperArmorHandle UARActionComponent::ApplyActionSuperArmor(FARActionHandle Handle, const FARSuperArmorSpec& Spec, bool& bSuccess)
{
	const TStrongObjectPtr<UARActionComponent> OperationOwner(this);
	bSuccess = false;
	if (!FindActiveAction(Handle) || !IsValid(StaggerComponent)) return FARSuperArmorHandle();
	const FARSuperArmorHandle Effect = StaggerComponent->AddSuperArmor(Spec, bSuccess);
	if (!bSuccess) return Effect;
	// The effect's change event may have ended this action or removed the effect.
	FARActiveAction* Action = FindActiveAction(Handle);
	if (Action && IsValid(StaggerComponent) && StaggerComponent->IsSuperArmorHandleActive(Effect))
	{
		Action->SuperArmorHandles.Add(Effect);
		return Effect;
	}
	if (IsValid(StaggerComponent)) StaggerComponent->RemoveSuperArmor(Effect);
	bSuccess = false;
	return FARSuperArmorHandle();
}

FARCCImmunityHandle UARActionComponent::ApplyActionCCImmunity(FARActionHandle Handle, const FARCCImmunitySpec& Spec, bool& bSuccess)
{
	const TStrongObjectPtr<UARActionComponent> OperationOwner(this);
	bSuccess = false;
	if (!FindActiveAction(Handle) || !IsValid(StatusEffectComponent)) return FARCCImmunityHandle();
	const FARCCImmunityHandle Effect = StatusEffectComponent->AddCCImmunity(Spec, bSuccess);
	if (!bSuccess) return Effect;
	// The effect's change event may have ended this action or removed the effect.
	FARActiveAction* Action = FindActiveAction(Handle);
	if (Action && IsValid(StatusEffectComponent) && StatusEffectComponent->IsCCImmunityHandleActive(Effect))
	{
		Action->CCImmunityHandles.Add(Effect);
		return Effect;
	}
	if (IsValid(StatusEffectComponent)) StatusEffectComponent->RemoveCCImmunity(Effect);
	bSuccess = false;
	return FARCCImmunityHandle();
}

bool UARActionComponent::IsActionActive(FARActionHandle Handle) const
{
	return FindActiveAction(Handle) != nullptr;
}

bool UARActionComponent::IsRollBlocked() const
{
	return ActiveActions.ContainsByPredicate([](const FARActiveAction& Action) { return Action.Request.bBlockRollWhileActive; });
}

bool UARActionComponent::IsBasicMovementBlocked() const
{
	return ActiveActions.ContainsByPredicate([](const FARActiveAction& Action) { return Action.Request.bBlockBasicMovementWhileActive; });
}

FARActiveAction* UARActionComponent::FindActiveAction(FARActionHandle Handle)
{
	return ActiveActions.FindByPredicate([&Handle](const FARActiveAction& Action) { return Action.Handle == Handle; });
}

const FARActiveAction* UARActionComponent::FindActiveAction(FARActionHandle Handle) const
{
	return ActiveActions.FindByPredicate([&Handle](const FARActiveAction& Action) { return Action.Handle == Handle; });
}

void UARActionComponent::CleanupAction(FARActiveAction& Action)
{
	ARLifetimeTimer::Clear(GetWorld(), Action.TimerHandles);
	const UARStatsComponent::FScopedNotifications Notifications(StatsComponent);
	if (StatsComponent)
	{
		for (const FARStatModifierHandle& Modifier : Action.StatModifiers)
		{
			StatsComponent->RemoveStatModifier(Modifier);
		}
	}
	if (StaggerComponent)
	{
		for (const FARSuperArmorHandle& Armor : Action.SuperArmorHandles)
		{
			StaggerComponent->RemoveSuperArmor(Armor);
		}
	}
	if (StatusEffectComponent)
	{
		for (const FARCCImmunityHandle& Immunity : Action.CCImmunityHandles)
		{
			StatusEffectComponent->RemoveCCImmunity(Immunity);
		}
	}
	if (MovementComponent)
	{
		for (const FARMovementLockHandle& Lock : Action.MovementLockHandles)
		{
			MovementComponent->ReleaseMovementLock(Lock);
		}
	}
	for (const TWeakObjectPtr<AActor>& Hitbox : Action.HitboxActors)
	{
		if (Hitbox.IsValid())
		{
			Hitbox->Destroy();
		}
	}
}

FTimerHandle UARActionComponent::SetGroupedActionTimerByEvent(FARActionHandle ActionHandle, FTimerDynamicDelegate Event,
	float Time, bool bLooping, bool& bSuccess, EARTimeGroup TimeGroup, float InitialStartDelay,
	float InitialStartDelayVariance, bool bMaxOncePerFrame)
{
	bSuccess = false;
	FARActiveAction* Action = !bEndingPlay && IsValid(GetOwner()) && !GetOwner()->IsActorBeingDestroyed()
		? FindActiveAction(ActionHandle) : nullptr;
	if (!Action) return FTimerHandle();
	const TWeakObjectPtr<UARActionComponent> WeakOwner(this);
	return ARLifetimeTimer::StartGrouped(this, Event, Time, bLooping, TimeGroup, InitialStartDelay,
		InitialStartDelayVariance, bMaxOncePerFrame,
		[WeakOwner, ActionHandle]()
		{
			const AActor* Owner = WeakOwner.IsValid() ? WeakOwner->GetOwner() : nullptr;
			return IsValid(Owner) && !Owner->IsActorBeingDestroyed() && WeakOwner->IsActionActive(ActionHandle);
		},
		Action->TimerHandles, bSuccess);
}

EARTimeGroup UARActionComponent::GetActionTimeGroup(FARActionHandle Handle) const
{
	const FARActiveAction* Action = FindActiveAction(Handle);
	return Action ? Action->Request.TimeGroup : EARTimeGroup::World;
}

bool UARActionComponent::ShouldCancelForReason(const FARActiveAction& Action, EARActionCancelReason Reason) const
{
	switch (Reason)
	{
	case EARActionCancelReason::Stagger: return Action.Request.CancelRules.bCancelOnStagger;
	case EARActionCancelReason::Stun: return Action.Request.CancelRules.bCancelOnStun;
	case EARActionCancelReason::Roll: return Action.Request.CancelRules.bCancelOnRoll;
	case EARActionCancelReason::BasicMovementInput: return Action.Request.CancelRules.bCancelOnBasicMovementInput;
	case EARActionCancelReason::OtherSkill:
		return !Action.Request.bIsRollAction && Action.Request.SkillGroupHandle.IsValid()
			&& Action.Request.bAllowOtherSkillActionsWhileActive && Action.Request.bCancelOnOtherSkillAction;
	case EARActionCancelReason::Root: return Action.Request.bIsRollAction;
	default: return true;
	}
}
