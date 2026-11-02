#pragma once
#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Styling/SlateBrush.h"
#include "Fonts/SlateFontInfo.h"
#include "Foundation/Core/ARFoundationTypes.h"
#include "ARRunUIStyle.generated.h"
class UTexture2D;
class UFont;

UCLASS(BlueprintType, meta=(DisplayName="런 UI 공통 스타일"))
class ACTION_ROGUELIKE_API UARRunUIStyle : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="도트 글꼴")) TObjectPtr<UFont> Font;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="작은 표시 글꼴")) TObjectPtr<UFont> SmallFont;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="제목 글꼴")) TObjectPtr<UFont> HeadingFont;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="본문 크기", ClampMin="8")) int32 BodySize=12;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="글꼴", meta=(DisplayName="제목 크기", ClampMin="8")) int32 TitleSize=15;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="이미지", meta=(DisplayName="이미지 목록", ToolTip="제작 묶음 catalog.json의 ID입니다. 이미지 교체는 이 에셋에서 합니다.")) TMap<FName,TObjectPtr<UTexture2D>> Images;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="이미지", meta=(DisplayName="부품별 9분할 여백")) TMap<FName,FMargin> SliceMargins;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="플레이어 미리보기", meta=(DisplayName="현재 플레이어 대기 아틀라스")) TObjectPtr<UTexture2D> PlayerIdleAtlas;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="플레이어 미리보기", meta=(DisplayName="방향별 프레임 수", ClampMin="1")) int32 PlayerIdleFrameCount=1;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="플레이어 미리보기", meta=(DisplayName="대기 초당 프레임", ClampMin="1")) float PlayerIdleFPS=12;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="색상", meta=(DisplayName="보조 글자색")) FLinearColor DimColor=FLinearColor(FColor(160,166,169));
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스탯 표시", meta=(DisplayName="스탯 한국어 이름")) TMap<EARStatType,FText> StatNames;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="색상", meta=(DisplayName="기본 글자색")) FLinearColor TextColor=FLinearColor(0.86f,0.83f,0.72f,1);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="색상", meta=(DisplayName="강조 글자색")) FLinearColor AccentColor=FLinearColor(0.91f,0.71f,0.37f,1);
	FSlateBrush Brush(FName Key, bool bSlice=false) const;
	FSlateFontInfo TextFont(int32 Size=0) const;
};
