#include "Weapons/ExcaliburDragonWings.h"
#include "Foundation/Blueprint/ARTimeBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "EngineUtils.h"
#include "PaperFlipbookComponent.h"
#include "PaperSprite.h"
#include "PaperSpriteComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "UObject/UnrealType.h"

AExcaliburDragonWings::AExcaliburDragonWings()
{
    PrimaryActorTick.bCanEverTick = true;
    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    SetRootComponent(SceneRoot);
    Wing = CreateDefaultSubobject<UPaperSpriteComponent>(TEXT("Wing"));
    Wing->SetupAttachment(SceneRoot);
    Wing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Wing->SetCastShadow(false);
    Wing->TranslucencySortPriority = -10;
    static ConstructorHelpers::FObjectFinder<UMaterialInterface> Mat(TEXT("/Paper2D/TranslucentUnlitSpriteMaterial.TranslucentUnlitSpriteMaterial"));
    if (Mat.Succeeded()) Wing->SetMaterial(0, Mat.Object);
    const TCHAR* Names[] = { TEXT("N"), TEXT("NE"), TEXT("E"), TEXT("SE"), TEXT("S"), TEXT("SW"), TEXT("W"), TEXT("NW") };
    for (const TCHAR* Name : Names)
    {
        const FString Path = FString::Printf(TEXT("/Game/Game/Art/Items/Weapons/Excalibur/DragonWings/Sprites/S_DragonWings_%s.S_DragonWings_%s"), Name, Name);
        Directions.Add(LoadObject<UPaperSprite>(nullptr, *Path));
    }
    MoteSprite = LoadObject<UPaperSprite>(nullptr, TEXT("/Game/Game/Art/Items/Weapons/Excalibur/DragonWings/Sprites/S_DragonMote.S_DragonMote"));
    for (int32 i=0; i<12; ++i)
    {
        UPaperSpriteComponent* Mote = CreateDefaultSubobject<UPaperSpriteComponent>(*FString::Printf(TEXT("Mote%d"), i));
        Mote->SetupAttachment(SceneRoot);
        Mote->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mote->SetCastShadow(false);
        Mote->TranslucencySortPriority = -9;
        Mote->SetSprite(MoteSprite);
        if (Mat.Succeeded()) Mote->SetMaterial(0, Mat.Object);
        Mote->SetVisibility(false);
        Motes.Add(Mote);
    }
    MoteOrigins.SetNumZeroed(12);
    MoteStart.Init(-1000, 12);
    MoteLifetime.Init(1.05, 12);
}

void AExcaliburDragonWings::StartInheritancePresentation(AActor* EffectOwner, AARPlayerCharacter* InPlayer)
{
    if (!IsValid(EffectOwner) || !IsValid(InPlayer) || !EffectOwner->GetWorld()) return;
    for (TActorIterator<AExcaliburDragonWings> It(EffectOwner->GetWorld()); It; ++It)
        if (It->GetOwner() == EffectOwner) return;
    FActorSpawnParameters Params;
    Params.Owner = EffectOwner;
    Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    if (AExcaliburDragonWings* Effect = EffectOwner->GetWorld()->SpawnActor<AExcaliburDragonWings>(Params)) Effect->BeginCast(InPlayer);
}

void AExcaliburDragonWings::FinishInheritancePresentation(AActor* EffectOwner, bool KeepWings)
{
    if (!IsValid(EffectOwner) || !EffectOwner->GetWorld()) return;
    for (TActorIterator<AExcaliburDragonWings> It(EffectOwner->GetWorld()); It; ++It)
    {
        AExcaliburDragonWings* Effect = *It;
        if (Effect->GetOwner() != EffectOwner) continue;
        Effect->RestoreCastTime();
        if (!KeepWings) Effect->Destroy();
    }
}

void AExcaliburDragonWings::BeginCast(AARPlayerCharacter* InPlayer)
{
    Player = InPlayer;
    CastStart = UARTimeBlueprintLibrary::GetTimeGroupSeconds(this, EARTimeGroup::Player);
    LastMote = CastStart;
    PreviousWorldRate = UARTimeBlueprintLibrary::GetTimeGroupRate(this, EARTimeGroup::World);
    bCastTimeFrozen = UARTimeBlueprintLibrary::SetTimeGroupRate(this, EARTimeGroup::World, .001f);
}

void AExcaliburDragonWings::RestoreCastTime()
{
    if (!bCastTimeFrozen) return;
    bCastTimeFrozen = false;
    UARTimeBlueprintLibrary::SetTimeGroupRate(this, EARTimeGroup::World, PreviousWorldRate);
}

void AExcaliburDragonWings::EndPlay(const EEndPlayReason::Type Reason)
{
    RestoreCastTime();
    Super::EndPlay(Reason);
}

void AExcaliburDragonWings::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    AARPlayerCharacter* P = Player.Get();
    if (!IsValid(P) || !IsValid(GetOwner()) || (P->GetHealthComponent() && P->GetHealthComponent()->IsDead())) { Destroy(); return; }
    UPaperFlipbookComponent* Body = P->GetSprite();
    UCameraComponent* Camera = P->GetTopDownCamera();
    if (!Body || !Camera) return;
    const double Now = UARTimeBlueprintLibrary::GetTimeGroupSeconds(this, EARTimeGroup::Player);
    int32 Direction = 4;
    if (const FIntProperty* Prop = FindFProperty<FIntProperty>(P->GetClass(), TEXT("VisualDirection"))) Direction = Prop->GetPropertyValue_InContainer(P);
    Direction = FMath::Clamp(Direction, 0, 7);
    Wing->SetSprite(Directions.IsValidIndex(Direction) ? Directions[Direction] : nullptr);
    const FVector TowardCamera = -Camera->GetForwardVector();
    const FVector BodyLocation = Body->GetComponentLocation();
    Wing->SetWorldLocationAndRotation(BodyLocation - TowardCamera * 2.f, Body->GetComponentRotation());
    Wing->SetWorldScale3D(Body->GetComponentScale());
    const double CastAge = Now - CastStart;
    const float Alpha = FMath::Clamp(static_cast<float>((CastAge - .1) / .75), 0.f, 1.f);
    // A single soft highlight makes the same-size wings distinct from the gold crest.
    const float Reveal = bCastTimeFrozen && CastAge > .15 && CastAge < 1.25
        ? FMath::Sin(PI * static_cast<float>((CastAge - .15) / 1.1)) : 0.f;
    Wing->SetSpriteColor(FLinearColor(1.f + .3f * Reveal, 1.f + .15f * Reveal, 1.f, Alpha));
    const FVector Velocity = P->GetVelocity();
    const bool bRevealMote = bCastTimeFrozen && CastAge > .15 && CastAge < 1.2;
    const bool bMovementMote = Alpha > .5f && Velocity.Size2D() > 10.f;
    if ((bRevealMote || bMovementMote) && Now - LastMote >= .13)
    {
        LastMote = Now;
        for (int32 i=0; i<Motes.Num(); ++i)
        {
            if (Now - MoteStart[i] < MoteLifetime[i]) continue;
            MoteStart[i] = Now;
            MoteLifetime[i] = bRevealMote ? .65 : 1.05;
            if (bRevealMote)
            {
                const bool bFrontOrBack = Direction == 0 || Direction == 4;
                const float Side = bFrontOrBack ? (i % 2 ? -1.f : 1.f) : (Direction <= 3 ? -1.f : 1.f);
                MoteOrigins[i] = BodyLocation - TowardCamera * 2.f
                    + Camera->GetRightVector() * Side * (43.75f + (i % 2) * 3.125f)
                    + Camera->GetUpVector() * (18.75f + (i % 3) * 3.125f);
            }
            else MoteOrigins[i] = BodyLocation - Velocity.GetSafeNormal2D() * 35.f - TowardCamera * 2.f + Camera->GetRightVector() * (i % 3 - 1) * 6.25f;
            break;
        }
    }
    for (int32 i=0; i<Motes.Num(); ++i)
    {
        const double Age = Now - MoteStart[i];
        const bool Visible = Age >= 0 && Age < MoteLifetime[i];
        Motes[i]->SetVisibility(Visible);
        if (!Visible) continue;
        Motes[i]->SetWorldLocationAndRotation(MoteOrigins[i] + Camera->GetUpVector() * static_cast<float>(Age * 9.375), Body->GetComponentRotation());
        Motes[i]->SetWorldScale3D(Body->GetComponentScale());
        Motes[i]->SetSpriteColor(FLinearColor(1.f,1.f,1.f,FMath::Clamp(static_cast<float>(1.0 - Age/MoteLifetime[i]),0.f,1.f)));
    }
}
