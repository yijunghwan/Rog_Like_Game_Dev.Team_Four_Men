#include "Presentation/ARImpactSlowMotionSubsystem.h"
#include "Foundation/Time/ARTimeSubsystem.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Presentation/ARImpactCameraModifier.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"

namespace
{
bool CanApplyPlayerHit(const UWorld* World, const APawn* Pawn, const UARMapRuntimeComponent* Room)
{
    const auto* Player = Cast<AARPlayerCharacter>(Pawn);
    return World && !World->bIsTearingDown && !World->IsPaused() && IsValid(Player) && Player->IsLocallyControlled()
        && !Player->GetHealthComponent()->IsDead() && Player->GetHealthComponent()->GetCurrentHealth() > 0.0f
        && !Player->GetUIManagerComponent()->IsScreenOpen()
        && (!Room || (!Room->IsBusy() && !Room->IsTransitionPresenting()));
}
}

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
    if (!GetWorld() || !IsValid(Player) || GetWorld()->IsPaused() || bActive ||
        (bPending && (!Pending.bPlayerHit || QueuedFrame != GFrameCounter)) ||
        !FMath::IsFinite(Duration) || !FMath::IsFinite(Rate) || Duration<0 || Rate<=0 || Rate>=1 ||
        !FMath::IsFinite(ShakeSeconds) || !FMath::IsFinite(ShakeCentimeters) ||
        (Duration<=0 && (ShakeSeconds<=0 || ShakeCentimeters<=0))) return false;
    Pending = {};
    Pending.Player = Player;
    Pending.Duration = Duration;
    Pending.Rate = Rate;
    Pending.ShakeSeconds = ShakeSeconds;
    Pending.ShakeCentimeters = ShakeCentimeters;
    QueuedFrame=GFrameCounter;bPending=true;return true;
}

bool UARImpactSlowMotionSubsystem::QueuePlayerHit(float Duration, float Rate, float Cooldown,
    APawn* Player, UARMapRuntimeComponent* Room)
{
    if (bActive || bPending || !CanApplyPlayerHit(GetWorld(), Player, Room) ||
        !FMath::IsFinite(Duration) || Duration <= 0.0f || !FMath::IsFinite(Rate) || Rate <= 0.0f || Rate >= 1.0f ||
        !FMath::IsFinite(Cooldown) || (CooldownPlayer.Get() == Player && FPlatformTime::Seconds() < NextPlayerHit)) return false;

    Pending = {};
    Pending.Player = Player;
    Pending.Room = Room;
    Pending.Duration = Duration;
    Pending.Rate = Rate;
    Pending.HitCooldown = FMath::Max(0.0f, Cooldown);
    Pending.bPlayerHit = true;
    QueuedFrame = GFrameCounter;
    bPending = true;
    return true;
}

void UARImpactSlowMotionSubsystem::CancelPlayerHit(const APawn* Player)
{
    if (bPending && Pending.bPlayerHit && Pending.Player.Get() == Player)
    {
        bPending = false;
        Pending = {};
    }
    if (bActivePlayerHit && ActiveHitPlayer.Get() == Player) Restore();
}

void UARImpactSlowMotionSubsystem::PostActorTick(UWorld* World,ELevelTick TickType,float DeltaSeconds)
{
    if (World!=GetWorld() || !bPending) return;
    bPending = false;
    const FPendingImpact Impact = Pending;
    Pending = {};
    auto* Player = Impact.Player.Get();
    if (!IsValid(Player) || World->bIsTearingDown || World->IsPaused()) return;
    if (Impact.bPlayerHit)
    {
        auto* Pawn = Cast<APawn>(Player);
        auto* Room = Impact.Room.Get();
        if (!CanApplyPlayerHit(World, Pawn, Room) || !Request(Impact.Duration, Impact.Rate)) return;
        bActivePlayerHit = true;
        ActiveHitPlayer = Pawn;
        ActiveHitRoom = Room;
        CooldownPlayer = Pawn;
        NextPlayerHit = FPlatformTime::Seconds() + Impact.HitCooldown;
        AppliedFrame = GFrameCounter;
        return;
    }
    // Number glyphs are created and camera-facing before this frame is rendered.
    // Flush after all actors, so actors later in the same frame never miss that setup.
    AppliedFrame=GFrameCounter;
    if (Impact.Duration>0) Request(Impact.Duration,Impact.Rate);
    if (Impact.ShakeSeconds>0 && Impact.ShakeCentimeters>0)
        if (auto* Camera=UGameplayStatics::GetPlayerCameraManager(Player,0))
        {
            auto* Shake=Cast<UARImpactCameraModifier>(Camera->FindCameraModifierByClass(UARImpactCameraModifier::StaticClass()));
            if (!Shake) Shake=Cast<UARImpactCameraModifier>(Camera->AddNewCameraModifier(UARImpactCameraModifier::StaticClass()));
            if (Shake) Shake->Pulse(Impact.ShakeSeconds,Impact.ShakeCentimeters);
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
    if (World->bIsTearingDown || World->GetRealTimeSeconds()>=ExpiresAt ||
        (bActivePlayerHit && !CanApplyPlayerHit(World, ActiveHitPlayer.Get(), ActiveHitRoom.Get()))) Restore();
}
void UARImpactSlowMotionSubsystem::Restore()
{
    if (!bActive) return;
    bActive=false;
    bActivePlayerHit = false;
    ActiveHitPlayer.Reset();
    ActiveHitRoom.Reset();
    UWorld* World=GetWorld();
    if (!World || World->bIsTearingDown) return;
    if (auto* Time=World->GetSubsystem<UARTimeSubsystem>())
    {
        // A later time effect takes ownership of its own changes. Do not reset
        // it to 1 or overwrite its rate when this short pulse expires.
        if (!FMath::IsNearlyEqual(PreviousWorld, AppliedWorld) &&
            FMath::IsNearlyEqual(World->GetWorldSettings()->TimeDilation,AppliedWorld))
            Time->SetTimeGroupRate(EARTimeGroup::World,PreviousWorld);
        if (!FMath::IsNearlyEqual(PreviousPlayer, AppliedPlayer) &&
            FMath::IsNearlyEqual(Time->GetTimeGroupRate(EARTimeGroup::Player),AppliedPlayer))
            Time->SetTimeGroupRate(EARTimeGroup::Player,PreviousPlayer);
    }
}
