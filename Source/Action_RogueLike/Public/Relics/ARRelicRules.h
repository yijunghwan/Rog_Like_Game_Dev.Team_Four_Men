#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Blueprint/UserWidget.h"
#include "Foundation/Items/ARItemTypes.h"
#include "Relics/ARRelicRuleTypes.h"
#include "ARRelicRules.generated.h"

class AARPlayerCharacter;
class UARLoadoutComponent;
class UARLoadoutItemInstance;
class UARItemDefinition;
class UARStatsComponent;
class UARHealthComponent;
class UARRelicCombatHub;
class UARMapRuntimeComponent;
class UARRelicRemovalScreen;
class UTextBlock;
class UVerticalBox;
class UButton;
struct FARCombatDamageRequest;
struct FARCombatDamageResult;
struct FARRelicHitInfo;
struct FARMapContext;
class UARMapRoomDefinition;
class UARMapFloorDefinition;

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FARRelicRuleSimpleSignature);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARRelicRuleBoolSignature, bool, bTookHealthDamage);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARRelicRuleIntSignature, int32, Value);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARRelicRuleRemovedSignature, const UARItemDefinition*, Definition, EARItemRemovalReason, Reason);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARRelicRuleGoldSignature, int32, OldGold, int32, NewGold);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARRelicRuleDistanceSignature, AActor*, Target, float, DistanceCm);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARRelicRuleIgnoredSignature, AActor*, Attacker, float, IgnoredDamage);

/**
 * 0.10.0.7 1-C 유물 공용 규칙(S01~S18). 유물 DA "유물 규칙"·세트 단계 "세트 규칙"·스킬 "S04 액티브 방식" 값을 실행한다.
 * BP는 이벤트를 받거나 조회·지급 노드를 부르기만 한다. 런은 한 레벨에서 진행되므로 상태는 이 월드 서브시스템에 둔다.
 */
UCLASS(meta=(DisplayName="유물 공용 규칙"))
class ACTION_ROGUELIKE_API UARRelicRuleSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	UFUNCTION(BlueprintPure, Category="유물 규칙", meta=(DisplayName="유물 규칙 얻기", WorldContext="WorldContext"))
	static UARRelicRuleSubsystem* Get(const UObject* WorldContext);

	// ---------------------------------------------------------------- 이벤트
	/** S12: 클리어 전 전투방에 들어감(입장 발동 유물은 이것만 쓴다) */
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|전투방", meta=(DisplayName="전투방 입장")) FARRelicRuleSimpleSignature OnCombatRoomEntered;
	/** S12: 그 전투방 클리어. 체력 피해를 받았는지 함께 */
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|전투방", meta=(DisplayName="전투방 클리어")) FARRelicRuleBoolSignature OnCombatRoomCleared;
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|껍질", meta=(DisplayName="껍질 스택 바뀜")) FARRelicRuleIntSignature OnShellStacksChanged;
	/** S01: 유물이 사라짐(사유 포함). "버림"만 쓰려면 사유 = Discarded */
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|제거", meta=(DisplayName="유물 사라짐")) FARRelicRuleRemovedSignature OnRelicRemoved;
	/** S01: 범용 제거 화면이 끝남(실제로 없앤 수) */
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|제거", meta=(DisplayName="제거 화면 끝남")) FARRelicRuleIntSignature OnRemovalScreenFinished;
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|골드", meta=(DisplayName="보유 골드 바뀜")) FARRelicRuleGoldSignature OnGoldChanged;
	/** S16: 거리 조건을 만족한 적중(피해 배율 0인 규칙도 보낸다) */
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|거리", meta=(DisplayName="거리 조건 적중")) FARRelicRuleDistanceSignature OnDistanceHit;
	/** S17: 피격에서 무시된 피해(감소·방어력·보호막·무효 포함 추정) */
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|피격", meta=(DisplayName="피해 무시됨")) FARRelicRuleIgnoredSignature OnDamageIgnored;
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|피격", meta=(DisplayName="피격 무효")) FARRelicRuleSimpleSignature OnHitNullified;
	UPROPERTY(BlueprintAssignable, Category="유물 규칙|즉사", meta=(DisplayName="사망 막음")) FARRelicRuleSimpleSignature OnDeathPrevented;

	// ---------------------------------------------------------------- S12 전투방
	UFUNCTION(BlueprintPure, Category="유물 규칙|전투방", meta=(DisplayName="클리어 전 전투방 안")) bool IsInCombatRoom() const { return bInCombatRoom; }
	UFUNCTION(BlueprintPure, Category="유물 규칙|전투방", meta=(DisplayName="이번 전투방 체력 피해 받음")) bool HasTakenHealthDamageThisRoom() const { return bTookHealthDamage; }
	UFUNCTION(BlueprintPure, Category="유물 규칙|전투방", meta=(DisplayName="전투방 입장 뒤 초")) float GetCombatRoomSeconds() const;
	/** 방마다 1회: 이번 전투방에서 처음이면 참(키는 유물 ID 등). 전투방 밖이면 거짓 */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|전투방", meta=(DisplayName="방마다 1회")) bool TryOncePerRoom(FName Key);
	UFUNCTION(BlueprintPure, Category="유물 규칙|전투방", meta=(DisplayName="현재 층")) int32 GetFloorNumber() const;

	// ---------------------------------------------------------------- S01 제거
	/** 범용 제거 화면을 연다(상점·성소와 같은 "버림" 사유). 버릴 수 없는 유물은 목록에서 빠진다. 열 대상이 없으면 바로 끝남 */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|제거", meta=(DisplayName="범용 유물 제거 화면 열기"))
	bool RequestRelicRemoval(int32 Count = 1, bool bCancellable = false, FText Title = FText(), bool bIncludeActive = true, UARLoadoutItemInstance* Exclude = nullptr);
	UFUNCTION(BlueprintPure, Category="유물 규칙|제거", meta=(DisplayName="제거 화면 열림")) bool IsRemovalScreenOpen() const { return RemovalScreen != nullptr; }
	/** 0.10.0.7 5부: 지금 제거(복제) 화면 후보의 유물 DA 목록(화면 순서) */
	UFUNCTION(BlueprintPure, Category="유물 규칙|제거", meta=(DisplayName="제거 화면 후보")) TArray<UARItemDefinition*> GetRemovalCandidateDefinitions() const;
	/** 화면에서 Index번째 후보를 골라 확정한 것과 같다(자동 시험·BP). 화면이 열려 있지 않으면 false */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|제거", meta=(DisplayName="제거 화면 후보 확정")) bool PickRemovalCandidate(int32 Index);
	/** 확정하지 않고 칸만 고른다(설명창 표시). 화면이 없으면 false */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|제거", meta=(DisplayName="제거 화면 후보 고르기")) bool SelectRemovalCandidate(int32 Index);
	/** 화면의 취소와 같다(취소할 수 있는 화면만) */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|제거", meta=(DisplayName="제거 화면 취소")) void CancelRemovalScreen() { CancelRemoval(); }
	/** 유물 하나를 사유와 함께 없앤다(부서짐 = Destroyed, 변환 = Transformed, 버림 = Discarded) */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|제거", meta=(DisplayName="유물 없애기(사유)", DefaultToSelf="Instance"))
	bool RemoveRelic(UARLoadoutItemInstance* Instance, EARItemRemovalReason Reason);
	UFUNCTION(BlueprintPure, Category="유물 규칙|제거", meta=(DisplayName="버릴 수 있는 유물")) static bool IsRelicDiscardable(const UARItemDefinition* Definition);
	/** 제거 화면 후보(지금 버릴 수 있는 보유 유물) */
	TArray<UARLoadoutItemInstance*> GetDiscardableRelics(bool bIncludeActive) const;
	/** 0.10.0.7 5부 N199 복사: 제거 화면을 "복제" 모드로 연다. 고른 유물을 하나 더 얻고 Source는 부서진다(Q31). */
	bool RequestRelicDuplicate(UARLoadoutItemInstance* Source, FText Title = FText());
	/** 복제할 수 있는 유물: 조건부·N199(복사 자신) 제외. 액티브는 액티브 칸이 남을 때만 */
	TArray<UARLoadoutItemInstance*> GetDuplicableRelics() const;
	/** 지금 화면 목록(제거 모드 = 버릴 수 있는 유물, 복제 모드 = 복제할 수 있는 유물) */
	/** 화면 후보. 제거 모드는 화면을 연 유물 자신(예: N203 악마와의 거래)을 뺀다 */
	TArray<UARLoadoutItemInstance*> GetRemovalCandidates() const;
	bool IsDuplicateMode() const { return Removal.bDuplicate; }

	// ---------------------------------------------------------------- S02 유물칸
	UFUNCTION(BlueprintPure, Category="유물 규칙|유물칸", meta=(DisplayName="빈 패시브 유물칸")) int32 GetEmptyPassiveSlots() const;
	/** 패시브 유물칸을 런 동안 바꾼다(PermanentFlat). 줄어 넘쳐도 강제 제거는 하지 않고 새 획득만 막힌다 */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|유물칸", meta=(DisplayName="패시브 유물칸 바꾸기")) void ChangePassiveSlots(int32 Delta);
	/** S02: 가진 패시브 유물 수 − 패시브 유물칸(0 이상). 0보다 크면 닫을 수 없는 제거 화면이 뜬다. */
	UFUNCTION(BlueprintPure, Category="유물 규칙|유물칸", meta=(DisplayName="넘친 패시브 유물 수")) int32 GetPassiveOverflow() const;

	// ---------------------------------------------------------------- S03 껍질
	UFUNCTION(BlueprintPure, Category="유물 규칙|껍질", meta=(DisplayName="껍질 스택")) int32 GetShellStacks() const { return ShellStacks; }
	UFUNCTION(BlueprintCallable, Category="유물 규칙|껍질", meta=(DisplayName="껍질 스택 더하기")) void AddShellStacks(int32 Amount);

	// ---------------------------------------------------------------- S06 영구 스탯
	/** 런 끝까지 남는 스탯(유물을 버려도 남음, PermanentFlat) */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|스탯", meta=(DisplayName="영구 스탯 얻기")) void GrantPermanentStat(EARStatType StatType, float Value);
	/** 이 유물을 가진 동안만 남는 누적 스탯(N223). 같은 스탯·연산은 더해진다 */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|스탯", meta=(DisplayName="유물 소유 누적 스탯", DefaultToSelf="Instance"))
	void AddRelicOwnedStat(UARLoadoutItemInstance* Instance, EARStatType StatType, EARStatModifierOperation Operation, float Value);
	/** 1.0.3.1: 무작위 능력치 유물(N139 재활용 · N198 · N223)이 이 인스턴스로 지금까지 적립한 능력치(스탯 순)와 발동 횟수. 그런 유물이 아니면 false */
	struct FEarnedLine { EARStatType StatType = EARStatType::AttackPower; EARStatModifierOperation Operation = EARStatModifierOperation::Flat; float Value = 0.f; };
	bool GetEarnedStats(FGuid InstanceId, TArray<FEarnedLine>& OutLines, int32& OutTriggers) const;
	/** DA 무작위 능력치 규칙대로 지금 한 번 굴린다(발동 조건 없이) */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|스탯", meta=(DisplayName="무작위 능력치 굴리기", DefaultToSelf="Instance"))
	void RollRandomStats(UARLoadoutItemInstance* Instance);

	// ---------------------------------------------------------------- S09 조건부 지급
	/** 칸 제한 없이 유물을 바로 준다(조건부 유물) */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|지급", meta=(DisplayName="유물 바로 지급")) UARLoadoutItemInstance* GrantRelicDirect(const UARItemDefinition* Definition);
	UFUNCTION(BlueprintCallable, Category="유물 규칙|지급", meta=(DisplayName="지정 유물 모두 없애기")) int32 RemoveRelicsByDefinition(const TArray<UARItemDefinition*>& Definitions, EARItemRemovalReason Reason);
	UFUNCTION(BlueprintPure, Category="유물 규칙|지급", meta=(DisplayName="유물 보유")) bool OwnsRelic(const UARItemDefinition* Definition) const;

	// ---------------------------------------------------------------- S10 즉사 · 공허
	/** 보호막·사망 방지를 무시하고 즉사 */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|즉사", meta=(DisplayName="플레이어 즉사")) void KillPlayer(FName Reason);
	/** 공허 피해: 방어력·피해 감소·보호막을 무시하는 고정 피해(N201 · N209) */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|즉사", meta=(DisplayName="공허 피해 주기")) float ApplyVoidDamage(AActor* Target, float Amount, FName RelicId);

	// ---------------------------------------------------------------- S13 골드 · S14 티어 보상
	UFUNCTION(BlueprintPure, Category="유물 규칙|골드", meta=(DisplayName="보유 골드")) int32 GetGold() const;
	UFUNCTION(BlueprintCallable, Category="유물 규칙|골드", meta=(DisplayName="골드 바꾸기")) void ChangeGold(int32 Delta);
	/** 플레이어 옆에 그 티어 상자를 놓는다(1 나무 · 2 실버 · 3 골드 · 4 프리즘). 놓은 수 */
	UFUNCTION(BlueprintCallable, Category="유물 규칙|보상", meta=(DisplayName="티어 보상 상자 주기")) int32 SpawnTierRewards(int32 Tier, int32 Count = 1);
	void NotifyMerchantSpend(int32 Gold, const UARItemDefinition* BoughtRelic);
	void NotifyChestOpened(AActor* Chest = nullptr);
	/** 0.10.0.7 5부 N134: 마지막으로 연 상자 종류와 시각(상자 카드로 얻을 때 상자 종류별 골드) */
	TWeakObjectPtr<UClass> LastChestClass;
	double LastChestAt = -1000.0;

	// ---------------------------------------------------------------- S16 거리
	/** 몸 중심 사이 거리(cm)가 범위 안인가. 정밀 세트 넓힘을 더한다 */
	UFUNCTION(BlueprintPure, Category="유물 규칙|거리", meta=(DisplayName="거리 조건 안")) bool IsTargetInDistanceRange(AActor* Target, float MinCm, float MaxCm) const;
	UFUNCTION(BlueprintPure, Category="유물 규칙|거리", meta=(DisplayName="거리 조건 넓힘(cm)")) float GetDistanceWiden() const;

	// ---------------------------------------------------------------- S04 액티브
	UFUNCTION(BlueprintPure, Category="유물 규칙|액티브", meta=(DisplayName="스킬 충전 수", DefaultToSelf="Instance")) int32 GetSkillCharges(const UARLoadoutItemInstance* Instance, FName SkillId) const;
	UFUNCTION(BlueprintPure, Category="유물 규칙|액티브", meta=(DisplayName="스킬 남은 사용 횟수", DefaultToSelf="Instance")) int32 GetSkillUsesLeft(const UARLoadoutItemInstance* Instance, FName SkillId) const;

	// ---------------------------------------------------------------- 세트
	/** 세트 규칙 종류의 합(달성한 단계만). 예: 껍질 세트 입장 껍질 +N, 정밀 넓힘 cm */
	UFUNCTION(BlueprintPure, Category="유물 규칙|세트", meta=(DisplayName="세트 규칙 값 합")) float GetSetRuleTotal(EARRelicSetRuleKind Kind) const;
	UFUNCTION(BlueprintPure, Category="유물 규칙|세트", meta=(DisplayName="세트 개수(다중 태그)")) int32 GetSetCount(FName SetId) const { return SetCounts.FindRef(SetId); }

	// ---------------------------------------------------------------- 시험용(자동 테스트)
	void SetPlayerOverrideForTest(AARPlayerCharacter* Player) { TestPlayer = Player; }
	void SimulateRoomEnteredForTest(bool bUnclearedCombat) { HandleRoomEnteredState(bUnclearedCombat); }
	void SimulateRoomClearedForTest() { HandleRoomClearedState(); }
	void TickRulesForTest(float DeltaTime) { SimTime += DeltaTime; RunTick(DeltaTime, true); }
	void PreApplyForTest(const FARCombatDamageRequest& Request, FARCombatDamageResult& Result) { HandlePreApply(Request, Result); }
	void DamageReceivedForTest(AActor* Subject, const FARCombatDamageResult& Result) { HandleDamageReceived(Subject, Result); }
	void PlayerHitForTest(const FARRelicHitInfo& Hit) { HandlePlayerHit(Hit); }
	void ConfirmRemoval(FGuid InstanceId);
	void CancelRemoval();
	int32 GetPendingRemovalCount() const { return Removal.Remaining; }
	/** 화면 없이 제거 요청만 쌓는다(자동 테스트용) */
	bool bHeadlessRemovalForTest = false;
	static float EvaluateDynamicValue(const FARRelicDynamicStat& Rule, float SourceValue);
	/**
	 * S04 "현재 마나 비율 비용": 스킬 정의에 비율이 있으면 Cost.Mana = 현재 마나 × 비율로 바꾸고 true.
	 * 전투 허브 비용 훅이 맨 먼저 부른다(사용자 결정 12-13: 비율 비용 스킬은 N064 무료 마나를 받지 않고, 무료 상태도 남는다).
	 */
	static bool ApplyCurrentManaFractionCost(const UARLoadoutItemInstance* Item, FName SkillId, struct FARResourceCost& Cost);
	double Now() const;

private:
	AARPlayerCharacter* GetPlayer() const;
	UARRelicCombatHub* GetHub() const;
	void BindAll();
	void RunTick(float DeltaTime, bool bForce);
	template<typename F> void ForEachRelic(F&& Func) const;

	UFUNCTION() void HandleRoomEntered(const FARMapContext& Context, UARMapRoomDefinition* Room);
	UFUNCTION() void HandleRoomCleared(const FARMapContext& Context, UARMapRoomDefinition* Room);
	UFUNCTION() void HandleFloorChanged(int32 FloorNumber, UARMapFloorDefinition* Floor);
	UFUNCTION() void HandleDamageReceived(AActor* Subject, const FARCombatDamageResult& Result);
	UFUNCTION() void HandlePlayerHit(const FARRelicHitInfo& Hit);
	UFUNCTION() void HandlePlayerKill(const FARRelicHitInfo& Hit);
	void HandleRoomEnteredState(bool bUnclearedCombat);
	void HandleRoomClearedState();
	void HandlePreApply(const FARCombatDamageRequest& Request, FARCombatDamageResult& Result);
	void HandleItemRegistered(const UARLoadoutItemInstance* Instance);
	void HandleItemUnregistered(const UARLoadoutItemInstance* Instance, EARItemRemovalReason Reason);
	void HandleCanExecuteSkill(const UARLoadoutItemInstance* Instance, const FARSkillDefinition& Skill, bool& bBlock);
	void HandleSkillCommitted(UARLoadoutItemInstance* Instance, const FARSkillDefinition& Skill);

	void RefreshDynamicStats();
	void RefreshSets();
	void ApplySetStageReached(FName SetId, const struct FARRelicSetStage& Stage);
	void TriggerRandomStats(EARRelicRandomStatTrigger Trigger);
	void AdvanceCounter(EARRelicCounterTrigger Trigger);
	void SetKeyedStat(FName Key, const FARRelicStatLine& Line, float Value, FText DisplayName);
	void ClearKeyedStatsWithPrefix(const FString& Prefix);
	void AddAccumulatedStat(FName Key, const FARRelicStatLine& Line, float Delta, FText DisplayName);
	void SetShellStacks(int32 Value);
	void ProcessPendingActions();
	void CheckPassiveOverflow();
	void OpenRemovalScreen();
	void FinishRemoval();
	float SourceValue(EARRelicDynamicSource Source, EARStatType SourceStat) const;
	static FString InstanceKey(const UARLoadoutItemInstance* Instance);
	static FString SkillKey(const UARLoadoutItemInstance* Instance, FName SkillId);

	TWeakObjectPtr<AARPlayerCharacter> BoundPlayer;
	TWeakObjectPtr<AARPlayerCharacter> TestPlayer;
	TWeakObjectPtr<UARLoadoutComponent> BoundLoadout;
	TWeakObjectPtr<UARMapRuntimeComponent> BoundMap;
	TWeakObjectPtr<UARRelicCombatHub> BoundHub;
	FDelegateHandle PreApplyHandle, RegisteredHandle, UnregisteredHandle, CanExecuteHandle, CommittedHandle, CostHandle;

	double SimTime = 0.0;
	float RefreshAcc = 0.f, SecondAcc = 0.f;
	bool bInCombatRoom = false, bTookHealthDamage = false, bRoomNullifyArmed = false, bShellNullifyUsed = false;
	double CombatRoomEnteredAt = -1.0;
	double LastHitTime = 0.0;
	TSet<FName> RoomOnce;
	int32 ShellStacks = 0;
	int32 LastGold = INDEX_NONE;
	bool bKillingPlayer = false;
	double DeathGuardUntil = -1.0;
	float PendingIgnored = 0.f;

	struct FKeyedStat { TArray<struct FARStatModifierHandle> Handles; float Value = 0.f; };
	TMap<FName, FKeyedStat> KeyedStats;
	TMap<FName, float> Accumulated;
	/** 1.0.3.1: 무작위 능력치 적립 장부(표시용). 방 클리어까지 유지되는 유물은 방 클리어 때 비운다 */
	struct FEarned { TArray<FEarnedLine> Lines; int32 Triggers = 0; bool bRoom = false; };
	TMap<FGuid, FEarned> Earned;
	TSet<FName> RunOnce;
	TMap<FString, int32> Counters;
	TMap<FString, double> NextAllowed;
	TMap<FName, int32> SetCounts;
	struct FChargeState { int32 Charges = 0; double NextChargeAt = 0.0; int32 UsesLeft = -1; };
	TMap<FString, FChargeState> Charges;

	struct FPendingAction
	{
		enum class EKind : uint8 { Destroy, Grant, BreakEffects, DeathPrevented, Kill } Kind = EKind::Destroy;
		TWeakObjectPtr<UARLoadoutItemInstance> Instance;
		TSoftObjectPtr<UARItemDefinition> Definition;
		EARItemRemovalReason Reason = EARItemRemovalReason::Destroyed;
		FARRelicBreakRule Break;
		FName Tag;
		/** Q49: 변환으로 얻음(결과 유물 transform 파트 + 아이콘 띄우기) */
		bool bTransform = false;
	};
	TArray<FPendingAction> Pending;

	struct FRemovalState { int32 Remaining = 0; int32 Removed = 0; bool bCancellable = false; bool bIncludeActive = true; bool bOverflow = false; bool bDuplicate = false; TWeakObjectPtr<UARLoadoutItemInstance> DuplicateSource; TWeakObjectPtr<UARLoadoutItemInstance> Exclude; FText Title; };
	FRemovalState Removal;
	UPROPERTY(Transient) TObjectPtr<UARRelicRemovalScreen> RemovalScreen;
	bool bOwnsPause = false;
};

/** S01 범용 유물 제거(·N199 복제) 화면. 0.10.0.7 5부: 인벤토리와 같은 런 UI 스타일(640×360 도트 캔버스, panel·slot·button 이미지, 설명창)로 코드에서 짓는다.
 *  확정하면 상점·성소와 같은 "버림" 사유로 없앤다(복제 모드는 하나 더 얻음). */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicRemovalScreen : public UUserWidget
{
	GENERATED_BODY()
public:
	void Setup(UARRelicRuleSubsystem* InRules, const FText& Title, int32 Remaining, bool bCancellable, bool bIncludeActive);
	void Rebuild();
	UFUNCTION() void HandleConfirm();
	UFUNCTION() void HandleCancel();
	void Select(FGuid Id) { Selected = Id; Rebuild(); }
	FGuid GetSelected() const { return Selected; }
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual FReply NativeOnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
	virtual void NativeTick(const FGeometry& Geometry, float DeltaTime) override;
private:
	TWeakObjectPtr<UARRelicRuleSubsystem> Rules;
	FText Title;
	int32 Remaining = 1;
	bool bCancellable = false, bIncludeActive = true;
	FGuid Selected;
	/** 640×360 도트 캔버스(런 UI와 같은 배율) */
	UPROPERTY(Transient) TObjectPtr<class UCanvasPanel> Body;
	UPROPERTY(Transient) TArray<TObjectPtr<class UARRelicRemovalPick>> Picks;
	class UARRunUIStyle* RunStyle() const;
};

UCLASS()
class ACTION_ROGUELIKE_API UARRelicRemovalPick : public UObject
{
	GENERATED_BODY()
public:
	TWeakObjectPtr<UARRelicRemovalScreen> Screen;
	FGuid Id;
	UFUNCTION() void Invoke() { if (Screen.IsValid()) Screen->Select(Id); }
};
