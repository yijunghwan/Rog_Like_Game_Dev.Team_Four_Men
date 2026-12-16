#include "Presentation/ARCombatPresentation.h"
#include "Presentation/ARVisualCenter.h"
#include "Presentation/ARImpactSlowMotionSubsystem.h"
#include "Foundation/Blueprint/ARTimeBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Combat/ARCombatSubsystem.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Blueprint/ARStatsBlueprintLibrary.h"
#include "Foundation/Interfaces/ARCombatTargetInterface.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Map/ARMapRuntimeComponent.h"
#include "UObject/UObjectIterator.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "PaperSprite.h"
#include "PaperSpriteComponent.h"
#include "PaperFlipbook.h"
#include "PaperFlipbookComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/UnrealType.h"

namespace ARPresentation
{
    UARCombatPresentationProfile* DefaultProfile()
    {
        return LoadObject<UARCombatPresentationProfile>(nullptr,TEXT("/Game/Game/Foundation/Data/DA_CombatPresentation.DA_CombatPresentation"));
    }
    UARCombatPresentationProfile* Resolve(TSoftObjectPtr<UARCombatPresentationProfile> Profile)
    { return Profile.IsNull()?DefaultProfile():Profile.LoadSynchronous(); }
    double Now(const UObject* Context)
    { return UARTimeBlueprintLibrary::GetTimeGroupSeconds(Context,EARTimeGroup::Player); }
    double Number(const UObject* Object,FName Field)
    {
        if (!IsValid(Object)) return 0;
        const auto* Property=FindFProperty<FNumericProperty>(Object->GetClass(),Field);
        if (!Property) return 0;
        const void* Value=Property->ContainerPtrToValuePtr<void>(Object);
        return Property->IsFloatingPoint()?Property->GetFloatingPointPropertyValue(Value):double(Property->GetSignedIntPropertyValue(Value));
    }
    bool Flag(const UObject* Object,FName Field)
    {
        const auto* P=IsValid(Object)?FindFProperty<FBoolProperty>(Object->GetClass(),Field):nullptr;
        return P && P->GetPropertyValue_InContainer(Object);
    }
    AActor* Actor(const UObject* Object,FName Field)
    {
        const auto* P=IsValid(Object)?FindFProperty<FObjectPropertyBase>(Object->GetClass(),Field):nullptr;
        return P?Cast<AActor>(P->GetObjectPropertyValue_InContainer(Object)):nullptr;
    }
    // 1.0.3.1.1: 무기 판정과 같은 사거리 배율(BP_Excalibur_W::GetRangeScale = 최종 사거리 / BaseRange).
    // 실행 액터의 Runtime에 BaseRange가 없으면 100(기본 사거리). 사거리 스탯이 없으면 1.
    float RangeScale(const UObject* Execution,AActor* Player)
    {
        if (!IsValid(Player)) return 1.f;
        const float Range=UARStatsBlueprintLibrary::GetFinalStat(Player,EARStatType::Range);
        if (!(Range>0.f)) return 1.f;
        const UObject* Runtime=nullptr;
        if (const auto* P=IsValid(Execution)?FindFProperty<FObjectPropertyBase>(Execution->GetClass(),TEXT("Runtime")):nullptr) Runtime=P->GetObjectPropertyValue_InContainer(Execution);
        const double Base=Number(Runtime,TEXT("BaseRange"));
        return Range/float(Base>0.?Base:100.);
    }
    FVector Vector(const UObject* Object,FName Field,FVector Fallback)
    {
        const auto* P=IsValid(Object)?FindFProperty<FStructProperty>(Object->GetClass(),Field):nullptr;
        return P && P->Struct==TBaseStructure<FVector>::Get()?*P->ContainerPtrToValuePtr<FVector>(Object):Fallback;
    }
    void SuppressLegacyWind(AActor* Visual,AActor* Execution=nullptr)
    {
        auto* Profile=DefaultProfile();if (!IsValid(Visual) || !Profile) return;
        auto* Override=Visual->FindComponentByClass<UARLegacyWindOverrideComponent>();
        if (!Override) {Override=NewObject<UARLegacyWindOverrideComponent>(Visual);Visual->AddInstanceComponent(Override);Override->RegisterComponent();Override->AddTickPrerequisiteActor(Visual);}
        auto Fields=Profile->LegacyWindFields;Fields.AddUnique(TEXT("HTMLWind"));
        Override->HideFor(2.f,Fields);
        if (IsValid(Execution))
        {
            auto* Children=Execution->FindComponentByClass<UARLegacyWindOverrideComponent>();
            if (!Children) { Children=NewObject<UARLegacyWindOverrideComponent>(Execution);Execution->AddInstanceComponent(Children);Children->RegisterComponent();Children->AddTickPrerequisiteActor(Execution); }
            Children->HideFor(2.f,{TEXT("DetachedWindChildren")});
        }
    }
    UARPresentationAudioComponent* Audio(AActor* Owner)
    {
        if (!IsValid(Owner)) return nullptr;
        auto* Result=Owner->FindComponentByClass<UARPresentationAudioComponent>();
        if (!Result)
        {
            Result=NewObject<UARPresentationAudioComponent>(Owner);
            Owner->AddInstanceComponent(Result);Result->RegisterComponent();
        }
        return Result;
    }
    void ShowResolvedHit(AActor* Owner,const FARCombatDamageResult& Result,FName Style,FVector Direction,const float* PatternAngle=nullptr)
    {
        if (!IsValid(Owner) || Result.Outcome!=EARDamageOutcome::Applied || Result.FinalDamage<=0 || !Result.HitContext.bHasTargetSpatialSnapshot) return;
        auto* Profile=DefaultProfile();if (!Profile) return;
        const auto* Animation=Profile->HitEffects.Find(Style);if (!Animation || !*Animation) return;
        if (const float* StyleAngle=Profile->CutStyleAngles.Find(Style))
        {
            FVector Aim=Direction.GetSafeNormal2D();if (Aim.IsNearlyZero()) Aim=FVector::ForwardVector;
            const float Base=PatternAngle?*PatternAngle:*StyleAngle;
            const float Range=FMath::IsFinite(Profile->CutAngleRandomRange)?FMath::Clamp(Profile->CutAngleRandomRange,0.f,90.f):0;
            Direction=Aim.RotateAngleAxis((FMath::IsFinite(Base)?Base:0)+FMath::FRandRange(-Range,Range),FVector::UpVector);
        }
        FVector Location=Result.HitContext.TargetLocationSnapshot+ARPresentation::VisualOffset(Result.HitContext.Target.Get());Location.Z+=10;
        if (auto* Effect=Owner->GetWorld()->SpawnActor<AARCombatSpriteEffect>(Location,FRotator::ZeroRotator)) Effect->StartHit(*Animation,Direction);
    }
}

UARCombatPresentationProfile::UARCombatPresentationProfile()
{
    CutStyleAngles={{TEXT("silver"),0},{TEXT("gold"),0},{TEXT("royal_cut"),90}};
    PatternCutAngles={{1,0},{2,0},{3,90},{11,90},{12,0},{13,0},{42,90},{60,90}};
}

AARCombatSpriteEffect::AARCombatSpriteEffect()
{
    PrimaryActorTick.bCanEverTick=true;
    Root=CreateDefaultSubobject<USceneComponent>(TEXT("Root"));SetRootComponent(Root);
    Flipbook=CreateDefaultSubobject<UPaperFlipbookComponent>(TEXT("Hit"));Flipbook->SetupAttachment(Root);
    Flipbook->SetCollisionEnabled(ECollisionEnabled::NoCollision);Flipbook->SetCastShadow(false);
    Flipbook->SetLooping(false);Flipbook->SetVisibility(false);Flipbook->TranslucencySortPriority=40;
    FrontWind=CreateDefaultSubobject<UPaperFlipbookComponent>(TEXT("FrontWind"));FrontWind->SetupAttachment(Root);
    FrontWind->SetCollisionEnabled(ECollisionEnabled::NoCollision);FrontWind->SetCastShadow(false);
    FrontWind->SetLooping(false);FrontWind->SetVisibility(false);FrontWind->TranslucencySortPriority=2;
}
void AARCombatSpriteEffect::BeginPlay()
{
    Super::BeginPlay();
    for (TObjectIterator<UARMapRuntimeComponent> It;It;++It)
        if (It->GetWorld()==GetWorld() && !It->HasAnyFlags(RF_ClassDefaultObject))
        { RoomRuntime=*It;It->OnRoomEntered.AddUniqueDynamic(this,&AARCombatSpriteEffect::RoomEntered);break; }
}
void AARCombatSpriteEffect::EndPlay(const EEndPlayReason::Type Reason)
{
    if (RoomRuntime.IsValid()) RoomRuntime->OnRoomEntered.RemoveDynamic(this,&AARCombatSpriteEffect::RoomEntered);
    Super::EndPlay(Reason);
}
void AARCombatSpriteEffect::RoomEntered(const FARMapContext& Context,UARMapRoomDefinition* Room)
{ Destroy(); }
UPaperSpriteComponent* AARCombatSpriteEffect::AddGlyph(UPaperSprite* Sprite,float Offset)
{
    if (!Sprite) return nullptr;
    auto* Glyph=NewObject<UPaperSpriteComponent>(this);Glyph->SetupAttachment(Root);
    Glyph->SetSprite(Sprite);Glyph->SetRelativeLocation(FVector(Offset,0,0));Glyph->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Glyph->SetCastShadow(false);Glyph->TranslucencySortPriority=200;
    Glyph->SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,TEXT("/Paper2D/TranslucentUnlitSpriteMaterial.TranslucentUnlitSpriteMaterial")));
    Glyph->RegisterComponent();GlyphComponents.Add(Glyph);return Glyph;
}
void AARCombatSpriteEffect::StartNumber(UARCombatPresentationProfile* Profile,const FARCombatDamageResult& Result,int32 Sequence)
{
    if (!Profile) { Destroy();return; }
    const auto* Style=Profile->Glyphs.FindByPredicate([&](const FARDamageGlyphStyle& S){return S.Attribute==Result.HitContext.Attribute;});
    if (!Style) { Destroy();return; }
    bNumber=true;StartedAt=ARPresentation::Now(this);Origin=GetActorLocation();
    if (auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0))
        SetActorRotation(Camera->GetCameraRotation().Quaternion()*FRotator(0,90,0).Quaternion());
    Lifetime=FMath::Max(.1f,Result.bCritical?Profile->CriticalLifetime:Profile->NormalLifetime);
    Rise=(Result.bCritical?22:16)*Profile->CentimetersPerPixel;Drift=((Sequence%3)-1)*12.f;
    const FString Text=FString::FromInt(Result.FinalDamage);const float Advance=(Result.bCritical?8.f:7.f)*Profile->CentimetersPerPixel;
    const auto& Digits=Result.bCritical?Style->Critical:Style->Normal;
    float Offset=-.5f*float(Text.Len()-1)*Advance;
    if (Result.bCritical) AddGlyph(Style->CriticalIcon,Offset-Advance*1.5f);
    for (TCHAR Digit:Text)
    {
        const int32 Index=Digit-TEXT('0');if (Digits.IsValidIndex(Index)) AddGlyph(Digits[Index],Offset);
        Offset+=Advance;
    }
    if (GlyphComponents.IsEmpty()) Destroy();
    else NumberReadyFrame=GFrameCounter;
}
void AARCombatSpriteEffect::StartHit(UPaperFlipbook* Animation,FVector Direction)
{
    if (!Animation) { Destroy();return; }
    StartedAt=ARPresentation::Now(this);Lifetime=Animation->GetTotalDuration();
    Flipbook->SetFlipbook(Animation);Flipbook->SetVisibility(true);Flipbook->Stop();
    Flipbook->SetRelativeRotation(FRotator(0,Direction.Rotation().Yaw,90));
    Flipbook->SetMaterial(0,LoadObject<UMaterialInterface>(nullptr,TEXT("/Paper2D/TranslucentUnlitSpriteMaterial.TranslucentUnlitSpriteMaterial")));
}
void AARCombatSpriteEffect::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (bMagicMotes) { TickMagicMotes();return; }
    if (bEndWithSource && (!SourceExecution.IsValid() || ARPresentation::Flag(SourceExecution.Get(),TEXT("Finished")))) { Destroy();return; }
    if (FollowingPlayer.IsValid())
    {
        SetActorLocation(ARBody::Center(FollowingPlayer.Get())+FVector(0,0,5));
        if (const auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0))
            for (auto* C:{Flipbook.Get(),FrontWind.Get()}) if (auto* M=Cast<UMaterialInstanceDynamic>(C->GetMaterial(0)))
                M->SetScalarParameterValue(TEXT("ClipDistance"),float(FVector::DotProduct(GetActorLocation(),Camera->GetCameraRotation().Quaternion().GetUpVector())));
    }
    if (bWindPending)
    {
        if (!SourceExecution.IsValid() || !PendingPlayer.IsValid()) { Destroy();return; }
        if (const auto* Finished=FindFProperty<FBoolProperty>(SourceExecution->GetClass(),TEXT("Finished"));Finished && Finished->GetPropertyValue_InContainer(SourceExecution.Get())) { Destroy();return; }
        const double Rate=FMath::Max(.01,ARPresentation::Number(SourceExecution.Get(),TEXT("TimeScale")));
        const double When=ARPresentation::Number(SourceExecution.Get(),TEXT("StartTime"))+FMath::Max(0.,ARPresentation::Number(SourceExecution.Get(),TEXT("HitAt"))-PendingWind.LeadSeconds)/Rate;
        if (ARPresentation::Now(this)<When) return;
        bWindPending=false;SetActorLocation(ARBody::Center(PendingPlayer.Get())+FVector(0,0,5));
        if (PendingWind.bFollowPlayer) FollowingPlayer=PendingPlayer;
        // InitializeExecution computes Aim after the BP entry hook. Read the
        // committed values now, rather than caching that entry's default +X.
        WindDirection=ARPresentation::Vector(SourceExecution.Get(),TEXT("Aim"),WindDirection);
        auto* Visual=ARPresentation::Actor(SourceExecution.Get(),TEXT("Visual"));
        StartWind(PendingWind,SourceExecution.Get(),WindDirection,float(Rate));ARPresentation::SuppressLegacyWind(Visual?Visual:PendingVisual.Get(),SourceExecution.Get());
    }
    const float Age=float(ARPresentation::Now(this)-StartedAt);
    if (Age>=Lifetime) { Destroy();return; }
    if (bWind)
    {
        float At=FMath::Min(Age*GenerationRate,GenerationSeconds)+FMath::Max(0.f,Age-GenerationSeconds/GenerationRate);
        if (bTrackExecutionCancellation && FrozenWindAge<0 && (!SourceExecution.IsValid() ||
            (FindFProperty<FBoolProperty>(SourceExecution->GetClass(),TEXT("Finished")) &&
             FindFProperty<FBoolProperty>(SourceExecution->GetClass(),TEXT("Finished"))->GetPropertyValue_InContainer(SourceExecution.Get()))))
        {
            if (Age<GenerationSeconds/GenerationRate) { FrozenWindAge=At;FrozenAt=Age; }
        }
        float Alpha=1;
        if (FrozenWindAge>=0) { At=FrozenWindAge;Alpha=1-FMath::Clamp((Age-FrozenAt)/.2f,0.f,1.f);if (Alpha<=0) {Destroy();return;} }
        Flipbook->SetPlaybackPosition(At,false);FrontWind->SetPlaybackPosition(At,false);
        Flipbook->SetSpriteColor(FLinearColor(1,1,1,Alpha));FrontWind->SetSpriteColor(FLinearColor(1,1,1,Alpha));return;
    }
    if (!bNumber) { Flipbook->SetPlaybackPosition(Age,false);return; }
    const float T=FMath::Clamp(Age/Lifetime,0.f,1.f);
    if (auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0))
    {
        const FQuat Q=Camera->GetCameraRotation().Quaternion();
        SetActorRotation(Q*FRotator(0,90,0).Quaternion());
        SetActorLocation(Origin+Q.GetUpVector()*Rise*(1-FMath::Square(1-T))+Q.GetRightVector()*Drift*T);
    }
    const float Alpha=1-FMath::Clamp((T-.68f)/.32f,0.f,1.f);
    for (const auto& Glyph:GlyphComponents) Glyph->SetSpriteColor(FLinearColor(1,1,1,Alpha));
}

void UARDamageNumberComponent::BeginPlay()
{
    Super::BeginPlay();
    if (auto* Combat=GetWorld()->GetSubsystem<UARCombatSubsystem>())
    { Combat->OnDamageEvaded.AddUniqueDynamic(this,&UARDamageNumberComponent::EvadedFeedback);Combat->OnDamageBlocked.AddUniqueDynamic(this,&UARDamageNumberComponent::BlockedFeedback); }
    if (auto* Health=GetOwner()->FindComponentByClass<UARHealthComponent>())
        Health->OnDamageApplied.AddUniqueDynamic(this,&UARDamageNumberComponent::DamageApplied);
}
void UARDamageNumberComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if (auto* Combat=GetWorld()->GetSubsystem<UARCombatSubsystem>())
    { Combat->OnDamageEvaded.RemoveDynamic(this,&UARDamageNumberComponent::EvadedFeedback);Combat->OnDamageBlocked.RemoveDynamic(this,&UARDamageNumberComponent::BlockedFeedback); }
    if (auto* Health=GetOwner()->FindComponentByClass<UARHealthComponent>())
        Health->OnDamageApplied.RemoveDynamic(this,&UARDamageNumberComponent::DamageApplied);
    // Numbers already emitted remain alive through the killing actor's destruction.
    ActiveNumbers.Empty();Super::EndPlay(Reason);
}
void UARDamageNumberComponent::DamageApplied(AActor* Target,const FARCombatDamageResult& Result)
{
    if (Target!=GetOwner() || Result.Outcome!=EARDamageOutcome::Applied || Result.FinalDamage<=0) return;
    if (Result.HitContext.HitId.IsValid())
    {
        if (RecentHits.Contains(Result.HitContext.HitId)) return;
        if (RecentHits.Num()>=64) RecentHits.RemoveAt(0);
        RecentHits.Add(Result.HitContext.HitId);
    }
    const auto* CombatTarget = Cast<IARCombatTargetInterface>(Target);
    if (Result.HitContext.Delivery == EARDamageDelivery::Direct || !CombatTarget || CombatTarget->GetCombatTeam() != EARCombatTeam::Enemy)
    {
        Flash();
    }
    if (!bShowDamageNumbers) return;
    const FARCombatDamageResult Snapshot=Result;
    ActiveNumbers.RemoveAll([](const auto& A){return !A.IsValid();});
    if (ActiveNumbers.Num()>=FMath::Max(1,MaximumNumbers))
    { if (ActiveNumbers[0].IsValid()) ActiveNumbers[0]->Destroy();ActiveNumbers.RemoveAt(0); }
    FVector Location=(Snapshot.HitContext.bHasTargetSpatialSnapshot?Snapshot.HitContext.TargetLocationSnapshot:GetOwner()->GetActorLocation())+ARPresentation::VisualOffset(GetOwner());
    const FVector ScreenUp=UGameplayStatics::GetPlayerCameraManager(this,0)?UGameplayStatics::GetPlayerCameraManager(this,0)->GetCameraRotation().Quaternion().GetUpVector():FVector::ForwardVector;
    Location+=ScreenUp*Height*FMath::Max(1.f,GetOwner()->GetActorScale3D().GetAbsMax())+FVector(0,0,5);
    auto* Effect=GetWorld()->SpawnActor<AARCombatSpriteEffect>(Location,FRotator::ZeroRotator);
    if (Effect) { Effect->StartNumber(ARPresentation::Resolve(Profile),Snapshot,Sequence++);ActiveNumbers.Add(Effect); }
}

void UARPresentationAudioComponent::PlayCue(FName Id)
{
    auto* Settings=ARPresentation::Resolve(Profile);if (!Settings) return;
    const auto* Cue=Settings->Sounds.Find(Id);if (!Cue || !Cue->Sound) return;
    if (const auto* Existing=Loops.Find(Id);Existing && IsValid(Existing->Get()) && (*Existing)->IsPlaying()) return;
    const double Now=FPlatformTime::Seconds();
    if (const double* Last=LastPlayed.Find(Id);Last && Now-*Last<FMath::Max(0.f,Cue->MinimumInterval)) return;
    LastPlayed.Add(Id,Now);
    UAudioComponent* Audio=nullptr;
    if (Cue->bPlayWhenPaused || !GetOwner()->GetRootComponent())
    {
        Audio=UGameplayStatics::CreateSound2D(this,Cue->Sound,Cue->Volume,Cue->Pitch,0,nullptr,false,!Cue->bLoop);
        if (Audio) { Audio->SetUISound(Cue->bPlayWhenPaused);Audio->Play(); }
    }
    else Audio=UGameplayStatics::SpawnSoundAttached(Cue->Sound,GetOwner()->GetRootComponent(),NAME_None,FVector::ZeroVector,EAttachLocation::KeepRelativeOffset,Cue->bLoop||Cue->bRetainHandle,Cue->Volume,Cue->Pitch);
    if (Audio && (Cue->bLoop || Cue->bRetainHandle))
    { Audio->bAutoDestroy=!Cue->bLoop;Loops.Add(Id,Audio); }
}
void UARPresentationAudioComponent::StopCue(FName Id,float FadeSeconds)
{
    TObjectPtr<UAudioComponent> Audio;
    if (Loops.RemoveAndCopyValue(Id,Audio) && IsValid(Audio))
    { Audio->bAutoDestroy=true;Audio->FadeOut(FMath::Max(0.f,FadeSeconds),0); }
}
void UARPresentationAudioComponent::StopAllCues()
{
    TArray<FName> Ids;Loops.GetKeys(Ids);for (FName Id:Ids) StopCue(Id);
}
void UARPresentationAudioComponent::EndPlay(const EEndPlayReason::Type Reason)
{ StopAllCues();Super::EndPlay(Reason); }

UARPlayerFeedbackComponent::UARPlayerFeedbackComponent() { PrimaryComponentTick.bCanEverTick=true; }
void UARPlayerFeedbackComponent::BeginPlay()
{
    Super::BeginPlay();PreviousLocation=GetOwner()->GetActorLocation();
    if (auto* Health=GetOwner()->FindComponentByClass<UARHealthComponent>())
    {
        Health->OnDamageApplied.AddUniqueDynamic(this,&UARPlayerFeedbackComponent::Received);
        Health->OnHealthRestored.AddUniqueDynamic(this,&UARPlayerFeedbackComponent::HealthRestored);
        Health->OnShieldChanged.AddUniqueDynamic(this,&UARPlayerFeedbackComponent::ShieldChanged);
        Health->OnDeath.AddUniqueDynamic(this,&UARPlayerFeedbackComponent::Died);
    }
    if (auto* Combat=GetWorld()->GetSubsystem<UARCombatSubsystem>())
    {
        Combat->OnDamageHit.AddUniqueDynamic(this,&UARPlayerFeedbackComponent::Hit);
        Combat->OnDamageEvaded.AddUniqueDynamic(this,&UARPlayerFeedbackComponent::Evaded);
    }
    if (auto* Stats=GetOwner()->FindComponentByClass<UARStatsComponent>())
    { LastMoney=Stats->GetBaseStat(EARStatType::Money);Stats->OnFinalStatChanged.AddUniqueDynamic(this,&UARPlayerFeedbackComponent::MoneyChanged); }
    if (auto* Acquisition=GetOwner()->FindComponentByClass<UARAcquisitionComponent>())
        Acquisition->OnAcquisitionFinished.AddUniqueDynamic(this,&UARPlayerFeedbackComponent::Acquired);
}
void UARPlayerFeedbackComponent::EndPlay(const EEndPlayReason::Type Reason)
{
    if (auto* Health=GetOwner()->FindComponentByClass<UARHealthComponent>())
    {
        Health->OnDamageApplied.RemoveDynamic(this,&UARPlayerFeedbackComponent::Received);
        Health->OnHealthRestored.RemoveDynamic(this,&UARPlayerFeedbackComponent::HealthRestored);
        Health->OnShieldChanged.RemoveDynamic(this,&UARPlayerFeedbackComponent::ShieldChanged);
        Health->OnDeath.RemoveDynamic(this,&UARPlayerFeedbackComponent::Died);
    }
    if (auto* Combat=GetWorld()->GetSubsystem<UARCombatSubsystem>())
    { Combat->OnDamageHit.RemoveDynamic(this,&UARPlayerFeedbackComponent::Hit);Combat->OnDamageEvaded.RemoveDynamic(this,&UARPlayerFeedbackComponent::Evaded); }
    if (auto* Stats=GetOwner()->FindComponentByClass<UARStatsComponent>()) Stats->OnFinalStatChanged.RemoveDynamic(this,&UARPlayerFeedbackComponent::MoneyChanged);
    if (auto* Acquisition=GetOwner()->FindComponentByClass<UARAcquisitionComponent>()) Acquisition->OnAcquisitionFinished.RemoveDynamic(this,&UARPlayerFeedbackComponent::Acquired);
    Super::EndPlay(Reason);
}
void UARPlayerFeedbackComponent::Received(AActor* Target,const FARCombatDamageResult& R)
{
    if (Target!=GetOwner()) return;
    if (R.ShieldDamage>0) PlayCue(TEXT("P05"));
    if (R.HealthDamage>0) PlayCue(R.HealthDamage>=20?TEXT("P03-2"):TEXT("P03-1"));
    if (auto* H=Target->FindComponentByClass<UARHealthComponent>();R.ShieldDamage>0 && H && H->GetCurrentShield()<=0) PlayCue(TEXT("P06"));
}
void UARPlayerFeedbackComponent::Hit(AActor* Subject,const FARCombatDamageResult& R)
{
    if (Subject != GetOwner() || R.Outcome != EARDamageOutcome::Applied || R.FinalDamage <= 0)
    {
        return;
    }

    if (R.bCritical)
    {
        const auto* Settings = ARPresentation::Resolve(Profile);
        const auto* CriticalCue = Settings ? Settings->Sounds.Find(TEXT("P11-Critical")) : nullptr;
        if (CriticalCue && CriticalCue->Sound)
        {
            PlayCue(TEXT("P11-Critical"));
            return;
        }
    }

    PlayCue(TEXT("P11"));
}
void UARPlayerFeedbackComponent::Evaded(AActor* Target,const FARCombatDamageResult& R)
{ if (Target==GetOwner()) PlayCue(TEXT("P09")); }
void UARPlayerFeedbackComponent::HealthRestored(AActor* Target,float Applied,const FARSourceInfo& Source,EARHealthRestoreCause Cause)
{ if (Target==GetOwner() && Applied>0 && Cause!=EARHealthRestoreCause::Absorption) PlayCue(TEXT("P07")); }
void UARPlayerFeedbackComponent::ShieldChanged(AActor* Target,float Current,float Delta,FARShieldHandle Handle,EARResourceChangeReason Reason)
{ if (Delta>0) PlayCue(TEXT("P04")); }
void UARPlayerFeedbackComponent::Died(AActor* Target,const FARCombatDamageResult& R)
{ StopAllCues();PlayCue(TEXT("P08")); }
void UARPlayerFeedbackComponent::MoneyChanged(AActor* Target,EARStatType Stat,float Before,float After)
{
    if (Stat!=EARStatType::Money) return;
    auto* Acquisition=GetOwner()->FindComponentByClass<UARAcquisitionComponent>();
    if (!Acquisition || !Acquisition->IsProcessing()) PublishMoneyChange();
}
void UARPlayerFeedbackComponent::Acquired(const FARAcquisitionResult& Result)
{
    if (Result.IsSuccess()) PublishMoneyChange(Result.bOutcomeKnown);
    else if (auto* Stats=GetOwner()->FindComponentByClass<UARStatsComponent>()) LastMoney=Stats->GetBaseStat(EARStatType::Money);
}
void UARPlayerFeedbackComponent::PublishMoneyChange(bool bConfirmedReward)
{
    auto* Stats=GetOwner()->FindComponentByClass<UARStatsComponent>();if (!Stats) return;
    const double Money=Stats->GetBaseStat(EARStatType::Money),Delta=Money-LastMoney;LastMoney=Money;
    if (Delta > 0)
    {
        PlayCue(Delta>=100?TEXT("R01c"):Delta>=30?TEXT("R01b"):TEXT("R01a"));
        if (bConfirmedReward)
        {
            if (auto* Feedback = GetOwner()->FindComponentByClass<UARPlayerHitFeedbackComponent>()) Feedback->NotifyGoldGained();
        }
    }
    else if (Delta<0) PlayCue(TEXT("R06"));
}
void UARPlayerFeedbackComponent::TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* TickFunction)
{
    Super::TickComponent(DeltaTime,TickType,TickFunction);
    auto* Player=Cast<AARPlayerCharacter>(GetOwner());if (!Player) return;
    const FVector Location=Player->GetActorLocation();const float Distance=FVector::Dist2D(Location,PreviousLocation);PreviousLocation=Location;
    const bool Rolling=Player->IsRolling();if (Rolling && !bRolling) PlayCue(TEXT("P02"));bRolling=Rolling;
    if (Rolling || Player->GetHealthComponent()->IsDead() || Distance>300 || !Player->GetCharacterMovement()->IsMovingOnGround()) { Walked=0;return; }
    const auto* Settings=ARPresentation::Resolve(Profile);
    if (!Settings || !Settings->bFootstepSounds) { Walked=0;return; }
    Walked+=Distance;
    if (Walked>=FMath::Max(20.f,FootstepDistance)) { Walked=FMath::Fmod(Walked,FMath::Max(20.f,FootstepDistance));PlayCue((Step++%2)?TEXT("P01-2"):TEXT("P01-1")); }
}

void UARCombatPresentationLibrary::FlashLegacyEnemyOnDirectDamage(AActor* Enemy,const FARCombatDamageResult& DamageResult)
{
    if (!IsValid(Enemy) || DamageResult.HitContext.Delivery != EARDamageDelivery::Direct) return;
    // Preserve the authored flash for direct hits and the independent Blueprint phase-flash calls.
    static const FName HitFlashName(TEXT("HitFlash"));
    if (UFunction* HitFlash = Enemy->FindFunction(HitFlashName); HitFlash && HitFlash->ParmsSize == 0)
    {
        Enemy->ProcessEvent(HitFlash,nullptr);
    }
}

void UARCombatPresentationLibrary::PlayWeaponCue(AActor* Owner,FName Cue)
{ if (auto* Audio=ARPresentation::Audio(Owner)) Audio->PlayCue(Cue); }
void UARCombatPresentationLibrary::StopWeaponCue(AActor* Owner,FName Cue)
{ if (IsValid(Owner)) if (auto* Audio=Owner->FindComponentByClass<UARPresentationAudioComponent>()) Audio->StopCue(Cue); }
void UARCombatPresentationLibrary::StopWeaponCues(AActor* Owner)
{ if (IsValid(Owner)) if (auto* Audio=Owner->FindComponentByClass<UARPresentationAudioComponent>()) Audio->StopAllCues(); }
void UARCombatPresentationLibrary::ShowWeaponHit(AActor* Owner,const FARCombatDamageResult& Result,FName Style,FVector Direction)
{
    if (IsValid(Owner) && Style==TEXT("king") && Result.Outcome==EARDamageOutcome::Applied && Result.FinalDamage>0)
        if (auto* Impact=Owner->GetWorld()->GetSubsystem<UARImpactSlowMotionSubsystem>())
            if (auto* Execution=Impact->GetArmedKingsStrike())
                if (!Execution->ActorHasTag(TEXT("AR.Presentation.KingsImpact")))
                {
                    Execution->Tags.AddUnique(TEXT("AR.Presentation.KingsImpact"));
                    if (auto* Profile=ARPresentation::DefaultProfile())
                        Impact->QueueImpact(Profile->bKingsImpactSlowMotion?Profile->KingsImpactSeconds:0,Profile->KingsImpactRate,
                            ARPresentation::Actor(Execution,TEXT("Player")),Profile->bKingsImpactShake?Profile->KingsShakeSeconds:0,
                            Profile->bKingsImpactShake?Profile->KingsShakeCentimeters:0);
                }
    ARPresentation::ShowResolvedHit(Owner,Result,Style,Direction);
}
void UARCombatPresentationLibrary::PlayAttackPhase(AActor* Owner,int32 PatternKind,FName Phase)
{
    auto* Profile=ARPresentation::DefaultProfile();if (!Profile) return;
    if (IsValid(Owner) && PatternKind==0 && Phase==TEXT("King"))
        if (auto* Impact=Owner->GetWorld()->GetSubsystem<UARImpactSlowMotionSubsystem>()) Impact->ArmKingsStrike(Owner);
    const FName Key(*FString::Printf(TEXT("%s.%d"),*Phase.ToString(),PatternKind));
    if (const FName* Id=Profile->PhaseSounds.Find(Key)) PlayWeaponCue(Owner,*Id);
    if (const auto* Vfx=Profile->PhaseEffects.Find(Key);Vfx && Vfx->Animation && IsValid(Owner))
    {
        auto* Player=ARPresentation::Actor(Owner,TEXT("Player"));if (!IsValid(Player)) return;
        const FVector Position=Vfx->Anchor==TEXT("Player")?ARBody::Center(Player):ARPresentation::Vector(Owner,Vfx->Anchor,ARBody::Center(Player));
        FVector Aim=ARPresentation::Vector(Owner,TEXT("Aim"),FVector::ForwardVector);
        if (Vfx->bScreenAligned) if (auto* Camera=UGameplayStatics::GetPlayerCameraManager(Owner,0)) Aim=Camera->GetCameraRotation().Quaternion().GetRightVector();
        if (auto* Effect=Owner->GetWorld()->SpawnActor<AARCombatSpriteEffect>(Position+FVector(0,0,5),FRotator::ZeroRotator))
        {
            // 1.0.3.1.1: AAA1S 꽂기·격발(판정 125·250 × 사거리 배율)과 2S 완충 격발(FullPrepare, 판정 400 × 사거리 배율 + 후방)
            // 그림은 판정과 같이 커진다. 왕의 일격·원탁·2S 일반 격발은 그대로.
            if (PatternKind==14 || (PatternKind==21 && Phase==TEXT("FullPrepare"))) Effect->SetRangeScale(ARPresentation::RangeScale(Owner,Player));
            Effect->StartPhase(*Vfx,Owner,Player,Aim);
        }
    }
}
void UARCombatPresentationLibrary::ShowAttackHit(AActor* Owner,const FARCombatDamageResult& Result,int32 PatternKind,FVector Direction)
{
    auto* Profile=ARPresentation::DefaultProfile();if (!Profile) return;
    // The parent round-table execution deals only the final king strike here.
    // Use its actual result directly, independently of the named-hit visual observer.
    if (IsValid(Owner) && PatternKind==32 && Result.Outcome==EARDamageOutcome::Applied && Result.FinalDamage>0 &&
        !Owner->ActorHasTag(TEXT("AR.Presentation.KingsImpact")))
    {
        Owner->Tags.AddUnique(TEXT("AR.Presentation.KingsImpact"));
        if (auto* Impact=Owner->GetWorld()->GetSubsystem<UARImpactSlowMotionSubsystem>())
            Impact->QueueImpact(Profile->bKingsImpactSlowMotion?Profile->KingsImpactSeconds:0,Profile->KingsImpactRate,
                ARPresentation::Actor(Owner,TEXT("Player")),Profile->bKingsImpactShake?Profile->KingsShakeSeconds:0,
                Profile->bKingsImpactShake?Profile->KingsShakeCentimeters:0);
    }
    if (IsValid(Owner) && PatternKind==22 && Result.Outcome==EARDamageOutcome::Applied && Result.FinalDamage>0 && Profile->bTorchFullImpactSlowMotion)
    {
        static const FName ImpactOnce(TEXT("AR.Presentation.TorchFullImpact"));
        if (!Owner->ActorHasTag(ImpactOnce))
        {
            Owner->Tags.AddUnique(ImpactOnce);
            if (auto* SlowMotion=Owner->GetWorld()->GetSubsystem<UARImpactSlowMotionSubsystem>())
            {
                // ManaFactor = held seconds / 3 (BP CommitTorchFullAttack). 1.5 s charged -> 3 s full scales the stop.
                const float Held=float(ARPresentation::Number(Owner,TEXT("ManaFactor")))*3.f;
                const float Charge=FMath::Clamp((Held-1.5f)/1.5f,0.f,1.f);
                const bool bFull=Held>=2.99f;
                SlowMotion->QueueImpact(FMath::Lerp(Profile->TorchChargedImpactSeconds,Profile->TorchFullImpactSeconds,Charge),Profile->TorchFullImpactRate,
                    ARPresentation::Actor(Owner,TEXT("Player")),bFull?Profile->TorchFullShakeSeconds:0,bFull?Profile->TorchFullShakeCentimeters:0);
            }
        }
    }
    if (IsValid(Owner) && PatternKind>=11 && PatternKind<=14 && Result.Outcome==EARDamageOutcome::Applied && Result.FinalDamage>0 && Profile->bSkillOneImpactSlowMotion)
    {
        static const FName SkillOneOnce(TEXT("AR.Presentation.SkillOneImpact"));
        if (!Owner->ActorHasTag(SkillOneOnce))
        {
            Owner->Tags.AddUnique(SkillOneOnce);
            if (auto* SlowMotion=Owner->GetWorld()->GetSubsystem<UARImpactSlowMotionSubsystem>())
                SlowMotion->QueueImpact(Profile->SkillOneImpactSeconds,Profile->SkillOneImpactRate,ARPresentation::Actor(Owner,TEXT("Player")));
        }
    }
    if (PatternKind==14 && Result.HitContext.Attribute!=EARDamageAttribute::Physical)
        ShowWeaponHit(Owner,Result,TEXT("burst_hit"),Direction);
    else if (const FName* Style=Profile->PatternHitStyles.Find(PatternKind)) ARPresentation::ShowResolvedHit(Owner,Result,*Style,Direction,Profile->PatternCutAngles.Find(PatternKind));
}

void AARCombatSpriteEffect::StartWind(const FARPresentationWind& Wind,AActor* Execution,FVector Direction,float Rate)
{
    if (!Wind.Animation) { Destroy();return; }
    bWind=true;SourceExecution=Execution;StartedAt=ARPresentation::Now(this);
    GenerationSeconds=FMath::Max(.001f,Wind.GenerationSeconds);GenerationRate=FMath::IsFinite(Rate)?FMath::Clamp(Rate,.01f,20.f):1;
    const float TotalDuration=FMath::Max(Wind.Animation->GetTotalDuration(),Wind.FrontAnimation?Wind.FrontAnimation->GetTotalDuration():0.f);
    Lifetime=GenerationSeconds/GenerationRate+FMath::Max(0.f,TotalDuration-GenerationSeconds);
    SetActorScale3D(FVector(FMath::Max(.01f,Wind.WorldScale*RangeScale)));
    const FVector Up=UGameplayStatics::GetPlayerCameraManager(this,0)?UGameplayStatics::GetPlayerCameraManager(this,0)->GetCameraRotation().Quaternion().GetUpVector():FVector::ForwardVector;
    if (Wind.FrontAnimation)
    {
        // Layered art: the base animation is drawn behind the player and the front animation in front of it.
        // Each layer keeps its own flipbook material (no camera-plane clipping).
        Flipbook->SetFlipbook(Wind.Animation);FrontWind->SetFlipbook(Wind.FrontAnimation);
        for (UPaperFlipbookComponent* Component:{Flipbook.Get(),FrontWind.Get()})
        {
            Component->SetVisibility(true);Component->Stop();
            Component->SetRelativeRotation(FRotator(0,Direction.Rotation().Yaw,90));
            if (auto* Material=Component->GetFlipbook()->GetDefaultMaterial()) Component->SetMaterial(0,Material);
        }
        Flipbook->TranslucencySortPriority=-20;FrontWind->TranslucencySortPriority=2;
        return;
    }
    for (UPaperFlipbookComponent* Component:{Flipbook.Get(),FrontWind.Get()})
    {
        Component->SetFlipbook(Wind.Animation);Component->SetVisibility(true);Component->Stop();
        Component->SetRelativeRotation(FRotator(0,Direction.Rotation().Yaw,90));
        auto* Material=Wind.Animation->GetDefaultMaterial();
        if (Material)
        {
            auto* Dynamic=UMaterialInstanceDynamic::Create(Material,this);
            Dynamic->SetVectorParameterValue(TEXT("ClipNormal"),FLinearColor(Up.X,Up.Y,Up.Z));
            Dynamic->SetScalarParameterValue(TEXT("ClipDistance"),float(FVector::DotProduct(GetActorLocation(),Up)));
            Dynamic->SetScalarParameterValue(TEXT("ClipSide"),Component==Flipbook?-1.f:1.f);Component->SetMaterial(0,Dynamic);
        }
        else if (Component==FrontWind) Component->SetVisibility(false);
    }
    Flipbook->TranslucencySortPriority=-20;
}
void AARCombatSpriteEffect::QueueWind(const FARPresentationWind& Wind,AActor* Execution,AActor* Player,AActor* Visual,FVector Direction)
{
    PendingWind=Wind;SourceExecution=Execution;PendingPlayer=Player;PendingVisual=Visual;WindDirection=Direction;bWindPending=true;
}
void AARCombatSpriteEffect::StartPhase(const FARPresentationPhase& Phase,AActor* Execution,AActor* Player,FVector Direction)
{
    FARPresentationWind Wind;Wind.Animation=Phase.Animation;Wind.GenerationSeconds=.001f;
    StartWind(Wind,Execution,Direction,1);bTrackExecutionCancellation=false;SourceExecution.Reset();
    // Phase frames were exported from a screen-space canvas (Y down).
    // Their sprite up axis must face the screen's up, unlike swept wind art.
    // Keep the wind transform intact; only the pre-rendered phase uses this basis.
    for (auto* Component:{Flipbook.Get(),FrontWind.Get()})
        Component->SetRelativeRotation(FRotator(0,Direction.Rotation().Yaw,-90));
    if (Phase.bFollow) FollowingPlayer=Player;
    if (Phase.bEndWithSource) { SourceExecution=Execution;bEndWithSource=true; }
}
void AARCombatSpriteEffect::StartMagicMotes(AActor* Sword)
{
    SourceExecution=Sword;bMagicMotes=true;PreviousSwordLocation=Sword->GetActorLocation();
    // Fixed-size reusable components: no actor allocation per particle, no game RNG.
    auto* Profile=ARPresentation::DefaultProfile();if (!Profile || !Profile->MotePixel) {Destroy();return;}
    for (int32 I=0;I<32;++I) {auto* C=AddGlyph(Profile->MotePixel,0);C->SetVisibility(false);Motes.AddDefaulted();Motes.Last().Birth=-100;}
}
void AARCombatSpriteEffect::TickMagicMotes()
{
    auto* Profile=ARPresentation::DefaultProfile();if (!Profile) {Destroy();return;}
    const double Time=ARPresentation::Now(this);auto* Camera=UGameplayStatics::GetPlayerCameraManager(this,0);if (!Camera) return;
    const FQuat Facing=Camera->GetCameraRotation().Quaternion();const FVector Up=Facing.GetUpVector();
    if (SourceExecution.IsValid())
    {
        auto* Sword=SourceExecution.Get();const bool Flying=ARPresentation::Flag(Sword,TEXT("Flying")),Golden=ARPresentation::Flag(Sword,TEXT("Golden"));
        const double Spacing=Flying?.035*.72:.18;const FVector Here=Sword->GetActorLocation(),Direction=(Here-PreviousSwordLocation).GetSafeNormal2D();
        const auto& Palette=Golden?Profile->GoldMoteColors:Profile->ManaMoteColors;
        if (LastMoteBirth<0) LastMoteBirth=Time-Spacing;
        int32 Guard=0;
        while (Time-LastMoteBirth>=Spacing && Guard++<8)
        {
            LastMoteBirth+=Spacing;const int32 Serial=MoteSequence++,Index=Serial%Motes.Num();auto& M=Motes[Index];
            const FVector Right=Direction.IsNearlyZero()?Facing.GetRightVector():FVector::CrossProduct(Direction,FVector::UpVector);
            const float Side=(Serial%2?1.f:-1.f)*(1+Serial%3)*Profile->CentimetersPerPixel;
            M.Birth=LastMoteBirth;M.Life=Flying?.28f:.32f;M.Position=Here-Direction*(Flying?10.f*Profile->CentimetersPerPixel:0.f)+Right*Side;
            M.Color=Palette.IsEmpty()?FLinearColor::White:Palette[(Serial%4==0?0:1)%Palette.Num()];M.Width=Serial%5==0?2:1;
        }
        PreviousSwordLocation=Here;
    }
    bool Any=false;
    for (int32 I=0;I<Motes.Num();++I)
    {
        const auto& M=Motes[I];const float Age=float(Time-M.Birth);auto* C=GlyphComponents[I].Get();const bool Active=Age>=0 && Age<M.Life;C->SetVisibility(Active);if (!Active) continue;Any=true;
        const float Alpha=.68f*FMath::Pow(1-FMath::Clamp((Age-.06f)/(M.Life-.06f),0.f,1.f),.85f);
        C->SetWorldLocation(M.Position+Up*Age*2*Profile->CentimetersPerPixel+FVector(0,0,5));C->SetWorldRotation(Facing*FRotator(0,90,0).Quaternion());
        C->SetWorldScale3D(FVector(M.Width,1,1));C->SetSpriteColor(FLinearColor(M.Color.R,M.Color.G,M.Color.B,Alpha));C->TranslucencySortPriority=1;
    }
    if (!SourceExecution.IsValid() && !Any) Destroy();
}
void UARCombatPresentationLibrary::StartMagicSwordMotes(AActor* Sword)
{
    if (!IsValid(Sword) || Sword->ActorHasTag(TEXT("AR.Presentation.Motes"))) return;
    Sword->Tags.AddUnique(TEXT("AR.Presentation.Motes"));
    if (auto* Effect=Sword->GetWorld()->SpawnActor<AARCombatSpriteEffect>()) Effect->StartMagicMotes(Sword);
}

UARLegacyWindOverrideComponent::UARLegacyWindOverrideComponent()
{ PrimaryComponentTick.bCanEverTick=true;PrimaryComponentTick.bStartWithTickEnabled=false; }
void UARLegacyWindOverrideComponent::HideFor(float Seconds,const TArray<FName>& Fields)
{
    Until=FMath::Max(Until,ARPresentation::Now(this)+FMath::Max(.1f,Seconds));
    WatchedFields=Fields;Refresh();SetComponentTickEnabled(true);
}
void UARLegacyWindOverrideComponent::Refresh()
{
    // 1.0.3.1: 연속 공격 때 무효 항목 누적 → 프레임 증가. 2초 안에 다시 공격하면 Until이 계속 늘어 Restore()가
    // 돌지 않으므로, 사라진 검풍(무효 약참조)을 여기서 짝(Hidden·Previous / HiddenActors·PreviousActors)째 지운다.
    for (int32 I=Hidden.Num()-1;I>=0;--I) if (!Hidden[I].IsValid()) { Hidden.RemoveAtSwap(I);Previous.RemoveAtSwap(I); }
    for (int32 I=HiddenActors.Num()-1;I>=0;--I) if (!HiddenActors[I].IsValid()) { HiddenActors.RemoveAtSwap(I);PreviousActors.RemoveAtSwap(I); }
    auto Collect=[this](UObject* Object)
    {
        auto* Component=Cast<USceneComponent>(Object);
        if (IsValid(Component) && !Hidden.Contains(Component)) {Hidden.Add(Component);Previous.Add(Component->bHiddenInGame);}
        auto* Actor=Cast<AActor>(Object);
        if (IsValid(Actor) && Actor!=GetOwner() && !HiddenActors.Contains(Actor)) {HiddenActors.Add(Actor);PreviousActors.Add(Actor->IsHidden());}
    };
    for (FName Field:WatchedFields)
    {
        auto* Property=FindFProperty<FObjectPropertyBase>(GetOwner()->GetClass(),Field);
        UObject* Object=Property?Property->GetObjectPropertyValue_InContainer(GetOwner()):nullptr;
        Collect(Object);
        if (const auto* Array=FindFProperty<FArrayProperty>(GetOwner()->GetClass(),Field))
            if (const auto* Inner=CastField<FObjectPropertyBase>(Array->Inner))
            {
                FScriptArrayHelper Values(Array,Array->ContainerPtrToValuePtr<void>(GetOwner()));
                for (int32 I=0;I<Values.Num();++I) Collect(Inner->GetObjectPropertyValue(Values.GetRawPtr(I)));
            }
    }
    for (auto& Component:Hidden) if (Component.IsValid()) Component->SetHiddenInGame(true);
    for (auto& Actor:HiddenActors) if (Actor.IsValid()) Actor->SetActorHiddenInGame(true);
}
void UARLegacyWindOverrideComponent::Restore()
{
    for (int32 I=0;I<Hidden.Num();++I) if (Hidden[I].IsValid()) Hidden[I]->SetHiddenInGame(Previous[I]);
    for (int32 I=0;I<HiddenActors.Num();++I) if (HiddenActors[I].IsValid()) HiddenActors[I]->SetActorHiddenInGame(PreviousActors[I]);
    Hidden.Empty();Previous.Empty();HiddenActors.Empty();PreviousActors.Empty();WatchedFields.Empty();SetComponentTickEnabled(false);
}
void UARLegacyWindOverrideComponent::TickComponent(float Delta,ELevelTick Type,FActorComponentTickFunction* Function)
{ Super::TickComponent(Delta,Type,Function);if (ARPresentation::Now(this)>=Until) Restore();else Refresh(); }
void UARLegacyWindOverrideComponent::EndPlay(const EEndPlayReason::Type Reason)
{ Restore();Super::EndPlay(Reason); }
void UARCombatPresentationLibrary::StartAttackWind(AActor* Execution,AActor* Player,AActor* Visual,int32 PatternKind,FVector Direction,float Rate,bool bPrepareOnly)
{
    auto* Profile=ARPresentation::DefaultProfile();if (!Profile || !IsValid(Player) || !IsValid(Execution)) return;
    const auto* Wind=Profile->PatternWinds.Find(PatternKind);
    if (!Wind || !Wind->Animation)
    {
        if (PatternKind==14) ARPresentation::SuppressLegacyWind(Visual,Execution);
        else if (IsValid(Visual)) if (auto* Override=Visual->FindComponentByClass<UARLegacyWindOverrideComponent>()) Override->Restore();
        return;
    }
    static const FName Scheduled(TEXT("AR.Presentation.WindScheduled"));
    if (Execution->ActorHasTag(Scheduled)) return;
    FVector Location=ARBody::Center(Player);Location.Z+=5;
    auto* Effect=Execution->GetWorld()->SpawnActor<AARCombatSpriteEffect>(Location,FRotator::ZeroRotator);
    if (!Effect) return;
    Execution->Tags.AddUnique(Scheduled);
    Effect->SetRangeScale(ARPresentation::RangeScale(Execution,Player)); // 1.0.3.1.1: 검풍도 판정처럼 사거리 배율로
    if (bPrepareOnly) Effect->QueueWind(*Wind,Execution,Player,Visual,Direction);
    else
    {
        Effect->StartWind(*Wind,Execution,Direction,Rate);ARPresentation::SuppressLegacyWind(Visual,Execution);
        if (Wind->bFollowPlayer) Effect->FollowPlayer(Player);
    }
}
bool UARCombatPresentationLibrary::UsesReplacementWind(AActor* Execution)
{
    auto* Profile=ARPresentation::DefaultProfile();if (!IsValid(Execution) || !Profile) return false;
    const auto* Wind=Profile->PatternWinds.Find(int32(ARPresentation::Number(Execution,TEXT("Kind"))));
    return Wind && Wind->Animation;
}
