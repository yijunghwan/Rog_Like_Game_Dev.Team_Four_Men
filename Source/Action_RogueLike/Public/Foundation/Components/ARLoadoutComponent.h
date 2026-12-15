#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Foundation/Items/ARItemTypes.h"
#include "ARLoadoutComponent.generated.h"

class AARPlayerCharacter;
class UARActionComponent;
class UARManaComponent;
class UARStaminaComponent;
class UARStatsComponent;
class UARItemDefinition;
class UARLoadoutItemInstance;
class AARLoadoutItemPickup;

USTRUCT()
struct FARRegisteredSkillRecord
{
	GENERATED_BODY()

	UPROPERTY() FARRegisteredSkillHandle Handle;
	UPROPERTY() TObjectPtr<UARLoadoutItemInstance> Instance = nullptr;
	UPROPERTY() FARSkillDefinition Definition;
	UPROPERTY() double CooldownEndsAt = 0.0;
	UPROPERTY() float CooldownTotal = 0.0f;
};

struct FARPendingAcquisition
{
	TWeakObjectPtr<const UARItemDefinition> Definition;
	int32 Revision = 0;
};

struct FARPendingEvolution
{
	int32 Revision = 0;
	FGuid WeaponInstanceId;
	TArray<FSoftObjectPath> CandidatePaths;
};

struct FARActiveSkillGroupRecord
{
	TArray<FARActionHandle> ActionHandles;
	bool bInputEnded = false;
};

/** Weak routing record; lifetime ownership remains with the loadout, not the notification map. */
struct FARActiveItemSkillExecution
{
	TWeakObjectPtr<UARLoadoutItemInstance> Instance;
	FName SkillId = NAME_None;
};

// Value-only keys: remembering an item must not retain its runtime UObject or load its DA.
struct FARRememberedSkillKey
{
	FSoftObjectPath Definition;
	FName SkillId;
	bool operator==(const FARRememberedSkillKey& Other) const
	{ return Definition == Other.Definition && SkillId == Other.SkillId; }
	friend uint32 GetTypeHash(const FARRememberedSkillKey& Key)
	{ return HashCombine(GetTypeHash(Key.Definition), GetTypeHash(Key.SkillId)); }
};

struct FARRememberedSkillCooldown
{
	double EndsAt = 0.0;
	float Total = 0.0f;
	EARTimeGroup TimeGroup = EARTimeGroup::World;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARLoadoutChangedSignature, int32, Revision);
/** 유물 재설계 v6 훅(2026-11-29, 사용자 허락): 스킬 비용을 쓰기 전에 고칠 수 있음(아이템, 스킬 이름, 비용). C++ 전용 */
DECLARE_MULTICAST_DELEGATE_ThreeParams(FARModifySkillCostNative, const class UARLoadoutItemInstance*, FName, struct FARResourceCost&);
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FARRegisteredSkillsChangedSignature);
// 0.10.0.7 1-C: 유물 공용 규칙(UARRelicRuleSubsystem)이 듣는 C++ 알림
DECLARE_MULTICAST_DELEGATE_TwoParams(FARItemUnregisteredNative, const class UARLoadoutItemInstance*, EARItemRemovalReason);
DECLARE_MULTICAST_DELEGATE_OneParam(FARItemRegisteredNative, const class UARLoadoutItemInstance*);
DECLARE_MULTICAST_DELEGATE_ThreeParams(FARCanExecuteSkillNative, const class UARLoadoutItemInstance*, const struct FARSkillDefinition&, bool& /*bBlock*/);
DECLARE_MULTICAST_DELEGATE_TwoParams(FARSkillCommittedNative, class UARLoadoutItemInstance*, const struct FARSkillDefinition&);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FARLoadoutItemUIStateChangedSignature, FGuid, ItemInstanceId, const FARItemUIState&, State, bool, bRemoved);

UCLASS(ClassGroup=(ARFoundation), meta=(BlueprintSpawnableComponent))
class ACTION_ROGUELIKE_API UARLoadoutComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UARLoadoutComponent();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	FARLoadoutAcquisitionResult BeginLoadoutAcquisition(const UARItemDefinition* Definition);

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	UARLoadoutItemInstance* CommitLoadoutAcquisition(FARAcquisitionToken Token, FARRequestStatus& Status);
	/** Outer transactions deliver the returned recovery only after their own commit. */
	UARLoadoutItemInstance* CommitLoadoutAcquisitionDeferred(FARAcquisitionToken Token, FARRequestStatus& Status,
		float& OutMaxHealthRecovery);
	void CompleteItemAcquisitionRecovery(const UARLoadoutItemInstance* Instance, float Amount);

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	bool CancelLoadoutAcquisition(FARAcquisitionToken Token);

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	bool CancelWeaponEvolution(FAREvolutionToken Token);

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	void CancelAllPendingRequests();

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	bool DiscardLoadoutItem(FGuid InstanceId, FARLoadoutDropRequest& DropRequest, FARRequestStatus& Status);

	/** Removes an owned relic and its effects without ever spawning a world pickup. */
	UFUNCTION(BlueprintCallable, Category="유물|제거", meta=(DisplayName="소유 유물 파괴", ToolTip="실제 소유 인스턴스와 대상 종류를 검사합니다. 무기는 허용하지 않으며 기존 월드 드롭 노드는 변경하지 않습니다."))
	bool DestroyOwnedRelic(UPARAM(DisplayName="유물 인스턴스") FGuid InstanceId,
		UPARAM(DisplayName="대상 종류") EARLoadoutItemKind ExpectedKind, UPARAM(DisplayName="처리 결과") FARRequestStatus& Status);

	/** 0.10.0.7 S01: 사유를 지정해 파괴한다. 버리기(상점·성소·범용 제거 화면) = Discarded, 자체 파괴 = Destroyed, 조건 변환 = Transformed. */
	bool DestroyOwnedRelicWithReason(FGuid InstanceId, EARLoadoutItemKind ExpectedKind, EARItemRemovalReason Reason, FARRequestStatus& Status);
	/** 0.10.0.7 S09: 보상 절차 없이 유물을 바로 준다. 패시브 유물칸 상한을 무시한다(조건부 지급). 액티브 칸이 가득이면 실패. */
	UARLoadoutItemInstance* GrantRelicIgnoringCapacity(const UARItemDefinition* Definition, FARRequestStatus& Status);
	FARItemUnregisteredNative OnItemUnregisteredNative;
	FARItemRegisteredNative OnItemRegisteredNative;
	FARCanExecuteSkillNative OnCanExecuteSkillNative;
	FARSkillCommittedNative OnSkillCommittedNative;

	UFUNCTION(BlueprintPure, Category="유물|보유 한도", meta=(DisplayName="현재 패시브 유물 수 조회"))
	int32 GetPassiveRelicCount() const { return PassiveRelics.Num(); }

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	FARRequestStatus HandleSkillInput(FGameplayTag InputTag, FARSkillGroupHandle& GroupHandle);

	/** One-based active relic slot and one-based skill number. Direct-tag skills are not routed here. */
	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	FARRequestStatus HandleActiveRelicSlotInput(int32 ActiveRelicSlot, int32 SkillIndex, FARSkillGroupHandle& GroupHandle);

	/** Notify an already-accepted input group, not candidates newly matching its tag/slot. Returns notified execution count. */
	UFUNCTION(BlueprintCallable, Category="AR|Loadout|Input")
	int32 ReleaseSkillInput(FARSkillGroupHandle GroupHandle);

	/** Notify input cancellation, then cancel surviving actions. Duplicate/stale groups do nothing. */
	UFUNCTION(BlueprintCallable, Category="AR|Loadout|Input")
	int32 CancelSkillInput(FARSkillGroupHandle GroupHandle);

	UFUNCTION(BlueprintPure, Category="AR|Loadout")
	TArray<FARRegisteredSkillUIData> GetRegisteredSkillUIData() const;

	UFUNCTION(BlueprintPure, Category="AR|Loadout")
	bool GetSkillCooldownState(FARRegisteredSkillHandle Handle, bool& bReady, float& Remaining, float& Total, float& Ratio) const;

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	bool ResetSkillCooldown(FARRegisteredSkillHandle Handle);

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	bool ModifySkillCooldown(FARRegisteredSkillHandle Handle, float DeltaSeconds, float& NewRemaining);

	/** Per-player DA history, not possession, appearance history or a disk save. */
	UFUNCTION(BlueprintPure, Category="AR|Loadout|Memory")
	bool HasAcquiredItemDefinition(const UARItemDefinition* Definition) const;

	/** Works while the item is dropped. No stored cooldown is a ready, valid skill. */
	UFUNCTION(BlueprintPure, Category="AR|Loadout|Memory")
	bool GetRememberedItemSkillCooldown(const UARItemDefinition* Definition, FName SkillId,
		bool& bReady, float& Remaining, float& Total) const;

	/** Clears only this player's history/cache. Active cooldowns, inventory and effects are unchanged.
	 * Subsequent cooldown mutations can create new records. Never reruns acquisition events immediately. */
	UFUNCTION(BlueprintCallable, Category="AR|Loadout|Memory")
	bool ClearItemAcquisitionAndCooldownRecords(int32& ClearedDefinitions, int32& ClearedCooldowns);

	/** Native backing for the item node. Instance identity and local SkillId must both match. */
	bool SetItemSkillCooldown(const UARLoadoutItemInstance* Instance, FName SkillId, float CooldownSeconds);
	bool ModifyItemSkillCooldown(const UARLoadoutItemInstance* Instance, FName SkillId, float DeltaSeconds, float& NewRemaining);

	UFUNCTION(BlueprintPure, Category="AR|Loadout")
	TArray<FARLoadoutItemSnapshot> GetLoadoutInventory() const;

	UFUNCTION(BlueprintPure, Category="AR|Loadout|UI")
	bool GetLoadoutItemDisplayData(FGuid InstanceId, FARLoadoutItemDisplayData& DisplayData) const;
	/** 0.10.0.7 5부 후속: 보상 카드 등 정의만 있을 때도 인벤토리와 같은 제공 스탯 글을 만든다 */
	static FARProvidedStatDisplayData MakeProvidedStatDisplay(const FARStatModifierSpec& Spec);

	UFUNCTION(BlueprintPure, Category="AR|Loadout|UI")
	bool GetLoadoutDefinitionDisplayData(const UARItemDefinition* Definition, FARLoadoutItemDisplayData& DisplayData) const;

	UFUNCTION(BlueprintPure, Category="AR|Loadout")
	UARLoadoutItemInstance* GetEquippedWeapon() const { return EquippedWeapon; }

	UFUNCTION(BlueprintPure, Category="AR|Loadout")
	const TArray<UARLoadoutItemInstance*>& GetActiveRelics() const { return ActiveRelics; }

	UFUNCTION(BlueprintPure, Category="AR|Loadout")
	const TArray<UARLoadoutItemInstance*>& GetPassiveRelics() const { return PassiveRelics; }

	/** 1.0.1.1.5: 액티브 유물 E·R 자리를 맞바꾼다. 유물을 빼고 다시 넣지 않는다 — 등록·획득 효과·스택·소환물·쿨타임이 그대로다.
	 * 하나뿐이면 빈 칸으로 옮긴다(E↔R). 액티브 유물이 없으면 false. */
	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	bool SwapActiveRelicSlots();

	/** 1.0.1.1.5: 칸 번호(1 = E, 2 = R)에 든 액티브 유물. 빈 칸이면 nullptr. 입력·HUD·인벤토리는 모두 이것으로 칸을 찾는다 */
	UFUNCTION(BlueprintPure, Category="AR|Loadout")
	UARLoadoutItemInstance* GetActiveRelicInSlot(int32 Slot) const;

	/** 1.0.1.1.5: 액티브 유물이 든 칸 번호(1 = E, 2 = R). 장착한 액티브 유물이 아니면 0 */
	int32 GetActiveRelicSlotOf(const UARLoadoutItemInstance* Instance) const;

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	FARWeaponEvolutionResult RequestWeaponEvolution();

	/** Read-only: unlike RequestWeaponEvolution, a single candidate is never automatically equipped. */
	UFUNCTION(BlueprintPure, Category="무기|진화", meta=(DisplayName="무기 진화 미리보기 조회", ToolTip="유효 후보를 조회만 합니다. 무기 교체나 진화 예약을 실행하지 않습니다."))
	FARWeaponEvolutionResult GetWeaponEvolutionPreview() const;

	UFUNCTION(BlueprintCallable, Category="AR|Loadout")
	UARLoadoutItemInstance* CommitWeaponEvolution(FAREvolutionToken Token, const UARItemDefinition* Candidate, FARRequestStatus& Status);

	UPROPERTY(BlueprintAssignable, Category="AR|Loadout") FARLoadoutChangedSignature OnLoadoutChanged;
	/** 유물 재설계 v6 훅(2026-11-29, 사용자 허락) */
	FARModifySkillCostNative OnModifySkillCost;
	UPROPERTY(BlueprintAssignable, Category="AR|Loadout") FARRegisteredSkillsChangedSignature OnRegisteredSkillsChanged;
	UPROPERTY(BlueprintAssignable, Category="AR|Loadout") FARLoadoutItemUIStateChangedSignature OnItemUIStateChanged;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="AR|Loadout", meta=(ClampMin="1")) int32 MaxActiveRelics = 2;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="AR|Loadout|Drop") TSubclassOf<AARLoadoutItemPickup> DroppedItemPickupClass;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="AR|Loadout|Drop", meta=(ClampMin="0.0")) float DropForwardDistance = 96.0f;

private:
	friend class UARLoadoutItemInstance;
	bool RecordFirstItemAcquisition(const UARItemDefinition* Definition);
	void PruneRememberedCooldowns() const;
	void RememberAndShareCooldown(const FARRegisteredSkillRecord& Skill);
	bool ValidateDefinition(const UARItemDefinition* Definition, FARRequestStatus& Status) const;
	bool CheckRelicCapacity(const UARItemDefinition* Definition, FARRequestStatus& Status) const;
	bool ValidateEvolutionCandidate(const UARItemDefinition* Current, const UARItemDefinition* Candidate, FARRequestStatus& Status) const;
	UARLoadoutItemInstance* CreateAndRegisterInstance(const UARItemDefinition* Definition, FARRequestStatus& Status,
		TArray<FARStatModifierHandle>& OutRecoveryModifiers);
	void UnregisterAndReleaseInstance(UARLoadoutItemInstance* Instance, EARItemRemovalReason Reason);
	void RegisterSkills(UARLoadoutItemInstance* Instance);
	void UnregisterSkills(UARLoadoutItemInstance* Instance);
	FARRequestStatus ExecuteSkillCandidates(TArray<FARRegisteredSkillRecord*>& Candidates, FARSkillGroupHandle& GroupHandle);
	FARRegisteredSkillRecord* FindSkill(FARRegisteredSkillHandle Handle);
	const FARRegisteredSkillRecord* FindSkill(FARRegisteredSkillHandle Handle) const;
	const UARLoadoutItemInstance* FindItemInstance(FGuid InstanceId) const;
	FARLoadoutItemSnapshot MakeSnapshot(const UARLoadoutItemInstance* Instance) const;
	void NotifyLoadoutChanged();
	double GetNow(EARTimeGroup TimeGroup = EARTimeGroup::World) const;

	UFUNCTION() void HandleItemUIStateChanged(FGuid ItemInstanceId, const FARItemUIState& State, bool bRemoved);
	UFUNCTION() void HandleActionEnded(FARActionHandle Handle);
	UFUNCTION() void HandleActionCancelled(FARActionHandle Handle, EARActionCancelReason Reason);
	void RemoveActionFromSkillGroups(FARActionHandle Handle);
	int32 NotifySkillInputEnded(FARSkillGroupHandle GroupHandle, bool bCancelled);

	UPROPERTY(Transient) TObjectPtr<AARPlayerCharacter> PlayerOwner;
	UPROPERTY(Transient) TObjectPtr<UARStatsComponent> StatsComponent;
	UPROPERTY(Transient) TObjectPtr<UARActionComponent> ActionComponent;
	UPROPERTY(Transient) TObjectPtr<UARManaComponent> ManaComponent;
	UPROPERTY(Transient) TObjectPtr<UARStaminaComponent> StaminaComponent;
	UPROPERTY(Transient) TObjectPtr<UARLoadoutItemInstance> EquippedWeapon;
	UPROPERTY(Transient) TArray<TObjectPtr<UARLoadoutItemInstance>> ActiveRelics;
	UPROPERTY(Transient) TArray<TObjectPtr<UARLoadoutItemInstance>> PassiveRelics;
	/** 1.0.1.1.5: 액티브 유물이 하나뿐이고 그 유물을 R 칸으로 옮겼으면 그 인스턴스. ActiveRelics 배열은 빈칸 없이 둔다 */
	TWeakObjectPtr<UARLoadoutItemInstance> LoneActiveRelicInSecondSlot;
	UPROPERTY(Transient) TArray<FARRegisteredSkillRecord> RegisteredSkills;
	TMap<FGuid, FARPendingAcquisition> PendingAcquisitions;
	TMap<FGuid, FARPendingEvolution> PendingEvolutions;
	TMap<FGuid, FARActiveSkillGroupRecord> ActiveSkillGroups;
	TMap<FARActionHandle, FARActiveItemSkillExecution> ActiveItemSkillExecutions;
	bool bDispatchingSkillExecution = false;
	bool bEndingPlay = false;
	bool bRegisteringItem = false;
	bool bRemovingOwnedRelic = false;
	bool bIgnorePassiveCapacity = false;
	TSet<FSoftObjectPath> AcquiredDefinitions;
	mutable TMap<FARRememberedSkillKey, FARRememberedSkillCooldown> RememberedCooldowns;
	int32 LoadoutRevision = 0;
};
