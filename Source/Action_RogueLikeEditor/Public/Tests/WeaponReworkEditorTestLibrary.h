#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "WeaponReworkEditorTestLibrary.generated.h"
class UARLoadoutItemInstance;
class UARRunUIWidget;

/** Editor-only fixtures call the real native contract without altering saved BP edit flags. */
UCLASS()
class ACTION_ROGUELIKEEDITOR_API UWeaponReworkEditorTestLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable,Category="검증|무기") static bool CanUseKnight(UARLoadoutItemInstance* Instance);
    UFUNCTION(BlueprintCallable,Category="검증|무기") static bool PrepareKnightForm(UARLoadoutItemInstance* Instance,int32 Stage);
    UFUNCTION(BlueprintCallable,Category="검증|무기") static bool AudioCuePlaying(UObject* Context,FName CueId,bool& bUISound);
    UFUNCTION(BlueprintCallable,Category="검증|무기") static int32 AudioCueState(UObject* Context,FName CueId);
    UFUNCTION(BlueprintCallable,Category="검증|무기") static bool ClickRunUI(UARRunUIWidget* Screen);
    UFUNCTION(BlueprintCallable,Category="검증|무기") static void EmitPresentationTestHit(AActor* Execution,int32 Kind,EARDamageOutcome Outcome,int32 Damage);
    UFUNCTION(BlueprintCallable,Category="검증|무기") static void EmitDirectedPresentationTestHit(AActor* Execution,int32 Kind,EARDamageOutcome Outcome,int32 Damage,FVector Direction);
    UFUNCTION(BlueprintPure,Category="검증|무기") static TArray<float> ImpactDebugState(UObject* Context);
    UFUNCTION(BlueprintCallable,Category="검증|무기")
    static bool QueueAttackImpactForTest(AActor* Player, float Duration, float Rate, float ShakeSeconds, float ShakeCentimeters);
    /** Migration only: delete owned redirectors after every external reference is saved. */
    UFUNCTION(BlueprintCallable,Category="검증|무기") static bool CleanupLegacyCombatAssetRedirectors();
    UFUNCTION(BlueprintCallable,Category="검증|무기") static bool MoveLegacyCombatAssets(const TMap<FString,FString>& Paths);
    UFUNCTION(BlueprintCallable,Category="검증|무기") static bool RegisterLegacyCombatAssetRedirects(const TMap<FString,FString>& Paths);
};
