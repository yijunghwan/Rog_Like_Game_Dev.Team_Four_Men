#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Acquisition/ARAcquisitionTypes.h"
#include "ARAcquisitionLibrary.generated.h"

class AARPlayerCharacter;

UCLASS(meta=(DisplayName="획득 공용 계산"))
class ACTION_ROGUELIKE_API UARAcquisitionLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category="획득|추첨", meta=(DisplayName="행운 보정 확률 계산", ToolTip="행운으로 확률 증가 후보의 가중치에 행운 × 증가량을 더한 뒤 확률(%)로 바꿉니다. 기본 가중치 0인 후보는 그대로 0입니다."))
	static bool BuildLuckProbabilities(UPARAM(DisplayName="후보 목록") const TArray<FARWeightedChoice>& Choices,
		UPARAM(DisplayName="행운") double Luck, UPARAM(DisplayName="행운 1당 가중치 증가량") double Rate,
		UPARAM(DisplayName="최종 확률(%)") TArray<double>& Probabilities, UPARAM(DisplayName="오류 설명") FText& Error);
	UFUNCTION(BlueprintCallable, Category="획득|추첨", meta=(DisplayName="가중치 후보 선택"))
	static int32 SelectWeighted(UPARAM(DisplayName="확률 목록") const TArray<double>& Probabilities,
		UPARAM(ref, DisplayName="난수 상태") FRandomStream& Random);
	UFUNCTION(BlueprintPure, Category="획득|검색", meta=(DisplayName="유물 검색 조건 검사"))
	static bool ValidateTagFilter(UPARAM(DisplayName="검색 조건") const FARItemTagFilter& Filter, UPARAM(DisplayName="오류 설명") FText& Error);
	UFUNCTION(BlueprintPure, Category="획득|검색", meta=(DisplayName="아이템 복수 태그 조건 일치"))
	static bool MatchesItemFilter(UPARAM(DisplayName="아이템 정의") const UARItemDefinition* Definition,
		UPARAM(DisplayName="검색 조건") const FARItemTagFilter& Filter);
	UFUNCTION(BlueprintCallable, Category="획득|검색", meta=(DisplayName="획득 가능한 유물 후보 조회"))
	static TArray<UARItemDefinition*> FindEligibleRelics(UPARAM(DisplayName="플레이어") const AARPlayerCharacter* Player,
		UPARAM(DisplayName="검색 조건") const FARItemTagFilter& Filter,
		UPARAM(DisplayName="다른 선택지 유물") const TArray<UARItemDefinition*>& Excluded);
	UFUNCTION(BlueprintPure, Category="획득|표시", meta=(DisplayName="스탯 카드 이름"))
	static FText GetRewardStatName(UPARAM(DisplayName="카드") const FARResolvedReward& Card);
	UFUNCTION(BlueprintPure, Category="획득|표시", meta=(DisplayName="스탯 카드 설명"))
	static FText GetRewardStatDescription(UPARAM(DisplayName="카드") const FARResolvedReward& Card);
	UFUNCTION(BlueprintCallable, Category="획득|추첨", meta=(DisplayName="범위 안 골드 추첨"))
	static bool RollMoney(UPARAM(DisplayName="골드 범위") const FARMoneyRange& Range,
		UPARAM(ref, DisplayName="난수 상태") FRandomStream& Random, UPARAM(DisplayName="확정 골드") int32& Gold);
};
