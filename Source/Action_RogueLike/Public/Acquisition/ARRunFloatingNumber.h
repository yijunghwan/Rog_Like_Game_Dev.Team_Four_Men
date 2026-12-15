#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ARRunFloatingNumber.generated.h"

class UARRunUIStyle;
class UTextBlock;

/** 0.10.0.7: a short "+N G" that rises from a shop tile and fades (gamble payout). Viewport overlay, no input. */
UCLASS()
class ACTION_ROGUELIKE_API UARRunFloatingNumber : public UUserWidget
{
	GENERATED_BODY()
public:
	/** PixelPosition/PixelScale are viewport pixels: the anchor point and the UI's pixel scale (screen px per layout unit). */
	void Launch(UARRunUIStyle* Style,const FText& Text,const FVector2D& PixelPosition,float PixelScale);
	static constexpr float Duration=1.3f;
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& Geometry,float DeltaTime) override;
private:
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Number;
	UPROPERTY(Transient) TObjectPtr<UARRunUIStyle> TextStyle;
	FVector2D Start=FVector2D::ZeroVector;
	float Scale=1,Elapsed=0;
};
