#include "Map/ARMapPersistentActor.h"
#include "Components/SceneComponent.h"
#include "Engine/DataAsset.h"

AARMapPersistentActor::AARMapPersistentActor()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	State = CreateDefaultSubobject<UARMapActorState>(TEXT("MapState"));
}
bool AARMapPersistentActor::CaptureMapActorState_Implementation(UObject* Outer,UARMapActorState*& Out)
{
	if (!State || !Outer) return false;
	Out = DuplicateObject<UARMapActorState>(State,Outer); Out->Transform = GetActorTransform(); return true;
}
bool AARMapPersistentActor::RestoreMapActorState_Implementation(UARMapActorState* Saved)
{
	if (!Saved || Saved->Version != 1) return false;
	State = DuplicateObject<UARMapActorState>(Saved,this); return true;
}
void AARMapPersistentActor::SetMapActorActive_Implementation(bool bActive)
{
	const bool Enabled = bActive && State && !State->bConsumed;
	SetActorHiddenInGame(!Enabled); SetActorEnableCollision(Enabled); SetActorTickEnabled(Enabled);
}
void AARMapPersistentActor::BeginMapCleanup_Implementation(FName) { SetMapActorActive_Implementation(false); }
bool AARMapPersistentActor::PrepareMapReward_Implementation(FName Key,UDataAsset* Config,UARMapActorState* Saved)
{
	MapRewardKey = Key; MapRewardConfig = Config; return !Saved || RestoreMapActorState_Implementation(Saved);
}
