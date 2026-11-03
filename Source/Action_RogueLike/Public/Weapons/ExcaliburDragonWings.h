#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ExcaliburDragonWings.generated.h"

class AARPlayerCharacter;
class UPaperSprite;
class UPaperSpriteComponent;

/** Excalibur-owned presentation; does not alter the player's own animation. */
UCLASS(NotBlueprintable)
class ACTION_ROGUELIKE_API AExcaliburDragonWings : public AActor
{
    GENERATED_BODY()
public:
    AExcaliburDragonWings();
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    UFUNCTION(BlueprintCallable, Category="Excalibur|Presentation")
    static void StartInheritancePresentation(AActor* EffectOwner, AARPlayerCharacter* Player);
    UFUNCTION(BlueprintCallable, Category="Excalibur|Presentation")
    static void FinishInheritancePresentation(AActor* EffectOwner, bool KeepWings);

private:
    void BeginCast(AARPlayerCharacter* InPlayer);
    void RestoreCastTime();
    UPROPERTY() TObjectPtr<USceneComponent> SceneRoot;
    UPROPERTY() TObjectPtr<UPaperSpriteComponent> Wing;
    UPROPERTY() TArray<TObjectPtr<UPaperSpriteComponent>> Motes;
    UPROPERTY() TArray<TObjectPtr<UPaperSprite>> Directions;
    UPROPERTY() TObjectPtr<UPaperSprite> MoteSprite;
    TWeakObjectPtr<AARPlayerCharacter> Player;
    TArray<FVector> MoteOrigins;
    TArray<double> MoteStart;
    TArray<double> MoteLifetime;
    double CastStart = 0;
    double LastMote = 0;
    float PreviousWorldRate = 1;
    bool bCastTimeFrozen = false;
};
