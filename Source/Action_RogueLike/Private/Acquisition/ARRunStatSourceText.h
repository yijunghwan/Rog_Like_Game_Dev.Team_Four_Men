#pragma once
#include "CoreMinimal.h"
#include "Foundation/Core/ARFoundationTypes.h"
class AARPlayerCharacter;
// Presentation-only read of current modifiers; does not change stat ownership/rules.
FString ARRunStatSourceText(AARPlayerCharacter* Player,EARStatType Type);
