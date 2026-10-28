#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Map/ARMapTypes.h"
#include "ARMapTemplateTiles.generated.h"

class UARMapRoomDefinition;

/** Applies the same optional authored tile cells in editor previews and gameplay. */
UCLASS()
class ACTION_ROGUELIKE_API UARMapTemplateTiles : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	// The Blueprint editor can construct an empty 4x4 transient map on an inherited
	// component. Recover a valid source before the room's generation graph runs.
	static bool EnsureRoomTileSource(AActor* Room,UARMapRoomDefinition* Definition,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|방", meta=(DisplayName="제작한 방 타일 적용"))
	static bool ApplyRoomTiles(AActor* Room,UARMapRoomDefinition* Definition,FARMapFailure& Failure);
};
