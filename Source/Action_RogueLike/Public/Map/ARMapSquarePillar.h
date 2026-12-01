#pragma once

#include "Map/ARMapPersistentActor.h"
#include "ARMapSquarePillar.generated.h"

class UMaterialInterface;
class UPaperTileMapComponent;
class UPaperFlipbookComponent;

UCLASS()
class ACTION_ROGUELIKE_API AARMapSquarePillar : public AARMapPersistentActor
{
	GENERATED_BODY()

public:
	AARMapSquarePillar();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetMapActorActive_Implementation(bool bActive) override;

	/** Enemy body colour while its feet are behind a pillar that covers it on screen (alpha keeps the enemy's own). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="기둥 가림", meta=(DisplayName="기둥 뒤 적 색"))
	FLinearColor BehindEnemyColor = FLinearColor(1.f, 0.4f, 0.4f, 1.f);

private:
	bool ScreenOverlap(UPaperFlipbookComponent* Body, const FVector& Right, const FVector& Up) const;
	void UpdateEnemies(const FVector& Forward, const FVector& Right, const FVector& Up);

	UPROPERTY(Transient) TObjectPtr<UPaperTileMapComponent> Tiles;
	UPROPERTY() TObjectPtr<UMaterialInterface> SolidMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> FadedMaterial;
	FBox LocalArtBounds = FBox(ForceInit);
	FVector TileOrigin = FVector::ZeroVector;
	FLinearColor SolidColor = FLinearColor::White;
};
