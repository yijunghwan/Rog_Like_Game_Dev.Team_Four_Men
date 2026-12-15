#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Engine/DataAsset.h"
#include "Presentation/AREnemyHealthBarComponent.h"
#include "AREnemyHealthBarWidget.generated.h"

class UAREnemyHealthBarRowWidget;
class UCanvasPanel;
class UImage;
class UARMapRuntimeComponent;
class UTextBlock;
class UTexture2D;

UCLASS(BlueprintType)
class ACTION_ROGUELIKE_API UAREnemyHealthBarProfile : public UDataAsset
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바") FText DisplayName;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바") TSubclassOf<UAREnemyHealthBarRowWidget> WidgetClass;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바") TObjectPtr<UTexture2D> NameTexture;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바", meta=(DisplayName="이름 텍스처 사용"))
    bool bUseNameTexture = true;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바|HP 표시 범위",
        meta=(ClampMin="0", ClampMax="100", Units="Percent", DisplayName="바가 비는 실제 HP"))
    float HealthDisplayMinPercent = 0.0f;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바|HP 표시 범위",
        meta=(ClampMin="0", ClampMax="100", Units="Percent", DisplayName="바가 가득 차는 실제 HP"))
    float HealthDisplayMaxPercent = 100.0f;

    float GetHealthDisplayFraction(float Health, float MaxHealth) const;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, AdvancedDisplay, Category="체력바",
        meta=(ClampMin="1", ClampMax="160", DisplayName="이름 표시 너비(px)"))
    int32 NameTextureWidth = 160;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바") TObjectPtr<UTexture2D> Frame;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바") TObjectPtr<UTexture2D> HealthFill;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바") bool bShowGroggyGauge = true;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바") TObjectPtr<UTexture2D> GroggyTrack;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바") TObjectPtr<UTexture2D> GroggyFill;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바|상태") TObjectPtr<UTexture2D> GroggyOverlay;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바|상태") TObjectPtr<UTexture2D> GroggyIcon;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바|상태") TObjectPtr<UTexture2D> StunOverlay;
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="체력바|상태") TObjectPtr<UTexture2D> StunIcon;
};

UCLASS(Blueprintable)
class ACTION_ROGUELIKE_API UAREnemyHealthBarRowWidget : public UUserWidget
{
    GENERATED_BODY()

public:
    void SetBarProfile(UAREnemyHealthBarProfile* InProfile);
    void RefreshBar(const FAREnemyHealthBarView& InView);
    void SetPhaseChanging(bool bChanging);
    void PlayDamage(float Previous, float Current, float Maximum, bool bKilled);
    bool IsDeathEffectPlaying() const;

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void NativeConstruct() override;
    virtual void NativeTick(const FGeometry& Geometry, float DeltaTime) override;
    virtual int32 NativePaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect,
        FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const override;

    UFUNCTION(BlueprintNativeEvent, Category="적 체력바")
    void ApplyBarView(const FAREnemyHealthBarView& View);
    virtual void ApplyBarView_Implementation(const FAREnemyHealthBarView& View);

    UPROPERTY(Transient, BlueprintReadOnly, Category="적 체력바") TObjectPtr<UAREnemyHealthBarProfile> Profile;

private:
    struct FDustParticle
    {
        FVector2D Origin;
        FVector2D Travel;
        FLinearColor Color;
        float Size;
        float Age;
        float Lifetime;
        bool bAssembling;
    };

    void AddDust(FRandomStream& Random, FVector2D Origin, FLinearColor Color, float Lifetime, bool bAssembling);
    void ScatterBar(float HealthWidth, float Lifetime, bool bAssembling);
    void ScatterLostHealthColumns(int32 PreviousWidth, int32 CurrentWidth, bool bTrail);
    void UpdateDamageTrail();
    void StartBarBreak();
    void TickBarBreak(float DeltaTime);
    int32 PaintBarBreak(const FGeometry& Geometry, FSlateWindowElementList& Elements, int32 Layer,
        const FWidgetStyle& Style) const;
    void StartDeathBreak();
    int32 PaintDeathBreak(const FGeometry& Geometry, FSlateWindowElementList& Elements, int32 Layer,
        const FWidgetStyle& Style) const;

    struct FBarFragment
    {
        float Left;
        float Right;
        float ReleaseAt;
        FVector2D Travel;
        bool bReleasedDust = false;
    };

    struct FDeathCrackPixel
    {
        FIntPoint Position;
        float RevealAt;
        float FadeAt;
    };

    struct FDeathShard
    {
        TArray<FIntPoint> Spans;
        TArray<FIntRect> OpaqueRuns;
        TArray<FDeathCrackPixel> Crack;
        FVector2D Travel;
        float ReleaseAt;
    };

    struct FDriftingDot
    {
        FVector2D Origin;
        FVector2D Velocity;
        FLinearColor Color;
        float BornAt;
        float Lifetime;
        float Gravity;
        float Sway;
        float MotionScale = 1.0f;
        float OpacityScale = 1.0f;
    };

    static void PaintDriftingDots(const FGeometry& Geometry, FSlateWindowElementList& Elements, int32 Layer,
        const FLinearColor& StyleTint, const TArray<FDriftingDot>& Dots, float Time);

    UPROPERTY(Transient) TObjectPtr<UImage> FrameImage;
    UPROPERTY(Transient) TObjectPtr<UImage> HealthImage;
    UPROPERTY(Transient) TObjectPtr<UImage> DamageTrailImage;
    UPROPERTY(Transient) TObjectPtr<UImage> GroggyTrackImage;
    UPROPERTY(Transient) TObjectPtr<UImage> GroggyImage;
    UPROPERTY(Transient) TObjectPtr<UImage> StateOverlay;
    UPROPERTY(Transient) TObjectPtr<UImage> StateIcon;
    UPROPERTY(Transient) TObjectPtr<UImage> NameImage;
    UPROPERTY(Transient) TObjectPtr<UTextBlock> NameLabel;
    UPROPERTY(Transient) TObjectPtr<UImage> StateLabelImage;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> GroggyLabelTexture;
    UPROPERTY(Transient) TObjectPtr<UTexture2D> StunLabelTexture;
    FAREnemyHealthBarView LastView;
    TArray<FDustParticle> Dust;
    TOptional<float> RootOpacityBeforeEffect;
    int32 DustSeed = 0;
    TArray<FBarFragment> Fragments;
    TArray<FDeathShard> DeathShards;
    TArray<FDriftingDot> DeathDust;
    TArray<FDriftingDot> DamageDots;
    FRandomStream DamageDotRandom{3742};
    float DamageDotTime = 0.0f;
    float BreakElapsed = -1.0f;
    float TrailFraction = 0.0f;
    float TrailStart = 0.0f;
    float TrailElapsed = 0.0f;
    bool bDeathEffect = false;
    float AssemblyRemaining = 0.0f;
    bool bHasView = false;
    bool bPhaseChanging = false;
};

UCLASS()
class ACTION_ROGUELIKE_API UAREnemyHealthBarStackWidget : public UUserWidget
{
    GENERATED_BODY()

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
    virtual void NativeTick(const FGeometry& Geometry, float DeltaTime) override;

private:
    struct FRowEntry
    {
        TWeakObjectPtr<UAREnemyHealthBarRowWidget> Widget;
        TWeakObjectPtr<UARMapRuntimeComponent> Runtime;
        FGuid RoomInstanceId;
    };

    void OnHealthDamage(UAREnemyHealthBarComponent* Source, float Previous, float Current, float Maximum, bool bKilled);

    UPROPERTY(Transient) TObjectPtr<UCanvasPanel> BarCanvas;
    TMap<TWeakObjectPtr<UAREnemyHealthBarComponent>, FRowEntry> Rows;
    TArray<TWeakObjectPtr<UAREnemyHealthBarComponent>> RowOrder;
};
