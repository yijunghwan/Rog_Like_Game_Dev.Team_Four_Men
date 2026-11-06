#include "Acquisition/ARRunUIComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Rendering/DrawElements.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SNullWidget.h"
#include "Acquisition/ARRunCursorView.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Widgets/SViewport.h"
#include "Framework/Application/IInputProcessor.h"
#include "Framework/Application/SlateApplication.h"
#include "InputCoreTypes.h"

namespace ARRunCursorPrivate
{
class SCursor;
class FClickObserver final : public IInputProcessor
{
public:
	explicit FClickObserver(TWeakPtr<SCursor> InCursor) : Cursor(InCursor) {}
	virtual void Tick(float,FSlateApplication&,TSharedRef<ICursor>) override {}
	virtual bool HandleMouseButtonDownEvent(FSlateApplication&,const FPointerEvent& Event) override;
	virtual bool HandleMouseButtonUpEvent(FSlateApplication&,const FPointerEvent& Event) override;
	virtual bool HandleMouseButtonDoubleClickEvent(FSlateApplication& App,const FPointerEvent& Event) override { return HandleMouseButtonDownEvent(App,Event); }
	virtual const TCHAR* GetDebugName() const override { return TEXT("RunCursorClickObserver"); }
private:
	TWeakPtr<SCursor> Cursor;
};
class SCursor final : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SCursor) {} SLATE_ARGUMENT(TWeakObjectPtr<UARRunUIComponent>,Connection) SLATE_ARGUMENT(TWeakObjectPtr<UARRunCursorView>,AimView) SLATE_ARGUMENT(TWeakObjectPtr<UARRunCursorView>,MenuView) SLATE_END_ARGS()
	void Construct(const FArguments& Args) { Connection=Args._Connection; AimView=Args._AimView; MenuView=Args._MenuView; SetVisibility(EVisibility::HitTestInvisible); SetCanTick(true); }
	virtual ~SCursor() override { StopObserving(); }
	void StartObserving()
	{
		Observer=MakeShared<FClickObserver>(SharedThis(this)); FSlateApplication::Get().RegisterInputPreProcessor(Observer);
	}
	void StopObserving()
	{
		if (Observer && FSlateApplication::IsInitialized()) FSlateApplication::Get().UnregisterInputPreProcessor(Observer);
		Observer.Reset(); ResetClick();
	}
	void ResetClick() { ClickTime=-1; ReleaseTime=-1; ClickImage.Reset(); ActiveButton=FKey(); }
	void Click(const FPointerEvent& Event)
	{
		if (Event.GetEffectingButton()!=EKeys::LeftMouseButton && Event.GetEffectingButton()!=EKeys::RightMouseButton) return;
		bool bMenu=false; const auto S=Connection.IsValid()?Connection->GetPixelCursorStyle(bMenu):FARRunCursorStyle{};
		if (!bMenu || !S.bAnimateClicks || !S.Image) return;
		const auto* World=Connection->GetWorld(); auto* View=World?World->GetGameViewport():nullptr;
		const auto ViewWidget=View?View->GetGameViewportWidget():nullptr;
		if (!ViewWidget || !ViewWidget->GetCachedGeometry().GetLayoutBoundingRect().ContainsPoint(Event.GetScreenSpacePosition())) return;
		ClickTime=FPlatformTime::Seconds(); ReleaseTime=-1; ActiveButton=Event.GetEffectingButton();
		ClickImage=S.Image; Invalidate(EInvalidateWidgetReason::Paint);
	}
	void Release(const FPointerEvent& Event)
	{
		if (ClickTime<0 || ActiveButton!=Event.GetEffectingButton()) return;
		// A quick click still has a readable pressed state. A held button stays
		// depressed; releasing it starts the return instead of another animation.
		ReleaseTime=FMath::Max(FPlatformTime::Seconds(),ClickTime+.055); ActiveButton=FKey();
		Invalidate(EInvalidateWidgetReason::Paint);
	}
	float ClickProgress() const
	{
		bool bMenu=false; const auto S=Connection.IsValid()?Connection->GetPixelCursorStyle(bMenu):FARRunCursorStyle{};
		if (!bMenu || !S.bAnimateClicks || ClickTime<0 || ClickImage.Get()!=S.Image) return -1;
		const double Now=FPlatformTime::Seconds();
		if (ReleaseTime<0 || Now<ReleaseTime) return .2f;
		const double Phase=.32+(Now-ReleaseTime)/(.7*FMath::Clamp(S.ClickDuration,.05f,.5f))*.68;
		return Phase<1?float(Phase):-1;
	}
	virtual void Tick(const FGeometry& G,double Time,float Delta) override
	{
		SCompoundWidget::Tick(G,Time,Delta);
        bool Menu=false;if(Connection.IsValid())Connection->GetPixelCursorStyle(Menu);
        auto* View=Menu?MenuView.Get():AimView.Get();
        if(View){if(ActiveView.Get()!=View){ActiveView=View;ChildSlot[View->TakeWidget()];Invalidate(EInvalidateWidgetReason::Layout);}View->ApplyClick(ClickProgress());}
		if (ClickTime>=0) { Invalidate(EInvalidateWidgetReason::Paint); if (ClickProgress()<0) ResetClick(); }
	}
	FARRunCursorStyle Appearance() const { bool bMenu=false; return Connection.IsValid()?Connection->GetPixelCursorStyle(bMenu):FARRunCursorStyle{}; }
	virtual FVector2D ComputeDesiredSize(float) const override
	{
		if(auto* View=ActiveView.Get()){View->ForceLayoutPrepass();return View->GetDesiredSize();}
		const auto S=Appearance();
		if (!S.Image || S.Image->GetSizeX()<1) return FVector2D(32,32);
		const FVector2D Native(S.Image->GetSizeX(),S.Image->GetSizeY());
		const double Scale=S.DisplayWidth>0?double(FMath::Clamp(S.DisplayWidth,1,256))/Native.X:double(FMath::Clamp(S.PixelScale,1,4));
		return Native*Scale;
	}
	virtual int32 OnPaint(const FPaintArgs& Args,const FGeometry& G,const FSlateRect& Clip,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle& Style,bool Enabled) const override
	{
		if(ActiveView.IsValid())return SCompoundWidget::OnPaint(Args,G,Clip,Out,Layer,Style,Enabled);
		const auto S=Appearance(); if (!S.Image || S.Image->GetSizeX()<1 || S.Image->GetSizeY()<1) return Layer;
		const FVector2D Native(S.Image->GetSizeX(),S.Image->GetSizeY()),Draw=G.GetLocalSize();
		const FVector2D Hotspot(FMath::Clamp(S.Hotspot.X,0.,Native.X-1),FMath::Clamp(S.Hotspot.Y,0.,Native.Y-1));
		// Slate centres software cursors at the pointer. Compensate to put the actual
		// source-pixel hotspot at that position; never move the pointer or aim.
		FSlateBrush Brush; Brush.SetResourceObject(S.Image); Brush.ImageSize=Native; Brush.DrawAs=ESlateBrushDrawType::Image;
		const float Phase=ClickProgress();
		const float Return=Phase>=.32f?FMath::Clamp((Phase-.32f)/.68f,0.f,1.f):0.f;
		const float Press=Phase<0?0:Phase<.32f?1:FMath::Max(0.f,1-Return*2.5f);
		const float Bounce=Phase>=.32f?.0275f*FMath::Sin(Return*PI):0;
		const float Shine=Phase>=.32f?FMath::Sin(Return*PI):0;
		// Contract around the exact source-pixel hotspot: the tip stays on the
		// click position while the gem visibly presses in and springs back.
		const FVector2D AnimatedDraw=Draw*(1-.12f*Press+Bounce);
		const FVector2D At=Draw*.5-Hotspot*AnimatedDraw/Native;
		const FLinearColor Tint(1-.5f*Press+.22f*Shine,1-.36f*Press+.22f*Shine,1-.18f*Press+.18f*Shine,1);
		FSlateDrawElement::MakeBox(Out,Layer,G.ToPaintGeometry(AnimatedDraw,FSlateLayoutTransform(At)),&Brush,ESlateDrawEffect::None,Tint);
		if (Shine>0)
		{
			// A small facet glint in native pixels; canvas and the pointer tip never move.
			FSlateBrush Dot; Dot.DrawAs=ESlateBrushDrawType::Image;
			const FVector2D Pixel=AnimatedDraw/Native;
			const int32 Step=FMath::Clamp(FMath::FloorToInt((Phase-.2f)*5),0,3);
			for (const FIntPoint P:{FIntPoint(14+Step,14+Step),FIntPoint(15+Step,14+Step),FIntPoint(14+Step,15+Step)})
				FSlateDrawElement::MakeBox(Out,Layer+1,G.ToPaintGeometry(Pixel,FSlateLayoutTransform(At+FVector2D(P.X,P.Y)*Pixel)),&Dot,ESlateDrawEffect::None,FLinearColor(1,.96f,.76f,.8f*Shine));
		}
		return Layer+1;
	}
private:
	TWeakObjectPtr<UARRunUIComponent> Connection;
 TWeakObjectPtr<UARRunCursorView> AimView,MenuView,ActiveView;
	TSharedPtr<IInputProcessor> Observer;
	TWeakObjectPtr<UTexture2D> ClickImage;
	double ClickTime=-1;
	double ReleaseTime=-1;
	FKey ActiveButton;
};
bool FClickObserver::HandleMouseButtonDownEvent(FSlateApplication&,const FPointerEvent& Event)
{
	if (auto Pinned=Cursor.Pin()) Pinned->Click(Event);
	return false; // Observe only: the original button, context menu and game still receive the event.
}
bool FClickObserver::HandleMouseButtonUpEvent(FSlateApplication&,const FPointerEvent& Event)
{
	if (auto Pinned=Cursor.Pin()) Pinned->Release(Event);
	return false;
}
}

float UARRunUIComponent::GetPixelCursorClickProgress() const
{
	return PixelCursorSlate?StaticCastSharedPtr<ARRunCursorPrivate::SCursor>(PixelCursorSlate)->ClickProgress():-1;
}

FARRunCursorStyle UARRunUIComponent::GetPixelCursorStyle(bool& bMenu) const
{
	bMenu=Player() && Player()->GetUIManagerComponent()->IsScreenOpen();
	return Style?(bMenu?Style->MenuCursor:Style->AimCursor):FARRunCursorStyle{};
}
void UARRunUIComponent::UpdatePixelCursor()
{
	auto* P=Player(); auto* PC=P?Cast<APlayerController>(P->GetController()):nullptr;
	auto* View=GetWorld()?GetWorld()->GetGameViewport():nullptr;
	if (!bEnabled || !Style || !Style->bUsePixelCursors || !Style->AimCursor.Image || !Style->MenuCursor.Image || !PC || !PC->IsLocalController() || PC->GetPawn()!=P || !View)
	{ ReleasePixelCursor(); return; }
	if (CursorViewport!=View) ReleasePixelCursor();
	if (!PixelCursorSlate)
	{
		CursorViewport=View; bPreviousSoftwareCursors=View->GetIsUsingSoftwareCursorWidgets();
		UARRunCursorView* Aim=nullptr;UARRunCursorView* Menu=nullptr;
        if(Style->bUseDesignerViews){for(const FName Key:{FName(TEXT("cursor.aim")),FName(TEXT("cursor.menu"))})if(const auto* Class=Style->DesignerParts.Find(Key)){auto* V=CreateWidget<UARRunCursorView>(PC,Class->LoadSynchronous());DesignerCursors.Add(V);if(Key==TEXT("cursor.aim"))Aim=V;else Menu=V;}}
        const auto Cursor=SNew(ARRunCursorPrivate::SCursor).Connection(this).AimView(Aim).MenuView(Menu); PixelCursorSlate=Cursor; Cursor->StartObserving();
		for (int32 I=int32(EMouseCursor::Default); I<int32(EMouseCursor::TotalCursorCount); ++I)
		{
			const auto Type=static_cast<EMouseCursor::Type>(I);
			PreviousCursorWidgets.Add(I,View->GetSoftwareCursorWidget(Type)); View->SetSoftwareCursorWidget(Type,PixelCursorSlate);
		}
		View->SetUseSoftwareCursorWidgets(true);
	}
	bool bMenu=false; const auto Next=GetPixelCursorStyle(bMenu);
	if (Next.Image!=LastCursorStyle.Image || Next.Hotspot!=LastCursorStyle.Hotspot || Next.PixelScale!=LastCursorStyle.PixelScale || Next.DisplayWidth!=LastCursorStyle.DisplayWidth || bMenu!=bLastCursorMenu)
	{
		StaticCastSharedPtr<ARRunCursorPrivate::SCursor>(PixelCursorSlate)->ResetClick();
		LastCursorStyle=Next; bLastCursorMenu=bMenu; PixelCursorSlate->Invalidate(EInvalidateWidgetReason::LayoutAndVolatility);
	}
}
void UARRunUIComponent::ReleasePixelCursor()
{
	if (PixelCursorSlate) StaticCastSharedPtr<ARRunCursorPrivate::SCursor>(PixelCursorSlate)->StopObserving();
	if (auto* View=CursorViewport.Get(); View && PixelCursorSlate)
	{
		bool bOwnsAll=true;
		for (const auto& Old:PreviousCursorWidgets)
		{
			const auto Type=static_cast<EMouseCursor::Type>(Old.Key);
			if (View->GetSoftwareCursorWidget(Type)==PixelCursorSlate) View->SetSoftwareCursorWidget(Type,Old.Value);
			else bOwnsAll=false; // Preserve a later owner's cursor replacement.
		}
		if (bOwnsAll) View->SetUseSoftwareCursorWidgets(bPreviousSoftwareCursors);
	}
	PreviousCursorWidgets.Empty(); PixelCursorSlate.Reset(); DesignerCursors.Reset(); CursorViewport.Reset(); LastCursorStyle={};
}
