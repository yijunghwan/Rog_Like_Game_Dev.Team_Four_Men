#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ARImpactSlowMotionSubsystem.generated.h"

class APawn;
class UARMapRuntimeComponent;

/** Short presentation pulse using the existing time API; never owns an attack. */
UCLASS()
class ACTION_ROGUELIKE_API UARImpactSlowMotionSubsystem : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;
    virtual bool DoesSupportWorldType(EWorldType::Type WorldType) const override;
    bool Request(float Duration, float Rate);
    bool QueueImpact(float Duration,float Rate,AActor* Player,float ShakeSeconds=0,float ShakeCentimeters=0);
    bool QueuePlayerHit(float Duration, float Rate, float Cooldown, APawn* Player, UARMapRuntimeComponent* Room);
    void CancelPlayerHit(const APawn* Player);
    void ArmKingsStrike(AActor* Execution);
    AActor* GetArmedKingsStrike() const;
    uint64 GetQueuedFrame() const { return QueuedFrame; }
    uint64 GetAppliedFrame() const { return AppliedFrame; }
    bool IsImpactActive() const { return bActive; }
private:
    struct FPendingImpact
    {
        TWeakObjectPtr<AActor> Player;
        TWeakObjectPtr<UARMapRuntimeComponent> Room;
        float Duration = 0.0f;
        float Rate = 1.0f;
        float ShakeSeconds = 0.0f;
        float ShakeCentimeters = 0.0f;
        float HitCooldown = 0.0f;
        bool bPlayerHit = false;
    };

    void PreActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds);
    void PostActorTick(UWorld* World,ELevelTick TickType,float DeltaSeconds);
    void Restore();
    FDelegateHandle TickBinding;
    FDelegateHandle PostTickBinding;
    FPendingImpact Pending;
    TWeakObjectPtr<AActor> ArmedKing;
    TWeakObjectPtr<APawn> ActiveHitPlayer, CooldownPlayer;
    TWeakObjectPtr<UARMapRuntimeComponent> ActiveHitRoom;
    double NextPlayerHit = 0.0;
    uint64 KingFrame=0,QueuedFrame=0,AppliedFrame=0;
    bool bPending=false;
    double ExpiresAt=0;
    float PreviousWorld=1, PreviousPlayer=1, AppliedWorld=1, AppliedPlayer=1;
    bool bActive=false;
    bool bActivePlayerHit=false;
};
