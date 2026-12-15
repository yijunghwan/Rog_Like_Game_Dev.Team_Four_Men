#pragma once

#include "CoreMinimal.h"
#include "GameplayTagContainer.h"
#include "Foundation/Actions/ARActionTypes.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Core/ARFoundationTypes.h"
#include "Relics/ARRelicRuleTypes.h"
#include "ARItemTypes.generated.h"

class UTexture2D;
class UARItemDefinition;
class UARLoadoutItemInstance;
class AARLoadoutItemPickup;

UENUM(BlueprintType)
enum class EARLoadoutItemKind : uint8
{
	Weapon,
	ActiveRelic,
	PassiveRelic
};

/** DirectTag keeps the legacy tag route; ActiveRelicSlot resolves the equipped slot at input time. */
UENUM(BlueprintType)
enum class EARSkillInputMode : uint8
{
	DirectTag,
	ActiveRelicSlot
};

UENUM(BlueprintType)
enum class EARItemRemovalReason : uint8
{
	Replaced,
	Discarded,
	Evolved,
	OwnerDestroyed,
	Manual,
	/** 0.10.0.7 S01: 유물이 스스로 부서지거나 다 써서 사라짐(N138 · N210 · N207). "버릴 때" 효과는 실행하지 않는다. */
	Destroyed UMETA(DisplayName="부서짐"),
	/** 0.10.0.7 S09: 조건 변환·세트 교체로 사라짐(N202 → N210, 변화 세트). "버릴 때" 효과는 실행하지 않는다. */
	Transformed UMETA(DisplayName="변환")
};

UENUM(BlueprintType)
enum class EARItemUIStateDisplayType : uint8
{
	Gauge,
	Number,
	SmallStack
};

UENUM(BlueprintType)
enum class EARItemUIStatePlacement : uint8
{
	HUD,
	Details,
	Both
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARUIStateDisplayDefinition
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly) FGameplayTag StateId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) FText DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> Icon;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) EARItemUIStateDisplayType DisplayType = EARItemUIStateDisplayType::Number;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(ClampMin="1", ClampMax="6", EditCondition="DisplayType==EARItemUIStateDisplayType::SmallStack", EditConditionHides)) int32 MaxDisplaySlots = 6;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) bool bShowNumberAlongside = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly) EARItemUIStatePlacement Placement = EARItemUIStatePlacement::Both;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="짧은 표시 이름")) FText HUDShortLabel;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="표시 줄", ToolTip="0=무기 이름 옆, 1=전용 자원 줄, 2=별도 시간 게이지", ClampMin="0", ClampMax="2")) int32 HUDLine=1;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="0일 때 숨김")) bool bHUDHideWhenZero=false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="충전을 표시할 스킬 식별자")) FName HUDSkillId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="초 단위로 표시", ToolTip="표시 형식만 바꿉니다. 시간과 자원 값은 무기가 제공합니다.")) bool bHUDTimeSeconds=false;
	/** Optional. With HUDSkillId set, the published value (rounded, clamped) picks one texture for that skill slot. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="스킬 칸 아이콘(값 순서)", ToolTip="비어 있으면 쓰지 않습니다. '충전을 표시할 스킬 식별자' 칸의 아이콘을 상태 값(0부터, 반올림)에 해당하는 그림으로 바꿉니다. 숫자·충전 칸으로는 표시하지 않습니다.")) TArray<TSoftObjectPtr<UTexture2D>> HUDSkillIcons;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="다음 차례 작은 칸으로 표시", ToolTip="켜면 스킬 칸 아이콘은 그대로 두고, 고른 그림을 스킬 칸 오른쪽의 작은 칸에 표시합니다.")) bool bHUDNextSkillSlot=false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="다음 차례 칸 틀", ToolTip="작은 칸 뒤에 깔리는 틀 그림입니다. 비워도 됩니다.")) TSoftObjectPtr<UTexture2D> HUDNextSlotFrame;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="스킬 칸 강조 테두리", ToolTip="켜면 상태 값이 0보다 클 때 '충전을 표시할 스킬 식별자' 칸에 깜빡이는 금색 테두리를 그립니다. 숫자·충전 칸으로는 표시하지 않습니다.")) bool bHUDSkillGlow=false;
	bool UsesHUDSkillIcon() const { return !HUDSkillId.IsNone() && !HUDSkillIcons.IsEmpty(); }
	bool IsHUDSkillDecoration() const { return UsesHUDSkillIcon() || (!HUDSkillId.IsNone() && bHUDSkillGlow); }
	int32 HUDSkillIconIndex(float Value) const { return FMath::Clamp(FMath::RoundToInt(Value),0,FMath::Max(0,HUDSkillIcons.Num()-1)); }
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARItemUIState
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FGameplayTag StateId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) float CurrentValue = 0.0f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) float MaximumValue = 0.0f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) EARItemUIStateDisplayType EffectiveDisplayType = EARItemUIStateDisplayType::Number;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARSkillDefinition
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Identity") FName SkillId = NAME_None;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Input") EARSkillInputMode InputMode = EARSkillInputMode::DirectTag;
	/** Used only by DirectTag; old assets keep their existing input behavior. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Input", meta=(EditCondition="InputMode == EARSkillInputMode::DirectTag", EditConditionHides)) FGameplayTag InputTag;
	/** One-based skill number local to an active relic; the equipped slot supplies the physical key. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Input", meta=(EditCondition="InputMode == EARSkillInputMode::ActiveRelicSlot", EditConditionHides, ClampMin="1")) int32 SlotSkillIndex = 1;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Input") int32 InputPriority = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Cost") FARResourceCost ResourceCost;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Cooldown", meta=(ClampMin="0.0")) float BaseCooldown = 0.0f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Cooldown", meta=(ClampMin="0.0")) float MinimumCooldown = 0.0f;
	/** Apply the owner's CooldownReduction stat when this skill starts. True preserves existing assets. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Cooldown") bool bApplyCooldownReduction = true;
	/** Divide base cooldown by final AttackSpeed / 100 before cooldown reduction and the minimum floor. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Cooldown") bool bScaleWithAttackSpeed = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Cooldown") EARTimeGroup CooldownTimeGroup = EARTimeGroup::World;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Action") FARActionRequest ActionRequest;
	// 0.10.0.7 1-C S04 액티브 방식(유물 공용 규칙이 처리한다. 기본값이면 기존과 같다)
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="S04 액티브 방식", meta=(DisplayName="충전 방식")) EARSkillChargeMode ChargeMode = EARSkillChargeMode::None;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="S04 액티브 방식", meta=(DisplayName="최대 충전", ClampMin="1", EditCondition="ChargeMode != EARSkillChargeMode::None", EditConditionHides)) int32 MaxCharges = 1;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="S04 액티브 방식", meta=(DisplayName="1 충전 시간(초)", ClampMin="0", EditCondition="ChargeMode == EARSkillChargeMode::Timed", EditConditionHides)) float ChargeSeconds = 0.f;
	/** 0 = 무제한. 다 쓰면 유물이 "부서짐"으로 사라지고, 바뀔 유물이 있으면 지급한다(N207 → N194). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="S04 액티브 방식", meta=(DisplayName="사용 횟수(0 = 무제한)", ClampMin="0")) int32 MaxUses = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="S04 액티브 방식", meta=(DisplayName="다 쓰면 바뀔 유물", EditCondition="MaxUses > 0", EditConditionHides)) TSoftObjectPtr<UARItemDefinition> ReplaceWhenUsedUp;
	/** 0보다 크면 마나 비용 = 현재 마나 × 비율(N222 0.33). DA 마나 비용 대신 쓴다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="S04 액티브 방식", meta=(DisplayName="마나 비용 = 현재 마나 비율", ClampMin="0", ClampMax="1")) float ManaCostFractionOfCurrent = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Display", meta=(DisplayName="스킬 이름")) FText SkillDisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Display", meta=(MultiLine="true", DisplayName="스킬 설명", ToolTip="인벤토리 상세의 '스킬·효과' 탭에 스킬 이름과 함께 표시합니다.")) FText SkillDescription;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Display") TSoftObjectPtr<UTexture2D> SkillIcon;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Display") bool bShowOnHUD = true;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Display", meta=(EditCondition="bShowOnHUD", EditConditionHides, HideEditConditionToggle)) int32 HUDSortOrder = 0;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRegisteredSkillUIData
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FARRegisteredSkillHandle RegisteredHandle;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FGuid ItemInstanceId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FName SkillId = NAME_None;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) EARSkillInputMode InputMode = EARSkillInputMode::DirectTag;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FGameplayTag InputTag;
	/** One-based active relic slot; zero for DirectTag skills. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) int32 ActiveRelicSlot = 0;
	/** One-based local skill number; zero for DirectTag skills. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) int32 SlotSkillIndex = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FText DisplayName;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FText Description;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> Icon;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<const UARItemDefinition> SourceDefinition = nullptr;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) int32 HUDSortOrder = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FARResourceCost ResourceCost;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) float CooldownRemaining = 0.0f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) float CooldownTotal = 0.0f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) bool bReady = true;
};

/** A localized, UI-safe view of one permanent stat modifier supplied by an item definition. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARProvidedStatDisplayData
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) EARStatType StatType = EARStatType::AttackPower;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) EARStatModifierOperation Operation = EARStatModifierOperation::Flat;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) float Value = 0.0f;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FText StatName;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FText DisplayText;
};

/** Immutable inventory detail data. Widgets consume this instead of reaching into runtime item objects. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARLoadoutItemDisplayData
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FGuid InstanceId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<const UARItemDefinition> Definition = nullptr;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) int32 ItemId = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FGameplayTag ItemTypeTag;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TArray<FString> AdditionalTags;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) EARLoadoutItemKind Kind = EARLoadoutItemKind::PassiveRelic;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FText DisplayName;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FText ShortDescription;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FText DetailedDescription;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FText PassiveDescription;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TSoftObjectPtr<UTexture2D> Icon;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TArray<FARProvidedStatDisplayData> ProvidedStats;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TArray<FARSkillDefinition> Skills;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TArray<FARItemUIState> UIStates;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARLoadoutItemSnapshot
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FGuid InstanceId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<const UARItemDefinition> Definition = nullptr;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) EARLoadoutItemKind Kind = EARLoadoutItemKind::PassiveRelic;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TArray<FARItemUIState> UIStates;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARLoadoutAcquisitionResult
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FARRequestStatus Status;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FARAcquisitionToken Token;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) bool bWillReplaceWeapon = false;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARLoadoutDropRequest
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<const UARItemDefinition> Definition = nullptr;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FVector SuggestedLocation = FVector::ZeroVector;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<AARLoadoutItemPickup> SpawnedPickup = nullptr;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARWeaponEvolutionResult
{
	GENERATED_BODY()

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FARRequestStatus Status;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) FAREvolutionToken Token;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TArray<TSoftObjectPtr<UARItemDefinition>> Candidates;
	/** False when the only valid candidate was committed immediately. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) bool bRequiresSelection = false;
	/** Set only for a successful single-candidate automatic evolution. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UARLoadoutItemInstance> EvolvedInstance = nullptr;
};
