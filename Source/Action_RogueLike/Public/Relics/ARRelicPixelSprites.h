#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ARRelicPixelSprites.generated.h"

/** 유물 픽셀 그림판에 찍는 사물 스프라이트 하나(시연 v16 SPRITES 표와 같은 자름) */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicPixelSpriteData
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스프라이트", meta=(DisplayName="이름")) FName Name;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스프라이트", meta=(DisplayName="프레임 폭")) int32 FrameWidth = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스프라이트", meta=(DisplayName="높이")) int32 Height = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스프라이트", meta=(DisplayName="프레임 수")) int32 Frames = 1;
	/** 가로로 이어진 전체 폭 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스프라이트", meta=(DisplayName="전체 폭")) int32 SheetWidth = 0;
	/** 왼쪽 위부터 RGBA 8비트를 base64로(생성 스크립트가 넣는다) */
	UPROPERTY(EditAnywhere, Category="스프라이트", meta=(DisplayName="픽셀(base64)")) FString RgbaBase64;
};

/** 유물 픽셀 스프라이트 묶음. 생성: Scripts/Relics/create_relic_pixel_sprites.py */
UCLASS(BlueprintType)
class ACTION_ROGUELIKE_API UARRelicPixelSpriteSet : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="스프라이트", meta=(DisplayName="스프라이트")) TArray<FARRelicPixelSpriteData> Sprites;

	struct FDecoded
	{
		int32 FrameWidth = 0, Height = 0, Frames = 1, SheetWidth = 0;
		TArray<FColor> Pixels;
	};
	/** 이름으로 찾아 한 번만 풀어 둔다. 없으면 nullptr(시연 spr()처럼 그리지 않음) */
	const FDecoded* Find(FName Name) const;

	static const TCHAR* DefaultPath;

private:
	mutable TMap<FName, FDecoded> Cache;
};
