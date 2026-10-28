#pragma once
#include "CoreMinimal.h"
#include "Map/ARMapDefinition.h"

class UWorld;

namespace ARMapPlacement
{
	// Caller registers original context before FinishSpawning. No BeginPlay runs inside this helper.
	AActor* SpawnDeferred(UWorld* World,UClass* Class,const FTransform& Origin,AActor* Owner,
		const FARMapPlacementSafety& Safety,FARMapFailure& Failure,bool* bTemporarilyBlocked = nullptr);
}
