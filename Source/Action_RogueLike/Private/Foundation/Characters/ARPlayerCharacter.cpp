#include "Foundation/Characters/ARPlayerCharacter.h"

#include "Camera/CameraComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Components/SceneComponent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedPlayerInput.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/RootMotionSource.h"
#include "InputActionValue.h"
#include "UObject/StrongObjectPtr.h"
#include "Foundation/Components/ARActionComponent.h"
#include "Foundation/Components/ARBodyCenterComponent.h"
#include "Foundation/Components/ARCameraFollowComponent.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "PaperFlipbookComponent.h"
#include "Foundation/Components/ARConsumableComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARInteractionComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARMovementControlComponent.h"
#include "Foundation/Components/ARStaminaComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Player/ARPlayerController.h"

AARPlayerCharacter::AARPlayerCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
	CombatTeam = EARCombatTeam::Player;
	GetStatsComponent()->BaseStats.Add(EARStatType::Money, 0.0f);
	GetStatsComponent()->BaseStats.Add(EARStatType::MaxPassiveRelicCount, 3.0f);
	StaminaComponent = CreateDefaultSubobject<UARStaminaComponent>(TEXT("StaminaComponent"));
	ManaComponent = CreateDefaultSubobject<UARManaComponent>(TEXT("ManaComponent"));
	LoadoutComponent = CreateDefaultSubobject<UARLoadoutComponent>(TEXT("LoadoutComponent"));
	ConsumableComponent = CreateDefaultSubobject<UARConsumableComponent>(TEXT("ConsumableComponent"));
	InteractionComponent = CreateDefaultSubobject<UARInteractionComponent>(TEXT("InteractionComponent"));
	UIManagerComponent = CreateDefaultSubobject<UARUIManagerComponent>(TEXT("UIManagerComponent"));
	AcquisitionComponent = CreateDefaultSubobject<UARAcquisitionComponent>(TEXT("AcquisitionComponent"));
	RunUIComponent = CreateDefaultSubobject<UARRunUIComponent>(TEXT("RunUIComponent"));
	// 0.10.0.1: 액터 원점 = 발 쪽 판정 중심. 보이는 몸은 BodyCenter(BP에서 화면 위 오프셋)에 붙는다.
	BodyCenter = CreateDefaultSubobject<UARBodyCenterComponent>(TEXT("BodyCenter"));
	BodyCenter->SetupAttachment(RootComponent);
	if (GetSprite()) GetSprite()->SetupAttachment(BodyCenter);
	CameraAnchor = CreateDefaultSubobject<USceneComponent>(TEXT("CameraAnchor"));
	CameraAnchor->SetupAttachment(RootComponent);
	CameraAnchor->SetUsingAbsoluteLocation(true);
	CameraAnchor->SetRelativeRotation(FRotator(-90.0f, 0.0f, 0.0f));
	TopDownCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("TopDownCamera"));
	TopDownCamera->SetupAttachment(CameraAnchor);
	TopDownCamera->ProjectionMode = ECameraProjectionMode::Orthographic;
	TopDownCamera->OrthoWidth = 1536.0f;
	CameraFollowComponent = CreateDefaultSubobject<UARCameraFollowComponent>(TEXT("CameraFollowComponent"));
}

int32 AARPlayerCharacter::GetMaxPassiveRelicCount() const
{
	return FMath::FloorToInt(FMath::Clamp(double(GetStatsComponent()->GetFinalStat(EARStatType::MaxPassiveRelicCount)), 0.0, double(MAX_int32)));
}

bool AARPlayerCharacter::SetMaxPassiveRelicCount(int32 NewMaximum)
{
	if (NewMaximum < 0 || !GetStatsComponent()) return false;
	GetStatsComponent()->SetBaseStat(EARStatType::MaxPassiveRelicCount, float(NewMaximum));
	return true;
}

void AARPlayerCharacter::HandlePassiveCapacityStatChanged(AActor* Target, EARStatType StatType, float OldValue, float NewValue)
{
	if (Target == this && StatType == EARStatType::MaxPassiveRelicCount)
		OnPassiveRelicCapacityChanged.Broadcast(GetMaxPassiveRelicCount());
}

void AARPlayerCharacter::BeginPlay()
{
	Super::BeginPlay();
	GetStatsComponent()->OnFinalStatChanged.AddDynamic(this, &AARPlayerCharacter::HandlePassiveCapacityStatChanged);
	if (UARTimeSubsystem* Time = GetWorld()->GetSubsystem<UARTimeSubsystem>()) Time->RegisterPlayer(this);
	GetActionComponent()->OnActionEnded.AddDynamic(this, &AARPlayerCharacter::HandleRollActionEnded);
	GetActionComponent()->OnActionCancelled.AddDynamic(this, &AARPlayerCharacter::HandleRollActionCancelled);
	PostHitDamageDelegateHandle = GetHealthComponent()->OnDamageAppliedNative.AddUObject(
		this, &AARPlayerCharacter::HandlePlayerDamageApplied);
	CameraFollowComponent->SetCameraAnchor(CameraAnchor);
	CameraFollowComponent->SnapToTarget();
}

void AARPlayerCharacter::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	bRollEndingPlay = true;
	GetStatsComponent()->OnFinalStatChanged.RemoveDynamic(this, &AARPlayerCharacter::HandlePassiveCapacityStatChanged);
	AnnouncedRollHandles.Reset();
	PressedSkillInputs.Reset(); // Loadout teardown owns action cancellation; do not emit new input callbacks during destruction.
	FinishRoll(true);
	if (UARTimeSubsystem* Time = GetWorld()->GetSubsystem<UARTimeSubsystem>()) Time->UnregisterPlayer(this);
	GetActionComponent()->OnActionEnded.RemoveDynamic(this, &AARPlayerCharacter::HandleRollActionEnded);
	GetActionComponent()->OnActionCancelled.RemoveDynamic(this, &AARPlayerCharacter::HandleRollActionCancelled);
	if (GetHealthComponent())
	{
		GetHealthComponent()->OnDamageAppliedNative.Remove(PostHitDamageDelegateHandle);
	}
	if (PostHitInvulnerabilityHandle.IsValid() && GetStatsComponent())
	{
		GetStatsComponent()->RemoveStatModifier(PostHitInvulnerabilityHandle);
		PostHitInvulnerabilityHandle = FARStatModifierHandle();
	}
	Super::EndPlay(EndPlayReason);
}

void AARPlayerCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UpdateAimFromCursor();
	UpdateRoll(DeltaSeconds);
	if (IsGameplayInputBlocked()) CancelPressedSkillInputs();
}

void AARPlayerCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	if (UEnhancedInputComponent* EnhancedInput = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		if (MoveAction)
		{
			EnhancedInput->BindAction(MoveAction, ETriggerEvent::Triggered, this, &AARPlayerCharacter::HandleMove);
			EnhancedInput->BindAction(MoveAction, ETriggerEvent::Completed, this, &AARPlayerCharacter::HandleMoveReleased);
			EnhancedInput->BindAction(MoveAction, ETriggerEvent::Canceled, this, &AARPlayerCharacter::HandleMoveReleased);
		}
		if (RollAction)
		{
			EnhancedInput->BindAction(RollAction, ETriggerEvent::Started, this, &AARPlayerCharacter::HandleRollPressed);
		}
		if (MouseRollAction && MouseRollAction != RollAction)
		{
			EnhancedInput->BindAction(MouseRollAction, ETriggerEvent::Started, this, &AARPlayerCharacter::HandleMouseRollPressed);
		}
		if (InteractAction)
		{
			EnhancedInput->BindAction(InteractAction, ETriggerEvent::Started, this, &AARPlayerCharacter::HandleInteractPressed);
		}
		TSet<const UInputAction*> PhaseBindings;
		const auto BindSkillInputEnd = [&](const UInputAction* InputAction)
		{
			if (PhaseBindings.Contains(InputAction)) return;
			PhaseBindings.Add(InputAction);
			EnhancedInput->BindAction(InputAction, ETriggerEvent::Completed, this, &AARPlayerCharacter::HandleSkillInputReleased, InputAction);
			EnhancedInput->BindAction(InputAction, ETriggerEvent::Canceled, this, &AARPlayerCharacter::HandleSkillInputCancelled, InputAction);
		};
		for (const FARSkillInputBinding& Binding : SkillInputBindings)
		{
			if (Binding.InputAction && Binding.InputTag.IsValid())
			{
				EnhancedInput->BindAction(Binding.InputAction, ETriggerEvent::Started, this,
					&AARPlayerCharacter::HandleSkillPressed, Binding.InputTag, static_cast<const UInputAction*>(Binding.InputAction.Get()));
				BindSkillInputEnd(Binding.InputAction.Get());
			}
		}
		for (const FARActiveRelicSlotInputBinding& Binding : ActiveRelicSlotInputBindings)
		{
			if (Binding.InputAction && Binding.ActiveRelicSlot > 0 && Binding.SkillIndex > 0)
			{
				EnhancedInput->BindAction(Binding.InputAction, ETriggerEvent::Started, this,
					&AARPlayerCharacter::HandleActiveRelicSlotPressed, Binding.ActiveRelicSlot, Binding.SkillIndex, static_cast<const UInputAction*>(Binding.InputAction.Get()));
				BindSkillInputEnd(Binding.InputAction.Get());
			}
		}
		if (InventoryAction)
		{
			EnhancedInput->BindAction(InventoryAction, ETriggerEvent::Started, this, &AARPlayerCharacter::HandleInventoryPressed);
		}
		if (UIBackAction)
		{
			EnhancedInput->BindAction(UIBackAction, ETriggerEvent::Started, this, &AARPlayerCharacter::HandleUIBackPressed);
		}
		for (int32 SlotIndex = 0; SlotIndex < ConsumableSlotActions.Num(); ++SlotIndex)
		{
			if (ConsumableSlotActions[SlotIndex])
			{
				EnhancedInput->BindAction(ConsumableSlotActions[SlotIndex], ETriggerEvent::Started, this, &AARPlayerCharacter::HandleConsumablePressed, SlotIndex);
			}
		}
	}
}

bool AARPlayerCharacter::SetAimWorldLocation(FVector WorldLocation)
{
	if (WorldLocation.ContainsNaN())
	{
		return false;
	}
	WorldLocation.Z = GetActorLocation().Z;
	// 0.10.0.1 Q2: 조준은 보이는 몸 가운데에서(발사 원점과 같은 점).
	const FVector Direction = WorldLocation - ARBody::Center(this);
	if (Direction.IsNearlyZero())
	{
		return false;
	}
	SetAimDirection(Direction);
	const bool bChanged = !bHasAimWorldLocation || !WorldLocation.Equals(AimWorldLocation, 0.01f);
	AimWorldLocation = WorldLocation;
	bHasAimWorldLocation = true;
	if (bChanged)
	{
		OnAimWorldLocationChanged.Broadcast(this, AimWorldLocation);
	}
	return true;
}

void AARPlayerCharacter::ClearAimWorldLocation()
{
	bHasAimWorldLocation = false;
	AimWorldLocation = FVector::ZeroVector;
	OnAimWorldLocationChanged.Broadcast(this, AimWorldLocation);
}

void AARPlayerCharacter::SetGameplayInputBlocked(bool bBlocked)
{
	bGameplayInputBlocked = bBlocked;
	if (bBlocked)
	{
		CancelPressedSkillInputs();
		GetMovementControlComponent()->StopMovementImmediately();
	}
}

bool AARPlayerCharacter::IsGameplayInputBlocked() const
{
	return bGameplayInputBlocked || (UIManagerComponent && UIManagerComponent->IsScreenOpen());
}

void AARPlayerCharacter::HandleMove(const FInputActionValue& Value)
{
	CurrentMoveInput = Value.Get<FVector2D>();
	if (IsGameplayInputBlocked() || ActiveRollHandle.IsValid()) return;
	const FVector Direction(CurrentMoveInput.Y, CurrentMoveInput.X, 0.0f);
	if (!Direction.IsNearlyZero()
		&& GetMovementControlComponent()->RequestBasicMove(Direction.GetSafeNormal(), FMath::Clamp(Direction.Size(), 0.0f, 1.0f)))
	{
		GetActionComponent()->CancelActionsByReason(EARActionCancelReason::BasicMovementInput);
	}
}

void AARPlayerCharacter::HandleMoveReleased(const FInputActionValue& Value)
{
	CurrentMoveInput = FVector2D::ZeroVector;
}

void AARPlayerCharacter::HandleRollPressed(const FInputActionValue& Value)
{
	if (RollInputOverride.IsBound() && RollInputOverride.Execute()) return; // 0.10.0.7 5부 N206
	TryStartRoll();
}

void AARPlayerCharacter::HandleMouseRollPressed(const FInputActionValue& Value)
{
	if (RollInputOverride.IsBound() && RollInputOverride.Execute()) return; // 0.10.0.7 5부 N206
	TryStartRoll(true);
}

float AARPlayerCharacter::GetRollCooldownRemaining() const
{
	return GetWorld() ? FMath::Max(0.0, RollCooldownEndsAt - UARTimeSubsystem::Now(this, EARTimeGroup::Player)) : 0.0f;
}

float AARPlayerCharacter::GetRollCooldownSeconds() const
{
	const float Milliseconds = GetStatsComponent()->GetFinalStat(EARStatType::RollCooldown);
	return FMath::IsFinite(Milliseconds) ? FMath::Max(0.0f, Milliseconds) / 1000.0f : 0.0f;
}

float AARPlayerCharacter::GetCalculatedRollDuration() const
{
	const float Distance = GetStatsComponent()->GetFinalStat(EARStatType::RollDistance);
	const float Speed = GetStatsComponent()->GetFinalStat(EARStatType::RollSpeed);
	const float Duration = bUseRollSpeedStat && FMath::IsFinite(Speed) && Speed > 0.0f
		? Distance / Speed : (bUseRollSpeedStat ? 0.0f : RollDuration);
	return FMath::IsFinite(Distance) && Distance > 0.0f && FMath::IsFinite(Duration)
		&& Duration > SMALL_NUMBER ? Duration : 0.0f;
}

bool AARPlayerCharacter::IsRolling() const
{
	return ActiveRollHandle.IsValid() && GetActionComponent()->IsActionActive(ActiveRollHandle);
}

float AARPlayerCharacter::GetActiveRollProgress() const
{
	if (!IsRolling()) return 0.0f;
	const TSharedPtr<FRootMotionSource> Motion = GetCharacterMovement()->GetRootMotionSourceByID(RollRootMotionId);
	return Motion.IsValid() && Motion->Duration > SMALL_NUMBER
		? FMath::Clamp(Motion->GetTime() / Motion->Duration, 0.0f, 1.0f) : 1.0f;
}

bool AARPlayerCharacter::TryStartRoll(bool bForceMouseDirection)
{
	if (bStartingRoll || bRollEndingPlay || !IsValid(this) || IsActorBeingDestroyed()
		|| IsGameplayInputBlocked() || ActiveRollHandle.IsValid() || !GetWorld()
		|| !GetMovementControlComponent()->CanMoveAtAll() || GetRollCooldownRemaining() > 0.0f) return false;
	const TStrongObjectPtr<AARPlayerCharacter> OperationOwner(this);
	TGuardValue<bool> StartingGuard(bStartingRoll, true);
	const float Duration = GetCalculatedRollDuration();
	const float Distance = GetStatsComponent()->GetFinalStat(EARStatType::RollDistance);
	if (!FMath::IsFinite(Duration) || Duration <= 0.0f || !FMath::IsFinite(Distance) || Distance <= 0.0f) return false;

	UpdateAimFromCursor();
	FVector2D MoveInput = CurrentMoveInput;
	if (const APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (const UEnhancedPlayerInput* Input = Cast<UEnhancedPlayerInput>(PC->PlayerInput); Input && MoveAction)
		{
			// Read this frame's evaluated value, not the previous movement callback.
			MoveInput = Input->GetActionValue(MoveAction).Get<FVector2D>();
		}
	}
	const bool bMouseOnly = bForceMouseDirection || RollDirectionMode == EARRollDirectionMode::MouseOnly;
	FVector Direction = !bMouseOnly && !MoveInput.IsNearlyZero()
		? FVector(MoveInput.Y, MoveInput.X, 0.0f) : GetAimDirection();
	Direction.Z = 0.0f;
	Direction = Direction.GetSafeNormal();
	if (Direction.IsNearlyZero()) return false;

	const float Cost = GetStatsComponent()->GetFinalStat(EARStatType::RollStaminaCost);
	if (!StaminaComponent->CanAfford(Cost)) return false;

	FARActionRequest Request;
	Request.TimeGroup = EARTimeGroup::Player;
	Request.bIsRollAction = true;
	Request.bBlockBasicMovementWhileActive = true;
	Request.CancelRules.bCancelOnStagger = true;
	Request.CancelRules.bCancelOnStun = true;
	FARRequestStatus Precheck = GetActionComponent()->CanStartAction(Request);
	if (!Precheck.IsSuccess()) return false;
	GetActionComponent()->CancelActionsByReason(EARActionCancelReason::Roll);
	if (bRollEndingPlay || !IsValid(this) || IsActorBeingDestroyed()) return false;
	ActiveRollHandle = GetActionComponent()->TryStartAction(Request, Precheck);
	if (!ActiveRollHandle.IsValid()) return false;
	const FARActionHandle StartedHandle = ActiveRollHandle;

	FARSourceInfo Source;
	Source.Category = EARModifierSourceCategory::Other;
	Source.SourceId = TEXT("Action.Roll");
	float NewStamina = 0.0f;
	if (!StaminaComponent->TryConsume(Cost, Source, NewStamina))
	{
		FinishRoll(true);
		return false;
	}
	// Resource callbacks may cancel the action or destroy the owner synchronously.
	if (bRollEndingPlay || !IsValid(this) || IsActorBeingDestroyed()
		|| ActiveRollHandle != StartedHandle || !GetActionComponent()->IsActionActive(StartedHandle)) return false;

	RollDirection = Direction;
	ConsumeMovementInputVector();
	TSharedPtr<FRootMotionSource_ConstantForce> Motion = MakeShared<FRootMotionSource_ConstantForce>();
	Motion->InstanceName = TEXT("AR.PlayerRoll");
	Motion->Priority = 1000;
	Motion->AccumulateMode = ERootMotionAccumulateMode::Override;
	Motion->Duration = Duration;
	// A roll finishes with zero velocity; preserve only its remaining travel on the
	// last physics tick instead of ConstantForce's full-tick momentum default.
	if (bUseRollSpeedStat) Motion->Settings.UnSetFlag(ERootMotionSourceSettingsFlags::DisablePartialEndTick);
	Motion->Force = Direction * (Distance / Duration);
	Motion->FinishVelocityParams.Mode = ERootMotionFinishVelocityMode::SetVelocity;
	Motion->FinishVelocityParams.SetVelocity = FVector::ZeroVector;
	RollRootMotionId = GetCharacterMovement()->ApplyRootMotionSource(Motion);

	FARStatModifierSpec EvasionGuarantee;
	EvasionGuarantee.StatType = EARStatType::Evasion;
	EvasionGuarantee.Operation = EARStatModifierOperation::Flat;
	EvasionGuarantee.Duration = GetStatsComponent()->GetFinalStat(EARStatType::RollEvasionDuration);
	EvasionGuarantee.Source = Source;
	EvasionGuarantee.bGuaranteeEvasion = true;
	bool bApplied = false;
	GetActionComponent()->ApplyActionStatModifier(ActiveRollHandle, EvasionGuarantee, bApplied);
	if (bRollEndingPlay || !IsValid(this) || IsActorBeingDestroyed()
		|| ActiveRollHandle != StartedHandle || !GetActionComponent()->IsActionActive(StartedHandle)) return false;
	AnnouncedRollHandles.Add(StartedHandle);
	ReceiveRollStarted(Direction, Duration, Distance, StartedHandle);
	// The request was accepted even if the visual callback immediately cancelled it.
	return true;
}

void AARPlayerCharacter::HandleInteractPressed(const FInputActionValue& Value)
{
	if (!IsGameplayInputBlocked() && InteractionComponent)
	{
		InteractionComponent->TryInteract();
	}
}

void AARPlayerCharacter::HandleSkillPressed(const FInputActionValue& Value, FGameplayTag InputTag, const UInputAction* InputAction)
{
	if (!IsGameplayInputBlocked() && LoadoutComponent && InputTag.IsValid())
	{
		FARSkillGroupHandle GroupHandle;
		if (LoadoutComponent->HandleSkillInput(InputTag, GroupHandle).IsSuccess() && GroupHandle.IsValid() && InputAction)
		{
			PressedSkillInputs.FindOrAdd(InputAction).AddUnique(GroupHandle);
		}
	}
}

void AARPlayerCharacter::HandleActiveRelicSlotPressed(const FInputActionValue& Value, int32 ActiveRelicSlot, int32 SkillIndex, const UInputAction* InputAction)
{
	if (!IsGameplayInputBlocked() && LoadoutComponent)
	{
		FARSkillGroupHandle GroupHandle;
		if (LoadoutComponent->HandleActiveRelicSlotInput(ActiveRelicSlot, SkillIndex, GroupHandle).IsSuccess() && GroupHandle.IsValid() && InputAction)
		{
			PressedSkillInputs.FindOrAdd(InputAction).AddUnique(GroupHandle);
		}
	}
}

void AARPlayerCharacter::HandleSkillInputReleased(const FInputActionValue& Value, const UInputAction* InputAction)
{
	FinishPressedSkillInput(InputAction, IsGameplayInputBlocked());
}

void AARPlayerCharacter::HandleSkillInputCancelled(const FInputActionValue& Value, const UInputAction* InputAction)
{
	FinishPressedSkillInput(InputAction, true);
}

void AARPlayerCharacter::FinishPressedSkillInput(const UInputAction* InputAction, bool bCancelled)
{
	TArray<FARSkillGroupHandle> Groups;
	if (!PressedSkillInputs.RemoveAndCopyValue(InputAction, Groups) || !LoadoutComponent) return;
	for (const FARSkillGroupHandle& Group : Groups)
	{
		if (bCancelled) LoadoutComponent->CancelSkillInput(Group);
		else LoadoutComponent->ReleaseSkillInput(Group);
	}
}

void AARPlayerCharacter::CancelPressedSkillInputs()
{
	const TMap<const UInputAction*, TArray<FARSkillGroupHandle>> Pending = MoveTemp(PressedSkillInputs);
	PressedSkillInputs.Reset();
	if (!LoadoutComponent) return;
	for (const auto& Pair : Pending)
	{
		for (const FARSkillGroupHandle& Group : Pair.Value) LoadoutComponent->CancelSkillInput(Group);
	}
}

void AARPlayerCharacter::HandleConsumablePressed(const FInputActionValue& Value, int32 SlotIndex)
{
	if (!IsGameplayInputBlocked() && ConsumableComponent)
	{
		UARItemDefinition* UsedDefinition = nullptr;
		ConsumableComponent->TryUseConsumableSlot(SlotIndex, UsedDefinition);
	}
}

void AARPlayerCharacter::HandleInventoryPressed(const FInputActionValue& Value)
{
	if (!UIManagerComponent)
	{
		return;
	}
	if (UIManagerComponent->GetCurrentScreen() == EARUIScreen::Inventory)
	{
		UIManagerComponent->RequestBack();
	}
	else if (!UIManagerComponent->IsScreenOpen())
	{
		UIManagerComponent->OpenScreen(EARUIScreen::Inventory, this);
	}
}

void AARPlayerCharacter::HandleUIBackPressed(const FInputActionValue& Value)
{
	if (UIManagerComponent && UIManagerComponent->IsScreenOpen())
	{
		UIManagerComponent->RequestBack();
	}
}

void AARPlayerCharacter::UpdateAimFromCursor()
{
	// UI pointer motion belongs to the screen/preview, not the live pawn's aim.
	if (RunUIComponent && RunUIComponent->bEnabled && UIManagerComponent && UIManagerComponent->IsScreenOpen()) return;
	if (const AARPlayerController* PlayerController = Cast<AARPlayerController>(GetController()))
	{
		FVector CursorPoint;
		if (PlayerController->ProjectMouseToGameplayPlane(GetActorLocation().Z, CursorPoint))
		{
			SetAimWorldLocation(CursorPoint);
		}
	}
}

void AARPlayerCharacter::HandlePlayerDamageApplied(AActor* Target, const FARCombatDamageResult& Result)
{
	if (Target != this || Result.FinalDamage <= 0 || Result.bKilledTarget || PostHitInvulnerabilityDuration <= 0.0f
		|| Result.HitContext.Delivery != EARDamageDelivery::Direct || Result.HitContext.Attribute == EARDamageAttribute::Void)
	{
		return;
	}

	UARStatsComponent* Stats = GetStatsComponent();
	if (!Stats)
	{
		return;
	}
	if (PostHitInvulnerabilityHandle.IsValid())
	{
		Stats->RemoveStatModifier(PostHitInvulnerabilityHandle);
	}

	FARStatModifierSpec Spec;
	Spec.StatType = EARStatType::OverallDamageReduction;
	Spec.Operation = EARStatModifierOperation::Flat;
	Spec.Value = 0.0f;
	Spec.Duration = PostHitInvulnerabilityDuration;
	Spec.Source.Category = EARModifierSourceCategory::Other;
	Spec.Source.SourceId = TEXT("System.PlayerPostHitInvulnerability");
	Spec.Source.DisplayName = NSLOCTEXT("ARPlayer", "PostHitInvulnerability", "피격 후 무적");
	Spec.bGuaranteeInvulnerability = true;
	bool bApplied = false;
	PostHitInvulnerabilityHandle = Stats->AddStatModifier(Spec, bApplied);
	if (!bApplied)
	{
		PostHitInvulnerabilityHandle = FARStatModifierHandle();
	}
}

void AARPlayerCharacter::UpdateRoll(float DeltaSeconds)
{
	if (!ActiveRollHandle.IsValid()) return;
	if (!GetActionComponent()->IsActionActive(ActiveRollHandle))
	{
		const FARActionHandle Handle = ActiveRollHandle;
		ClearRollMovement();
		NotifyRollFinished(Handle, true, EARActionCancelReason::Manual);
		return;
	}
	if (IsGameplayInputBlocked() || !GetMovementControlComponent()->CanMoveAtAll())
	{
		FinishRoll(true);
		return;
	}
	const TSharedPtr<FRootMotionSource> Motion = GetCharacterMovement()->GetRootMotionSourceByID(RollRootMotionId);
	if (!Motion.IsValid() || Motion->Status.HasFlag(ERootMotionSourceStatusFlags::Finished)
		|| Motion->Status.HasFlag(ERootMotionSourceStatusFlags::MarkedForRemoval))
	{
		FinishRoll(false);
	}
}

void AARPlayerCharacter::FinishRoll(bool bCancel)
{
	const FARActionHandle Handle = ActiveRollHandle;
	ClearRollMovement();
	if (!Handle.IsValid()) return;
	if (bCancel) GetActionComponent()->CancelAction(Handle, EARActionCancelReason::Manual);
	else GetActionComponent()->EndAction(Handle);
	// Normally dispatched by the action delegate; also handles an already-removed action.
	NotifyRollFinished(Handle, bCancel, EARActionCancelReason::Manual);
}

void AARPlayerCharacter::ClearRollMovement()
{
	if (RollRootMotionId != 0)
	{
		RollCooldownEndsAt = GetWorld() ? UARTimeSubsystem::Now(this, EARTimeGroup::Player) + GetRollCooldownSeconds() : -1.0;
		GetCharacterMovement()->RemoveRootMotionSourceByID(RollRootMotionId);
		RollRootMotionId = 0;
	}
	if (ActiveRollHandle.IsValid()) GetMovementControlComponent()->StopMovementImmediately();
	ActiveRollHandle = FARActionHandle();
}

void AARPlayerCharacter::HandleRollActionEnded(FARActionHandle Handle)
{
	if (Handle == ActiveRollHandle) ClearRollMovement();
	NotifyRollFinished(Handle, false, EARActionCancelReason::None);
}

void AARPlayerCharacter::HandleRollActionCancelled(FARActionHandle Handle, EARActionCancelReason Reason)
{
	if (Handle == ActiveRollHandle) ClearRollMovement();
	NotifyRollFinished(Handle, true, Reason);
}

void AARPlayerCharacter::NotifyRollFinished(FARActionHandle Handle, bool bCancelled, EARActionCancelReason Reason)
{
	// Clear before invoking Blueprint: callbacks can reenter, start another roll or destroy us.
	if (AnnouncedRollHandles.RemoveSingle(Handle) == 0) return;
	if (bRollEndingPlay || !IsValid(this) || IsActorBeingDestroyed()) return;
	if (bCancelled) ReceiveRollCancelled(Handle, Reason);
	else ReceiveRollEnded(Handle);
}
