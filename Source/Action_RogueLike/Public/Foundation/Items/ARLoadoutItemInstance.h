#pragma once

#include "CoreMinimal.h"
#include "Foundation/Items/ARItemInstance.h"
#include "Foundation/Items/ARItemTypes.h"
#include "Foundation/Combat/ARStaggerTypes.h"
#include "Foundation/Status/ARStatusEffectTypes.h"
#include "TimerManager.h"
#include "ARLoadoutItemInstance.generated.h"

class AARPlayerCharacter;
class UARItemDefinition;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FARItemUIStateChangedSignature, FGuid, ItemInstanceId, const FARItemUIState&, State, bool, bRemoved);

/** Concrete base is valid for data-only weapons/relics that only use Definition stat modifiers. */
UCLASS(Blueprintable, BlueprintType)
class ACTION_ROGUELIKE_API UARLoadoutItemInstance : public UARItemInstance
{
	GENERATED_BODY()

public:
	virtual UWorld* GetWorld() const override;

	void InitializeInstance(AARPlayerCharacter* InOwner, const UARItemDefinition* InDefinition);
	bool RegisterItem(TArray<FARStatModifierHandle>* OutRecoveryModifiers = nullptr);
	friend class UARLoadoutComponent;
	void UnregisterItem(EARItemRemovalReason Reason);

	/** Once per player and DA, before On Item Registered. Cleared only by the explicit history reset.
	 * Existing registration callbacks keep their timing; registered skills are not yet available here. */
	UFUNCTION(BlueprintImplementableEvent, Category="AR|Item", meta=(DisplayName="On Item First Acquired"))
	void ReceiveItemFirstAcquired();

	// 0.10.0.7 5부: C++ 유물 동작(ARRelicBehaviorsB)용 훅. 같은 이름의 BP 이벤트 바로 앞에 부른다. 기본은 아무 일도 하지 않는다.
	virtual void NativeItemFirstAcquired() {}
	virtual void NativeItemRegistered() {}
	virtual void NativeItemUnregistered(EARItemRemovalReason Reason) {}
	virtual void NativeExecuteItemSkill(FName SkillId, FARActionHandle ActionHandle) {}
	virtual void NativeItemSkillInputReleased(FName SkillId, FARActionHandle ActionHandle) {}
	virtual void NativeItemSkillInputCancelled(FName SkillId, FARActionHandle ActionHandle) {}
	virtual void NativeItemSkillCancelled(FName SkillId, FARActionHandle ActionHandle, EARActionCancelReason Reason) {}

	UFUNCTION(BlueprintImplementableEvent, Category="AR|Item", meta=(DisplayName="On Item Registered"))
	void ReceiveItemRegistered();

	UFUNCTION(BlueprintImplementableEvent, Category="AR|Item", meta=(DisplayName="On Item Unregistered"))
	void ReceiveItemUnregistered(EARItemRemovalReason Reason);

	UFUNCTION(BlueprintNativeEvent, BlueprintPure, Category="AR|Item")
	bool CanExecuteItemSkill(FName SkillId, FGameplayTag& FailureTag) const;

	/** Content Blueprint implements the actual skill after the native input/cost transaction. */
	UFUNCTION(BlueprintImplementableEvent, Category="AR|Item")
	void ExecuteItemSkill(FName SkillId, FARActionHandle ActionHandle);

	/** Completion of the original Input Action, routed only to its still-active, already-executed skill. No new cost/cooldown transaction. */
	UFUNCTION(BlueprintImplementableEvent, Category="AR|Item|Skill", meta=(DisplayName="On Item Skill Input Released"))
	void ReceiveItemSkillInputReleased(FName SkillId, FARActionHandle ActionHandle);

	/** Input cancellation (including input blocking). Native code cancels the still-active action after this notification. */
	UFUNCTION(BlueprintImplementableEvent, Category="AR|Item|Skill", meta=(DisplayName="On Item Skill Input Cancelled"))
	void ReceiveItemSkillInputCancelled(FName SkillId, FARActionHandle ActionHandle);

	/** Only this instance's executed skills are notified, after native action cleanup. Not a normal-end event. */
	UFUNCTION(BlueprintImplementableEvent, Category="AR|Item|Skill", meta=(DisplayName="On Item Skill Cancelled"))
	void ReceiveItemSkillCancelled(FName SkillId, FARActionHandle ActionHandle, EARActionCancelReason Reason);

	/** Restart the local SkillId cooldown with exact seconds (0 readies it), sharing same-player/same-DA copies and drop memory.
	 * No stat/floor recalculation or change to future uses. */
	UFUNCTION(BlueprintCallable, Category="AR|Item|Skill|Cooldown")
	bool SetItemSkillCooldown(FName SkillId, float CooldownSeconds);

	/** Adds DeltaSeconds to this item's running skill cooldown (negative shortens). Total is kept, so the HUD ratio stays smooth.
	 * Ready skills stay ready. Returns false when the skill is not registered by this item. */
	UFUNCTION(BlueprintCallable, Category="AR|Item|Skill|Cooldown")
	bool ModifyItemSkillCooldown(FName SkillId, float DeltaSeconds, float& NewRemaining);

	UFUNCTION(BlueprintCallable, Category="AR|Item")
	FARStatModifierHandle ApplyItemStatModifier(const FARStatModifierSpec& Spec, bool& bSuccess);

	UFUNCTION(BlueprintCallable, Category="AR|Item")
	bool RemoveOwnItemModifier(FARStatModifierHandle Handle);

	UFUNCTION(BlueprintCallable, Category="AR|Item")
	int32 RemoveAllOwnItemModifiers();

	/** Clears on item unregistration (drop, replacement or owner EndPlay), not skill cancellation alone.
	 * Unreal Blueprint timer semantics; same event re-registration replaces only this item's timer. */
	UFUNCTION(BlueprintCallable, Category="AR|Item|Timer", meta=(DisplayName="Set Item Timer by Event", AdvancedDisplay="InitialStartDelay,InitialStartDelayVariance,bMaxOncePerFrame"))
	FTimerHandle SetGroupedItemTimerByEvent(UPARAM(DisplayName="Event") FTimerDynamicDelegate Event, float Time,
		bool bLooping, bool& bSuccess, EARTimeGroup TimeGroup = EARTimeGroup::World,
		float InitialStartDelay = 0.0f, float InitialStartDelayVariance = 0.0f, bool bMaxOncePerFrame = false);

	/** Item-owned guarantees are removed automatically when this runtime instance is unregistered. */
	UFUNCTION(BlueprintCallable, Category="AR|Item|Guarantees")
	FARSuperArmorHandle ApplyItemSuperArmor(const FARSuperArmorSpec& Spec, bool& bSuccess);

	UFUNCTION(BlueprintCallable, Category="AR|Item|Guarantees")
	bool RemoveOwnItemSuperArmor(FARSuperArmorHandle Handle);

	UFUNCTION(BlueprintCallable, Category="AR|Item|Guarantees")
	FARCCImmunityHandle ApplyItemCCImmunity(const FARCCImmunitySpec& Spec, bool& bSuccess);

	UFUNCTION(BlueprintCallable, Category="AR|Item|Guarantees")
	bool RemoveOwnItemCCImmunity(FARCCImmunityHandle Handle);

	UFUNCTION(BlueprintCallable, Category="AR|Item")
	bool SetItemUIState(FGameplayTag StateId, float CurrentValue, float MaximumValue);

	UFUNCTION(BlueprintCallable, Category="AR|Item")
	bool RemoveItemUIState(FGameplayTag StateId);

	UFUNCTION(BlueprintPure, Category="AR|Item") AARPlayerCharacter* GetItemOwner() const { return ItemOwner.Get(); }
	UFUNCTION(BlueprintPure, Category="AR|Item") const UARItemDefinition* GetItemDefinition() const { return Definition; }
	UFUNCTION(BlueprintPure, Category="AR|Item") FGuid GetInstanceId() const { return InstanceId; }
	UFUNCTION(BlueprintPure, Category="AR|Item") bool IsRegistered() const { return bRegistered; }
	UFUNCTION(BlueprintPure, Category="AR|Item") TArray<FARItemUIState> GetItemUIStates() const;

	UPROPERTY(BlueprintAssignable, Category="AR|Item") FARItemUIStateChangedSignature OnItemUIStateChanged;

private:
	FARSourceInfo MakeOwnedSource(const FARSourceInfo& RequestedSource) const;

	UPROPERTY(Transient) TWeakObjectPtr<AARPlayerCharacter> ItemOwner;
	UPROPERTY(Transient) TObjectPtr<const UARItemDefinition> Definition = nullptr;
	UPROPERTY(Transient) FGuid InstanceId;
	UPROPERTY(Transient) TArray<FARStatModifierHandle> OwnModifierHandles;
	UPROPERTY(Transient) TArray<FARSuperArmorHandle> OwnSuperArmorHandles;
	UPROPERTY(Transient) TArray<FARCCImmunityHandle> OwnCCImmunityHandles;
	UPROPERTY(Transient) TMap<FGameplayTag, FARItemUIState> UIStates;
	bool bRegistered = false;
	bool bUnregistering = false;
	TArray<FTimerHandle> OwnTimerHandles;
};
