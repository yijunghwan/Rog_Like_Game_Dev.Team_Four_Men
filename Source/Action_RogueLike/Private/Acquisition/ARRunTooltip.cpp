#include "Acquisition/ARRunTooltip.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/TextBlock.h"
#include "Components/SizeBox.h"

void UARRunTooltip::Attach(UWidget* Host,UARRunUIStyle* Style,const FText& Text)
{
	if (!Host || Text.IsEmpty()) return;
	auto* Tip=CreateWidget<UARRunTooltip>(Host->GetWorld()); if (!Tip) return;
	Tip->Theme=Style; Tip->Description=Text; Host->SetToolTip(Tip);
}
TSharedRef<SWidget> UARRunTooltip::RebuildWidget()
{
	if (!WidgetTree->RootWidget)
	{
		auto* Size=WidgetTree->ConstructWidget<USizeBox>(); Size->SetMaxDesiredWidth(264); WidgetTree->RootWidget=Size;
		auto* Border=WidgetTree->ConstructWidget<UBorder>(); Border->SetPadding(FMargin(8)); Size->SetContent(Border);
		if (Theme) Border->SetBrush(Theme->Brush(TEXT("panel.tooltip"),true));
		auto* Text=WidgetTree->ConstructWidget<UTextBlock>(); Text->SetText(Description); Text->SetWrapTextAt(248); Text->SetAutoWrapText(true);
		if (Theme) { Text->SetFont(Theme->TextFont(12)); Text->SetColorAndOpacity(Theme->TextColor); }
		Border->SetContent(Text);
	}
	return Super::RebuildWidget();
}
