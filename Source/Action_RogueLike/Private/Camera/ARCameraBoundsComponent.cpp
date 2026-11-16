#include "Camera/ARCameraBoundsComponent.h"

UARCameraBoundsComponent::UARCameraBoundsComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetCollisionResponseToAllChannels(ECR_Ignore);
	SetGenerateOverlapEvents(false);
	SetCanEverAffectNavigation(false);
	SetHiddenInGame(true);
	ShapeColor = FColor(70, 210, 230);
	InitBoxExtent(FVector(750., 750., 100.));
}
