#pragma once

#include "CoreMinimal.h"
#include "GameplayTagContainer.h"
#include "Foundation/Characters/ARBaseCharacter.h"
#include "ARPlayerCharacter.generated.h"

class UARCameraFollowComponent;
class UARBodyCenterComponent;
class UARManaComponent;
class UARStaminaComponent;
class UARLoadoutComponent;
class UARConsumableComponent;
class UARInteractionComponent;
class UARUIManagerComponent;
class UARAcquisitionComponent;
class UARRunUIComponent;
class UCameraComponent;
class UInputAction;
class USceneComponent;
struct FInputActionValue;
class AARPlayerCharacter;

UENUM(BlueprintType)
enum class EARRollDirectionMode : uint8
{
	MovementOrMouse,
	MouseOnly
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARSkillInputBinding
{
	GENERATED_BODY()

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Input") TObjectPtr<UInputAction> InputAction = nullptr;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Input") FGameplayTag InputTag;
};

/** Map an Input Action to a one-based equipped active-relic slot and that relic's local skill number. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARActiveRelicSlotInputBinding
{
	GENERATED_BODY()

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Input") TObjectPtr<UInputAction> InputAction = nullptr;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Input", meta=(ClampMin="1")) int32 ActiveRelicSlot = 1;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Input", meta=(ClampMin="1")) int32 SkillIndex = 1;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARAimWorldLocationChangedSignature, AARPlayerCharacter*, Player, FVector, WorldLocation);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARPassiveRelicCapacityChangedSignature, int32, Maximum);
/** 0.10.0.7 5부 N206: 구르기 입력을 가로챈다(참을 돌려주면 구르지 않는다). C++ 전용 */
DECLARE_DELEGATE_RetVal(bool, FARRollInputOverride);

UCLASS(Blueprintable)
class ACTION_ROGUELIKE_API AARPlayerCharacter : public AARBaseCharacter
{
	GENERATED_BODY()

public:
	AARPlayerCharacter();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

	/** Compatibility accessors. The authoritative value is now the normal capacity stat. */
	UFUNCTION(BlueprintPure, Category="유물|보유 한도", meta=(DisplayName="최대 패시브 유물 수 조회"))
	int32 GetMaxPassiveRelicCount() const;
	UFUNCTION(BlueprintCallable, Category="유물|보유 한도", meta=(DisplayName="최대 패시브 유물 수 설정", DeprecatedFunction, DeprecationMessage="기본값은 Stats Component에서, 증감은 Apply Stat Modifier의 최대 패시브 유물 수 항목으로 설정하세요."))
	bool SetMaxPassiveRelicCount(UPARAM(DisplayName="최대 보유 수") int32 NewMaximum);
	UPROPERTY(BlueprintAssignable, Category="유물|보유 한도", meta=(DisplayName="패시브 유물 한도 변경"))
	FARPassiveRelicCapacityChangedSignature OnPassiveRelicCapacityChanged;
	UFUNCTION() void HandlePassiveCapacityStatChanged(AActor* Target, EARStatType StatType, float OldValue, float NewValue);

	UFUNCTION(BlueprintCallable, Category="AR|Roll") bool TryStartRoll(bool bForceMouseDirection = false);
	/** 0.10.0.7 5부 N206 되받이 칼: 켜져 있는 동안 구르기 키가 패링이 된다(사용자 Q36). 구르기 입력(키·마우스)만 가로챈다 */
	FARRollInputOverride RollInputOverride;
	UFUNCTION(BlueprintPure, Category="AR|Roll") float GetRollCooldownRemaining() const;
	/** Preview of the next accepted roll. Invalid/nonpositive speed or distance returns zero. */
	UFUNCTION(BlueprintPure, Category="AR|Roll") float GetCalculatedRollDuration() const;
	/** Final RollCooldown stat (ms) in Player seconds; counted from the moment a roll ends or is cancelled. */
	UFUNCTION(BlueprintPure, Category="AR|Roll") float GetRollCooldownSeconds() const;
	/** Uses the actual root-motion clock, not a second Blueprint timer. Zero when inactive. */
	UFUNCTION(BlueprintPure, Category="AR|Roll") float GetActiveRollProgress() const;
	UFUNCTION(BlueprintPure, Category="AR|Roll") bool IsRolling() const;
	/** Opt-in preserves existing pawns' RollDuration. Stats are snapshotted at acceptance. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Roll") bool bUseRollSpeedStat = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="AR|Roll") EARRollDirectionMode RollDirectionMode = EARRollDirectionMode::MovementOrMouse;

	UFUNCTION(BlueprintCallable, Category="AR|Player") void SetGameplayInputBlocked(bool bBlocked);
	UFUNCTION(BlueprintPure, Category="AR|Player") bool IsGameplayInputBlocked() const;
	bool IsGameplayInputManuallyBlocked() const { return bGameplayInputBlocked; }
	UFUNCTION(BlueprintPure, Category="AR|Player") UARStaminaComponent* GetStaminaComponent() const { return StaminaComponent; }
	UFUNCTION(BlueprintPure, Category="AR|Player") UARManaComponent* GetManaComponent() const { return ManaComponent; }
	UFUNCTION(BlueprintPure, Category="AR|Player") UARLoadoutComponent* GetLoadoutComponent() const { return LoadoutComponent; }
	UFUNCTION(BlueprintPure, Category="AR|Player") UARConsumableComponent* GetConsumableComponent() const { return ConsumableComponent; }
	UFUNCTION(BlueprintPure, Category="AR|Player") UARInteractionComponent* GetInteractionComponent() const { return InteractionComponent; }
	UFUNCTION(BlueprintPure, Category="AR|Player") UARUIManagerComponent* GetUIManagerComponent() const { return UIManagerComponent; }
	UFUNCTION(BlueprintPure, Category="획득", meta=(DisplayName="획득·거래 컴포넌트 조회")) UARAcquisitionComponent* GetAcquisitionComponent() const { return AcquisitionComponent; }
	UFUNCTION(BlueprintPure, Category="AR|Player") UCameraComponent* GetTopDownCamera() const { return TopDownCamera; }
	/** 보이는 몸 가운데 부품. 액터 원점은 발 쪽 판정 중심이다(0.10.0.1). */
	UFUNCTION(BlueprintPure, Category="AR|Player", meta=(DisplayName="몸 중심 부품 조회")) UARBodyCenterComponent* GetBodyCenterComponent() const { return BodyCenter; }
	UFUNCTION(BlueprintPure, Category="AR|Player|Aim") FVector GetAimWorldLocation() const { return AimWorldLocation; }
	UFUNCTION(BlueprintPure, Category="AR|Player|Aim") bool HasAimWorldLocation() const { return bHasAimWorldLocation; }
	UFUNCTION(BlueprintCallable, Category="AR|Player|Aim") bool SetAimWorldLocation(FVector WorldLocation);
	UFUNCTION(BlueprintCallable, Category="AR|Player|Aim") void ClearAimWorldLocation();
	UFUNCTION(BlueprintPure, Category="AR|Player|Damage") float GetPostHitInvulnerabilityDuration() const { return PostHitInvulnerabilityDuration; }

	UPROPERTY(BlueprintAssignable, Category="AR|Player|Aim") FARAimWorldLocationChangedSignature OnAimWorldLocationChanged;

protected:
	/** Accepted roll only. Direction is the normalized world XY direction actually used;
	 * Duration is Player seconds and Distance is requested uu, both snapshotted at start.
	 * A wall can shorten actual travel. The event does not grant evasion or start another action. */
	UFUNCTION(BlueprintImplementableEvent, Category="AR|Roll|Events", meta=(DisplayName="On Roll Started"))
	void ReceiveRollStarted(FVector Direction, float Duration, float Distance, FARActionHandle ActionHandle);
	/** Once after normal action/movement cleanup, only for a roll whose start was announced. */
	UFUNCTION(BlueprintImplementableEvent, Category="AR|Roll|Events", meta=(DisplayName="On Roll Ended"))
	void ReceiveRollEnded(FARActionHandle ActionHandle);
	/** Mutually exclusive with On Roll Ended. No visual callbacks during owner EndPlay. */
	UFUNCTION(BlueprintImplementableEvent, Category="AR|Roll|Events", meta=(DisplayName="On Roll Cancelled"))
	void ReceiveRollCancelled(FARActionHandle ActionHandle, EARActionCancelReason Reason);

	void HandleMove(const FInputActionValue& Value);
	void HandleMoveReleased(const FInputActionValue& Value);
	void HandleRollPressed(const FInputActionValue& Value);
	void HandleMouseRollPressed(const FInputActionValue& Value);
	UFUNCTION() void HandleRollActionEnded(FARActionHandle Handle);
	UFUNCTION() void HandleRollActionCancelled(FARActionHandle Handle, EARActionCancelReason Reason);
	void ClearRollMovement();
	void NotifyRollFinished(FARActionHandle Handle, bool bCancelled, EARActionCancelReason Reason);
	void HandleSkillPressed(const FInputActionValue& Value, FGameplayTag InputTag, const UInputAction* InputAction);
	void HandleActiveRelicSlotPressed(const FInputActionValue& Value, int32 ActiveRelicSlot, int32 SkillIndex, const UInputAction* InputAction);
	void HandleSkillInputReleased(const FInputActionValue& Value, const UInputAction* InputAction);
	void HandleSkillInputCancelled(const FInputActionValue& Value, const UInputAction* InputAction);
	void FinishPressedSkillInput(const UInputAction* InputAction, bool bCancelled);
	void CancelPressedSkillInputs();
	void HandleInteractPressed(const FInputActionValue& Value);
	void HandleConsumablePressed(const FInputActionValue& Value, int32 SlotIndex);
	void HandleInventoryPressed(const FInputActionValue& Value);
	void HandleUIBackPressed(const FInputActionValue& Value);
	void UpdateAimFromCursor();
	void UpdateRoll(float DeltaSeconds);
	void FinishRoll(bool bCancel);
	void HandlePlayerDamageApplied(AActor* Target, const FARCombatDamageResult& Result);

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="AR|Input") TObjectPtr<UInputAction> MoveAction;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="AR|Input") TObjectPtr<UInputAction> RollAction;
	/** Assign IA_Roll_v2 to always dash toward the cursor. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="AR|Input") TObjectPtr<UInputAction> MouseRollAction;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="AR|Input") TObjectPtr<UInputAction> InteractAction;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="AR|Input") TArray<FARSkillInputBinding> SkillInputBindings;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="AR|Input") TArray<FARActiveRelicSlotInputBinding> ActiveRelicSlotInputBindings;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="AR|Input") TArray<TObjectPtr<UInputAction>> ConsumableSlotActions;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="AR|Input") TObjectPtr<UInputAction> InventoryAction;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="AR|Input") TObjectPtr<UInputAction> UIBackAction;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="AR|Roll", meta=(ClampMin="0.01")) float RollDuration = 0.20f;
	/** Direct, non-Void damage grants this much normal invulnerability. Zero disables it. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="AR|Damage", meta=(ClampMin="0.0")) float PostHitInvulnerabilityDuration = 0.0f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components") TObjectPtr<UARStaminaComponent> StaminaComponent;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components") TObjectPtr<UARManaComponent> ManaComponent;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components") TObjectPtr<UARLoadoutComponent> LoadoutComponent;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components") TObjectPtr<UARConsumableComponent> ConsumableComponent;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components") TObjectPtr<UARInteractionComponent> InteractionComponent;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components") TObjectPtr<UARUIManagerComponent> UIManagerComponent;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="획득", meta=(DisplayName="획득·거래 처리")) TObjectPtr<UARAcquisitionComponent> AcquisitionComponent;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="런 UI", meta=(DisplayName="런 UI 연결")) TObjectPtr<UARRunUIComponent> RunUIComponent;
	/** 몸 중심(0.10.0.1). 루트(발 쪽 판정)에 붙고 몸 그림(Sprite0)이 이 부품에 붙는다. 상대 위치는 BP에서 정한다(C++ 기본 0). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components", meta=(DisplayName="몸 중심")) TObjectPtr<UARBodyCenterComponent> BodyCenter;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components") TObjectPtr<USceneComponent> CameraAnchor;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components") TObjectPtr<UCameraComponent> TopDownCamera;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="AR|Components") TObjectPtr<UARCameraFollowComponent> CameraFollowComponent;

private:
	friend class FARPlayerPostHitInvulnerabilityTest;
	friend class FARPlayerDashDirectionsTest;
	friend class FARPlayerDashMovementTest;
	friend class FARPlayerDashCooldownTest;
	friend class FARPlayerSkillInputPhasesTest;
	friend class FARPlayerRollAnimationEventsTest;
	friend class FARPlayerRollSpeedTest;
	// Input Action identity -> accepted groups for that press. Release never re-resolves a tag or equipped slot.
	TMap<const UInputAction*, TArray<FARSkillGroupHandle>> PressedSkillInputs;
	FVector2D CurrentMoveInput = FVector2D::ZeroVector;
	uint16 RollRootMotionId = 0;
	double RollCooldownEndsAt = -1.0;
	FVector RollDirection = FVector::ZeroVector;
	FARActionHandle ActiveRollHandle;
	// Separate from movement ownership: FinishRoll clears movement before action callbacks.
	// A generic action callback may start a new roll before the old roll's delegate runs.
	TArray<FARActionHandle> AnnouncedRollHandles;
	bool bStartingRoll = false;
	bool bRollEndingPlay = false;
	FARStatModifierHandle PostHitInvulnerabilityHandle;
	FDelegateHandle PostHitDamageDelegateHandle;
	FVector AimWorldLocation = FVector::ZeroVector;
	bool bHasAimWorldLocation = false;
	bool bGameplayInputBlocked = false;
};
