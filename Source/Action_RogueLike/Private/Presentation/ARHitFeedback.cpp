#include "Presentation/ARHitFeedback.h"
#include "Presentation/ARVisualCenter.h"
#include "Presentation/ARCombatPresentation.h"
#include "Foundation/Blueprint/ARTimeBlueprintLibrary.h"
#include "Foundation/Combat/ARCombatSubsystem.h"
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
    if(auto* Player=Cast<UARPlayerHitFeedbackComponent>(this))if(auto* Overlay=Player->GetVignette())Overlay->ClearPulse();
}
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
    }
}
void UARPlayerHitFeedbackComponent::EnsureVignette()
{
    auto* PC=UGameplayStatics::GetPlayerController(this,0);
    if(!PC || PC->GetPawn()!=GetOwner() || !PC->IsLocalController())
    {if(Vignette){Vignette->RemoveFromParent();Vignette=nullptr;}return;}
    if(!Vignette && (bDamageVignette || bHealingVignette))
    {
        Vignette=CreateWidget<UARCombatVignetteWidget>(PC);
        Vignette->SetVisibility(ESlateVisibility::HitTestInvisible);Vignette->AddToPlayerScreen(5);
    }
}
void UARPlayerHitFeedbackComponent::TickComponent(float DeltaTime,ELevelTick Type,FActorComponentTickFunction* Function)
{
    Super::TickComponent(DeltaTime,Type,Function);
}
void UARPlayerHitFeedbackComponent::AdvanceVisuals()
{
    Super::AdvanceVisuals();EnsureVignette();
    if(Vignette)Vignette->AdvancePulse();
    if(Vignette && ((!bDamageVignette && Vignette->IsDamagePulse()) || (!bHealingVignette && !Vignette->IsDamagePulse())))Vignette->ClearPulse();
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
    if(HP>0 || (bFlashIncludesShield && Shield))Flash();
    if(bDamageVignette && (HP>0 || (bVignetteIncludesShield && Shield)))
    {EnsureVignette();if(Vignette)Vignette->Pulse(true,Settings());}
}
void UARPlayerHitFeedbackComponent::Restored(AActor* Target,float Applied,const FARSourceInfo& Source,EARHealthRestoreCause Cause)
{
    if(Target!=GetOwner() || Applied<=0 || Cause==EARHealthRestoreCause::Absorption || !bHealingVignette)return;
    EnsureVignette();if(Vignette)Vignette->Pulse(false,Settings());
}
void UARPlayerHitFeedbackComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if(auto* Health=GetOwner()->FindComponentByClass<UARHealthComponent>())
    {Health->OnDamageApplied.RemoveDynamic(this,&UARPlayerHitFeedbackComponent::Received);Health->OnHealthRestored.RemoveDynamic(this,&UARPlayerHitFeedbackComponent::Restored);}
    if(Vignette){Vignette->ClearPulse();Vignette->RemoveFromParent();Vignette=nullptr;}
    Super::EndPlay(Reason);
}
void UARCombatVignetteWidget::Pulse(bool bDamage,UARHitFeedbackProfile* Profile)
{
#if WITH_EDITOR
    if(Profile && Profile->VignetteMaterial && Profile->VignetteMaterial->IsCompiling())return;
#endif
    const double Now=RealNow();
    if(!bDamage && bRed && Now-Started<Duration)return;
    if(bDamage==bRed && Now-Started<.08)return;
    if(!MID && Profile && Profile->VignetteMaterial)
    {MID=UMaterialInstanceDynamic::Create(Profile->VignetteMaterial,this);Brush.SetResourceObject(MID);Brush.DrawAs=ESlateBrushDrawType::Image;}
    if(!MID)return;
    const UARHitFeedbackProfile* Defaults=GetDefault<UARHitFeedbackProfile>();
    const float Seconds=bDamage?(Profile?Profile->DamageVignetteSeconds:Defaults->DamageVignetteSeconds)
        :(Profile?Profile->HealingVignetteSeconds:Defaults->HealingVignetteSeconds);
    bRed=bDamage;Started=Now;Duration=FMath::Clamp(Seconds,.05f,3.f);Alpha=bDamage?.42f:.3f;
    MID->SetVectorParameterValue(TEXT("PulseColor"),bDamage?FLinearColor(.65f,.015f,.025f,1):FLinearColor(.04f,.5f,.12f,1));
    MID->SetScalarParameterValue(TEXT("PulseAlpha"),Alpha);
}
void UARCombatVignetteWidget::ClearPulse(){Alpha=0;Started=-100;if(MID)MID->SetScalarParameterValue(TEXT("PulseAlpha"),0);}
void UARCombatVignetteWidget::NativeTick(const FGeometry& Geometry,float DeltaTime)
{
    Super::NativeTick(Geometry,DeltaTime);AdvancePulse();
}
void UARCombatVignetteWidget::AdvancePulse()
{
    if(UGameplayStatics::IsGamePaused(this)){ClearPulse();return;}
    Alpha=(bRed?.42f:.3f)*FMath::Pow(1-FMath::Clamp(float((RealNow()-Started)/Duration),0.f,1.f),1.5f);
    if(MID)MID->SetScalarParameterValue(TEXT("PulseAlpha"),Alpha);
}
int32 UARCombatVignetteWidget::NativePaint(const FPaintArgs& Args,const FGeometry& Geometry,const FSlateRect& Culling,FSlateWindowElementList& Elements,int32 Layer,const FWidgetStyle& Style,bool bParentEnabled) const
{
    if(MID && Alpha>0)
    {
        const FBox2D Rect=ARRunUILayout::CameraRect(this,Geometry);
        MID->SetScalarParameterValue(TEXT("Aspect"),Rect.GetSize().X/FMath::Max(1.,Rect.GetSize().Y));
        FSlateDrawElement::MakeBox(Elements,Layer,Geometry.ToPaintGeometry(Rect.GetSize(),FSlateLayoutTransform(Rect.Min)),&Brush,ESlateDrawEffect::None,FLinearColor::White);
    }
    return Layer;
}
