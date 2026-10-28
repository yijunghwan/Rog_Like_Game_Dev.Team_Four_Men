#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ARMapLayoutActor.generated.h"

/** Stable identity root. A spawn point must never become the actor's transform root. */
UCLASS(Blueprintable, meta=(DisplayName="맵 내부 배치 BP 기반"))
class ACTION_ROGUELIKE_API AARMapLayoutActor : public AActor
{
	GENERATED_BODY()
public:
	AARMapLayoutActor();
};
