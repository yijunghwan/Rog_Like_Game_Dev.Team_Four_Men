#include "Presentation/ARHitFeedback.h"
#include "Presentation/ARVisualCenter.h"
#include "Presentation/ARCombatPresentation.h"
#include "Presentation/ARImpactSlowMotionSubsystem.h"
#include "Foundation/Blueprint/ARTimeBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Combat/ARCombatSubsystem.h"
#include "Foundation/Components/ARStatusEffectComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Interfaces/ARCombatTargetInterface.h"
#include "Acquisition/ARRunViewportLayout.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "PaperFlipbookComponent.h"
#include "PaperSpriteComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Rendering/DrawElements.h"
#include "Engine/World.h"
#include "Map/ARMapRuntimeComponent.h"
#include "UObject/UObjectIterator.h"

namespace
{
double RealNow(){ return FPlatformTime::Seconds(); }
bool Remember(TArray<FGuid>& Hits,const FGuid& Id)
{
    if(!Id.IsValid())return true;
    if(Hits.Contains(Id))return false;
    if(Hits.Num()>=64)Hits.RemoveAt(0);
    Hits.Add(Id);return true;
}
}

UARHitVisualComponent::UARHitVisualComponent()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.bTickEvenWhenPaused=true;
    HitProfile=TSoftObjectPtr<UARHitFeedbackProfile>(FSoftObjectPath(TEXT("/Game/Game/Foundation/Data/DA_HitFeedback.DA_HitFeedback")));
}
void UARHitVisualComponent::BeginPlay()
{
    Super::BeginPlay();Settings(); // Preload shared art before the first hit.
    VisualTicker=FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this,[this](float){AdvanceVisuals();return true;}));
    for(TObjectIterator<UARMapRuntimeComponent> It;It;++It)
        if(It->GetWorld()==GetWorld() && !It->HasAnyFlags(RF_ClassDefaultObject))
        {RoomRuntime=*It;It->OnRoomEntered.AddUniqueDynamic(this,&UARHitVisualComponent::RoomEntered);break;}
}
void UARHitVisualComponent::RoomEntered(const FARMapContext& Context,UARMapRoomDefinition* Room)
{
    ResetFlash();ResetPunch();
    OnRoomChanged();
}
UARMapRuntimeComponent* UARHitVisualComponent::GetRoomRuntime() const { return RoomRuntime.Get(); }
UARHitFeedbackProfile* UARHitVisualComponent::Settings(){ return HitProfile.LoadSynchronous(); }
UMaterialInterface* UARHitVisualComponent::ResolveSpriteMaterial(UMaterialInterface* Material)
{
    if(Material)
        if(auto* Owner=Cast<UARHitVisualComponent>(Material->GetOuter()))
            if(Owner->FlashMID==Material && Owner->OriginalMaterial)return Owner->OriginalMaterial;
    return Material;
}
void UARHitVisualComponent::ResetFlash()
{
    // Another visual may have temporarily replaced this MID and kept a reference to it.
    // Neutralize it even when it no longer occupies the sprite's material slot.
    if(FlashMID)FlashMID->SetScalarParameterValue(TEXT("FlashAmount"),0);
    if(IsValid(FlashTarget) && FlashMID && FlashTarget->GetMaterial(0)==FlashMID)
        FlashTarget->SetMaterial(0,OriginalMaterial);
    FlashMID=nullptr;OriginalMaterial=nullptr;FlashTarget=nullptr;FlashStarted=-100;
}
void UARHitVisualComponent::Flash()
{
    if(!bFlashSprite){ResetFlash();return;}
    const double Now=RealNow();
    if(Now-FlashStarted<.06)return;
    auto* Config=Settings();if(!Config)return;
    UMeshComponent* Target=SpriteTarget;
    if(!Target)
    {
        if(auto* FB=GetOwner()->FindComponentByClass<UPaperFlipbookComponent>())Target=FB;
        else Target=GetOwner()->FindComponentByClass<UPaperSpriteComponent>();
    }
    if(!IsValid(Target))return;
    if(FlashTarget!=Target || !FlashMID || Target->GetMaterial(0)!=FlashMID)
    {
        ResetFlash();FlashTarget=Target;OriginalMaterial=Target->GetMaterial(0);
        if(!OriginalMaterial)return;
        const EBlendMode Mode=OriginalMaterial->GetBlendMode();
        // Unsupported/custom blend modes keep their own shader rather than losing alpha/depth semantics.
        UMaterialInterface* Parent=Mode==BLEND_Masked?Config->MaskedFlash.Get():
            (Mode==BLEND_Translucent?Config->TranslucentFlash.Get():nullptr);
        if(!Parent){ResetFlash();return;}
#if WITH_EDITOR
        if(Parent->IsCompiling()){ResetFlash();return;} // Keep the real sprite while editor shaders are pending.
#endif
        FlashMID=UMaterialInstanceDynamic::Create(Parent,this);
        Target->SetMaterial(0,FlashMID);
    }
    FlashStarted=Now;
    FlashMID->SetVectorParameterValue(TEXT("FlashColor"),FLinearColor::White);
    FlashMID->SetScalarParameterValue(TEXT("FlashAmount"),1);
}
void UARHitVisualComponent::PunchSprite(FVector Direction,float PushPixels,int32 StopFrames)
{
    USceneComponent* Target=SpriteTarget;
    if(!Target)
    {
        if(auto* FB=GetOwner()->FindComponentByClass<UPaperFlipbookComponent>())Target=FB;
        else Target=GetOwner()->FindComponentByClass<UPaperSpriteComponent>();
    }
    if(!IsValid(Target))return;
    ResetPunch(); // 이전 밀림이 남아 있으면 제자리로 돌린 뒤 새로 시작
    Direction.Z=0;
    PunchTarget=Target;PunchBase=Target->GetRelativeLocation();PunchDirection=Direction.GetSafeNormal();
    PunchPixels=FMath::Max(0.f,PushPixels);PunchStop=FMath::Max(0,StopFrames)/24.f;PunchStarted=RealNow();
    // 정지 동안 흰 실루엣 유지: 점멸 시작 시각을 정지 끝으로 미룬다(그 전까지 FlashAmount 1)
    if(FlashMID && PunchStop>0)FlashStarted=FMath::Max(FlashStarted,PunchStarted+PunchStop);
}
void UARHitVisualComponent::ResetPunch()
{
    if(PunchStarted>=0 && PunchTarget.IsValid())PunchTarget->SetRelativeLocation(PunchBase);
    PunchTarget=nullptr;PunchStarted=-100;
}
void UARHitVisualComponent::AdvancePunch()
{
    if(PunchStarted<0)return;
    if(!PunchTarget.IsValid()){PunchTarget=nullptr;PunchStarted=-100;return;}
    const float Age=float(RealNow()-PunchStarted),After=Age-PunchStop;
    if(After>=.24f){ResetPunch();return;}
    const float Pixels=Age<PunchStop?0.f:(After<.08f?PunchPixels:(After<.16f?FMath::CeilToFloat(PunchPixels*.5f):-1.f));
    const auto* Config=Settings();
    FVector Offset=PunchDirection*Pixels*(Config?Config->CentimetersPerPixel:3.125f);
    if(const USceneComponent* Parent=PunchTarget->GetAttachParent())Offset=Parent->GetComponentTransform().InverseTransformVector(Offset);
    PunchTarget->SetRelativeLocation(PunchBase+Offset);
}
void UARHitVisualComponent::TickComponent(float DeltaTime,ELevelTick Type,FActorComponentTickFunction* Function)
{
    Super::TickComponent(DeltaTime,Type,Function);AdvanceVisuals();
}
void UARHitVisualComponent::AdvanceVisuals()
{
    AdvancePunch();
    if(FlashMID)
    {
        const float T=float((RealNow()-FlashStarted)/FMath::Max(.02f,FlashSeconds));
        if(!bFlashSprite || T>=1 || UGameplayStatics::IsGamePaused(this))ResetFlash();
        else FlashMID->SetScalarParameterValue(TEXT("FlashAmount"),1-FMath::Clamp(T,0.f,1.f));
    }
}
void UARHitVisualComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    FTSTicker::RemoveTicker(VisualTicker);
    if(RoomRuntime.IsValid())RoomRuntime->OnRoomEntered.RemoveDynamic(this,&UARHitVisualComponent::RoomEntered);
    ResetFlash();ResetPunch();FeedbackActors.Empty();Super::EndPlay(Reason);
}
void UARHitVisualComponent::EmitArt(const FARCombatDamageResult& Result,bool bIncoming,UPaperSprite* Label,float Height,int32 Maximum)
{
    auto* Config=Settings();if(!Config)return;
    FeedbackActors.RemoveAll([](const auto& A){return !A.IsValid();});
    if(FeedbackActors.Num()>=FMath::Clamp(Maximum,1,100))
    {if(FeedbackActors[0].IsValid())FeedbackActors[0]->Destroy();FeedbackActors.RemoveAt(0);}
    FVector Location=(Result.HitContext.bHasTargetSpatialSnapshot?Result.HitContext.TargetLocationSnapshot:GetOwner()->GetActorLocation())+ARPresentation::VisualOffset(GetOwner());
    auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0);
    const FVector Up=Camera?Camera->GetCameraRotation().Quaternion().GetUpVector():FVector::UpVector;
    Location+=Up*Height*FMath::Max(1.f,GetOwner()->GetActorScale3D().GetAbsMax())+FVector(0,0,5);
    if(auto* Effect=GetWorld()->SpawnActor<AARCombatSpriteEffect>(Location,FRotator::ZeroRotator))
    {
        Effect->StartFeedback(Config,bIncoming?Result.FinalDamage:0,Label,FeedbackSequence++);
        FeedbackActors.Add(Effect);
    }
}
void AARCombatSpriteEffect::StartFeedback(UARHitFeedbackProfile* Profile,int32 Damage,UPaperSprite* Label,int32 Sequence)
{
    if(!Profile){Destroy();return;}
    bNumber=true;StartedAt=UARTimeBlueprintLibrary::GetTimeGroupSeconds(this,EARTimeGroup::Player);Origin=GetActorLocation();
    Lifetime=Label?.58f:.85f;Rise=16*Profile->CentimetersPerPixel;Drift=((Sequence%3)-1)*12.f;
    if(auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0))
        SetActorRotation(Camera->GetCameraRotation().Quaternion()*FRotator(0,90,0).Quaternion());
    if(Label)AddGlyph(Label,0);
    else
    {
        const FString Text=TEXT("-")+FString::FromInt(FMath::Max(1,Damage));
        const float Advance=7*Profile->CentimetersPerPixel;
        float Offset=-.5f*(Text.Len()-1)*Advance;
        for(TCHAR C:Text)
        {
            if(C==TEXT('-'))AddGlyph(Profile->Minus,Offset);
            else if(Profile->PlayerDigits.IsValidIndex(C-TEXT('0')))AddGlyph(Profile->PlayerDigits[C-TEXT('0')],Offset);
            Offset+=Advance;
        }
    }
    if(GlyphComponents.IsEmpty())Destroy();else NumberReadyFrame=GFrameCounter;
}
void UARDamageNumberComponent::EvadedFeedback(AActor* Target,const FARCombatDamageResult& Result)
{
    if(Target!=GetOwner() || !bShowMiss || Result.Outcome!=EARDamageOutcome::Evaded)return;
    if(!Remember(RecentHits,Result.HitContext.HitId) || RealNow()-LastLabel<.08)return;
    LastLabel=RealNow();if(auto* P=Settings())EmitArt(Result,false,P->Miss,Height,MaximumNumbers);
}
void UARDamageNumberComponent::BlockedFeedback(AActor* Target,const FARCombatDamageResult& Result)
{
    if(Target!=GetOwner() || !bShowInvulnerable || Result.Outcome!=EARDamageOutcome::Blocked || Result.FailureReason!=EARRequestResult::Blocked)return;
    if(!Remember(RecentHits,Result.HitContext.HitId) || RealNow()-LastLabel<.08)return;
    LastLabel=RealNow();if(auto* P=Settings())EmitArt(Result,false,P->Invulnerable,Height,MaximumNumbers);
}

void UARPlayerHitFeedbackComponent::BeginPlay()
{
    Super::BeginPlay();
    if(auto* Health=GetOwner()->FindComponentByClass<UARHealthComponent>())
    {
        Health->OnDamageApplied.AddUniqueDynamic(this,&UARPlayerHitFeedbackComponent::Received);
        Health->OnHealthRestored.AddUniqueDynamic(this,&UARPlayerHitFeedbackComponent::Restored);
        Health->OnDeath.AddUniqueDynamic(this, &UARPlayerHitFeedbackComponent::Died);
    }
    if (auto* Status = GetOwner()->FindComponentByClass<UARStatusEffectComponent>())
    {
        Status->OnStatusAddedNative.AddUObject(this, &UARPlayerHitFeedbackComponent::StatusChanged);
        Status->OnStatusUpdatedNative.AddUObject(this, &UARPlayerHitFeedbackComponent::StatusChanged);
        Status->OnStatusRemovedNative.AddUObject(this, &UARPlayerHitFeedbackComponent::StatusChanged);
    }
    RefreshCrowdControl();
}

APlayerController* UARPlayerHitFeedbackComponent::GetLocalController() const
{
    const auto* Pawn = Cast<APawn>(GetOwner());
    auto* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
    return PC && PC->IsLocalController() && PC->GetPawn() == Pawn ? PC : nullptr;
}

bool UARPlayerHitFeedbackComponent::CanPresent() const
{
    const auto* Player = Cast<AARPlayerCharacter>(GetOwner());
    const auto* Room = GetRoomRuntime();
    return GetLocalController() && Player && !GetWorld()->IsPaused() && !Player->GetHealthComponent()->IsDead()
        && Player->GetHealthComponent()->GetCurrentHealth() > 0.0f && !Player->GetUIManagerComponent()->IsScreenOpen()
        && (!Room || (!Room->IsBusy() && !Room->IsTransitionPresenting()));
}

void UARPlayerHitFeedbackComponent::EnsureVignette()
{
    auto* PC = GetLocalController();
    if (!PC || !(bDamageVignette || bHealingVignette || bGoldVignette || bCrowdControlVignette))
    {if(Vignette){Vignette->RemoveFromParent();Vignette=nullptr;}return;}
    if (!Vignette)
    {
        Vignette=CreateWidget<UARCombatVignetteWidget>(PC);
        if (Vignette)
        {
            Vignette->SetVisibility(ESlateVisibility::HitTestInvisible);
            Vignette->AddToPlayerScreen(5);
        }
    }
}

void UARPlayerHitFeedbackComponent::NotifyGoldGained()
{
    if (!bGoldVignette || bPendingGold || !GetLocalController()) return;
    bPendingGold = true;
    PendingGoldFrame = GFrameCounter;
}

void UARPlayerHitFeedbackComponent::RefreshCrowdControl()
{
    const auto* Status = GetOwner()->FindComponentByClass<UARStatusEffectComponent>();
    bHasCrowdControl = Status && (Status->HasStatus(ARGameplayTags::Status_Stun) || Status->HasStatus(ARGameplayTags::Status_Root));
}

void UARPlayerHitFeedbackComponent::StatusChanged(AActor* Target, const FARStatusEffectView& Status)
{
    if (Target == GetOwner() && (Status.StatusTag == ARGameplayTags::Status_Stun || Status.StatusTag == ARGameplayTags::Status_Root))
    {
        RefreshCrowdControl();
    }
}

void UARPlayerHitFeedbackComponent::ClearPresentation(bool bDiscardGold)
{
    bWasPresenting = false;
    if (bDiscardGold) bPendingGold = false;
    if (Vignette)
    {
        Vignette->ClearPulse();
        Vignette->SetCrowdControl(false, nullptr);
    }
    if (auto* World = GetWorld())
        if (auto* Impact = World->GetSubsystem<UARImpactSlowMotionSubsystem>()) Impact->CancelPlayerHit(Cast<APawn>(GetOwner()));
}

void UARPlayerHitFeedbackComponent::OnRoomChanged()
{
    ClearPresentation(true);
}

void UARPlayerHitFeedbackComponent::Died(AActor* Target, const FARCombatDamageResult& Result)
{
    if (Target == GetOwner()) ClearPresentation(true);
}

void UARPlayerHitFeedbackComponent::AdvanceVisuals()
{
    Super::AdvanceVisuals();
    EnsureVignette();
    if (!CanPresent())
    {
        const auto* Player = Cast<AARPlayerCharacter>(GetOwner());
        const auto* Room = GetRoomRuntime();
        const bool bDiscardGold = !bGoldVignette || !GetLocalController() || !Player
            || Player->GetHealthComponent()->IsDead() || (Room && Room->IsBusy());
        ClearPresentation(bDiscardGold);
        return;
    }
    if (!bWasPresenting) RefreshCrowdControl();
    bWasPresenting = true;
    if (!bGoldVignette) bPendingGold = false;
    if (!Vignette) return;
    Vignette->AdvancePulse();
    const EARCombatVignettePulse Kind = Vignette->GetPulseKind();
    if ((Kind == EARCombatVignettePulse::Damage && !bDamageVignette) ||
        (Kind == EARCombatVignettePulse::Healing && !bHealingVignette) ||
        (Kind == EARCombatVignettePulse::Gold && !bGoldVignette)) Vignette->ClearPulse();
    if (bPendingGold && GFrameCounter != PendingGoldFrame)
    {
        bPendingGold = false;
        Vignette->Pulse(EARCombatVignettePulse::Gold, Settings());
    }
    Vignette->SetCrowdControl(bCrowdControlVignette && bHasCrowdControl, bHasCrowdControl ? Settings() : nullptr);
}
void UARPlayerHitFeedbackComponent::Received(AActor* Target,const FARCombatDamageResult& Result)
{
    if(Target!=GetOwner() || Result.Outcome!=EARDamageOutcome::Applied || !Remember(RecentHits,Result.HitContext.HitId))return;
    const float HP=Result.HitContext.HealthDamageSnapshot;
    const bool Shield=Result.ShieldDamage>0;
    if(bShowDamageNumbers && (HP>0 || (bNumberIncludesShield && Shield)))
    {
        FARCombatDamageResult Display=Result;
        Display.FinalDamage=FMath::Max(1,FMath::RoundToInt(HP)+(bNumberIncludesShield?Result.ShieldDamage:0));
        EmitArt(Display,true,nullptr,Height,MaximumNumbers);
    }
    const bool bDirectHit = Result.HitContext.Delivery == EARDamageDelivery::Direct;
    if(bDirectHit && (HP>0 || (bFlashIncludesShield && Shield)))Flash();
    if (!CanPresent()) return;
    if (bDamageVignette && (HP > 0 || (bVignetteIncludesShield && Shield)))
    {
        EnsureVignette();
        if (Vignette) Vignette->Pulse(EARCombatVignettePulse::Damage, Settings());
    }
    if (bPlayerHitSlowMotion && HP > 0 && !Result.bKilledTarget && bDirectHit)
    {
        const auto* Attacker = Cast<IARCombatTargetInterface>(Result.HitContext.Attacker.Get());
        if (Attacker && Result.HitContext.Attacker.Get() != Target && Attacker->GetCombatTeam() == EARCombatTeam::Enemy)
        {
            if (auto* Impact = GetWorld()->GetSubsystem<UARImpactSlowMotionSubsystem>())
            {
                const auto* Profile = Settings();
                if (!Profile) Profile = GetDefault<UARHitFeedbackProfile>();
                Impact->QueuePlayerHit(Profile->PlayerHitSlowSeconds, Profile->PlayerHitSlowRate,
                    Profile->PlayerHitSlowCooldown, Cast<APawn>(Target), GetRoomRuntime());
            }
        }
    }
}
void UARPlayerHitFeedbackComponent::Restored(AActor* Target,float Applied,const FARSourceInfo& Source,EARHealthRestoreCause Cause)
{
    if(Target!=GetOwner() || Applied<=0 || Cause==EARHealthRestoreCause::Absorption || !bHealingVignette || !CanPresent())return;
    EnsureVignette();if(Vignette)Vignette->Pulse(EARCombatVignettePulse::Healing,Settings());
}
void UARPlayerHitFeedbackComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if(auto* Health=GetOwner()->FindComponentByClass<UARHealthComponent>())
    {
        Health->OnDamageApplied.RemoveDynamic(this,&UARPlayerHitFeedbackComponent::Received);
        Health->OnHealthRestored.RemoveDynamic(this,&UARPlayerHitFeedbackComponent::Restored);
        Health->OnDeath.RemoveDynamic(this, &UARPlayerHitFeedbackComponent::Died);
    }
    if (auto* Status = GetOwner()->FindComponentByClass<UARStatusEffectComponent>())
    {
        Status->OnStatusAddedNative.RemoveAll(this);
        Status->OnStatusUpdatedNative.RemoveAll(this);
        Status->OnStatusRemovedNative.RemoveAll(this);
    }
    ClearPresentation(true);
    if(Vignette){Vignette->RemoveFromParent();Vignette=nullptr;}
    Super::EndPlay(Reason);
}

namespace
{
bool EnsureVignetteMaterial(UObject* Owner, const UARHitFeedbackProfile* Profile, TObjectPtr<UMaterialInstanceDynamic>& MID, FSlateBrush& Brush)
{
    if (MID) return true;
    if (!Profile || !Profile->VignetteMaterial) return false;
#if WITH_EDITOR
    if (Profile->VignetteMaterial->IsCompiling()) return false;
#endif
    MID = UMaterialInstanceDynamic::Create(Profile->VignetteMaterial, Owner);
    Brush.SetResourceObject(MID);
    Brush.DrawAs = ESlateBrushDrawType::Image;
    return MID != nullptr;
}

void InvalidateVignette(const UWidget* Widget)
{
    if (auto Slate = Widget->GetCachedWidget()) Slate->Invalidate(EInvalidateWidgetReason::Paint);
}
}

void UARCombatVignetteWidget::Pulse(EARCombatVignettePulse Kind, const UARHitFeedbackProfile* Profile)
{
    AdvancePulse();
    const double Now = RealNow();
    if (!Profile || Kind < PulseKind || (Kind == PulseKind && (Kind == EARCombatVignettePulse::Gold || Now - Started < .08))
        || !EnsureVignetteMaterial(this, Profile, MID, Brush)) return;

    FLinearColor Color;
    switch (Kind)
    {
    case EARCombatVignettePulse::Damage:
        Color = FLinearColor(.65f, .015f, .025f);
        PeakAlpha = .42f;
        Duration = Profile->DamageVignetteSeconds;
        break;
    case EARCombatVignettePulse::Healing:
        Color = FLinearColor(.04f, .50f, .12f);
        PeakAlpha = .30f;
        Duration = Profile->HealingVignetteSeconds;
        break;
    case EARCombatVignettePulse::Gold:
        Color = FLinearColor(1.0f, .59f, .065f);
        PeakAlpha = FMath::Clamp(Profile->GoldVignetteOpacity, 0.0f, 1.0f);
        Duration = Profile->GoldVignetteSeconds;
        break;
    default:
        return;
    }
    PulseKind = Kind;
    Started = Now;
    Duration = FMath::Clamp(Duration, .05f, 3.0f);
    Alpha = PeakAlpha;
    MID->SetVectorParameterValue(TEXT("PulseColor"), Color);
    InvalidateVignette(this);
}

void UARCombatVignetteWidget::ClearPulse()
{
    if (PulseKind == EARCombatVignettePulse::None) return;
    PulseKind = EARCombatVignettePulse::None;
    Alpha = 0.0f;
    InvalidateVignette(this);
}

void UARCombatVignetteWidget::AdvancePulse()
{
    if (PulseKind == EARCombatVignettePulse::None) return;
    const float Age = float((RealNow() - Started) / Duration);
    if (Age >= 1.0f)
    {
        ClearPulse();
        return;
    }
    Alpha = PeakAlpha * FMath::Pow(1.0f - FMath::Clamp(Age, 0.0f, 1.0f), 1.5f);
    InvalidateVignette(this);
}

void UARCombatVignetteWidget::SetCrowdControl(bool bActive, const UARHitFeedbackProfile* Profile)
{
    float NewAlpha = 0.0f;
    if (bActive && Profile && EnsureVignetteMaterial(this, Profile, CrowdControlMID, CrowdControlBrush))
    {
        NewAlpha = FMath::Clamp(Profile->CrowdControlVignetteOpacity, 0.0f, 1.0f);
    }
    if (NewAlpha == CrowdControlAlpha) return;
    CrowdControlAlpha = NewAlpha;
    if (CrowdControlMID) CrowdControlMID->SetVectorParameterValue(TEXT("PulseColor"), FLinearColor(.48f, .13f, .76f));
    InvalidateVignette(this);
}

float UARCombatVignetteWidget::GetCrowdControlAlpha() const
{
    return CrowdControlAlpha * (IsDamagePulse() ? .5f : 1.0f);
}

int32 UARCombatVignetteWidget::NativePaint(const FPaintArgs& Args,const FGeometry& Geometry,const FSlateRect& Culling,FSlateWindowElementList& Elements,int32 Layer,const FWidgetStyle& Style,bool bParentEnabled) const
{
    if (Alpha <= 0.0f && CrowdControlAlpha <= 0.0f) return Layer;
    // The cached widget and viewport use the same desktop coordinates even in a moved PIE window.
    const FBox2D Rect = ARRunUILayout::CameraRect(this, GetCachedGeometry());
    const FVector2D Size = Rect.GetSize();
    if (Size.X <= 0.0 || Size.Y <= 0.0) return Layer;
    const float Aspect = float(Size.X / Size.Y);
    const auto Paint = Geometry.ToPaintGeometry(Size, FSlateLayoutTransform(Rect.Min));
    if (CrowdControlMID && CrowdControlAlpha > 0.0f)
    {
        CrowdControlMID->SetScalarParameterValue(TEXT("Aspect"), Aspect);
        CrowdControlMID->SetScalarParameterValue(TEXT("PulseAlpha"), GetCrowdControlAlpha());
        FSlateDrawElement::MakeBox(Elements, Layer++, Paint, &CrowdControlBrush, ESlateDrawEffect::None, FLinearColor::White);
    }
    if (MID && Alpha > 0.0f)
    {
        MID->SetScalarParameterValue(TEXT("Aspect"), Aspect);
        MID->SetScalarParameterValue(TEXT("PulseAlpha"), Alpha);
        FSlateDrawElement::MakeBox(Elements, Layer, Paint, &Brush, ESlateDrawEffect::None, FLinearColor::White);
    }
    return Layer;
}
