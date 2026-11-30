#include "Presentation/ARCombatDummyDamageWidget.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Styling/CoreStyle.h"
#include "UObject/ConstructorHelpers.h"

#define LOCTEXT_NAMESPACE "ARCombatDummyDamageWidget"

namespace
{
FText FormatDamage(double Value, bool bFractional)
{
    if (Value >= 9999999.95)
    {
        return FText::FromString(FString::Printf(TEXT("%.1e"), Value));
    }

    FNumberFormattingOptions Options;
    Options.SetMinimumFractionalDigits(bFractional ? 1 : 0);
    Options.SetMaximumFractionalDigits(bFractional ? 1 : 0);
    Options.SetRoundingMode(ERoundingMode::HalfFromZero);
    return FText::AsNumber(Value, &Options);
}
}

UARCombatDummyDamageWidget::UARCombatDummyDamageWidget(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
    static ConstructorHelpers::FObjectFinder<UObject> FontAsset(
        TEXT("/Game/Game/UI/Fonts/FF_Galmuri11_Font.FF_Galmuri11_Font"));
    PixelFont = FontAsset.Object;
    SetDamage(0.0, 0, 0, true);
}

void UARCombatDummyDamageWidget::SetDamage(double Dps, int64 TotalDamage, int32 LastHitDamage, bool bHasDps)
{
    DpsText = bHasDps ? FormatDamage(Dps, true) : LOCTEXT("PendingDps", "—");
    TotalDamageText = FormatDamage(static_cast<double>(TotalDamage), false);
    LastHitText = FormatDamage(LastHitDamage, false);
    if (DpsValue)
    {
        DpsValue->SetText(DpsText);
        TotalDamageValue->SetText(TotalDamageText);
        LastHitValue->SetText(LastHitText);
    }
}

TSharedRef<SWidget> UARCombatDummyDamageWidget::RebuildWidget()
{
    if (!WidgetTree->RootWidget)
    {
        SetVisibility(ESlateVisibility::HitTestInvisible);
        UVerticalBox* Root = WidgetTree->ConstructWidget<UVerticalBox>();
        WidgetTree->RootWidget = Root;

        UBorder* Panel = WidgetTree->ConstructWidget<UBorder>();
        Panel->SetBrushColor(FLinearColor(0.018f, 0.026f, 0.035f, 0.92f));
        Panel->SetPadding(FMargin(8, 5));
        Root->AddChildToVerticalBox(Panel)->SetPadding(FMargin(0, 7, 0, 0));

        USizeBox* Width = WidgetTree->ConstructWidget<USizeBox>();
        Width->SetWidthOverride(204);
        Panel->SetContent(Width);
        UVerticalBox* Rows = WidgetTree->ConstructWidget<UVerticalBox>();
        Width->SetContent(Rows);

        const FSlateFontInfo Font = PixelFont ? FSlateFontInfo(PixelFont, 12) :
            FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), 12);
        const auto AddRow = [this, Rows, &Font](const FText& Label, const FText& Value, FName Name)
        {
            UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
            Rows->AddChildToVerticalBox(Row)->SetPadding(FMargin(0, 0, 0, 1));
            UTextBlock* Caption = WidgetTree->ConstructWidget<UTextBlock>();
            Caption->SetText(Label);
            Caption->SetFont(Font);
            Caption->SetColorAndOpacity(FSlateColor(FLinearColor(0.77f, 0.84f, 0.9f)));
            Row->AddChildToHorizontalBox(Caption);

            UTextBlock* Number = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
            Number->SetText(Value);
            Number->SetFont(Font);
            Number->SetColorAndOpacity(FSlateColor(FLinearColor(1.0f, 0.92f, 0.76f)));
            Number->SetJustification(ETextJustify::Right);
            UHorizontalBoxSlot* Slot = Row->AddChildToHorizontalBox(Number);
            Slot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
            Slot->SetPadding(FMargin(8, 0, 0, 0));
            return Number;
        };

        DpsValue = AddRow(LOCTEXT("Dps", "DPS"), DpsText, TEXT("DpsValue"));
        TotalDamageValue = AddRow(LOCTEXT("TotalDamage", "총합 피해"), TotalDamageText, TEXT("TotalDamageValue"));
        LastHitValue = AddRow(LOCTEXT("LastHit", "마지막 타격 피해"), LastHitText, TEXT("LastHitValue"));
    }
    return Super::RebuildWidget();
}

#undef LOCTEXT_NAMESPACE
