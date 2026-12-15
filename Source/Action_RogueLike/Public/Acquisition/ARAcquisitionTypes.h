#pragma once

#include "CoreMinimal.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "ARAcquisitionTypes.generated.h"

class UARItemDefinition;
class UTexture2D;

UENUM(BlueprintType)
enum class EARHealthRestoreMode : uint8
{
	Fixed UMETA(DisplayName="고정 체력"), MaximumPercent UMETA(DisplayName="최대 체력 비율(%)"), MissingPercent UMETA(DisplayName="잃은 체력 비율(%)")
};

UENUM(BlueprintType)
enum class EARRewardKind : uint8
{
	Relic UMETA(DisplayName="유물"), Stat UMETA(DisplayName="이번 판 스탯 강화"), Gold UMETA(DisplayName="골드만 지급")
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARWeightedChoice
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="추첨", meta=(DisplayName="후보 식별자")) FName Id;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="추첨", meta=(DisplayName="기본 가중치", ClampMin="0")) double Weight = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="추첨", meta=(DisplayName="행운으로 확률 증가")) bool bLuckEnhanced = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="추첨", meta=(DisplayName="최소 등장 확률(%)", ClampMin="0", ClampMax="100")) double MinimumPercent = 0;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARItemTagFilter
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물 검색", meta=(DisplayName="아이템 종류")) FGameplayTag TypeFilter;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물 검색", meta=(DisplayName="검색 태그 목록", ToolTip="아이템 DA의 Additional Tags 문자열입니다. 동일 태그의 중복 입력은 하나로 셉니다.")) TArray<FString> Tags;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물 검색", meta=(DisplayName="최소 일치 태그 수", ClampMin="1")) int32 MinimumMatches = 1;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMoneyRange
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="골드", meta=(DisplayName="최소 골드", ClampMin="0")) int32 Minimum = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="골드", meta=(DisplayName="최대 골드", ClampMin="0")) int32 Maximum = 0;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRewardStatDefinition
{
	GENERATED_BODY()
	FARRewardStatDefinition() { Modifier.Operation = EARStatModifierOperation::PermanentFlat; }
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯 강화", meta=(DisplayName="강화 보상 식별자")) FName RewardId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯 강화", meta=(DisplayName="강화 이름")) FText Name;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯 강화", meta=(DisplayName="강화 설명", MultiLine="true")) FText Description;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯 강화", meta=(DisplayName="강화 아이콘")) TSoftObjectPtr<UTexture2D> Icon;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯 강화", meta=(DisplayName="스탯 변경 설정")) FARStatModifierSpec Modifier;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯 강화", meta=(DisplayName="같은 값으로 함께 올릴 스탯", ToolTip="스탯 변경 설정과 같은 연산 · 값으로 함께 적용합니다(예: 방어력 3종 = 물리 방어력 + 화염 · 마법 방어력).")) TArray<EARStatType> AlsoStats;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯 강화", meta=(DisplayName="후보 가중치", ClampMin="0", ToolTip="상자 그룹의 스탯 후보 목록에서만 씁니다. 0이면 나오지 않습니다.")) double PoolWeight = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="스탯 강화", meta=(DisplayName="특수 스탯", ToolTip="묶음 카드 한 장에 특수 스탯은 1개까지만 들어갑니다(회복력 · 회피 · 쿨타임 감소 · 생명력 흡수).")) bool bSpecial = false;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRewardGroupDefinition
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="그룹 추첨 설정")) FARWeightedChoice Selection;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="보상 종류")) EARRewardKind Kind = EARRewardKind::Relic;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="유물 검색 조건", EditCondition="Kind == EARRewardKind::Relic", EditConditionHides)) FARItemTagFilter RelicFilter;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="스탯 강화", EditCondition="Kind == EARRewardKind::Stat", EditConditionHides, ToolTip="스탯 후보 목록이 비어 있을 때 쓰는 고정 강화입니다.")) FARRewardStatDefinition Stat;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="스탯 후보 목록", EditCondition="Kind == EARRewardKind::Stat", EditConditionHides, ToolTip="비어 있지 않으면 카드마다 이 목록에서 후보 가중치로 뽑습니다. 다른 카드에 이미 나온 강화 식별자는 빼고 뽑습니다.")) TArray<FARRewardStatDefinition> StatPool;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="카드당 스탯 수", ClampMin="1", ClampMax="2", EditCondition="Kind == EARRewardKind::Stat", EditConditionHides, ToolTip="2면 서로 다른 스탯 2종을 한 카드로 줍니다(골드 · 프리즘 묶음 카드). 값은 후보 목록에 적은 값 그대로입니다.")) int32 StatsPerCard = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="함께 지급할 골드")) FARMoneyRange Gold;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRewardChestSettings
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상자 보상", meta=(DisplayName="보상 그룹 목록")) TArray<FARRewardGroupDefinition> Groups;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상자 보상", meta=(DisplayName="행운 1당 가중치 증가량", ToolTip="행운으로 확률 증가 후보의 기본 가중치에 행운 × 이 값을 더합니다(0.10.0.7). 예: 70·30·10, 실버·골드 체크, 행운 1 → 70·31·11.", ClampMin="0")) double LuckPercentPerPoint = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상자 보상", meta=(DisplayName="리롤 1회를 주는 행운 간격", ClampMin="0.001")) double LuckPerReroll = 5;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상자 보상", meta=(DisplayName="넘기기 골드")) FARMoneyRange SkipGold;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상자 보상", meta=(DisplayName="확정 카드 그룹", ToolTip="비어 있지 않으면 카드 1장은 항상 이 그룹에서 나옵니다(0.10.0.7: 패시브 유물). 그 카드를 리롤해도 같은 그룹 안에서 다시 뽑습니다. 나머지 카드는 그룹 가중치로 뽑습니다.")) FName GuaranteedGroupId;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARResolvedReward
{
	GENERATED_BODY()
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="카드 식별자")) FGuid CardId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="카드 버전")) int32 Revision = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="원래 보상 그룹")) FName GroupId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="보상 종류")) EARRewardKind Kind = EARRewardKind::Gold;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="유물 정의")) TObjectPtr<UARItemDefinition> Relic;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="스탯 강화")) FARRewardStatDefinition Stat;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="추가 스탯 강화", ToolTip="묶음 스탯 카드의 두 번째 이후 스탯입니다.")) TArray<FARRewardStatDefinition> ExtraStats;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="확정 카드 칸")) bool bGuaranteed = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="확정 골드")) int32 Gold = 0;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRewardSession
{
	GENERATED_BODY()
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="보상 세션 식별자")) FGuid SessionId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="확정 카드 목록")) TArray<FARResolvedReward> Cards;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="확정 행운")) double Luck = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="남은 리롤 횟수")) int32 RerollsRemaining = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="확정 넘기기 골드")) int32 SkipGold = 0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="지급 완료")) bool bCompleted = false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="결과 확인 필요", ToolTip="확정 도중 오류로 결과를 확인할 수 없으면 재지급을 막습니다.")) bool bOutcomeUncertain = false;
	UPROPERTY() FRandomStream Random;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARAcquisitionResult
{
	GENERATED_BODY()
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="요청 식별자")) FGuid RequestId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="처리 결과")) FARRequestStatus Status;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="결과 사유")) FName Reason;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="안내 문구")) FText Message;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, meta=(DisplayName="결과 확인됨")) bool bOutcomeKnown = true;
	bool IsSuccess() const { return Status.IsSuccess(); }
};
