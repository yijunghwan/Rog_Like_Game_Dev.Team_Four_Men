#pragma once

#include "Blueprint/UserWidget.h"
#include "ARCombatDummyDamageWidget.generated.h"

class UTextBlock;

UCLASS()
class UARCombatDummyDamageWidget : public UUserWidget
{
    GENERATED_BODY()

public:
    explicit UARCombatDummyDamageWidget(const FObjectInitializer& ObjectInitializer);
    void SetDamage(double Dps, int64 TotalDamage, int32 LastHitDamage, bool bHasDps);

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;

private:
    UPROPERTY()
    TObjectPtr<UObject> PixelFont;

    UPROPERTY(Transient)
    TObjectPtr<UTextBlock> DpsValue;

    UPROPERTY(Transient)
    TObjectPtr<UTextBlock> TotalDamageValue;

    UPROPERTY(Transient)
    TObjectPtr<UTextBlock> LastHitValue;

    FText DpsText;
    FText TotalDamageText;
    FText LastHitText;
};
