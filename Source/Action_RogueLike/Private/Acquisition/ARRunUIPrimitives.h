#pragma once
#include "Acquisition/ARRunUIStyle.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScaleBox.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"

namespace ARRunPixelUI
{
inline UCanvasPanelSlot* Place(UCanvasPanel* C,UWidget* W,FVector2D P,FVector2D Size)
{ auto* S=C->AddChildToCanvas(W); S->SetPosition(P); S->SetSize(Size); return S; }
inline UCanvasPanel* Canvas(UWidgetTree* T,FName Name=NAME_None)
{ return T->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(),Name); }
inline UCanvasPanel* Root(UWidgetTree* T,bool bShade=false)
{
	auto* O=T->ConstructWidget<UOverlay>(); T->RootWidget=O;
	if (bShade) { auto* Shade=T->ConstructWidget<UImage>(UImage::StaticClass(),TEXT("ScreenShade")); Shade->SetColorAndOpacity({.015f,.025f,.04f,.65f}); auto* Slot=O->AddChildToOverlay(Shade); Slot->SetHorizontalAlignment(HAlign_Fill); Slot->SetVerticalAlignment(VAlign_Fill); }
	auto* Scale=T->ConstructWidget<UScaleBox>(UScaleBox::StaticClass(),TEXT("PixelScale")); Scale->SetStretch(EStretch::UserSpecified); Scale->SetUserSpecifiedScale(1);
	auto* Slot=O->AddChildToOverlay(Scale); Slot->SetHorizontalAlignment(HAlign_Fill); Slot->SetVerticalAlignment(VAlign_Fill);
	auto* Size=T->ConstructWidget<USizeBox>(); Size->SetWidthOverride(640); Size->SetHeightOverride(360); Scale->SetContent(Size);
	auto* C=Canvas(T,TEXT("ScreenCanvas")); Size->SetContent(C); return C;
}
inline void UpdateScale(UWidget* ScaleWidget,const FGeometry& G)
{
	if (auto* S=Cast<UScaleBox>(ScaleWidget))
	{
		const float ParentScale=FMath::Max(.01f,G.GetAccumulatedLayoutTransform().GetScale());
		const auto Size=G.GetLocalSize()*ParentScale; const float Fit=FMath::Min(Size.X/640.f,Size.Y/360.f);
		const float Pixels=Fit>=1?FMath::FloorToFloat(Fit):FMath::Max(.1f,Fit);
		const float Scale=Pixels/ParentScale; if (!FMath::IsNearlyEqual(S->GetUserSpecifiedScale(),Scale)) S->SetUserSpecifiedScale(Scale);
	}
}
inline UBorder* Frame(UWidgetTree* T,UARRunUIStyle* Style,UCanvasPanel* C,FVector2D P,FVector2D Size,FName Key=TEXT("panel.main"),FName Name=NAME_None)
{
	auto* B=T->ConstructWidget<UBorder>(UBorder::StaticClass(),Name); B->SetPadding(FMargin(0));
	if (Style) B->SetBrush(Style->Brush(Key,true)); Place(C,B,P,Size); return B;
}
inline UTextBlock* Label(UWidgetTree* T,UARRunUIStyle* Style,UCanvasPanel* C,FVector2D P,FVector2D Size,const FText& Text,int32 FontSize=12,ETextJustify::Type Align=ETextJustify::Left,FName Name=NAME_None,bool bAccent=false)
{
	auto* L=T->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(),Name); L->SetText(Text); L->SetJustification(Align); L->SetAutoWrapText(false);
	L->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
	if (Style) { L->SetFont(Style->TextFont(FontSize)); L->SetColorAndOpacity(bAccent?Style->AccentColor:Style->TextColor); }
	Place(C,L,P,Size); return L;
}
inline UImage* Picture(UWidgetTree* T,UCanvasPanel* C,FVector2D P,FVector2D Size,UTexture2D* Texture,FName Name=NAME_None)
{ auto* I=T->ConstructWidget<UImage>(UImage::StaticClass(),Name); I->SetBrushFromTexture(Texture); Place(C,I,P,Size); return I; }
inline void ScrollStyle(UScrollBox* S,UARRunUIStyle* Style)
{
	S->SetScrollbarThickness({8,8}); S->SetScrollbarPadding(FMargin(0)); S->SetAnimateWheelScrolling(false); S->SetAllowOverscroll(false);
	if (!Style) return; FScrollBarStyle B; B.VerticalBackgroundImage=Style->Brush(TEXT("scroll.track"),true);
	B.VerticalTopSlotImage.DrawAs=B.VerticalBottomSlotImage.DrawAs=B.HorizontalTopSlotImage.DrawAs=B.HorizontalBottomSlotImage.DrawAs=ESlateBrushDrawType::NoDrawType;
	B.NormalThumbImage=Style->Brush(TEXT("scroll.thumb.normal"),true); B.HoveredThumbImage=Style->Brush(TEXT("scroll.thumb.hover"),true); B.DraggedThumbImage=Style->Brush(TEXT("scroll.thumb.pressed"),true); S->SetWidgetBarStyle(B);
}
}
