#include "Foundation/Components/ARBodyCenterComponent.h"

UARBodyCenterComponent::UARBodyCenterComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetCanEverAffectNavigation(false);
}
