#include "Presentation/ARCombatTestDummy.h"

#include "Presentation/ARCombatDummyDamageWidget.h"
#include "Presentation/ARCombatPresentation.h"
#include "Presentation/ARYSortComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/WidgetComponent.h"
#include "Engine/World.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "PaperFlipbook.h"
#include "PaperFlipbookComponent.h"

namespace
{
constexpr float InactivitySeconds = 5.0f;
}

AARCombatTestDummy::AARCombatTestDummy()
{
    AIControllerClass = nullptr;
    AutoPossessAI = EAutoPossessAI::Disabled;
    DamageNumbers = CreateDefaultSubobject<UARDamageNumberComponent>(TEXT("DamageNumbers"));
    DamageNumbers->bFlashSprite = false; // The authored hit flipbook supplies the white flash.
    GetCharacterMovement()->GravityScale = 0;
    GetCharacterMovement()->bSnapToPlaneAtStart = false;
    PrimaryActorTick.bCanEverTick = true;
    GetSprite()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    YSortComponent->bApplyToTargets = false;

    DamageReadout = CreateDefaultSubobject<UWidgetComponent>(TEXT("DamageReadout"));
    DamageReadout->SetupAttachment(GetRootComponent());
    DamageReadout->SetWidgetSpace(EWidgetSpace::Screen);
    DamageReadout->SetWidgetClass(UARCombatDummyDamageWidget::StaticClass());
    DamageReadout->SetDrawAtDesiredSize(true);
    DamageReadout->SetPivot(FVector2D(0.5, 0.0));
    DamageReadout->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void AARCombatTestDummy::ConfigureDisplay()
{
    // Only the capsule is a combat volume. Artwork/pivot changes cannot shift it.
    UPaperFlipbookComponent* Artwork = GetSprite();
    Artwork->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Artwork->SetRelativeLocation(FVector(0, 0, -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() + 2));
    if (IdleAnimation)
    {
        Artwork->SetFlipbook(IdleAnimation);
        Artwork->SetLooping(true);
        Artwork->Play();
    }
}

void AARCombatTestDummy::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    ConfigureDisplay();
}

void AARCombatTestDummy::BeginPlay()
{
    // Serialized instances can still carry both inherited startup settings.
    YSortComponent->bApplyToTargets = false;
    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->bSnapToPlaneAtStart = false;
    if (bPlaceOnGround)
    {
        const float Half = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
        const FVector Here = GetActorLocation();
        FHitResult Ground;
        const FCollisionQueryParams Query(SCENE_QUERY_STAT(CombatDummyGround), false, this);
        if (GetWorld()->LineTraceSingleByObjectType(Ground, Here + FVector(0, 0, Half + 100),
            Here - FVector(0, 0, Half + 1000), FCollisionObjectQueryParams(ECC_WorldStatic), Query))
        {
            SetActorLocation(FVector(Here.X, Here.Y, Ground.ImpactPoint.Z + Half + FMath::Max(0.f, GroundClearance)),
                false, nullptr, ETeleportType::TeleportPhysics);
        }
    }
    Movement->SetPlaneConstraintOrigin(GetActorLocation());
    ConfigureDisplay();
    BaseSpriteHeight = GetSprite()->GetComponentLocation().Z - GetActorLocation().Z;

    // Use the union of both flipbooks so that the label stays below the stand during a hit.
    if (const UPaperFlipbook* Base = GetSprite()->GetFlipbook())
    {
        ReadoutArtworkBounds += Base->GetRenderBounds().GetBox();
    }
    if (HitAnimation)
    {
        ReadoutArtworkBounds += HitAnimation->GetRenderBounds().GetBox();
    }

    GetSprite()->OnFinishedPlaying.AddUniqueDynamic(this, &AARCombatTestDummy::ReturnToIdle);
    GetHealthComponent()->OnDamageApplied.AddUniqueDynamic(this, &AARCombatTestDummy::HandleDummyDamage);
    GetStatsComponent()->SetBaseStat(EARStatType::MaxHealth, FMath::Max(1.f, TestHealth));
    Super::BeginPlay();
    RestoreDummy();
    UpdateDisplay();
    UpdateDamageReadout();
}

void AARCombatTestDummy::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateDisplay();
}

void AARCombatTestDummy::UpdateDisplay()
{
    UPaperFlipbookComponent* Artwork = GetSprite();
    const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
    const FQuat CameraRotation = Camera ? Camera->GetCameraRotation().Quaternion() : FRotator(-90, 0, 0).Quaternion();
    if (bFaceCamera && Camera)
    {
        Artwork->SetWorldRotation(CameraRotation * FRotator(0, 90, 0).Quaternion());
    }

    // Keep the lower limit from ground placement. Apply sort depth in world units so a scaled
    // capsule cannot multiply the depth offset or move the artwork through the floor.
    FVector SpriteLocation = Artwork->GetComponentLocation();
    const double MinimumSpriteZ = GetActorLocation().Z + BaseSpriteHeight;
    SpriteLocation.Z = MinimumSpriteZ;
    static const IConsoleVariable* SortEnabled = IConsoleManager::Get().FindConsoleVariable(TEXT("ar.YSort.Enabled"));
    if (!SortEnabled || SortEnabled->GetBool())
    {
        if (const APaperCharacter* Player = Cast<APaperCharacter>(UGameplayStatics::GetPlayerPawn(this, 0)))
        {
            SpriteLocation.Z = FMath::Max(MinimumSpriteZ,
                Player->GetSprite()->GetComponentLocation().Z + YSortComponent->GetDepthOffset());
        }
    }
    Artwork->SetWorldLocation(SpriteLocation);

    // Project the bottom of the authored sprite bounds. Screen space supplies the fixed UI gap
    // and size, independent of the sprite scale and the camera zoom.
    FVector Anchor = SpriteLocation;
    if (ReadoutArtworkBounds.IsValid)
    {
        const FTransform& SpriteTransform = Artwork->GetComponentTransform();
        const FVector ScreenUp = CameraRotation.GetUpVector();
        const FVector LocalUp = (SpriteTransform.InverseTransformVectorNoScale(ScreenUp) *
            SpriteTransform.GetScale3D()).GetAbs();
        const double HalfHeight = FVector::DotProduct(LocalUp, ReadoutArtworkBounds.GetExtent());
        Anchor = SpriteTransform.TransformPosition(ReadoutArtworkBounds.GetCenter()) - ScreenUp * HalfHeight;
    }
    DamageReadout->SetWorldLocation(Anchor);
}

void AARCombatTestDummy::EndPlay(const EEndPlayReason::Type Reason)
{
    GetWorldTimerManager().ClearTimer(MeasurementTimer);
    GetHealthComponent()->OnDamageApplied.RemoveDynamic(this, &AARCombatTestDummy::HandleDummyDamage);
    GetSprite()->OnFinishedPlaying.RemoveDynamic(this, &AARCombatTestDummy::ReturnToIdle);
    Super::EndPlay(Reason);
}

void AARCombatTestDummy::HandleDummyDamage(AActor* Target, const FARCombatDamageResult& Result)
{
    if (Target != this || Result.Outcome != EARDamageOutcome::Applied || Result.FinalDamage <= 0)
    {
        return;
    }

    const double Now = GetWorld()->GetTimeSeconds();
    if (LastHitDamage == 0 || Now - LastHitTime >= InactivitySeconds)
    {
        FirstHitTime = Now;
        TotalDamage = 0;
    }
    LastHitTime = Now;
    LastHitDamage = Result.FinalDamage;
    TotalDamage += LastHitDamage;
    GetWorldTimerManager().SetTimer(MeasurementTimer, this, &AARCombatTestDummy::FinishMeasurement, InactivitySeconds, false);
    UpdateDamageReadout();

    if (HitAnimation && Result.HitContext.Delivery == EARDamageDelivery::Direct)
    {
        GetSprite()->SetFlipbook(HitAnimation);
        GetSprite()->SetLooping(false);
        GetSprite()->PlayFromStart();
    }
}

void AARCombatTestDummy::FinishMeasurement()
{
    const double Remaining = InactivitySeconds - (GetWorld()->GetTimeSeconds() - LastHitTime);
    if (Remaining > 0.0)
    {
        GetWorldTimerManager().SetTimer(MeasurementTimer, this, &AARCombatTestDummy::FinishMeasurement,
            FMath::Max(0.001f, static_cast<float>(Remaining)), false);
        return;
    }

    FirstHitTime = 0.0;
    LastHitTime = 0.0;
    TotalDamage = 0;
    LastHitDamage = 0;
    UpdateDamageReadout();
}

void AARCombatTestDummy::UpdateDamageReadout()
{
    if (UARCombatDummyDamageWidget* Readout = Cast<UARCombatDummyDamageWidget>(DamageReadout->GetUserWidgetObject()))
    {
        const double Duration = LastHitTime - FirstHitTime;
        const double Dps = Duration > 0.0 ? TotalDamage / Duration : 0.0;
        Readout->SetDamage(Dps, TotalDamage, LastHitDamage, LastHitDamage == 0 || Duration > 0.0);
    }
}

void AARCombatTestDummy::ReturnToIdle()
{
    if (IdleAnimation)
    {
        GetSprite()->SetFlipbook(IdleAnimation);
        GetSprite()->SetLooping(true);
        GetSprite()->PlayFromStart();
    }
}

void AARCombatTestDummy::RestoreDummy()
{
    FARSourceInfo Source;
    Source.SourceId = TEXT("TestDummy.Reset");
    if (!GetHealthComponent()->IsDead())
    {
        GetHealthComponent()->RestoreHealthWithCause(0.0f, Source, EARHealthRestoreCause::FullRestore);
    }
}
