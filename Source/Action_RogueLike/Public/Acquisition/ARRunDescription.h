#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ARRunDescription.generated.h"
class UARRunUIStyle;

/** Read-only presentation; never changes loadout membership or set effects. */
namespace ARRunDescription
{
using FTagCounts = TMap<FString,int32>;
ACTION_ROGUELIKE_API FTagCounts Collect(AActor* Viewer);
ACTION_ROGUELIKE_API FString Convert(const FString& Source,const UARRunUIStyle* Style,const FTagCounts& Counts,bool bPlain);
}

UCLASS()
class ACTION_ROGUELIKE_API UARRunDescriptionLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintPure,Category="런 UI|설명",meta=(DisplayName="장착 유물 태그 개수 조회"))
	static int32 GetEquippedTagCount(UPARAM(DisplayName="플레이어") AActor* Viewer,UPARAM(DisplayName="추가 태그") const FString& Tag);
	UFUNCTION(BlueprintPure,Category="런 UI|설명",meta=(DisplayName="아이템 설명 태그 평가"))
	static FText FormatDescription(UPARAM(DisplayName="플레이어") AActor* Viewer,UPARAM(DisplayName="설명 원문") const FText& Source,
		UPARAM(DisplayName="화면 스타일") UARRunUIStyle* Style,UPARAM(DisplayName="색·이미지 없는 일반 글씨") bool bPlain=false);
};
