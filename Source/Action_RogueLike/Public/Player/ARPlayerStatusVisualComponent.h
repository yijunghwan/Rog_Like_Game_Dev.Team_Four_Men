#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ARPlayerStatusVisualComponent.generated.h"

class UPaperFlipbook;
class UPaperFlipbookComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class AARBaseCharacter;

/** Presentation only: never grants or removes a gameplay state. */
UCLASS(ClassGroup=(Player), meta=(BlueprintSpawnableComponent))
class ACTION_ROGUELIKE_API UARPlayerStatusVisualComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UARPlayerStatusVisualComponent();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

    UPROPERTY(EditDefaultsOnly, Category="Player Status Visual") TObjectPtr<UPaperFlipbook> CCVisual;
    UPROPERTY(EditDefaultsOnly, Category="Player Status Visual") TObjectPtr<UPaperFlipbook> ArmorVisual;
    UPROPERTY(EditDefaultsOnly, Category="Player Status Visual") TObjectPtr<UPaperFlipbook> ShieldVisual;
    UPROPERTY(EditDefaultsOnly, Category="Player Status Visual") TObjectPtr<UPaperFlipbook> RootVisual;
    UPROPERTY(EditDefaultsOnly, Category="Player Status Visual") TObjectPtr<UPaperFlipbook> StunVisual;
    UPROPERTY(EditDefaultsOnly, Category="Player Status Visual") TObjectPtr<UMaterialInterface> GoldMaterial;
    UPROPERTY(EditDefaultsOnly, Category="Player Status Visual") TObjectPtr<UMaterialInterface> TransparentMaterial;
private:
    UPaperFlipbookComponent* CreateLayer(UPaperFlipbook* Flipbook, int32 SortPriority);
    void SetEvasion(bool bActive);
    UPROPERTY(Transient) TObjectPtr<AARBaseCharacter> Character;
    UPROPERTY(Transient) TObjectPtr<UPaperFlipbookComponent> Body;
    UPROPERTY(Transient) TArray<TObjectPtr<UPaperFlipbookComponent>> Layers;
    UPROPERTY(Transient) TArray<TObjectPtr<UPaperFlipbookComponent>> Rim;
    UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> RimMaterials;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> SavedMaterial;
    FLinearColor SavedColor = FLinearColor::White;
    FLinearColor LastWrittenColor = FLinearColor::White;
    bool bEvasionApplied = false;
    float AnimationClock = 0;
};
