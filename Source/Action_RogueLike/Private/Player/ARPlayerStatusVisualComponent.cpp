#include "Player/ARPlayerStatusVisualComponent.h"
#include "Presentation/ARHitFeedback.h"
#include "Foundation/Characters/ARBaseCharacter.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Components/ARStatusEffectComponent.h"
#include "Foundation/Components/ARStaggerComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "PaperFlipbookComponent.h"
#include "PaperFlipbook.h"
#include "PaperSprite.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

UARPlayerStatusVisualComponent::UARPlayerStatusVisualComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

UPaperFlipbookComponent* UARPlayerStatusVisualComponent::CreateLayer(UPaperFlipbook* Flipbook, int32 SortPriority)
{
    if (!Body) return nullptr;
    auto* Layer = NewObject<UPaperFlipbookComponent>(GetOwner());
    if (!Layer) return nullptr;
    Layer->SetupAttachment(Body);
    Layer->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Layer->SetCastShadow(false);
    Layer->TranslucencySortPriority = SortPriority;
    Layer->RegisterComponent();
    Layer->SetRelativeLocation(FVector(0, SortPriority < 0 ? -1.0f : 1.0f, 0));
    Layer->SetFlipbook(Flipbook);
    Layer->Stop();
    Layer->SetVisibility(false);
    return Layer;
}

void UARPlayerStatusVisualComponent::BeginPlay()
{
    Super::BeginPlay();
    Character = Cast<AARBaseCharacter>(GetOwner());
    Body = Character ? Character->GetSprite() : nullptr;
    if (!Body) { SetComponentTickEnabled(false); return; }
    AddTickPrerequisiteActor(GetOwner());
    Layers.Add(CreateLayer(CCVisual,-3));
    Layers.Add(CreateLayer(ArmorVisual,-2));
    Layers.Add(CreateLayer(ShieldVisual,2));
    Layers.Add(CreateLayer(RootVisual,3));
    Layers.Add(CreateLayer(StunVisual,4));
    const FVector RimOffsets[] = { FVector(3.125f,0,0), FVector(-3.125f,0,0), FVector(0,0,3.125f), FVector(0,0,-3.125f) };
    for (const FVector& Offset : RimOffsets)
    {
        auto* Layer = CreateLayer(nullptr,5);
        UMaterialInstanceDynamic* Mat = GoldMaterial ? UMaterialInstanceDynamic::Create(GoldMaterial, this) : nullptr;
        if (Layer) { Layer->SetRelativeLocation(Offset + FVector(0,2.0f,0)); if (Mat) Layer->SetMaterial(0,Mat); }
        Rim.Add(Layer); RimMaterials.Add(Mat);
    }
}

void UARPlayerStatusVisualComponent::SetEvasion(bool bActive)
{
    if (!Body || !TransparentMaterial) return;
    if (bActive)
    {
        if (!bEvasionApplied)
        {
            SavedColor = Body->GetSpriteColor(); SavedMaterial = UARHitVisualComponent::ResolveSpriteMaterial(Body->GetMaterial(0));
            Body->SetMaterial(0,TransparentMaterial); bEvasionApplied = true;
        }
        else if (!Body->GetSpriteColor().Equals(LastWrittenColor, 0.001f)) SavedColor = Body->GetSpriteColor();
        const float Opacity = 0.62f + 0.20f * (0.5f + 0.5f * FMath::Cos(AnimationClock * PI * 1.5f));
        LastWrittenColor = SavedColor; LastWrittenColor.A *= Opacity; Body->SetSpriteColor(LastWrittenColor);
    }
    else if (bEvasionApplied)
    {
        if (Body->GetSpriteColor().Equals(LastWrittenColor,0.001f)) Body->SetSpriteColor(SavedColor);
        if (UARHitVisualComponent::ResolveSpriteMaterial(Body->GetMaterial(0)) == TransparentMaterial) Body->SetMaterial(0,SavedMaterial);
        SavedMaterial = nullptr; bEvasionApplied = false;
    }
}

void UARPlayerStatusVisualComponent::TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* TickFunction)
{
    Super::TickComponent(DeltaTime,TickType,TickFunction);
    if (!Character || !Body) return;
    AnimationClock += DeltaTime;
    const auto* Stats = Character->GetStatsComponent(); const auto* Status = Character->GetStatusEffectComponent();
    const auto* Stagger = Character->GetStaggerComponent(); const auto* Health = Character->GetHealthComponent();
    const bool bAlive = Health && !Health->IsDead();
    const bool bInvulnerable = bAlive && Stats && Stats->HasGuaranteedInvulnerability();
    const bool bEvasion = bAlive && Stats && Stats->HasGuaranteedEvasion();
    const bool Enabled[] = { bAlive && Status && Status->IsCCImmunityActive(), bAlive && Stagger && Stagger->IsSuperArmorActive(), bAlive && Health && Health->GetCurrentShield() > 0, bAlive && Status && Status->HasStatus(ARGameplayTags::Status_Root), bAlive && Status && Status->HasStatus(ARGameplayTags::Status_Stun) };
    const int32 Frame = FMath::FloorToInt(AnimationClock * 12.f) % 16;
    for (int32 I=0; I<Layers.Num(); ++I) if (auto* Layer = Layers[I].Get())
    {
        Layer->SetVisibility(Enabled[I] && Layer->GetFlipbook());
        if (Enabled[I] && Layer->GetFlipbook()) Layer->SetPlaybackPositionInFrames(Frame,false);
    }
    for (int32 I=0; I<Rim.Num(); ++I) if (auto* Layer=Rim[I].Get())
    {
        auto* Flipbook = Body->GetFlipbook();
        Layer->SetVisibility(bInvulnerable && RimMaterials.IsValidIndex(I) && RimMaterials[I] && Flipbook);
        if (bInvulnerable && RimMaterials.IsValidIndex(I) && RimMaterials[I] && Flipbook)
        {
            if (Layer->GetFlipbook()!=Flipbook) { Layer->SetFlipbook(Flipbook); Layer->Stop(); }
            const int32 FrameIndex = Body->GetPlaybackPositionInFrames();
            Layer->SetPlaybackPositionInFrames(FrameIndex,false);
            if (const UPaperSprite* Sprite=Flipbook->GetSpriteAtFrame(FrameIndex))
            {
                if (const UTexture2D* Texture=Sprite->GetBakedTexture())
                {
                    const FVector Offset = Layer->GetRelativeLocation();
                    RimMaterials[I]->SetVectorParameterValue(TEXT("UVOffset"),FLinearColor(Offset.X / (3.125f * Texture->GetSizeX()), -Offset.Z / (3.125f * Texture->GetSizeY()),0,0));
                }
            }
        }
    }
    SetEvasion(bEvasion);
}

void UARPlayerStatusVisualComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    SetEvasion(false);
    for (const auto& Layer : Layers) if (Layer) Layer->DestroyComponent();
    for (const auto& Layer : Rim) if (Layer) Layer->DestroyComponent();
    Layers.Empty(); Rim.Empty(); RimMaterials.Empty();
    Super::EndPlay(Reason);
}
