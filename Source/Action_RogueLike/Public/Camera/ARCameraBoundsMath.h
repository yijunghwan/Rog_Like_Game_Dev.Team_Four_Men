#pragma once

#include "CoreMinimal.h"

/** Stateless camera geometry. The room component supplies only transform and extents. */
namespace ARCameraBounds
{
	ACTION_ROGUELIKE_API bool ConstrainOrthoView(const FTransform& Transform, const FVector& Extent,
		const FVector& CameraOffset, const FRotator& CameraRotation, float ViewWidth, float AspectRatio,
		const FVector& DesiredAnchor, FVector& Result, bool& bViewFits);
}
