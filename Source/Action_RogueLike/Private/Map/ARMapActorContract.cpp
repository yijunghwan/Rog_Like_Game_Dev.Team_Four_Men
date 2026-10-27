#include "Map/ARMapActorContract.h"
#include "Engine/DataAsset.h"
#include "Map/ARMapEncounterComponent.h"

void UARMapActorContextComponent::BeginPlay()
{
	Super::BeginPlay();
	if (Encounter.IsValid()) Encounter->NoteEnemyBeginPlay(GetOwner());
}
bool IARMapActorContract::CaptureMapActorState_Implementation(UObject*, UARMapActorState*&) { return false; }
bool IARMapActorContract::RestoreMapActorState_Implementation(UARMapActorState*) { return false; }
void IARMapActorContract::SetMapActorActive_Implementation(bool) {}
void IARMapActorContract::BeginMapCleanup_Implementation(FName) {}
bool IARMapActorContract::PrepareMapReward_Implementation(FName,UDataAsset*,UARMapActorState*) { return true; }
