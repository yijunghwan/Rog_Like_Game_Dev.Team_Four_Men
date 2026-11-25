#pragma once
#include "CoreMinimal.h"
#include "PaperFlipbookComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"

namespace ARPresentation
{
/**
 * Ground-plane offset from the player's collision centre (actor location) to the visible body sprite.
 * Zero while the sprite stays at the actor origin (0.7.1.4); used once the collision centre moves to the feet. Body-attached display such as damage numbers adds this. Other actors: zero.
 */
inline FVector VisualOffset(const AActor* Actor)
{
	const auto* Player=Cast<AARPlayerCharacter>(Actor);
	const auto* Sprite=Player?Player->GetSprite():nullptr;
	if (!Sprite) return FVector::ZeroVector;
	FVector Offset=Sprite->GetComponentLocation()-Player->GetActorLocation(); Offset.Z=0;
	return Offset;
}
}
