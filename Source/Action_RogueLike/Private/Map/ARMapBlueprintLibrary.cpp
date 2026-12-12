#include "Map/ARMapBlueprintLibrary.h"
#include "Map/ARMapRoomHostComponent.h"
#include "Map/ARMapEncounterComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Menu/ARMenuFlowSubsystem.h"

namespace
{
UARMapRuntimeComponent* Progress(AActor* Manager) { return IsValid(Manager) ? Manager->FindComponentByClass<UARMapRuntimeComponent>() : nullptr; }
}
UARMapEncounterComponent* UARMapBlueprintLibrary::GetActorEncounter(AActor* Actor)
{
	const auto* Context = IsValid(Actor) ? Actor->FindComponentByClass<UARMapActorContextComponent>() : nullptr;
	if (!Context) return nullptr;
	// The original weak binding survives external ownership changes without attaching to a newer room.
	return Context->Encounter.Get();
}
FARMapContext UARMapBlueprintLibrary::GetActorMapContext(AActor* Actor)
{
	const auto* Context = IsValid(Actor) ? Actor->FindComponentByClass<UARMapActorContextComponent>() : nullptr;
	return Context ? Context->Context : FARMapContext();
}
bool UARMapBlueprintLibrary::TrackEnemyEffect(AActor* Source,AActor* Effect)
{
	if (!IsValid(Effect)) return false;
	const auto* Context = IsValid(Source) ? Source->FindComponentByClass<UARMapActorContextComponent>() : nullptr;
	if (!Context) return true;
	auto* Encounter = Context->Encounter.Get();
	FARMapFailure Failure;
	const FName Id(*FString::Printf(TEXT("EnemyEffect_%u"),Effect->GetUniqueID()));
	if (IsValid(Encounter) && Encounter->RegisterCombatCleanupActor(Context->Context,Effect,Id,Failure)) return true;
	Effect->Destroy();
	return false;
}
bool UARMapBlueprintLibrary::LegacyStartStage(AActor* Manager)
{
	auto* Runtime = Progress(Manager);
	if (!Runtime) return false;
	int64 Seed = Runtime->InitialSeed;
	if (auto* World = Runtime->GetWorld())
	{
		auto* Instance = World->GetGameInstance();
		if (const auto* Menu = Instance ? Instance->GetSubsystem<UARMenuFlowSubsystem>() : nullptr)
		{
			int64 Override = 0;
			if (Menu->TryReadRunSeed(*World,Override)) Seed = Override;
		}
	}
	return Runtime->StartMapRun(Runtime->InitialFloor,Seed).bAccepted;
}
void UARMapBlueprintLibrary::LegacyRequestMove(AActor* Manager,uint8 Direction)
{
	if (auto* R = Progress(Manager)) R->RequestAdjacentRoom(R->GetContext().RoomInstanceId,Direction);
}
void UARMapBlueprintLibrary::LegacyLoadRoom(AActor* Manager,FIntPoint Coord)
{
	if (auto* R = Progress(Manager))
	{
		const FIntPoint D = Coord - R->GetContext().RoomKey.Coord;
		const FIntPoint Directions[] = {{0,1},{0,-1},{-1,0},{1,0}};
		for (uint8 I = 0; I < 4; ++I) if (Directions[I] == D) { R->RequestAdjacentRoom(R->GetContext().RoomInstanceId,I); break; }
	}
}
bool UARMapBlueprintLibrary::LegacyRequestStageExit(AActor* Manager)
{
	auto* R = Progress(Manager); return R && R->RequestCheckpointRoom(R->GetContext().RoomInstanceId).bAccepted;
}
void UARMapBlueprintLibrary::LegacyConfigureDoors(AActor* Manager)
{
	if (auto* R = Progress(Manager); R && R->GetCurrentHost())
	{
		const auto C = R->GetContext().RoomKey.Coord;
		const auto Map = R->GetLayout();
		if (const auto* Room = Map.Rooms.FindByPredicate([&](const auto& Room) { return Room.Coord == C; })) R->GetCurrentHost()->SetDoors(Room->EntranceMask);
	}
}
TArray<int32> UARMapBlueprintLibrary::LegacyDistances(AActor* Manager)
{
	TArray<int32> Result; if (auto* R = Progress(Manager)) for (const auto& Room : R->GetLayout().Rooms) Result.Add(Room.Distance); return Result;
}
int32 UARMapBlueprintLibrary::LegacyConnectionCount(AActor* Manager,FIntPoint Coord)
{
	if (auto* R = Progress(Manager))
	{
		const auto Map = R->GetLayout();
		if (const auto* Room = Map.Rooms.FindByPredicate([&](const auto& Room) { return Room.Coord == Coord; })) return FMath::CountBits(uint32(Room->EntranceMask));
	}
	return 0;
}
