#pragma once

#include "CoreMinimal.h"
#include "Foundation/Core/ARFoundationTypes.h"
#include "ARRelicRuleTypes.generated.h"

class UARItemDefinition;

/**
 * 0.10.0.7 1-C (0.10.0.7.3) 유물 공용 규칙 데이터.
 * 유물 DA의 "유물 규칙" 칸과 DA_RelicPresentation 세트 단계 "세트 규칙"에 값만 넣으면
 * UARRelicRuleSubsystem이 실행한다. 유물마다 C++를 따로 만들지 않는다.
 * 사용법: 제작툴/언리얼/패치/0.10.0.7_유물_제작/1C_공용시스템_사용법.md
 */

/** S19: DA Additional Tags의 티어 종류. 숫자 티어(T1~T5)와 별도로 저주·조건부 표시 티어가 있다. */
UENUM(BlueprintType)
enum class EARRelicTierKind : uint8
{
	None UMETA(DisplayName="없음"),
	T1, T2, T3, T4, T5,
	Curse UMETA(DisplayName="저주"),
	Conditional UMETA(DisplayName="조건부")
};

/** 한 줄 스탯(값은 DA 기본 스탯과 같은 단위). AlsoStats는 같은 값으로 함께 올릴 스탯(예: 방어력 3종). */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicStatLine
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯", meta=(DisplayName="스탯")) EARStatType StatType = EARStatType::AttackPower;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯", meta=(DisplayName="연산")) EARStatModifierOperation Operation = EARStatModifierOperation::Flat;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯", meta=(DisplayName="값")) float Value = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯", meta=(DisplayName="함께 올릴 스탯")) TArray<EARStatType> AlsoStats;
};

/** S15·S13·S03: 동적 스탯의 출처 값. */
UENUM(BlueprintType)
enum class EARRelicDynamicSource : uint8
{
	None UMETA(DisplayName="없음"),
	Gold UMETA(DisplayName="보유 골드"),
	MissingHealthPercent UMETA(DisplayName="잃은 체력 %(0~100)"),
	HealthPercent UMETA(DisplayName="현재 체력 %(0~100)"),
	EmptyPassiveSlots UMETA(DisplayName="빈 패시브 유물칸 수"),
	SecondsWithoutHit UMETA(DisplayName="마지막 피격 뒤 초"),
	ShellStacks UMETA(DisplayName="껍질 스택"),
	FinalStat UMETA(DisplayName="다른 스탯의 최종값"),
	CombatRoomSeconds UMETA(DisplayName="클리어 전 전투방 입장 뒤 초(전투방 밖이면 매우 큼)")
};

/**
 * 출처 값 → 스탯. 간격이 0보다 크면 단계 = floor(max(0, 출처 - 기준) / 간격), 값 = min(단계 × 단계당 값, 최댓값(0이면 무제한)).
 * 간격이 0이면 켜짐/꺼짐: 출처 ≥ 기준(기준 미만 체크 시 출처 < 기준)일 때 단계당 값 그대로.
 * 예) N148 방어력 = 골드 5%: 출처 골드, 간격 1, 단계당 0.05 · N148 300골드 이상 받는 피해 감소: 간격 0, 기준 300.
 */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicDynamicStat
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="동적 스탯", meta=(DisplayName="출처")) EARRelicDynamicSource Source = EARRelicDynamicSource::None;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="동적 스탯", meta=(DisplayName="출처 스탯", EditCondition="Source == EARRelicDynamicSource::FinalStat", EditConditionHides)) EARStatType SourceStat = EARStatType::MoveSpeed;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="동적 스탯", meta=(DisplayName="기준")) float Threshold = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="동적 스탯", meta=(DisplayName="간격(0 = 켜짐/꺼짐)", ClampMin="0")) float Step = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="동적 스탯", meta=(DisplayName="기준 미만일 때 켜짐", EditCondition="Step == 0", EditConditionHides)) bool bBelowThreshold = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="동적 스탯", meta=(DisplayName="단계당 값")) float ValuePerStep = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="동적 스탯", meta=(DisplayName="최댓값(0 = 무제한)", ClampMin="0")) float MaxValue = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="동적 스탯", meta=(DisplayName="적용 스탯")) FARRelicStatLine Stat;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="동적 스탯", meta=(DisplayName="클리어 전 전투방에서만")) bool bOnlyInCombatRoom = false;
};

/** S18: 스탯 전환(N160 SP → AP 100%). 출처 스탯의 기본값 + 합(Flat)을 비율만큼 옮긴다. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicStatConversion
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="전환", meta=(DisplayName="옮길 스탯")) EARStatType From = EARStatType::SpellPower;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="전환", meta=(DisplayName="받을 스탯")) EARStatType To = EARStatType::AttackPower;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="전환", meta=(DisplayName="비율", ClampMin="0", ClampMax="1")) float Fraction = 1.f;
};

/** S16: 거리 조건 추가 피해(N164 250~350cm 적응형 50%). 몸 중심 기준 거리. 정밀 세트 넓힘은 세트 규칙으로 더한다. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicDistanceBonus
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="거리", meta=(DisplayName="최소 거리(cm)", ClampMin="0")) float MinCm = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="거리", meta=(DisplayName="최대 거리(cm)", ClampMin="0")) float MaxCm = 0.f;
	/** 적응형(위력) 배율. 0이면 피해 없이 "거리 적중" 이벤트만 보낸다. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="거리", meta=(DisplayName="추가 피해 배율(적응형)")) float AdaptiveMultiplier = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="거리", meta=(DisplayName="속성")) EARDamageAttribute Attribute = EARDamageAttribute::Physical;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="거리", meta=(DisplayName="무기 적중만")) bool bWeaponHitsOnly = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="거리", meta=(DisplayName="거리 고리 표시")) bool bShowRing = true;
};

/** S17: 피격 전처리. 순서: 무효 → 고정 감소 → 비율 경감(마나) → 보호막 → 체력. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicIncomingRule
{
	GENERATED_BODY()
	/** N153: 받는 모든 피해 −N(최소 1은 남김. 0 = 없음) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="피격", meta=(DisplayName="고정 감소", ClampMin="0")) float FlatReduction = 0.f;
	/** N165: 피해의 이 비율을 마나로 대신 받는다(마나 부족 시 있는 만큼). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="피격", meta=(DisplayName="마나로 대신 받는 비율", ClampMin="0", ClampMax="1")) float ManaAbsorbFraction = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="피격", meta=(DisplayName="마나 대신 받기 간격(초)", ClampMin="0")) float ManaAbsorbCooldown = 0.f;
	/** 0.10.0.7 5부 N165(서류): 없앤 피해 1당 쓰는 마나. 0이면 옛 방식(있는 만큼 대신 받음, 1당 1). 0보다 크면 마나가 모자랄 때 대신 받지 않고 간격만 돈다 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="피격", meta=(DisplayName="없앤 피해 1당 마나(0 = 있는 만큼)", ClampMin="0")) float ManaPerAbsorbed = 0.f;
	/** N166: 방마다 첫 피격 1회는 껍질 1스택을 써서 피해를 없앤다. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="피격", meta=(DisplayName="방마다 첫 피격 껍질로 무효")) bool bShellNullifyFirstHitPerRoom = false;
};

/** S03: 껍질 스택. 클리어 전 전투방 입장 시 얻고, 회피·무적이 아닌 피격마다 −1, 방 클리어 시 0. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicShellRule
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="껍질", meta=(DisplayName="전투방 입장 시 껍질", ClampMin="0")) int32 StacksOnCombatRoomEnter = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="껍질", meta=(DisplayName="스택당 스탯")) TArray<FARRelicStatLine> PerStack;
};

/** S06: 무작위 능력치가 오르는 때. */
UENUM(BlueprintType)
enum class EARRelicRandomStatTrigger : uint8
{
	None UMETA(DisplayName="없음"),
	ChestOpened UMETA(DisplayName="보상 상자 열 때"),
	CombatRoomSecond UMETA(DisplayName="클리어 전 전투방에서 매초"),
	PerfectClear UMETA(DisplayName="체력 피해 없이 전투방 클리어"),
	CombatRoomCleared UMETA(DisplayName="전투방 클리어")
};

/** 오른 능력치가 남는 범위. */
UENUM(BlueprintType)
enum class EARRelicStatLifetime : uint8
{
	Run UMETA(DisplayName="런 끝까지(유물을 없애도 남음)"),
	WhileOwned UMETA(DisplayName="유물을 가진 동안"),
	UntilRoomCleared UMETA(DisplayName="방 클리어까지")
};

/** S06: N139 · N198 · N223. 후보마다 1회 가치를 같게 값을 따로 준다(서류_규칙 5-4). */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicRandomStatRule
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="무작위 능력치", meta=(DisplayName="발동")) EARRelicRandomStatTrigger Trigger = EARRelicRandomStatTrigger::None;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="무작위 능력치", meta=(DisplayName="한 번에 고르는 수", ClampMin="1")) int32 PickCount = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="무작위 능력치", meta=(DisplayName="방마다 최대 횟수(0 = 무제한)", ClampMin="0")) int32 MaxPerRoom = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="무작위 능력치", meta=(DisplayName="유지 범위")) EARRelicStatLifetime Lifetime = EARRelicStatLifetime::Run;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="무작위 능력치", meta=(DisplayName="후보")) TArray<FARRelicStatLine> Pool;
};

/** S01·S14: 이 유물을 "버리면"(상점·성소·범용 제거 화면) 받는 것. 자체 파괴·교체·조건 변환 때는 주지 않는다. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicRemovalPayout
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="버릴 때", meta=(DisplayName="골드", ClampMin="0")) int32 Gold = 0;
	/** N135: 현재 층 × 값 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="버릴 때", meta=(DisplayName="층당 골드", ClampMin="0")) int32 GoldPerFloor = 0;
	/** N214: T2 보상 → 2. 0 = 없음 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="버릴 때", meta=(DisplayName="티어 보상 상자 티어", ClampMin="0", ClampMax="4")) int32 RewardTier = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="버릴 때", meta=(DisplayName="티어 보상 상자 수", ClampMin="0")) int32 RewardCount = 1;
};

/** 0.10.0.7 5부 N134: 이 상자(또는 자식 BP)에서 얻었을 때 받는 골드. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicChestGold
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="얻을 때", meta=(DisplayName="상자 BP")) TSoftClassPtr<AActor> Chest;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="얻을 때", meta=(DisplayName="골드", ClampMin="0")) int32 Gold = 0;
};

/** S14·S09: 얻을 때 받는 것. 같은 DA는 런에서 첫 획득에만 준다. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicAcquirePayout
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="얻을 때", meta=(DisplayName="골드", ClampMin="0")) int32 Gold = 0;
	/** 0.10.0.7 5부 N134: 마지막으로 연 보상 상자의 종류에 따라 더 받는 골드(첫 일치 하나). 상자가 아닌 곳에서 얻으면 0. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="얻을 때", meta=(DisplayName="상자 종류별 골드")) TArray<FARRelicChestGold> GoldByChest;
	/** 1~4 = 그 티어. 0 = 없음. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="얻을 때", meta=(DisplayName="티어 보상 상자 티어", ClampMin="0", ClampMax="4")) int32 RewardTier = 0;
	/** 켜면 티어 = 이 유물 숫자 티어(T1~T4 태그) + 값. N212 "한 단계 높은" = 켬 + 1 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="얻을 때", meta=(DisplayName="티어를 이 유물 티어 기준으로")) bool bRewardTierRelative = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="얻을 때", meta=(DisplayName="상대 티어 차이", EditCondition="bRewardTierRelative", EditConditionHides)) int32 RelativeTier = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="얻을 때", meta=(DisplayName="티어 보상 상자 수", ClampMin="0")) int32 RewardCount = 1;
	/** 이 스탯은 PermanentFlat으로 더해 유물을 없애도 남는다. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="얻을 때", meta=(DisplayName="영구 스탯")) TArray<FARRelicStatLine> PermanentStats;
};

/** S09: 조건을 채우면 이 유물이 다른 유물로 바뀐다(N202 처치 100 → N210). */
UENUM(BlueprintType)
enum class EARRelicCounterTrigger : uint8
{
	None UMETA(DisplayName="없음"),
	Kills UMETA(DisplayName="적 처치"),
	HitsTaken UMETA(DisplayName="피격(회피·무효 제외)"),
	CombatRoomsCleared UMETA(DisplayName="전투방 클리어")
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicTransformRule
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="변환", meta=(DisplayName="세는 것")) EARRelicCounterTrigger Trigger = EARRelicCounterTrigger::None;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="변환", meta=(DisplayName="필요 횟수", ClampMin="1")) int32 Count = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="변환", meta=(DisplayName="바뀔 유물")) TSoftObjectPtr<UARItemDefinition> Into;
};

/** S10: 체력이 비율 이하로 떨어지면 부서진다(N138 · N216). 효과는 사유 "부서짐"으로 BP On Item Unregistered에서도 받을 수 있다. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicBreakRule
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="부서짐", meta=(DisplayName="체력 비율 이하(0 = 끔)", ClampMin="0", ClampMax="1")) float HealthFraction = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="부서짐", meta=(DisplayName="최대 체력 비율 회복", ClampMin="0")) float HealMaxHealthFraction = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="부서짐", meta=(DisplayName="잃은 체력 비율 보호막", ClampMin="0")) float ShieldMissingHealthFraction = 0.f;
	/** 0.10.0.7 5부: 보호막 지속(초). 0 이하 = 줄지 않음(옛 동작). N138 5초 · N216 3초 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="부서짐", meta=(DisplayName="보호막 지속(초, 0 = 계속)", ClampMin="0")) float ShieldSeconds = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="부서짐", meta=(DisplayName="패시브 유물칸 변화")) int32 PassiveSlotDelta = 0;
};

/** 유물 DA "유물 규칙" 칸. 모두 기본값이면 아무 일도 하지 않는다. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicRuleData
{
	GENERATED_BODY()
	/** S01: 상점·성소·범용 제거 화면에서 고를 수 없다(저주 · 거래). 태그 "NoDiscard"와 같다. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S01 제거", meta=(DisplayName="버릴 수 없음")) bool bCannotDiscard = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S01 제거", meta=(DisplayName="버릴 때 받는 것")) FARRelicRemovalPayout OnDiscarded;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S14 얻을 때", meta=(DisplayName="얻을 때 받는 것")) FARRelicAcquirePayout OnAcquired;
	/** S02: N203 피격 N회마다 패시브 유물칸 −1, 줄일 빈칸이 없으면 즉사(0 = 끔). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S02 유물칸", meta=(DisplayName="피격 N회마다 유물칸 −1", ClampMin="0")) int32 PassiveSlotLossEveryHits = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S03 껍질", meta=(DisplayName="껍질")) FARRelicShellRule Shell;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S06 무작위 능력치", meta=(DisplayName="무작위 능력치")) FARRelicRandomStatRule RandomStats;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S09 변환", meta=(DisplayName="조건 변환")) FARRelicTransformRule Transform;
	/** S10: 죽을 피해를 받으면 대신 이 유물이 부서지고 체력을 모두 회복(N210). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S10 즉사", meta=(DisplayName="사망 1회 막고 부서짐")) bool bPreventDeathOnce = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S10 즉사", meta=(DisplayName="체력 낮으면 부서짐")) FARRelicBreakRule Break;
	/** S13: N228 상인에게 쓴 골드의 비율을 돌려받는다. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S13 골드", meta=(DisplayName="상점 구매 환급 비율", ClampMin="0", ClampMax="1")) float MerchantRefundFraction = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S15 동적 스탯", meta=(DisplayName="동적 스탯")) TArray<FARRelicDynamicStat> DynamicStats;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S16 거리", meta=(DisplayName="거리 조건")) TArray<FARRelicDistanceBonus> DistanceBonuses;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S17 피격", meta=(DisplayName="피격 전처리")) FARRelicIncomingRule Incoming;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="S18 전환", meta=(DisplayName="스탯 전환")) TArray<FARRelicStatConversion> Conversions;
};

/** S11: 세트 단계에서 C++가 실행하는 규칙(DA_RelicPresentation 세트 목록 → 단계 → 세트 규칙). */
UENUM(BlueprintType)
enum class EARRelicSetRuleKind : uint8
{
	None UMETA(DisplayName="없음"),
	GrantGoldOnce UMETA(DisplayName="달성 시 골드 1회(골드)"),
	OpenRemovalOnce UMETA(DisplayName="달성 시 유물 제거 화면 1회(저주)"),
	ReplaceMembersWithRelic UMETA(DisplayName="구성 유물을 없애고 유물 지급(변화)"),
	GrantRelicOnce UMETA(DisplayName="달성 시 유물 지급 1회(CBNU)"),
	KillPlayer UMETA(DisplayName="즉사(거래)"),
	Stats UMETA(DisplayName="단계 동안 스탯"),
	ShellStacksOnEnter UMETA(DisplayName="전투방 입장 시 껍질 +N(껍질)"),
	NullifyFirstHitPerCombatRoom UMETA(DisplayName="전투방 입장 시 피해 1회 무효(완벽)"),
	WidenDistanceRange UMETA(DisplayName="거리 조건 양쪽 넓힘 cm(정밀)"),
	ReflectIgnoredDamage UMETA(DisplayName="무시된 피해 배율 반사(갑옷)")
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicSetStageRule
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="세트 규칙", meta=(DisplayName="종류")) EARRelicSetRuleKind Kind = EARRelicSetRuleKind::None;
	/** 골드 · 껍질 수 · 넓힐 cm */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="세트 규칙", meta=(DisplayName="정수 값")) int32 Amount = 0;
	/** 반사 배율(3 = 300%) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="세트 규칙", meta=(DisplayName="실수 값")) float Value = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="세트 규칙", meta=(DisplayName="지급할 유물")) TSoftObjectPtr<UARItemDefinition> Relic;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="세트 규칙", meta=(DisplayName="스탯")) TArray<FARRelicStatLine> Stats;
};

/** S04: 액티브 충전 방식. */
UENUM(BlueprintType)
enum class EARSkillChargeMode : uint8
{
	None UMETA(DisplayName="없음(쿨타임만)"),
	PerFloor UMETA(DisplayName="층마다 채움"),
	Timed UMETA(DisplayName="시간마다 1 충전")
};
