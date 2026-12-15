#include "Acquisition/ARRunFloatingNumber.h"
#include "Acquisition/ARRunUIStyle.h"
#include "ARRunUIPrimitives.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/TextBlock.h"

TSharedRef<SWidget> UARRunFloatingNumber::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		auto* Root=WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(),TEXT("Root"));
		WidgetTree->RootWidget=Root;
		Number=ARRunPixelUI::Label(WidgetTree,TextStyle,Root,{0,0},{120,24},FText::GetEmpty(),TextStyle?TextStyle->TitleSize:14,ETextJustify::Center,TEXT("Number"),true);
		Number->SetVisibility(ESlateVisibility::HitTestInvisible);
	}
	return Super::RebuildWidget();
}

void UARRunFloatingNumber::Launch(UARRunUIStyle* Style,const FText& Text,const FVector2D& PixelPosition,float PixelScale)
{
	TextStyle=Style; Start=PixelPosition; Scale=FMath::Max(.25f,PixelScale); Elapsed=0;
	if (!Number) TakeWidget();
	if (Number)
	{
		Number->SetText(Text);
		if (Style) { Number->SetFont(Style->TextFont(Style->TitleSize)); Number->SetColorAndOpacity(Style->AccentColor); }
		Number->SetShadowOffset({1,1}); Number->SetShadowColorAndOpacity(FLinearColor(0,0,0,.85f));
	}
	SetVisibility(ESlateVisibility::HitTestInvisible);
	SetAlignmentInViewport({.5f,1.f});
	const float Dpi=FMath::Max(.01f,UWidgetLayoutLibrary::GetViewportScale(this));
	SetDesiredSizeInViewport(FVector2D(120,24));
	SetRenderTransformPivot({.5f,1.f});
	SetRenderScale(FVector2D(Scale/Dpi));
	SetPositionInViewport(Start,true);
}

void UARRunFloatingNumber::NativeTick(const FGeometry& Geometry,float DeltaTime)
{
	Super::NativeTick(Geometry,DeltaTime);
	Elapsed+=DeltaTime;
	const float Phase=FMath::Clamp(Elapsed/Duration,0.f,1.f);
	// Quick pop, slow rise, fade over the last 40%.
	const float Pop=1.f+.25f*FMath::Sin(FMath::Clamp(Phase/.2f,0.f,1.f)*PI);
	const float Dpi=FMath::Max(.01f,UWidgetLayoutLibrary::GetViewportScale(this));
	SetRenderScale(FVector2D(Scale*Pop/Dpi));
	SetPositionInViewport(Start-FVector2D(0,28.f*Scale*(1.f-FMath::Square(1.f-Phase))),true);
	SetRenderOpacity(1.f-FMath::Clamp((Phase-.6f)/.4f,0.f,1.f));
	if (Phase>=1.f) RemoveFromParent();
}
