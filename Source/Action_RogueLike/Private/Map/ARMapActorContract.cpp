#include "Map/ARMapActorContract.h"
#include "Engine/DataAsset.h"
bool IARMapActorContract::CaptureMapActorState_Implementation(UObject*, UARMapActorState*&) { return false; }
bool IARMapActorContract::RestoreMapActorState_Implementation(UARMapActorState*) { return false; }
void IARMapActorContract::SetMapActorActive_Implementation(bool) {}
void IARMapActorContract::BeginMapCleanup_Implementation(FName) {}
bool IARMapActorContract::PrepareMapReward_Implementation(FName,UDataAsset*,UARMapActorState*) { return true; }
