#include "Map/ARMapLayoutActor.h"
#include "Map/ARMapActorContract.h"
#include "Components/SceneComponent.h"
AARMapLayoutActor::AARMapLayoutActor()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("LayoutOrigin"));
}
void AARMapLayoutActor::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyPlacementExclusions();
}
void AARMapLayoutActor::ApplyPlacementExclusions()
{
	TArray<UARMapSpawnPointComponent*> Points; GetComponents(Points);
	for (auto* Point:Points)
		if (Point!=GetRootComponent() && ExcludedSpawnPointIds.Contains(Point->MarkerId)) Point->DestroyComponent();
	TArray<UARMapPlacementComponent*> Placements; GetComponents(Placements);
	for (auto* Placement:Placements)
		if (Placement!=GetRootComponent() && ExcludedPlacementIds.Contains(Placement->PlacementId)) Placement->DestroyComponent();
}
