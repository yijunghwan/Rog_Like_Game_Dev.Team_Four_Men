#pragma once
#include "CoreMinimal.h"
#include "Map/ARMapActorContract.h"

namespace ARMapState
{
	// Accept values, assets/classes, and owned nested state only. Reject live world references.
	bool Validate(const UARMapActorState* State);
}
