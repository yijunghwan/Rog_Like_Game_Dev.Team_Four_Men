#include "Acquisition/ARRunTooltip.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunRichText.h"
#include "Acquisition/ARRunDescription.h"
#include "Acquisition/ARRunHUDWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/TextBlock.h"
#include "Components/SizeBox.h"
#include "Components/ScaleBox.h"
#include "Components/ScrollBox.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/LocalPlayer.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "Framework/Application/SlateApplication.h"
#include "SceneView.h"
#include "UnrealClient.h"
#include "Widgets/SViewport.h"
#include "Widgets/SWindow.h"

void UARRunTooltip::Attach(UWidget* Host,UARRunUIStyle* Style,const FText& Text,FName Part)
{
	if (!Host || Text.IsEmpty()) return;
	// A part without a Designer template falls back to the normal tooltip.
	if (!Style || !Style->bUseDesignerViews || !Style->DesignerParts.Contains(Part)) Part=TEXT("tooltip");
	if (auto* Existing=Cast<UARRunTooltip>(Host->GetToolTip()); Existing && Existing->Theme==Style && Existing->PartKey==Part)
	{
		Existing->TooltipHost=Host;
		if (Existing->Description.EqualTo(Text)) return;
		Existing->Description=Text; FString Heading,Body;
		if (!Text.ToString().Split(TEXT("\n"),&Heading,&Body)) Heading=Text.ToString();
		if (auto* Title=Cast<UTextBlock>(Existing->GetWidgetFromName(TEXT("TooltipTitle")))) Title->SetText(UARRunDescriptionLibrary::FormatDescription(Existing->GetOwningPlayerPawn(),FText::FromString(Heading),Style,true));
		if (auto* Rich=Cast<UARRunRichText>(Existing->GetWidgetFromName(TEXT("TooltipBody")))) Rich->Configure(Style,FText::FromString(Body),0,Existing->GetOwningPlayerPawn());
		if (auto* Scroll=Existing->GetWidgetFromName(TEXT("TooltipScroll"))) Scroll->SetVisibility(Body.IsEmpty()?ESlateVisibility::Collapsed:ESlateVisibility::SelfHitTestInvisible);
		return;
	}
	auto* Owner=Cast<UUserWidget>(Host); if (!Owner) Owner=Host->GetTypedOuter<UUserWidget>();
	auto* PC=Owner?Owner->GetOwningPlayer():nullptr;
	const auto* DesignerClass=Style && Style->bUseDesignerViews?Style->DesignerParts.Find(Part):nullptr; auto* Class=DesignerClass?DesignerClass->LoadSynchronous():UARRunTooltip::StaticClass();
	auto* Tip=PC?CreateWidget<UARRunTooltip>(PC,Class):CreateWidget<UARRunTooltip>(Host->GetWorld(),Class); if (!Tip) return;
	Tip->Theme=Style; Tip->Description=Text; Tip->PartKey=Part; Tip->TooltipHost=Host; Tip->bHUDScale=Owner && Owner->IsA<UARRunHUDWidget>(); Host->SetToolTip(Tip);
}
TSharedRef<SWidget> UARRunTooltip::RebuildWidget()
{
	if (!WidgetTree->RootWidget)
	{
		PixelScale=WidgetTree->ConstructWidget<UScaleBox>(UScaleBox::StaticClass(),TEXT("TooltipScale")); PixelScale->SetStretch(EStretch::UserSpecified); WidgetTree->RootWidget=PixelScale;
		Bounds=WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(),TEXT("TooltipBounds")); Bounds->SetWidthOverride(Theme?Theme->TooltipWidth:292); Bounds->SetMaxDesiredHeight(260); PixelScale->SetContent(Bounds);
		auto* Border=WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(),TEXT("TooltipFrame")); Border->SetPadding(FMargin(Theme?Theme->TooltipPadding:12)); Border->SetClipping(EWidgetClipping::ClipToBoundsAlways); Bounds->SetContent(Border);
		if (Theme) Border->SetBrush(Theme->Brush(TEXT("panel.tooltip"),true));
		auto* Content=WidgetTree->ConstructWidget<UVerticalBox>(); Border->SetContent(Content);
		FString Heading,Body; const FString All=Description.ToString();
		if (!All.Split(TEXT("\n"),&Heading,&Body)) Heading=All;
		auto* Title=WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),TEXT("TooltipTitle")); Title->SetText(UARRunDescriptionLibrary::FormatDescription(GetOwningPlayerPawn(),FText::FromString(Heading),Theme,true)); Title->SetAutoWrapText(true);
		if (Theme) { Title->SetFont(Theme->TextFont(Theme->NameSize)); Title->SetColorAndOpacity(Theme->AccentColor); }
		Content->AddChildToVerticalBox(Title)->SetPadding({0,0,0,Body.IsEmpty()?0.f:8.f});
		{
			auto* Scroll=WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(),TEXT("TooltipScroll")); Scroll->SetScrollBarVisibility(ESlateVisibility::Collapsed); Scroll->SetAllowOverscroll(false); Content->AddChildToVerticalBox(Scroll)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			auto* Rich=WidgetTree->ConstructWidget<UARRunRichText>(UARRunRichText::StaticClass(),TEXT("TooltipBody")); Rich->Configure(Theme,FText::FromString(Body),0,GetOwningPlayerPawn()); Rich->SetWrapTextAt((Theme?Theme->TooltipWidth:292)-2*(Theme?Theme->TooltipPadding:12)); Scroll->AddChild(Rich);
			Scroll->SetVisibility(Body.IsEmpty()?ESlateVisibility::Collapsed:ESlateVisibility::SelfHitTestInvisible);
		}
		SetVisibility(ESlateVisibility::HitTestInvisible);
	}
 if(Theme && Theme->bUseDesignerViews){PixelScale=Cast<UScaleBox>(GetWidgetFromName(TEXT("TooltipScale")));Bounds=Cast<USizeBox>(GetWidgetFromName(TEXT("TooltipBounds")));FString Heading,Body;if(!Description.ToString().Split(TEXT("\n"),&Heading,&Body))Heading=Description.ToString();if(auto* Title=Cast<UTextBlock>(GetWidgetFromName(TEXT("TooltipTitle"))))Title->SetText(UARRunDescriptionLibrary::FormatDescription(GetOwningPlayerPawn(),FText::FromString(Heading),Theme,true));if(auto* Rich=Cast<UARRunRichText>(GetWidgetFromName(TEXT("TooltipBody"))))Rich->Configure(Theme,FText::FromString(Body),0,GetOwningPlayerPawn());if(auto* Scroll=GetWidgetFromName(TEXT("TooltipScroll")))Scroll->SetVisibility(Body.IsEmpty()?ESlateVisibility::Collapsed:ESlateVisibility::SelfHitTestInvisible);}
	return Super::RebuildWidget();
}
void UARRunTooltip::NativeTick(const FGeometry& G,float Delta)
{
	Super::NativeTick(G,Delta);
	// A popup can outlive the hover path for a paint when a page or selection
	// changes. Never draw that old content away from its actual source widget.
	const auto* Host=TooltipHost.Get();
	const bool Hovered=Host && Host->IsHovered() && FSlateApplication::IsInitialized() &&
		Host->GetCachedGeometry().GetLayoutBoundingRect().ContainsPoint(FSlateApplication::Get().GetCursorPos());
	if (PixelScale) PixelScale->SetRenderOpacity(Hovered?1.f:0.f);
	if (!Hovered) return; // Retain layout/ticking so a later valid hover can show it again.
	if (auto* Rich=Cast<UARRunRichText>(GetWidgetFromName(TEXT("TooltipBody")))) Rich->RefreshConditions(GetOwningPlayerPawn());
	if (auto* Title=Cast<UTextBlock>(GetWidgetFromName(TEXT("TooltipTitle"))))
	{
		FString Heading,Body; if (!Description.ToString().Split(TEXT("\n"),&Heading,&Body)) Heading=Description.ToString();
		const auto Next=UARRunDescriptionLibrary::FormatDescription(GetOwningPlayerPawn(),FText::FromString(Heading),Theme,true);
		if (!Title->GetText().EqualTo(Next)) Title->SetText(Next);
	}
	const auto* PC=GetOwningPlayer(); const auto* Player=PC?PC->GetLocalPlayer():nullptr;
	auto* Client=Player?Player->ViewportClient.Get():nullptr; auto* Viewport=Client?Client->Viewport:nullptr;
	const auto View=Client?Client->GetGameViewportWidget():nullptr; if (!Viewport || !View || !PixelScale) return;
	FSceneViewProjectionData Projection; if (!Player->GetProjectionData(Viewport,Projection)) return;
	const auto Pixels=Viewport->GetSizeXY(); if (Pixels.X<=0 || Pixels.Y<=0) return;
	const auto Rect=Projection.GetConstrainedViewRect(); const auto& VG=View->GetCachedGeometry();
	const FVector2D A=VG.LocalToAbsolute(FVector2D(Rect.Min)*VG.GetLocalSize()/FVector2D(Pixels));
	const FVector2D B=VG.LocalToAbsolute(FVector2D(Rect.Max)*VG.GetLocalSize()/FVector2D(Pixels));
	const float PixelFit=FMath::Max(.1f,bHUDScale?(B.Y-A.Y)/360.:FMath::Min((B.X-A.X)/640.,(B.Y-A.Y)/360.));
	const float Fit=PixelFit/FMath::Max(.01f,G.GetAccumulatedLayoutTransform().GetScale());
	if (!FMath::IsNearlyEqual(PixelScale->GetUserSpecifiedScale(),Fit)) PixelScale->SetUserSpecifiedScale(Fit);
	if (auto Window=FSlateApplication::Get().FindWidgetWindow(TakeWidget()); Window)
	{
		// Clamp the actual scaled content, rather than the native window's unscaled size.
		const FVector2D Draw=G.LocalToAbsolute(FVector2D::ZeroVector),Size=G.LocalToAbsolute(G.GetLocalSize())-Draw;
		const FVector2D Target(FMath::Clamp(Draw.X,A.X+6,FMath::Max(A.X+6,B.X-Size.X-6)),FMath::Clamp(Draw.Y,A.Y+6,FMath::Max(A.Y+6,B.Y-Size.Y-6)));
		if (!Target.Equals(Draw,.5))
		{
			if (Window->GetType()==EWindowType::ToolTip) Window->MoveWindowTo(Window->GetPositionInScreen()+Target-Draw);
			else
			{
				// Slate may host a tooltip in the game window instead of a separate popup.
				// Move only this widget in that case; never move the game/editor window.
				const FVector2D LocalDelta=G.AbsoluteToLocal(Target)-G.AbsoluteToLocal(Draw);
				SetRenderTranslation(GetRenderTransform().Translation+LocalDelta);
			}
		}
	}
}
