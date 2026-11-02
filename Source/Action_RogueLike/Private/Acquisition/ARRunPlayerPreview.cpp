#include "Acquisition/ARRunPlayerPreview.h"
#include "Acquisition/ARRunUIComponent.h"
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
	Body=Picture(WidgetTree,PreviewCanvas,{105,10},{64,64},Style?Style->PlayerIdleAtlas.Get():nullptr);
	Blade=Picture(WidgetTree,PreviewCanvas,{131,45},{32,64},nullptr); Blade->SetRenderTransformPivot({.5f,11.f/64.f});
	Blade->SetVisibility(ESlateVisibility::Collapsed);
	return Super::RebuildWidget();
}
void UARRunPlayerPreview::NativeTick(const FGeometry& G,float Delta)
{
	Super::NativeTick(G,Delta); if (!Style || !Body || !Blade || !OwnerConnection || !OwnerConnection->Player()) return;
	const FVector2D Mouse=G.AbsoluteToLocal(FSlateApplication::Get().GetCursorPos())-FVector2D(137,48);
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
	}
	Blade->SetVisibility(Weapon && Blade->GetBrush().GetResourceObject()?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);
	static const FVector2D Hands[8]={{140,53},{148,53},{149,55},{148,56},{147,56},{126,56},{126,55},{129,53}};
	const FVector2D Hand=Hands[Direction]; CastChecked<UCanvasPanelSlot>(Blade->Slot)->SetPosition(Hand-FVector2D(16,11));
	Blade->SetRenderTransformAngle(Direction*45.f-180.f);
	CastChecked<UCanvasPanelSlot>(Blade->Slot)->SetZOrder(Direction==0 || Direction==1 || Direction==7?0:2);
	CastChecked<UCanvasPanelSlot>(Body->Slot)->SetZOrder(1);
}
