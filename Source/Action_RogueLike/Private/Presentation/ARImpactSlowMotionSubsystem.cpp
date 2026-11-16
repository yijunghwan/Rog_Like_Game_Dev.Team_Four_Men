#include "Presentation/ARImpactSlowMotionSubsystem.h"
#include "Foundation/Time/ARTimeSubsystem.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Presentation/ARImpactCameraModifier.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"

bool UARImpactSlowMotionSubsystem::DoesSupportWorldType(EWorldType::Type Type) const
{
    return Type==EWorldType::Game || Type==EWorldType::PIE || Type==EWorldType::GamePreview;
}
void UARImpactSlowMotionSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Collection.InitializeDependency<UARTimeSubsystem>();
    TickBinding=FWorldDelegates::OnWorldPreActorTick.AddUObject(this,&UARImpactSlowMotionSubsystem::PreActorTick);
    PostTickBinding=FWorldDelegates::OnWorldPostActorTick.AddUObject(this,&UARImpactSlowMotionSubsystem::PostActorTick);
}
void UARImpactSlowMotionSubsystem::Deinitialize()
{
    FWorldDelegates::OnWorldPreActorTick.Remove(TickBinding);
    FWorldDelegates::OnWorldPostActorTick.Remove(PostTickBinding);bPending=false;
    Restore();
    Super::Deinitialize();
}
void UARImpactSlowMotionSubsystem::ArmKingsStrike(AActor* Execution)
{ ArmedKing=Execution;KingFrame=GFrameCounter; }
AActor* UARImpactSlowMotionSubsystem::GetArmedKingsStrike() const
{ return ArmedKing.Get(); }
bool UARImpactSlowMotionSubsystem::QueueImpact(float Duration,float Rate,AActor* Player,float ShakeSeconds,float ShakeCentimeters)
{
    if (!GetWorld() || !IsValid(Player) || GetWorld()->IsPaused() || bActive || bPending ||
        !FMath::IsFinite(Duration) || !FMath::IsFinite(Rate) || Duration<0 || Rate<=0 || Rate>=1 ||
        !FMath::IsFinite(ShakeSeconds) || !FMath::IsFinite(ShakeCentimeters) ||
        (Duration<=0 && (ShakeSeconds<=0 || ShakeCentimeters<=0))) return false;
    PendingDuration=Duration;PendingRate=Rate;PendingPlayer=Player;
    PendingShakeSeconds=ShakeSeconds;PendingShakeCentimeters=ShakeCentimeters;
    QueuedFrame=GFrameCounter;bPending=true;return true;
}
void UARImpactSlowMotionSubsystem::PostActorTick(UWorld* World,ELevelTick TickType,float DeltaSeconds)
{
    if (World!=GetWorld() || !bPending) return;
    bPending=false;
    auto* Player=PendingPlayer.Get();PendingPlayer.Reset();
    if (!IsValid(Player) || World->bIsTearingDown || World->IsPaused()) return;
    // Number glyphs are created and camera-facing before this frame is rendered.
    // Flush after all actors, so actors later in the same frame never miss that setup.
    AppliedFrame=GFrameCounter;
    if (PendingDuration>0) Request(PendingDuration,PendingRate);
    if (PendingShakeSeconds>0 && PendingShakeCentimeters>0)
        if (auto* Camera=UGameplayStatics::GetPlayerCameraManager(Player,0))
        {
            auto* Shake=Cast<UARImpactCameraModifier>(Camera->FindCameraModifierByClass(UARImpactCameraModifier::StaticClass()));
            if (!Shake) Shake=Cast<UARImpactCameraModifier>(Camera->AddNewCameraModifier(UARImpactCameraModifier::StaticClass()));
            if (Shake) Shake->Pulse(PendingShakeSeconds,PendingShakeCentimeters);
        }
}
bool UARImpactSlowMotionSubsystem::Request(float Duration,float Rate)
{
    UWorld* World=GetWorld();
    if (!World || World->bIsTearingDown || World->IsPaused() || bActive ||
        !FMath::IsFinite(Duration) || !FMath::IsFinite(Rate) || Duration<=0 || Rate<=0 || Rate>=1) return false;
    auto* Time=World->GetSubsystem<UARTimeSubsystem>();
    if (!Time) return false;
    PreviousWorld=World->GetWorldSettings()->TimeDilation;
    PreviousPlayer=Time->GetTimeGroupRate(EARTimeGroup::Player);
    // Preserve stronger slow motion already in progress. The player clock is
    // independent of World, so both groups must be slowed explicitly.
    const float SafeRate=FMath::Clamp(Rate,.001f,1.f);
    if (!Time->SetTimeGroupRate(EARTimeGroup::World,FMath::Min(PreviousWorld,SafeRate))) return false;
    AppliedWorld=World->GetWorldSettings()->TimeDilation;
    if (!Time->SetTimeGroupRate(EARTimeGroup::Player,FMath::Min(PreviousPlayer,SafeRate)))
    {
        Time->SetTimeGroupRate(EARTimeGroup::World,PreviousWorld);
        return false;
    }
    AppliedPlayer=Time->GetTimeGroupRate(EARTimeGroup::Player);
    ExpiresAt=World->GetRealTimeSeconds()+FMath::Min(Duration,.5f);
    bActive=true;
    return true;
}
void UARImpactSlowMotionSubsystem::PreActorTick(UWorld* World,ELevelTick TickType,float DeltaSeconds)
{
    if (World!=GetWorld() || !bActive) return;
    if (World->bIsTearingDown || World->GetRealTimeSeconds()>=ExpiresAt) Restore();
}
void UARImpactSlowMotionSubsystem::Restore()
{
    if (!bActive) return;
    bActive=false;
    UWorld* World=GetWorld();
    if (!World || World->bIsTearingDown) return;
    if (auto* Time=World->GetSubsystem<UARTimeSubsystem>())
    {
        // A later time effect takes ownership of its own changes. Do not reset
        // it to 1 or overwrite its rate when this short pulse expires.
        if (FMath::IsNearlyEqual(World->GetWorldSettings()->TimeDilation,AppliedWorld))
            Time->SetTimeGroupRate(EARTimeGroup::World,PreviousWorld);
        if (FMath::IsNearlyEqual(Time->GetTimeGroupRate(EARTimeGroup::Player),AppliedPlayer))
            Time->SetTimeGroupRate(EARTimeGroup::Player,PreviousPlayer);
    }
}
