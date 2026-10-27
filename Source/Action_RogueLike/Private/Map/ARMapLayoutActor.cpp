#include "Map/ARMapLayoutActor.h"
#include "Components/SceneComponent.h"
AARMapLayoutActor::AARMapLayoutActor()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("LayoutOrigin"));
}
