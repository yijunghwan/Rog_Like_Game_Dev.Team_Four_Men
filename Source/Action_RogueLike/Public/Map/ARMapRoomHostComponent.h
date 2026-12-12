#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Map/ARMapRuntimeRecords.h"
#include "ARMapRoomHostComponent.generated.h"

class UARMapRuntimeComponent;
class UARMapRoomArtComponent;

USTRUCT()
struct FARMapOwnedActor
{
	GENERATED_BODY()
	UPROPERTY() TWeakObjectPtr<AActor> Actor;
	UPROPERTY() FName Id;
	UPROPERTY() EARMapActorRole Role = EARMapActorRole::Environment;
	UPROPERTY() bool bSave = false;
};

/** Adapter component on existing RoomBase_XY. Native progress never owns the tile implementation. */
UCLASS(ClassGroup=(Map), meta=(BlueprintSpawnableComponent, DisplayName="맵 방 호스트"))
class ACTION_ROGUELIKE_API UARMapRoomHostComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	bool Prepare(UARMapRuntimeComponent* Runtime, UARMapRoomDefinition* Definition, const FARMapContext& Context,
		int32 EntranceMask, const FARMapRoomRecord& Record, FARMapFailure& Failure);
	bool Capture(TArray<FARMapSavedActor>& States, FARMapFailure& Failure) const;
	void SetRoomActive(bool bActive);
	void ActivateTerrainOnly();
	void Cleanup(FName Reason);
	void CombatCleanup();
	bool EntryLocation(uint8 Direction, FVector& Location) const;
	void SetDoors(int32 EntranceMask);
	void SetLocked(bool bLocked);
	UFUNCTION(BlueprintCallable, Category="맵|등록", meta=(DisplayName="방 귀속 객체 등록"))
	bool RegisterActor(AActor* Actor, FName LogicalId, EARMapActorRole Role, bool bSaveState, FARMapFailure& Failure);
	bool UnregisterActor(AActor* Actor,FName LogicalId,AActor* NewOwner,FARMapFailure& Failure);
	UFUNCTION(BlueprintPure, Category="맵|문맥", meta=(DisplayName="방 원래 문맥 조회")) FARMapContext GetContext() const { return RoomContext; }
	UARMapRoomArtComponent* GetRoomArt() const { return Art; }
	UFUNCTION(BlueprintPure, Category="맵|검사", meta=(DisplayName="소환점 실제 위치 조회")) bool GetMarker(FName Id, FTransform& Transform) const;
	TArray<FName> FindMarkers(FName RuleId) const;
	bool SpawnClearReward(const FARMapRoomRecord& Record,FARMapFailure& Failure);
	bool SpawnManagedReward(const FARMapSavedReward& Reward,const FARMapRoomRecord& Record,FARMapFailure& Failure);
	bool HasAttemptedReward(FName Id) const { return AttemptedRewards.Contains(Id); }
private:
	UPROPERTY() TObjectPtr<UARMapRuntimeComponent> Manager;
	UPROPERTY() TObjectPtr<UARMapRoomDefinition> RoomDefinition;
	UPROPERTY() FARMapContext RoomContext;
	UPROPERTY() TObjectPtr<AActor> Layout;
	UPROPERTY() TObjectPtr<UARMapRoomArtComponent> Art;
	UPROPERTY() TArray<FARMapOwnedActor> Owned;
	TMap<FName,FTransform> Markers;
	TMap<FName,FName> MarkerRules;
	TSet<FName> AttemptedRewards;
	bool bPreparing = false;
	bool bCleaning = false;
	mutable bool bCapturing = false;
	bool RestoreActor(AActor* Actor,const FARMapSavedActor& Saved,FARMapFailure& Failure);
};
