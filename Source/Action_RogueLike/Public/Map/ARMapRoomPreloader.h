#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "ARMapRoomPreloader.generated.h"

class UARMapRoomDefinition;
struct FStreamableHandle;

/**
 * 0.8.0.2: Loads the assets of every room a floor can use in the background and keeps them while the floor lasts.
 * Room staging still calls LoadSynchronous; a finished handle makes those calls return already-loaded objects.
 * An unfinished room is completed with WaitUntilComplete (same blocking cost as before, never worse).
 */
UCLASS()
class ACTION_ROGUELIKE_API UARMapRoomPreloader : public UObject
{
	GENERATED_BODY()
public:
	/** Starts requests for the given rooms (duplicates and already-requested rooms are skipped). Order = priority (first = highest). */
	void RequestRooms(const TArray<UARMapRoomDefinition*>& Rooms, int32 FloorTag);
	/** Blocks until this room's assets are loaded. Returns seconds spent waiting (0 when already complete or not requested). */
	double WaitForRoom(UARMapRoomDefinition* Room);
	bool IsRoomLoaded(UARMapRoomDefinition* Room) const;
	/** Requested here and not finished yet. */
	bool IsRoomPending(UARMapRoomDefinition* Room) const;
	/** Removes every other floor tag; rooms left without a tag are released. Rooms shared with the kept floor stay. */
	void ReleaseOtherFloors(int32 KeepFloorTag);
	/** Removes one floor tag (e.g. a failed floor change); rooms left without a tag are released. */
	void ReleaseFloor(int32 FloorTag);
	void ReleaseAll();
	int32 GetPendingCount() const;
	int32 GetRequestedCount() const { return Entries.Num(); }
	virtual void BeginDestroy() override;

	/** Soft paths a room needs: host/layout classes, tile map, rewards, enemy candidates, icon and music. */
	static void CollectRoomPaths(const UARMapRoomDefinition* Room, TArray<FSoftObjectPath>& Out);
	/** Placement actor classes authored in a loaded layout Blueprint (SCS templates and native defaults). */
	static void CollectLayoutPlacementPaths(UClass* LayoutClass, TArray<FSoftObjectPath>& Out);

private:
	struct FEntry
	{
		TWeakObjectPtr<UARMapRoomDefinition> Room;
		TSharedPtr<FStreamableHandle> Handle;
		TSharedPtr<FStreamableHandle> PlacementHandle;
		TSet<int32> Tags;
		double RequestedAt = 0;
		bool bPlacementsRequested = false;
	};
	TArray<FEntry> Entries;
	FEntry* Find(const UARMapRoomDefinition* Room);
	const FEntry* Find(const UARMapRoomDefinition* Room) const;
	void RequestPlacements(FEntry& Entry, bool bBlocking);
	static void Release(FEntry& Entry);
};
