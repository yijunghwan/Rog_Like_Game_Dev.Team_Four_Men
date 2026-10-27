#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Map/ARMapRuntimeComponent.h"
#include "ARMapBlueprintLibrary.generated.h"

UCLASS()
class ACTION_ROGUELIKE_API UARMapBlueprintLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintPure, Category="맵|연결", meta=(DisplayName="객체의 원래 방 전투 관리자")) static UARMapEncounterComponent* GetActorEncounter(AActor* Actor);
	UFUNCTION(BlueprintPure, Category="맵|연결", meta=(DisplayName="객체의 원래 맵 문맥")) static FARMapContext GetActorMapContext(AActor* Actor);
	UFUNCTION(BlueprintCallable, Category="맵|호환") static bool LegacyStartStage(AActor* Manager);
	UFUNCTION(BlueprintCallable, Category="맵|호환") static void LegacyRequestMove(AActor* Manager,uint8 Direction);
	UFUNCTION(BlueprintCallable, Category="맵|호환") static void LegacyLoadRoom(AActor* Manager,FIntPoint TargetCoord);
	UFUNCTION(BlueprintCallable, Category="맵|호환") static bool LegacyRequestStageExit(AActor* Manager);
	UFUNCTION(BlueprintCallable, Category="맵|호환") static void LegacyConfigureDoors(AActor* Manager);
	UFUNCTION(BlueprintPure, Category="맵|호환") static TArray<int32> LegacyDistances(AActor* Manager);
	UFUNCTION(BlueprintPure, Category="맵|호환") static int32 LegacyConnectionCount(AActor* Manager,FIntPoint Coord);
};
