#include "Acquisition/ARRunPlayerPreview.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARRunWeaponPreviewDefinition.h"
#include "ARRunUIPrimitives.h"
#include "Components/CanvasPanelSlot.h"
#include "Engine/Texture2D.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Framework/Application/SlateApplication.h"

void UARRunPlayerPreview::Configure(UARRunUIComponent* C,UARRunUIStyle* T) { OwnerConnection=C; Style=T; }
TSharedRef<SWidget> UARRunPlayerPreview::RebuildWidget()
{
	using namespace ARRunPixelUI;
	PreviewCanvas=Canvas(WidgetTree); WidgetTree->RootWidget=PreviewCanvas;
	SetClipping(EWidgetClipping::ClipToBoundsAlways); PreviewCanvas->SetClipping(EWidgetClipping::ClipToBoundsAlways);
	Body=Picture(WidgetTree,PreviewCanvas,{0,0},{64,64},Style?Style->PlayerIdleAtlas.Get():nullptr,TEXT("PreviewBody"),false);
	Blade=Picture(WidgetTree,PreviewCanvas,{0,0},{64,128},nullptr,TEXT("PreviewBlade")); Blade->SetRenderTransformPivot({.5f,11.f/64.f});
	Blade->SetVisibility(ESlateVisibility::Collapsed);
	return Super::RebuildWidget();
}
void UARRunPlayerPreview::NativeTick(const FGeometry& G,float Delta)
{
	Super::NativeTick(G,Delta); if (!Style || !Body || !Blade || !OwnerConnection || !OwnerConnection->Player()) return;
	const FVector2D Center=G.GetLocalSize()*.5f;
	CastChecked<UCanvasPanelSlot>(Body->Slot)->SetPosition(Center-FVector2D(32,32));
	const FVector2D Mouse=G.AbsoluteToLocal(FSlateApplication::Get().GetCursorPos())-Center;
	const float Angle=FMath::RadiansToDegrees(FMath::Atan2(Mouse.Y,Mouse.X));
	const int32 Direction=(FMath::RoundToInt((Angle+90.f)/45.f)+8)%8;
	PreviewDirection=Direction;
	if (auto* Atlas=Style->PlayerIdleAtlas.Get())
	{
		const int32 Frame=FMath::FloorToInt(FPlatformTime::Seconds()*Style->PlayerIdleFPS)%FMath::Max(1,Style->PlayerIdleFrameCount);
		FSlateBrush B; B.SetResourceObject(Atlas); B.ImageSize=FVector2D(32,32);
		B.SetUVRegion(FBox2f(FVector2f(Frame*32.f/Atlas->GetSizeX(),Direction*32.f/Atlas->GetSizeY()),FVector2f((Frame+1)*32.f/Atlas->GetSizeX(),(Direction+1)*32.f/Atlas->GetSizeY()))); Body->SetBrush(B);
	}
	auto* Weapon=OwnerConnection->Player()->GetLoadoutComponent()->GetEquippedWeapon();
	if (Weapon && WeaponId!=Weapon->GetInstanceId())
	{
		WeaponId=Weapon->GetInstanceId(); const auto* Def=Weapon->GetItemDefinition();
		Blade->SetBrushFromTexture(Def?Def->InventoryPreviewTexture.LoadSynchronous():nullptr);
		WeaponPose=Def?Def->InventoryPreviewPose.LoadSynchronous():nullptr; bAngleReady=false;
	}
	const bool bShow=Weapon && Blade->GetBrush().GetResourceObject() && WeaponPose && WeaponPose->Poses.Num()==8;
	Blade->SetVisibility(bShow?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
	if (!Weapon) { WeaponId.Invalidate(); WeaponPose=nullptr; bAngleReady=false; }
	if (bShow)
	{
		if (!bAngleReady) { DisplayAngle=Angle; bAngleReady=true; }
		else DisplayAngle=FMath::FixedTurn(DisplayAngle,Angle,FMath::Max(0.f,Delta)*WeaponPose->TurnSpeed);
		float DirectionFloat=FMath::Fmod((DisplayAngle+90.f)/45.f+16.f,8.f); const int32 A=FMath::FloorToInt(DirectionFloat)%8,B=(A+1)%8; const float Alpha=DirectionFloat-FMath::FloorToFloat(DirectionFloat);
		const auto& First=WeaponPose->Poses[A]; const auto& Next=WeaponPose->Poses[B];
		if (!First.bValid || !Next.bValid) { Blade->SetVisibility(ESlateVisibility::Collapsed); return; }
		const FVector2D Size=FMath::Lerp(First.Size,Next.Size,Alpha)*2, Pivot=FMath::Lerp(First.Pivot,Next.Pivot,Alpha);
		const FVector2D Hand=Center+FMath::Lerp(First.GripOffset,Next.GripOffset,Alpha)*2;
		auto* Cell=CastChecked<UCanvasPanelSlot>(Blade->Slot); Cell->SetPosition(Hand-Pivot*Size); Cell->SetSize(Size);
		Blade->SetRenderTransformPivot(Pivot); Blade->SetRenderTransformAngle(First.AngleDegrees+FMath::FindDeltaAngleDegrees(First.AngleDegrees,Next.AngleDegrees)*Alpha);
		Cell->SetZOrder((Alpha<.5f?First:Next).bInFront?2:0);
	}
	CastChecked<UCanvasPanelSlot>(Body->Slot)->SetZOrder(1);
}
