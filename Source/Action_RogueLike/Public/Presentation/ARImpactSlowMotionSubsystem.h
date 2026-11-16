#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ARImpactSlowMotionSubsystem.generated.h"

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
    void ArmKingsStrike(AActor* Execution);
    AActor* GetArmedKingsStrike() const;
    uint64 GetQueuedFrame() const { return QueuedFrame; }
    uint64 GetAppliedFrame() const { return AppliedFrame; }
    bool IsImpactActive() const { return bActive; }
private:
    void PreActorTick(UWorld* World, ELevelTick TickType, float DeltaSeconds);
    void PostActorTick(UWorld* World,ELevelTick TickType,float DeltaSeconds);
    void Restore();
    FDelegateHandle TickBinding;
    FDelegateHandle PostTickBinding;
    TWeakObjectPtr<AActor> PendingPlayer,ArmedKing;
    uint64 KingFrame=0,QueuedFrame=0,AppliedFrame=0;
    float PendingDuration=0,PendingRate=1,PendingShakeSeconds=0,PendingShakeCentimeters=0;
    bool bPending=false;
    double ExpiresAt=0;
    float PreviousWorld=1, PreviousPlayer=1, AppliedWorld=1, AppliedPlayer=1;
    bool bActive=false;
};
