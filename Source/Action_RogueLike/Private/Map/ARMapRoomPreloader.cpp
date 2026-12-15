#include "Map/ARMapRoomPreloader.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapActorContract.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/SimpleConstructionScript.h"
#include "Engine/SCS_Node.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformTime.h"

namespace
{
void AddPath(TArray<FSoftObjectPath>& Out,const FSoftObjectPath& Path) { if (Path.IsValid()) Out.AddUnique(Path); }
}

void UARMapRoomPreloader::CollectRoomPaths(const UARMapRoomDefinition* Room,TArray<FSoftObjectPath>& Out)
{
	if (!Room) return;
	AddPath(Out,Room->RoomHostClass.ToSoftObjectPath());
	AddPath(Out,Room->LayoutClass.ToSoftObjectPath());
	AddPath(Out,Room->TemplateTileMap.ToSoftObjectPath());
	AddPath(Out,Room->ClearReward.ActorClass.ToSoftObjectPath());
	for (const auto& Extra : Room->ExtraClearRewards) AddPath(Out,Extra.ActorClass.ToSoftObjectPath());
	// MiniMapIcon is not preloaded: the HUD loads it synchronously, and a sync load of a queued package flushes the queue.
	AddPath(Out,Room->RoomMusic.ToSoftObjectPath());
	TArray<FARMapSpawnRule> Rules; FARMapFailure Ignored;
	if (Room->CollectRules(Rules,Ignored))
		for (const FARMapSpawnRule& Rule : Rules)
		{
			for (const FARMapEnemyCandidate& Candidate : Rule.Candidates) if (Candidate.Weight > 0) AddPath(Out,Candidate.EnemyClass.ToSoftObjectPath());
			AddPath(Out,Rule.DeathReward.ActorClass.ToSoftObjectPath());
		}
}

void UARMapRoomPreloader::CollectLayoutPlacementPaths(UClass* LayoutClass,TArray<FSoftObjectPath>& Out)
{
	if (!LayoutClass) return;
	for (UClass* Class = LayoutClass; Class; Class = Class->GetSuperClass())
	{
		const auto* Generated = Cast<UBlueprintGeneratedClass>(Class);
		if (!Generated || !Generated->SimpleConstructionScript) continue;
		for (const USCS_Node* Node : Generated->SimpleConstructionScript->GetAllNodes())
			if (const auto* Placement = Node ? Cast<UARMapPlacementComponent>(Node->ComponentTemplate) : nullptr) AddPath(Out,Placement->ActorClass.ToSoftObjectPath());
	}
	if (const AActor* Defaults = Cast<AActor>(LayoutClass->GetDefaultObject()))
	{
		TArray<UARMapPlacementComponent*> Native; Defaults->GetComponents(Native);
		for (const UARMapPlacementComponent* Placement : Native) if (Placement) AddPath(Out,Placement->ActorClass.ToSoftObjectPath());
	}
}

UARMapRoomPreloader::FEntry* UARMapRoomPreloader::Find(const UARMapRoomDefinition* Room)
{ return Entries.FindByPredicate([&](const FEntry& E) { return E.Room.Get() == Room; }); }
const UARMapRoomPreloader::FEntry* UARMapRoomPreloader::Find(const UARMapRoomDefinition* Room) const
{ return Entries.FindByPredicate([&](const FEntry& E) { return E.Room.Get() == Room; }); }

void UARMapRoomPreloader::RequestRooms(const TArray<UARMapRoomDefinition*>& Rooms,int32 FloorTag)
{
	FStreamableManager& Streamable = UAssetManager::GetStreamableManager();
	int32 Order = 0;
	for (UARMapRoomDefinition* Room : Rooms)
	{
		if (!Room) continue;
		if (FEntry* Existing = Find(Room)) { Existing->Tags.Add(FloorTag); continue; } // Shared room (e.g. the same start room) stays loaded.
		FEntry Entry; Entry.Room = Room; Entry.Tags.Add(FloorTag); Entry.RequestedAt = FPlatformTime::Seconds();
		TArray<FSoftObjectPath> Paths; CollectRoomPaths(Room,Paths);
		if (!Paths.IsEmpty())
		{
			const TWeakObjectPtr<UARMapRoomDefinition> WeakRoom(Room);
			Entry.Handle = Streamable.RequestAsyncLoad(Paths,FStreamableDelegate::CreateWeakLambda(this,[this,WeakRoom]()
			{
				if (FEntry* Loaded = Find(WeakRoom.Get())) RequestPlacements(*Loaded,false);
			}),FMath::Max(0,100 - Order),false,false,TEXT("ARMapRoomPreload ") + Room->GetName());
		}
		++Order;
		Entries.Add(MoveTemp(Entry));
		if (!Entries.Last().Handle.IsValid() || Entries.Last().Handle->HasLoadCompleted()) RequestPlacements(Entries.Last(),false);
	}
}

void UARMapRoomPreloader::RequestPlacements(FEntry& Entry,bool bBlocking)
{
	if (Entry.bPlacementsRequested) { if (bBlocking && Entry.PlacementHandle.IsValid()) Entry.PlacementHandle->WaitUntilComplete(); return; }
	const UARMapRoomDefinition* Room = Entry.Room.Get(); if (!Room) return;
	UClass* Layout = Room->LayoutClass.Get(); // Already loaded by the first handle.
	if (!Layout && !Room->LayoutClass.IsNull()) return;
	Entry.bPlacementsRequested = true;
	TArray<FSoftObjectPath> Paths; CollectLayoutPlacementPaths(Layout,Paths);
	if (Paths.IsEmpty()) return;
	Entry.PlacementHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,FStreamableDelegate(),50,false,false,TEXT("ARMapRoomPreload placements ") + Room->GetName());
	if (bBlocking && Entry.PlacementHandle.IsValid()) Entry.PlacementHandle->WaitUntilComplete();
}

double UARMapRoomPreloader::WaitForRoom(UARMapRoomDefinition* Room)
{
	FEntry* Entry = Find(Room); if (!Entry) return 0;
	const double Start = FPlatformTime::Seconds();
	if (Entry->Handle.IsValid() && !Entry->Handle->HasLoadCompleted()) Entry->Handle->WaitUntilComplete();
	if ((Entry = Find(Room)) != nullptr) RequestPlacements(*Entry,true);
	return FPlatformTime::Seconds() - Start;
}

bool UARMapRoomPreloader::IsRoomLoaded(UARMapRoomDefinition* Room) const
{
	const FEntry* Entry = Find(Room); if (!Entry) return false;
	const bool bMain = !Entry->Handle.IsValid() || Entry->Handle->HasLoadCompleted();
	const bool bPlacements = Entry->bPlacementsRequested && (!Entry->PlacementHandle.IsValid() || Entry->PlacementHandle->HasLoadCompleted());
	return bMain && bPlacements;
}

int32 UARMapRoomPreloader::GetPendingCount() const
{
	int32 Count = 0; for (const FEntry& E : Entries) Count += E.Room.IsValid() && !IsRoomLoaded(E.Room.Get()); return Count;
}

void UARMapRoomPreloader::Release(FEntry& Entry)
{
	if (Entry.Handle.IsValid()) { Entry.Handle->ReleaseHandle(); Entry.Handle.Reset(); }
	if (Entry.PlacementHandle.IsValid()) { Entry.PlacementHandle->ReleaseHandle(); Entry.PlacementHandle.Reset(); }
}

void UARMapRoomPreloader::ReleaseOtherFloors(int32 KeepFloorTag)
{
	for (int32 I = Entries.Num() - 1; I >= 0; --I)
	{
		const bool bKeep = Entries[I].Tags.Contains(KeepFloorTag);
		Entries[I].Tags.Reset(); if (bKeep) { Entries[I].Tags.Add(KeepFloorTag); continue; }
		Release(Entries[I]); Entries.RemoveAt(I);
	}
}

void UARMapRoomPreloader::ReleaseFloor(int32 FloorTag)
{
	for (int32 I = Entries.Num() - 1; I >= 0; --I)
	{
		Entries[I].Tags.Remove(FloorTag);
		if (Entries[I].Tags.IsEmpty()) { Release(Entries[I]); Entries.RemoveAt(I); }
	}
}

bool UARMapRoomPreloader::IsRoomPending(UARMapRoomDefinition* Room) const
{
	return Find(Room) != nullptr && !IsRoomLoaded(Room);
}

void UARMapRoomPreloader::ReleaseAll()
{
	for (FEntry& Entry : Entries) Release(Entry);
	Entries.Empty();
}

void UARMapRoomPreloader::BeginDestroy()
{
	ReleaseAll();
	Super::BeginDestroy();
}
