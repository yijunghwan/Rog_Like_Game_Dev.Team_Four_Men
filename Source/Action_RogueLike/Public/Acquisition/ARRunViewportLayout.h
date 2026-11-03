#pragma once
#include "CoreMinimal.h"
class UUserWidget;
struct FGeometry;

namespace ARRunUILayout
{
	/** Local widget coordinates of the actual camera view, excluding constrained black bars. */
	ACTION_ROGUELIKE_API FBox2D CameraRect(const UUserWidget* Widget,const FGeometry& Geometry);
}
