#include "Map/ARMapSquarePillar.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "PaperFlipbook.h"
#include "PaperFlipbookComponent.h"
#include "PaperSprite.h"
#include "PaperTileLayer.h"
#include "PaperTileMapComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	bool OverlapsOnAxis(const FBoxSphereBounds& First, const FBoxSphereBounds& Second, const FVector& Axis)
	{
		const double Distance = FMath::Abs(FVector::DotProduct(First.Origin - Second.Origin, Axis));
		return Distance < FVector::DotProduct(First.BoxExtent + Second.BoxExtent, Axis.GetAbs());
	}
}

AARMapSquarePillar::AARMapSquarePillar()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Solid(TEXT("/Paper2D/MaskedUnlitSpriteMaterial"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Faded(TEXT("/Paper2D/TranslucentUnlitSpriteMaterial"));
	SolidMaterial = Solid.Object;
	FadedMaterial = Faded.Object;
}

void AARMapSquarePillar::BeginPlay()
{
	Super::BeginPlay();
	Tiles = FindComponentByClass<UPaperTileMapComponent>();
	if (!Tiles) return;
	TileOrigin = GetActorTransform().InverseTransformPosition(Tiles->GetComponentLocation());
	SolidColor = Tiles->GetTileMapColor();
	Tiles->SetMaterial(0, SolidMaterial);

	int32 Width, Height, LayerCount;
	Tiles->GetMapSize(Width, Height, LayerCount);
	TArray<FVector> Corners;
	for (int32 Y = 0; Y < Height; ++Y)
	{
		for (int32 X = 0; X < Width; ++X)
		{
			const FPaperTileInfo Tile = Tiles->GetTile(X, Y, 0);
			if (!Tile.IsValid() || Tile.GetTileIndex() == 0) continue; // The pillar atlas uses tile 0 as transparent padding.
			Tiles->GetTilePolygon(X, Y, Corners);
			for (const FVector& Corner : Corners) LocalArtBounds += Corner;
		}
	}
}

void AARMapSquarePillar::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Tiles || !LocalArtBounds.IsValid) return;

	const AARPlayerCharacter* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerCharacter(this, 0));
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	UPaperFlipbookComponent* Body = Player ? Player->GetSprite() : nullptr;
	if (!Camera || !Body) return;

	const FRotationMatrix View(Camera->GetCameraRotation());
	const FVector Forward = View.GetUnitAxis(EAxis::X);
	const FVector Right = View.GetUnitAxis(EAxis::Y);
	const FVector Up = View.GetUnitAxis(EAxis::Z);
	const FVector PlayerFeet = Player->GetActorLocation() - FVector::UpVector * Player->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const bool bPlayerInFront = FVector::DotProduct(PlayerFeet - GetActorLocation(), Up) <= 0.0;
	const FVector Origin = GetActorTransform().TransformPosition(TileOrigin);
	const double PlayerDepthOffset = FVector::DotProduct(Body->GetComponentLocation() - Origin, Forward);
	Tiles->SetWorldLocation(Origin + Forward * (PlayerDepthOffset + (bPlayerInFront ? 2.0 : -2.0)));

	bool bOccludingPlayer = false;
	if (!bPlayerInFront && Body->IsVisible() && !Player->IsHidden())
	{
		const UPaperFlipbook* Flipbook = Body->GetFlipbook();
		const UPaperSprite* Frame = Flipbook ? Flipbook->GetSpriteAtFrame(Body->GetPlaybackPositionInFrames()) : nullptr;
		if (Frame)
		{
			const FBoxSphereBounds PlayerBounds = Frame->GetRenderBounds().TransformBy(Body->GetComponentTransform());
			const FBoxSphereBounds PillarBounds = FBoxSphereBounds(LocalArtBounds).TransformBy(Tiles->GetComponentTransform());
			bOccludingPlayer = OverlapsOnAxis(PlayerBounds, PillarBounds, Right) && OverlapsOnAxis(PlayerBounds, PillarBounds, Up);
		}
	}

	UMaterialInterface* Material = bOccludingPlayer ? FadedMaterial.Get() : SolidMaterial.Get();
	if (Tiles->GetMaterial(0) != Material) Tiles->SetMaterial(0, Material);
	FLinearColor Color = SolidColor;
	if (bOccludingPlayer) Color.A *= 0.45f;
	if (Tiles->GetTileMapColor() != Color) Tiles->SetTileMapColor(Color);
}
