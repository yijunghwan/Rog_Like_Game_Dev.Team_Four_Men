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
/** DescriptionIcons key prefix for <용어> icons: "용어." + id. */
ACTION_ROGUELIKE_API const TCHAR* TermIconPrefix();
/** Markup lines "<약함>용어 ·</> <용어 id/>: 뜻" for each registered term used in Source (first-use order, once each). Empty when none. */
ACTION_ROGUELIKE_API FString TermGlossary(const FString& Source,const UARRunUIStyle* Style);
/** Source followed by a blank line and TermGlossary(Source), or Source unchanged. Inventory detail only. */
ACTION_ROGUELIKE_API FString AppendTermGlossary(const FString& Source,const UARRunUIStyle* Style);
/** Short descriptions (cards, shop): registered <용어> become coloured names without icons. */
ACTION_ROGUELIKE_API FString WithoutTermIcons(const FString& Source,const UARRunUIStyle* Style);
/** 0.10.0.7 5부 후속: 스타일 목록 밖의 <img id/> 그림(무기 스킬 아이콘 등). 화면이 글을 그리기 전에 등록한다 */
ACTION_ROGUELIKE_API void SetRuntimeIcon(FName Id,class UTexture2D* Image);
ACTION_ROGUELIKE_API class UTexture2D* FindRuntimeIcon(FName Id);
ACTION_ROGUELIKE_API void ForEachRuntimeIcon(TFunctionRef<void(FName,class UTexture2D*)> Visit);
/** "스킬." + SkillId */
ACTION_ROGUELIKE_API FString SkillIconId(FName SkillId);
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
