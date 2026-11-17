#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Foundation/Characters/ARBaseEnemy.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapRuntimeRecords.h"
#include "PaperTileLayer.h"
#include "ARMapRuntimeTestLibrary.generated.h"

struct FARCombatDamageResult;
class UARMapEncounterComponent;
class UARMapRuntimeComponent;
class UPaperTileMap;
class UARCameraBoundsComponent;

USTRUCT(BlueprintType)
struct FMapProbeResult
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly) bool bSuccess = false;
	UPROPERTY(BlueprintReadOnly) FGuid Handle;
	UPROPERTY(BlueprintReadOnly) FARMapSpawnPlan Plan;
	UPROPERTY(BlueprintReadOnly) FARMapFailure Failure;
};

/** Editor-only fixture. No saved game asset references these classes. */
UCLASS()
class ACTION_ROGUELIKEEDITOR_API AMapRuntimeProbeEnemy : public AARBaseEnemy
{
	GENERATED_BODY()
public:
	AMapRuntimeProbeEnemy();
	virtual void BeginPlay() override;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bDieOnBeginPlay = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bSpawnOnDeath = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) bool bDestroySelfOnDeath = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) float ChildDelaySeconds = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TObjectPtr<UARMapSpawnPattern> ChildPattern;
	UPROPERTY(BlueprintReadOnly) bool bContextReadyOnBegin = false;
	UPROPERTY(BlueprintReadOnly) bool bDeathReservationAccepted = false;
	UPROPERTY(BlueprintReadOnly) FARMapFailure LastProbeFailure;
private:
	bool bHandledDeath = false;
	UFUNCTION() void ProbeDamage(AActor* Target,const FARCombatDamageResult& Damage);
};

UCLASS()
class ACTION_ROGUELIKEEDITOR_API AMapRuntimeProbeChild : public AMapRuntimeProbeEnemy { GENERATED_BODY() };

UCLASS()
class ACTION_ROGUELIKEEDITOR_API AMapRuntimeProbeImmediateChild : public AMapRuntimeProbeChild
{
	GENERATED_BODY()
public:
	AMapRuntimeProbeImmediateChild() { bDieOnBeginPlay = true; }
};

UCLASS()
class ACTION_ROGUELIKEEDITOR_API UARMapRuntimeTestLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category="맵|검증") static FPaperTileInfo ReadTemplateTile(UPaperTileMap* Map,int32 X,int32 Y,int32 Layer);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static UARCameraBoundsComponent* CreateCameraBoundsProbe(AActor* Room);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static bool WriteTemplateTile(UPaperTileMap* Map,int32 X,int32 Y,int32 Layer,FPaperTileInfo Tile);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static UARMapFloorDefinition* MakeContractFloor();
	UFUNCTION(BlueprintCallable, Category="맵|검증") static UARMapSpawnPattern* MakeChildPattern(bool bImmediateDeath = false);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static void CollectTestGarbage();
	UFUNCTION(BlueprintCallable, Category="맵|검증") static bool InputPlayerKey(UObject* WorldContext,FName Key,bool bDown);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static FMapProbeResult BeginExternal(UARMapEncounterComponent* Encounter,const FARMapExternalSpawnSpec& Spec);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static FMapProbeResult RegisterExternal(UARMapEncounterComponent* Encounter,FGuid Handle,AARBaseEnemy* Enemy,int32 Item);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static FMapProbeResult CompleteExternal(UARMapEncounterComponent* Encounter,FGuid Handle);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static FMapProbeResult BeginDelivery(UARMapRuntimeComponent* Runtime,const FARMapContext& Context,FName Key);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static bool SavedConsumed(UARMapRuntimeComponent* Runtime,FName Id);
	UFUNCTION(BlueprintCallable, Category="맵|검증") static AActor* SpawnProbeActor(UObject* WorldContext,TSubclassOf<AActor> ActorClass,const FTransform& Transform);
};
