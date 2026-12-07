#pragma once
#include "CoreMinimal.h"
#include "PaperFlipbookComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Core/ARBodyCenter.h"

namespace ARPresentation
{
/**
 * Ground-plane offset from the collision centre (actor location = feet since 0.10.0.1) to the visible body centre.
 * Source is the body centre component (ARBody::Offset); actors without one return zero.
 * Body-attached display such as damage numbers and hit effects adds this to an actor-location snapshot.
 */
inline FVector VisualOffset(const AActor* Actor)
{
	return ARBody::Offset(Actor);
}
}
