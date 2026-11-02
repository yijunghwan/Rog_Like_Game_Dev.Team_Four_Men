#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ARRunTooltip.generated.h"
class UARRunUIStyle;

/** Same imported frame and pixel type as the inventory, instead of engine defaults. */
UCLASS()
class ACTION_ROGUELIKE_API UARRunTooltip : public UUserWidget
{
	GENERATED_BODY()
public:
	static void Attach(UWidget* Host,UARRunUIStyle* Style,const FText& Text);
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
private:
	UPROPERTY(Transient) TObjectPtr<UARRunUIStyle> Theme;
	UPROPERTY(Transient) FText Description;
};
