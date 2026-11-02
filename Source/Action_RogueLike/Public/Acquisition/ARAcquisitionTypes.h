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
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRewardGroupDefinition
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="그룹 추첨 설정")) FARWeightedChoice Selection;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="보상 종류")) EARRewardKind Kind = EARRewardKind::Relic;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="유물 검색 조건", EditCondition="Kind == EARRewardKind::Relic", EditConditionHides)) FARItemTagFilter RelicFilter;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="스탯 강화", EditCondition="Kind == EARRewardKind::Stat", EditConditionHides)) FARRewardStatDefinition Stat;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상 그룹", meta=(DisplayName="함께 지급할 골드")) FARMoneyRange Gold;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRewardChestSettings
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상자 보상", meta=(DisplayName="보상 그룹 목록")) TArray<FARRewardGroupDefinition> Groups;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상자 보상", meta=(DisplayName="행운 1당 확률 증가량(%p)", ClampMin="0")) double LuckPercentPerPoint = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상자 보상", meta=(DisplayName="리롤 1회를 주는 행운 간격", ClampMin="0.001")) double LuckPerReroll = 5;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상자 보상", meta=(DisplayName="넘기기 골드")) FARMoneyRange SkipGold;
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
