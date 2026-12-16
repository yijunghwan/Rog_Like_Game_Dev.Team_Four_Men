#include "Presentation/AREnemyHealthBarComponent.h"

#include "Engine/World.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARStaggerComponent.h"
#include "Foundation/Components/ARStatusEffectComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Map/ARMapActorContract.h"
#include "Map/ARMapEncounterComponent.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Presentation/AREnemyHealthBarWidget.h"

void UAREnemyHealthBarComponent::BeginPlay()
{
    Super::BeginPlay();
    if (!bShowEnemyHealthBar || !HealthBarProfile) return;

    if (auto* Status = GetOwner()->FindComponentByClass<UARStatusEffectComponent>())
    {
        Status->OnStatusAddedNative.AddUObject(this, &UAREnemyHealthBarComponent::OnStatusChanged);
        Status->OnStatusUpdatedNative.AddUObject(this, &UAREnemyHealthBarComponent::OnStatusChanged);
        Status->OnStatusRemovedNative.AddUObject(this, &UAREnemyHealthBarComponent::OnStatusRemoved);
        for (const FARStatusEffectView& Effect : Status->GetActiveStatusEffects())
        {
            OnStatusChanged(GetOwner(), Effect);
        }
    }
    if (auto* Health = GetOwner()->FindComponentByClass<UARHealthComponent>())
    {
        Health->OnHealthChanged.AddDynamic(this, &UAREnemyHealthBarComponent::OnHealthChanged);
    }
    if (auto* Registry = GetWorld()->GetSubsystem<UAREnemyHealthBarRegistry>()) Registry->Register(this);
}

void UAREnemyHealthBarComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (auto* Health = GetOwner()->FindComponentByClass<UARHealthComponent>())
    {
        Health->OnHealthChanged.RemoveDynamic(this, &UAREnemyHealthBarComponent::OnHealthChanged);
    }
    if (auto* Status = GetOwner()->FindComponentByClass<UARStatusEffectComponent>())
    {
        Status->OnStatusAddedNative.RemoveAll(this);
        Status->OnStatusUpdatedNative.RemoveAll(this);
        Status->OnStatusRemovedNative.RemoveAll(this);
    }
    if (auto* World = GetWorld())
        if (auto* Registry = World->GetSubsystem<UAREnemyHealthBarRegistry>()) Registry->Unregister(this);
    ActiveStuns.Reset();
    ActiveGroggy.Reset();
    Super::EndPlay(EndPlayReason);
}

void UAREnemyHealthBarComponent::OnHealthChanged(AActor* Actor, float Current, float Maximum, float Delta,
    EARResourceChangeReason Reason)
{
    if (Reason != EARResourceChangeReason::Damage || Delta >= 0.0f) return;

    // Snapshot the bar before damage and death callbacks can remove the actor.
    if (auto* Registry = GetWorld()->GetSubsystem<UAREnemyHealthBarRegistry>())
    {
        Registry->OnHealthDamage.Broadcast(this, Current - Delta, Current, Maximum, Current <= 0.0f);
    }
}

void UAREnemyHealthBarComponent::BeginPhaseChange()
{
    if (PhaseProfile && !bPhaseComplete) bPhaseChanging = true;
}

void UAREnemyHealthBarComponent::CompletePhaseChange()
{
    if (bPhaseChanging)
    {
        bPhaseChanging = false;
        bPhaseComplete = true;
    }
}

UAREnemyHealthBarProfile* UAREnemyHealthBarComponent::GetDisplayProfile() const
{
    if (bPhaseComplete && PhaseProfile) return PhaseProfile.Get();
    // 1.0.3.1: 보스 BP가 '체력바 페이즈 분해/재조립'을 부르지 않아도, 체력이 첫 프로필 구간(아서 50~100%) 밑이면 다음 페이즈 프로필로 그린다.
    // 예전엔 아서 2페이즈 내내 첫 프로필 기준으로 채움이 0이라 체력바 틀만 보였다.
    if (PhaseProfile && !bPhaseChanging && HealthBarProfile && HealthBarProfile->HealthDisplayMinPercent > 0.0f)
        if (const auto* Health = GetOwner() ? GetOwner()->FindComponentByClass<UARHealthComponent>() : nullptr)
            if (Health->GetMaxHealth() > 0.0f && 100.0f * Health->GetCurrentHealth() / Health->GetMaxHealth() < HealthBarProfile->HealthDisplayMinPercent)
                return PhaseProfile.Get();
    return HealthBarProfile.Get();
}

void UAREnemyHealthBarComponent::OnStatusChanged(AActor* Actor, const FARStatusEffectView& Status)
{
    if (!Status.StatusTag.MatchesTag(ARGameplayTags::Status_Stun)) return;

    ActiveStuns.Add(Status.Handle.Id);
}

void UAREnemyHealthBarComponent::OnStatusRemoved(AActor* Actor, const FARStatusEffectView& Status)
{
    ActiveStuns.Remove(Status.Handle.Id);
    ActiveGroggy.Remove(Status.Handle.Id);
}

void UAREnemyHealthBarComponent::MarkGroggyStatus(const FARStatusEffectHandle& Handle)
{
    if (ActiveStuns.Contains(Handle.Id)) ActiveGroggy.Add(Handle.Id);
}

bool UAREnemyHealthBarComponent::GetVisibleHealthBar(FAREnemyHealthBarView& OutView) const
{
    const AActor* Enemy = GetOwner();
    if (!bShowEnemyHealthBar || !HealthBarProfile || !IsValid(Enemy) || Enemy->IsActorBeingDestroyed()
        || Enemy->IsHidden()) return false;

    if (const auto* MapActor = Enemy->FindComponentByClass<UARMapActorContextComponent>())
    {
        const auto* Encounter = MapActor->Encounter.Get();
        const auto* Runtime = Encounter ? Encounter->GetRuntime() : nullptr;
        if (!Runtime || !Runtime->IsCurrent(MapActor->Context)
            || Encounter->GetEncounterState() != EARMapRoomState::Combat) return false;
    }

    const auto* Health = Enemy->FindComponentByClass<UARHealthComponent>();
    if (!Health || Health->IsDead() || Health->GetCurrentHealth() <= 0.0f) return false;

    OutView = {};
    OutView.Health = Health->GetCurrentHealth();
    OutView.MaxHealth = Health->GetMaxHealth();
    OutView.DisplayedHealthFraction = GetDisplayProfile()->GetHealthDisplayFraction(OutView.Health, OutView.MaxHealth);
    bool bGaugeGroggy = false;
    if (const auto* Stagger = Enemy->FindComponentByClass<UARStaggerComponent>())
    {
        OutView.Groggy = Stagger->GetCurrentGroggy();
        OutView.MaxGroggy = Stagger->GetMaxGroggy();
        OutView.bHasGroggyGauge = Stagger->bUseGroggyGauge && OutView.MaxGroggy > 0.0f;
        bGaugeGroggy = Stagger->IsGroggyDepleted() && !ActiveStuns.IsEmpty();
    }
    if (bGaugeGroggy || !ActiveGroggy.IsEmpty()) OutView.State = EAREnemyHealthBarState::Groggy;
    else if (!ActiveStuns.IsEmpty()) OutView.State = EAREnemyHealthBarState::Stunned;
    return true;
}

void UAREnemyHealthBarRegistry::Register(UAREnemyHealthBarComponent* Component)
{
    Registered.AddUnique(Component);
}

void UAREnemyHealthBarRegistry::Unregister(UAREnemyHealthBarComponent* Component)
{
    Registered.Remove(Component);
}
