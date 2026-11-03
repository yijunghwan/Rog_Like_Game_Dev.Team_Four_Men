#include "Acquisition/ARRunViewportLayout.h"
#include "Blueprint/UserWidget.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/PlayerController.h"
#include "SceneView.h"
#include "UnrealClient.h"
#include "Widgets/SViewport.h"

FBox2D ARRunUILayout::CameraRect(const UUserWidget* Widget,const FGeometry& Geometry)
{
	const FVector2D Size=Geometry.GetLocalSize(); const FBox2D Full(FVector2D::ZeroVector,Size);
	const auto* PC=Widget?Widget->GetOwningPlayer():nullptr; const auto* Player=PC?PC->GetLocalPlayer():nullptr;
	const auto* Client=Player?Player->ViewportClient.Get():nullptr; auto* Viewport=Client?Client->Viewport:nullptr;
	const auto SlateViewport=Client?Client->GetGameViewportWidget():nullptr;
	if (!Viewport || !SlateViewport.IsValid()) return Full;
	const FIntPoint Pixels=Viewport->GetSizeXY(); if (Pixels.X<=0 || Pixels.Y<=0) return Full;
	FSceneViewProjectionData Projection; if (!Player->GetProjectionData(Viewport,Projection)) return Full;
	const FIntRect View=Projection.GetConstrainedViewRect(); const auto& ViewGeometry=SlateViewport->GetCachedGeometry();
	if (View.IsEmpty() || ViewGeometry.GetLocalSize().IsNearlyZero()) return Full;
	auto Local=[&](FIntPoint Point)
	{
		const FVector2D ViewLocal=FVector2D(Point)*ViewGeometry.GetLocalSize()/FVector2D(Pixels);
		const FVector2D InWidget=Geometry.AbsoluteToLocal(ViewGeometry.LocalToAbsolute(ViewLocal));
		return FVector2D(FMath::Clamp(InWidget.X,0.,Size.X),FMath::Clamp(InWidget.Y,0.,Size.Y));
	};
	const FBox2D Result(Local(View.Min),Local(View.Max));
	return Result.GetSize().X>1 && Result.GetSize().Y>1?Result:Full;
}
