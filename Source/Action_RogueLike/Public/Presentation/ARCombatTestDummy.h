#pragma once

#include "CoreMinimal.h"
#include "Foundation/Characters/ARBaseEnemy.h"
#include "TimerManager.h"
#include "ARCombatTestDummy.generated.h"

class UARDamageNumberComponent;
class UPaperFlipbook;
class UWidgetComponent;

/** Opt-in test enemy; no AI/attacks and no changes to production enemies. */
UCLASS(Blueprintable, meta=(DisplayName="전투 연출 테스트 허수아비"))
class ACTION_ROGUELIKE_API AARCombatTestDummy : public AARBaseEnemy
{
    GENERATED_BODY()

public:
    AARCombatTestDummy();
    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="테스트", meta=(DisplayName="테스트 최대 체력", ClampMin="1"))
    float TestHealth = 100000;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="테스트", meta=(DisplayName="피해 숫자"))
    TObjectPtr<UARDamageNumberComponent> DamageNumbers;

    UFUNCTION(BlueprintCallable, Category="테스트", meta=(DisplayName="허수아비 체력 회복"))
    void RestoreDummy();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="테스트|표시", meta=(DisplayName="기본 애니메이션"))
    TObjectPtr<UPaperFlipbook> IdleAnimation;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="테스트|표시", meta=(DisplayName="피격 애니메이션"))
    TObjectPtr<UPaperFlipbook> HitAnimation;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="테스트|표시", meta=(DisplayName="카메라 방향으로 표시"))
    bool bFaceCamera = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="테스트|배치", meta=(DisplayName="시작 시 바닥에 맞추기"))
    bool bPlaceOnGround = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="테스트|배치", meta=(DisplayName="바닥 여유 간격(cm)", ClampMin="0"))
    float GroundClearance = 2;

private:
    void ConfigureDisplay();
    void UpdateDisplay();
    void UpdateDamageReadout();
    void FinishMeasurement();

    UFUNCTION()
    void HandleDummyDamage(AActor* Target, const FARCombatDamageResult& Result);

    UFUNCTION()
    void ReturnToIdle();

    UPROPERTY(VisibleAnywhere, Category="테스트|표시")
    TObjectPtr<UWidgetComponent> DamageReadout;

    FBox ReadoutArtworkBounds{ForceInit};
    double BaseSpriteHeight = 0.0;
    FTimerHandle MeasurementTimer;
    double FirstHitTime = 0.0;
    double LastHitTime = 0.0;
    int64 TotalDamage = 0;
    int32 LastHitDamage = 0;
};
