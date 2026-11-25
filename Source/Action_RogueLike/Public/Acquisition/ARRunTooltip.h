#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ARRunTooltip.generated.h"
class UARRunUIStyle;
class UScaleBox;
class USizeBox;

/** Same imported frame and pixel type as the inventory, instead of engine defaults. */
UCLASS()
class ACTION_ROGUELIKE_API UARRunTooltip : public UUserWidget
{
	GENERATED_BODY()
public:
	/** Part selects the Designer template: "tooltip" (inventory size) or e.g. "tooltip.compact" (map, content-sized). */
	static void Attach(UWidget* Host,UARRunUIStyle* Style,const FText& Text,FName Part=TEXT("tooltip"));
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& Geometry,float DeltaTime) override;
private:
	bool bHUDScale=false;
	FName PartKey=TEXT("tooltip");
	TWeakObjectPtr<UWidget> TooltipHost;
	UPROPERTY(Transient) TObjectPtr<UARRunUIStyle> Theme;
	UPROPERTY(Transient) FText Description;
	UPROPERTY(Transient) TObjectPtr<UScaleBox> PixelScale;
	UPROPERTY(Transient) TObjectPtr<USizeBox> Bounds;
};
