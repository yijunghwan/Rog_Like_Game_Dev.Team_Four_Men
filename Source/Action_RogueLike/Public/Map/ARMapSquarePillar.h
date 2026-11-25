#pragma once

#include "Map/ARMapPersistentActor.h"
#include "ARMapSquarePillar.generated.h"

class UMaterialInterface;
class UPaperTileMapComponent;

UCLASS()
class ACTION_ROGUELIKE_API AARMapSquarePillar : public AARMapPersistentActor
{
	GENERATED_BODY()

public:
	AARMapSquarePillar();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY(Transient) TObjectPtr<UPaperTileMapComponent> Tiles;
	UPROPERTY() TObjectPtr<UMaterialInterface> SolidMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> FadedMaterial;
	FBox LocalArtBounds = FBox(ForceInit);
	FVector TileOrigin = FVector::ZeroVector;
	FLinearColor SolidColor = FLinearColor::White;
};
