#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Foundation/Core/ARFoundationTypes.h"
#include "Subsystems/WorldSubsystem.h"
#include "AREnemyHealthBarComponent.generated.h"

class UAREnemyHealthBarProfile;
class UAREnemyHealthBarRowWidget;
class UARStatusEffectComponent;
struct FARStatusEffectView;

UENUM(BlueprintType)
enum class EAREnemyHealthBarState : uint8
{
    Normal,
    Groggy,
    Stunned
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FAREnemyHealthBarView
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category="Enemy Health Bar") float Health = 0.0f;
    UPROPERTY(BlueprintReadOnly, Category="Enemy Health Bar") float MaxHealth = 0.0f;
    UPROPERTY(BlueprintReadOnly, Category="Enemy Health Bar") float DisplayedHealthFraction = 0.0f;
    UPROPERTY(BlueprintReadOnly, Category="Enemy Health Bar") float Groggy = 0.0f;
    UPROPERTY(BlueprintReadOnly, Category="Enemy Health Bar") float MaxGroggy = 0.0f;
    UPROPERTY(BlueprintReadOnly, Category="Enemy Health Bar") bool bHasGroggyGauge = false;
    UPROPERTY(BlueprintReadOnly, Category="Enemy Health Bar") EAREnemyHealthBarState State = EAREnemyHealthBarState::Normal;

    bool operator==(const FAREnemyHealthBarView& Other) const
    {
        return Health == Other.Health && MaxHealth == Other.MaxHealth
            && DisplayedHealthFraction == Other.DisplayedHealthFraction && Groggy == Other.Groggy
            && MaxGroggy == Other.MaxGroggy && bHasGroggyGauge == Other.bHasGroggyGauge && State == Other.State;
    }
};

UCLASS(ClassGroup=(Presentation), meta=(BlueprintSpawnableComponent, DisplayName="적 체력바"))
class ACTION_ROGUELIKE_API UAREnemyHealthBarComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="적 체력바", meta=(DisplayName="체력바 표시"))
    bool bShowEnemyHealthBar = false;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="적 체력바", meta=(DisplayName="체력바 프로필"))
    TObjectPtr<UAREnemyHealthBarProfile> HealthBarProfile;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="적 체력바", meta=(DisplayName="체력바 위젯"))
    TSubclassOf<UAREnemyHealthBarRowWidget> HealthBarWidgetClass;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="적 체력바", meta=(DisplayName="다음 페이즈 체력바 프로필"))
    TObjectPtr<UAREnemyHealthBarProfile> PhaseProfile;

    UFUNCTION(BlueprintCallable, Category="적 체력바", meta=(DisplayName="그로기 상태 연결"))
    void MarkGroggyStatus(const FARStatusEffectHandle& Handle);

    UFUNCTION(BlueprintCallable, Category="적 체력바", meta=(DisplayName="체력바 페이즈 분해"))
    void BeginPhaseChange();

    UFUNCTION(BlueprintCallable, Category="적 체력바", meta=(DisplayName="체력바 페이즈 재조립"))
    void CompletePhaseChange();

    UAREnemyHealthBarProfile* GetDisplayProfile() const;
    bool IsPhaseChanging() const { return bPhaseChanging; }
    bool GetVisibleHealthBar(FAREnemyHealthBarView& OutView) const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UFUNCTION()
    void OnHealthChanged(AActor* Actor, float Current, float Maximum, float Delta, EARResourceChangeReason Reason);
    void OnStatusChanged(AActor* Actor, const FARStatusEffectView& Status);
    void OnStatusRemoved(AActor* Actor, const FARStatusEffectView& Status);

    TSet<FGuid> ActiveStuns;
    TSet<FGuid> ActiveGroggy;
    bool bPhaseChanging = false;
    bool bPhaseComplete = false;
};

DECLARE_MULTICAST_DELEGATE_FiveParams(FAREnemyHealthBarDamage, UAREnemyHealthBarComponent*, float, float, float, bool);

UCLASS()
class UAREnemyHealthBarRegistry : public UWorldSubsystem
{
    GENERATED_BODY()

public:
    FAREnemyHealthBarDamage OnHealthDamage;
    void Register(UAREnemyHealthBarComponent* Component);
    void Unregister(UAREnemyHealthBarComponent* Component);
    const TArray<TWeakObjectPtr<UAREnemyHealthBarComponent>>& GetRegistered() const { return Registered; }

private:
    TArray<TWeakObjectPtr<UAREnemyHealthBarComponent>> Registered;
};
