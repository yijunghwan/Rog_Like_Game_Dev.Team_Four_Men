#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Containers/Ticker.h"
#include "Map/ARMapTypes.h"
#include "Engine/DataAsset.h"
#include "Blueprint/UserWidget.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "ARHitFeedback.generated.h"

class UPaperSprite;
class UMeshComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class AARCombatSpriteEffect;
class APlayerController;
class UARMapRuntimeComponent;
struct FARStatusEffectView;

UENUM(BlueprintType)
enum class EARCombatVignettePulse : uint8
{
    None,
    Gold,
    Healing,
    Damage
};

/** Shared art only. Each character keeps its own switches and material instances. */
UCLASS(BlueprintType)
class ACTION_ROGUELIKE_API UARHitFeedbackProfile : public UDataAsset
{
    GENERATED_BODY()
public:
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="플레이어 숫자") TArray<TObjectPtr<UPaperSprite>> PlayerDigits;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="플레이어 숫자") TObjectPtr<UPaperSprite> Minus;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="판정 표시") TObjectPtr<UPaperSprite> Miss;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="판정 표시") TObjectPtr<UPaperSprite> Invulnerable;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="점멸") TObjectPtr<UMaterialInterface> MaskedFlash;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="점멸") TObjectPtr<UMaterialInterface> TranslucentFlash;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="비네트") TObjectPtr<UMaterialInterface> VignetteMaterial;
    /** Real seconds until the red damage pulse fades to zero. Green is suppressed while red is active. */
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="비네트",meta=(DisplayName="피해 비네트 시간(실제 초)",ClampMin="0.05",ClampMax="3",ToolTip="빨간 피해 비네트가 사라지는 시간. 이 시간 동안 초록 회복 비네트는 표시하지 않습니다.")) float DamageVignetteSeconds=.3f;
    /** Real seconds until the green healing pulse fades to zero. */
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="비네트",meta=(DisplayName="회복 비네트 시간(실제 초)",ClampMin="0.05",ClampMax="3",ToolTip="초록 회복 비네트가 사라지는 시간. 흡혈 회복은 표시하지 않습니다.")) float HealingVignetteSeconds=.6f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="비네트",meta=(DisplayName="골드 비네트 시간(실제 초)",ClampMin="0.05",ClampMax="3")) float GoldVignetteSeconds = .45f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="비네트",meta=(DisplayName="골드 비네트 불투명도",ClampMin="0",ClampMax="1")) float GoldVignetteOpacity = .28f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="비네트",meta=(DisplayName="기절·속박 비네트 불투명도",ClampMin="0",ClampMax="1")) float CrowdControlVignetteOpacity = .18f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="피격 감속",meta=(DisplayName="피격 감속 시간(실제 초)",ClampMin="0.02",ClampMax="0.5")) float PlayerHitSlowSeconds = .08f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="피격 감속",meta=(DisplayName="피격 감속 배율",ClampMin="0.01",ClampMax="0.99")) float PlayerHitSlowRate = .55f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="피격 감속",meta=(DisplayName="피격 감속 재발동 간격(실제 초)",ClampMin="0",ClampMax="3")) float PlayerHitSlowCooldown = .25f;
    UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="숫자",meta=(ClampMin="0.1")) float CentimetersPerPixel=3.125f;
};

/** Internal shared implementation, not a third component users need to add. */
UCLASS(Abstract)
class ACTION_ROGUELIKE_API UARHitVisualComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UARHitVisualComponent();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void TickComponent(float DeltaTime,ELevelTick Type,FActorComponentTickFunction* Function) override;
    /** Persistent status visuals must save the base material, never a temporary flash MID. */
    static UMaterialInterface* ResolveSpriteMaterial(UMaterialInterface* Material);
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="피격 아트 설정")) TSoftObjectPtr<UARHitFeedbackProfile> HitProfile;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="흰색 피격 점멸")) bool bFlashSprite=true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="점멸 시간(실제 초)",ClampMin="0.02",ClampMax="0.3")) float FlashSeconds=.08f;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="점멸 대상(비워두면 주 스프라이트 자동 탐색)")) TObjectPtr<UMeshComponent> SpriteTarget;
    /** 그림만 움직이는 타격감(판정·이동과 무관). StopFrames(24fps) 동안 흰 점멸을 유지한 채 멈췄다가,
        Direction 쪽으로 PushPixels만큼 0.08초 밀림 → 절반 0.08초 → 반대로 1px 0.08초 → 제자리. 0.10.0.4 멀린 달무리 파동. */
    UFUNCTION(BlueprintCallable,Category="피격 표시",meta=(DisplayName="피격 그림 밀림·정지")) void PunchSprite(FVector Direction,float PushPixels=2.f,int32 StopFrames=0);
protected:
    virtual void AdvanceVisuals();
    virtual void OnRoomChanged() {}
    UARMapRuntimeComponent* GetRoomRuntime() const;
    UARHitFeedbackProfile* Settings();
    void Flash();
    void ResetFlash();
    void AdvancePunch();
    void ResetPunch();
    void EmitArt(const FARCombatDamageResult& Result,bool bIncoming,UPaperSprite* Label,float Height,int32 Maximum);
private:
    UPROPERTY(Transient) TObjectPtr<UMeshComponent> FlashTarget;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> OriginalMaterial;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FlashMID;
    FTSTicker::FDelegateHandle VisualTicker;
    UFUNCTION() void RoomEntered(const FARMapContext& Context,class UARMapRoomDefinition* Room);
    TWeakObjectPtr<class UARMapRuntimeComponent> RoomRuntime;
    double FlashStarted=-100;
    TWeakObjectPtr<USceneComponent> PunchTarget;
    FVector PunchBase=FVector::ZeroVector;
    FVector PunchDirection=FVector::ZeroVector;
    float PunchPixels=0;
    float PunchStop=0;
    double PunchStarted=-100;
    TArray<TWeakObjectPtr<AARCombatSpriteEffect>> FeedbackActors;
    int32 FeedbackSequence=0;
};

UCLASS(ClassGroup=(Presentation),meta=(BlueprintSpawnableComponent,DisplayName="플레이어 피격 연출"))
class ACTION_ROGUELIKE_API UARPlayerHitFeedbackComponent : public UARHitVisualComponent
{
    GENERATED_BODY()
public:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="피해 숫자 표시")) bool bShowDamageNumbers=true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="피해 비네트")) bool bDamageVignette=true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="회복 비네트(흡혈 제외)")) bool bHealingVignette=true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="골드 획득 비네트")) bool bGoldVignette = true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 표시",meta=(DisplayName="기절·속박 비네트")) bool bCrowdControlVignette = true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피격 감속",meta=(DisplayName="플레이어 피격 감속")) bool bPlayerHitSlowMotion = true;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="보호막 피격",meta=(DisplayName="피해 숫자에 보호막 피해 포함")) bool bNumberIncludesShield=false;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="보호막 피격",meta=(DisplayName="흰색 점멸에 보호막 적중 포함")) bool bFlashIncludesShield=false;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="보호막 피격",meta=(DisplayName="피해 비네트에 보호막 적중 포함")) bool bVignetteIncludesShield=false;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피해 숫자",meta=(DisplayName="화면 위쪽 표시 간격(cm)")) float Height=55;
    UPROPERTY(EditAnywhere,BlueprintReadWrite,Category="피해 숫자",meta=(DisplayName="동시 숫자 상한",ClampMin="1",ClampMax="100")) int32 MaximumNumbers=32;
    UFUNCTION(BlueprintPure,Category="피격 표시") class UARCombatVignetteWidget* GetVignette() const { return Vignette; }
    void NotifyGoldGained();
private:
    UFUNCTION() void Received(AActor* Target,const FARCombatDamageResult& Result);
    UFUNCTION() void Restored(AActor* Target,float Applied,const FARSourceInfo& Source,EARHealthRestoreCause Cause);
    UFUNCTION() void Died(AActor* Target,const FARCombatDamageResult& Result);
    void StatusChanged(AActor* Target,const FARStatusEffectView& Status);
    virtual void AdvanceVisuals() override;
    virtual void OnRoomChanged() override;
    void EnsureVignette();
    void RefreshCrowdControl();
    void ClearPresentation(bool bDiscardGold);
    APlayerController* GetLocalController() const;
    bool CanPresent() const;
    UPROPERTY(Transient) TObjectPtr<class UARCombatVignetteWidget> Vignette;
    TArray<FGuid> RecentHits;
    uint64 PendingGoldFrame = 0;
    bool bPendingGold = false;
    bool bHasCrowdControl = false;
    bool bWasPresenting = false;
};

UCLASS()
class ACTION_ROGUELIKE_API UARCombatVignetteWidget : public UUserWidget
{
    GENERATED_BODY()
public:
    void Pulse(EARCombatVignettePulse Kind, const UARHitFeedbackProfile* Profile);
    void AdvancePulse();
    void SetCrowdControl(bool bActive, const UARHitFeedbackProfile* Profile);
    UFUNCTION(BlueprintCallable,Category="피격 표시") void ClearPulse();
    UFUNCTION(BlueprintPure,Category="피격 표시") float GetPulseAlpha() const { return Alpha; }
    UFUNCTION(BlueprintPure,Category="피격 표시") bool IsDamagePulse() const { return PulseKind == EARCombatVignettePulse::Damage; }
    UFUNCTION(BlueprintPure,Category="피격 표시") EARCombatVignettePulse GetPulseKind() const { return PulseKind; }
    UFUNCTION(BlueprintPure,Category="피격 표시") float GetCrowdControlAlpha() const;
protected:
    virtual int32 NativePaint(const FPaintArgs& Args,const FGeometry& Geometry,const FSlateRect& Culling,FSlateWindowElementList& Elements,int32 Layer,const FWidgetStyle& Style,bool bParentEnabled) const override;
private:
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> MID;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CrowdControlMID;
    FSlateBrush Brush;
    FSlateBrush CrowdControlBrush;
    double Started=-100;
    float Alpha=0;
    float PeakAlpha=0;
    float Duration=.2f;
    float CrowdControlAlpha = 0.0f;
    EARCombatVignettePulse PulseKind = EARCombatVignettePulse::None;
};
