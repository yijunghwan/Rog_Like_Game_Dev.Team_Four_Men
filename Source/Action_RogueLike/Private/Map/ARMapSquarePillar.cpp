#include "Map/ARMapSquarePillar.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "EngineUtils.h"
#include "Foundation/Characters/ARBaseEnemy.h"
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

	/**
	 * Enemy bodies drawn in front of pillars. Shared by every pillar so an enemy covered by two pillars is changed
	 * once. Each frame the covering pillars claim the body; a body nobody claimed during the previous frame gets its
	 * own colour and relative location back. Values another system wrote in between are kept as the new originals.
	 */
	struct FPillarFrontBody
	{
		FLinearColor SavedColor = FLinearColor::White;
		FLinearColor WrittenColor = FLinearColor::White;
		FVector BaseRelative = FVector::ZeroVector;
		FVector AppliedRelative = FVector::ZeroVector;
		uint64 Frame = 0;
		double Lift = 0.0;
		bool bTinted = false;
		bool bHasApplied = false;
	};
	TMap<TWeakObjectPtr<UPaperFlipbookComponent>, FPillarFrontBody> GFrontBodies;

	void RestoreBody(UPaperFlipbookComponent* Body, const FPillarFrontBody& State)
	{
		if (!IsValid(Body)) return;
		if (State.bHasApplied && Body->GetRelativeLocation().Equals(State.AppliedRelative, 0.01)) Body->SetRelativeLocation(State.BaseRelative);
		if (State.bTinted && Body->GetSpriteColor().Equals(State.WrittenColor, 0.001f)) Body->SetSpriteColor(State.SavedColor);
	}

	void ReleaseStaleBodies(bool bAll)
	{
		for (auto It = GFrontBodies.CreateIterator(); It; ++It)
		{
			UPaperFlipbookComponent* Body = It.Key().Get();
			if (!IsValid(Body)) { It.RemoveCurrent(); continue; }
			if (bAll || It.Value().Frame + 1 < GFrameCounter) { RestoreBody(Body, It.Value()); It.RemoveCurrent(); }
		}
	}

	/** Lift the body along -Forward until it is Margin closer to the camera than the pillar tiles; optionally tint. */
	void ClaimBody(UPaperFlipbookComponent* Body, const FVector& Forward, const FVector& PillarDepthPoint, bool bTint, const FLinearColor& Tint)
	{
		constexpr double Margin = 3.0;
		FPillarFrontBody& State = GFrontBodies.FindOrAdd(Body);
		const bool bNew = State.Frame == 0;
		if (State.Frame != GFrameCounter)
		{
			const FVector Current = Body->GetRelativeLocation();
			State.BaseRelative = (State.bHasApplied && Current.Equals(State.AppliedRelative, 0.01)) ? State.BaseRelative : Current;
			const FLinearColor Color = Body->GetSpriteColor();
			if (bNew || !State.bTinted || !Color.Equals(State.WrittenColor, 0.001f)) State.SavedColor = Color;
			else Body->SetSpriteColor(State.SavedColor); // Re-tinted below only if a pillar still sees it behind.
			State.Frame = GFrameCounter; State.Lift = 0.0; State.bTinted = false;
		}
		const USceneComponent* Parent = Body->GetAttachParent();
		const FVector BaseWorld = Parent ? Parent->GetComponentTransform().TransformPosition(State.BaseRelative) : State.BaseRelative;
		State.Lift = FMath::Max(State.Lift, FVector::DotProduct(BaseWorld - PillarDepthPoint, Forward) + Margin);
		const FVector WorldOffset = -Forward * FMath::Max(0.0, State.Lift);
		const FVector RelativeOffset = Parent ? Parent->GetComponentTransform().InverseTransformVector(WorldOffset) : WorldOffset;
		State.AppliedRelative = State.BaseRelative + RelativeOffset; State.bHasApplied = true;
		if (!Body->GetRelativeLocation().Equals(State.AppliedRelative, 0.01)) Body->SetRelativeLocation(State.AppliedRelative);
		if (bTint || State.bTinted)
		{
			State.bTinted = true;
			State.WrittenColor = FLinearColor(Tint.R, Tint.G, Tint.B, State.SavedColor.A);
			if (!Body->GetSpriteColor().Equals(State.WrittenColor, 0.001f)) Body->SetSpriteColor(State.WrittenColor);
		}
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

void AARMapSquarePillar::EndPlay(const EEndPlayReason::Type Reason)
{
	ReleaseStaleBodies(true); // Other active pillars claim their bodies again on their next tick.
	Super::EndPlay(Reason);
}

void AARMapSquarePillar::SetMapActorActive_Implementation(bool bActive)
{
	Super::SetMapActorActive_Implementation(bActive);
	if (!bActive) ReleaseStaleBodies(true);
}

bool AARMapSquarePillar::ScreenOverlap(UPaperFlipbookComponent* Body, const FVector& Right, const FVector& Up) const
{
	const UPaperFlipbook* Flipbook = Body->GetFlipbook();
	const UPaperSprite* Frame = Flipbook ? Flipbook->GetSpriteAtFrame(Body->GetPlaybackPositionInFrames()) : nullptr;
	if (!Frame) return false;
	const FBoxSphereBounds BodyBounds = Frame->GetRenderBounds().TransformBy(Body->GetComponentTransform());
	const FBoxSphereBounds PillarBounds = FBoxSphereBounds(LocalArtBounds).TransformBy(Tiles->GetComponentTransform());
	return OverlapsOnAxis(BodyBounds, PillarBounds, Right) && OverlapsOnAxis(BodyBounds, PillarBounds, Up);
}

void AARMapSquarePillar::UpdateEnemies(const FVector& Forward, const FVector& Right, const FVector& Up)
{
	// Enemies covering this pillar on screen are always drawn in front of it; the ones whose feet are behind the
	// pillar are also tinted so they stay readable. Collision, AI and enemy assets are not touched.
	const FVector PillarDepthPoint = Tiles->GetComponentLocation();
	for (TActorIterator<AARBaseEnemy> It(GetWorld()); It; ++It)
	{
		AARBaseEnemy* Enemy = *It;
		UPaperFlipbookComponent* Body = Enemy ? Enemy->GetSprite() : nullptr;
		if (!Body || Enemy->IsHidden() || !Body->IsVisible() || !ScreenOverlap(Body, Right, Up)) continue;
		const UCapsuleComponent* Capsule = Enemy->GetCapsuleComponent();
		const FVector Feet = Enemy->GetActorLocation() - FVector::UpVector * (Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 0.0);
		const bool bBehind = FVector::DotProduct(Feet - GetActorLocation(), Up) > 0.0;
		ClaimBody(Body, Forward, PillarDepthPoint, bBehind, BehindEnemyColor);
	}
}

void AARMapSquarePillar::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	ReleaseStaleBodies(false);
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

	const bool bOccludingPlayer = !bPlayerInFront && Body->IsVisible() && !Player->IsHidden() && ScreenOverlap(Body, Right, Up);

	UMaterialInterface* Material = bOccludingPlayer ? FadedMaterial.Get() : SolidMaterial.Get();
	if (Tiles->GetMaterial(0) != Material) Tiles->SetMaterial(0, Material);
	FLinearColor Color = SolidColor;
	if (bOccludingPlayer) Color.A *= 0.45f;
	if (Tiles->GetTileMapColor() != Color) Tiles->SetTileMapColor(Color);

	UpdateEnemies(Forward, Right, Up);
}
