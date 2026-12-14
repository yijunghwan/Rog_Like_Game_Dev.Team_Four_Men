#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GameFramework/Actor.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Subsystems/WorldSubsystem.h"
#include "Blueprint/UserWidget.h"
#include "Relics/ARRelicRuleTypes.h"
#include "ARRelicPresentation.generated.h"

class UARItemDefinition;
class AARPlayerCharacter;
class UTexture2D;
class UPaperSprite;
class UPaperSpriteComponent;
class UMaterialInterface;
class UUserWidget;
class UCameraShakeBase;
class UFont;
class UARRunUIStyle;
class UARRelicSetPanel;

/**
 * Relic tier/set presentation (2026-11-28, RelicRework step 1 + 3).
 * Presentation only: nothing here grants, removes or changes a relic effect.
 */

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicSetStage
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="필요 개수", ClampMin="1")) int32 Count = 2;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="효과 설명", MultiLine="true")) FText Summary;
	/** 0.10.0.7 1-C S11: 이 단계에서 C++가 실행할 규칙(비우면 기존처럼 유물 BP가 처리). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="세트 규칙")) TArray<FARRelicSetStageRule> Rules;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicSetInfo
{
	GENERATED_BODY()
	/** Matches the relic DA Additional Tag "Set.<SetId>", e.g. S10. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="세트 ID")) FName SetId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="세트 이름")) FText DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="구성 유물 수", ClampMin="1")) int32 MemberCount = 2;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="단계")) TArray<FARRelicSetStage> Stages;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="세트 색")) FLinearColor Color = FLinearColor::White;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(DisplayName="대표 아이콘")) TSoftObjectPtr<UTexture2D> Icon;
};

/** Single editable data asset: set catalogue, tier colours and the shared presentation sprites. */
UCLASS(BlueprintType)
class ACTION_ROGUELIKE_API UARRelicPresentationSettings : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="세트", meta=(DisplayName="세트 목록")) TArray<FARRelicSetInfo> Sets;
	/** Index 0..3 = T1..T4, 4 = T5, 5 = 저주, 6 = 조건부(0.10.0.7 S19). 비면 기본 색. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="티어", meta=(DisplayName="티어 색 (T1~T4, T5, 저주, 조건부)")) TArray<FLinearColor> TierColors;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="점 (고리용)")) TObjectPtr<UPaperSprite> DotSprite;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="반짝임")) TObjectPtr<UPaperSprite> SparkSprite;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="빛 웅덩이")) TObjectPtr<UPaperSprite> PoolSprite;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="빛 기둥")) TObjectPtr<UPaperSprite> ColumnSprite;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="반투명 스프라이트 재질")) TObjectPtr<UMaterialInterface> SpriteMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면", meta=(DisplayName="이름 띠 위젯")) TSoftClassPtr<UUserWidget> BannerClass;
	/** Opened from a reward card's set name. Empty = plain tooltip instead. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면", meta=(DisplayName="세트 창 위젯")) TSoftClassPtr<UARRelicSetPanel> SetPanelClass;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면", meta=(DisplayName="T3 이상 화면 흔들림")) TSoftClassPtr<UCameraShakeBase> ShakeClass;

	const FARRelicSetInfo* FindSet(FName SetId) const;
	FLinearColor TierColor(int32 Tier) const;
};

UCLASS()
class ACTION_ROGUELIKE_API UARRelicPresentationLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	/** 1..4 from the DA Additional Tag "T1".."T4"; 0 when the definition has none. */
	UFUNCTION(BlueprintPure, Category="AR|유물 연출", meta=(DisplayName="유물 티어")) static int32 GetRelicTier(const UARItemDefinition* Definition);
	/** "S10" from the DA Additional Tag "Set.S10"; None when the relic has no set. */
	UFUNCTION(BlueprintPure, Category="AR|유물 연출", meta=(DisplayName="유물 세트 ID")) static FName GetRelicSetId(const UARItemDefinition* Definition);
	UFUNCTION(BlueprintPure, Category="AR|유물 연출", meta=(DisplayName="보유한 세트 구성 수")) static int32 CountOwnedSetMembers(const AARPlayerCharacter* Player, FName SetId);
	/** S11: 유물의 모든 세트 ID("Set.S13", "Set.S14" 둘 다 있으면 둘 다). 첫 번째 = 유물 세트 ID. */
	UFUNCTION(BlueprintPure, Category="AR|유물 연출", meta=(DisplayName="유물 세트 ID 전부")) static TArray<FName> GetRelicSetIds(const UARItemDefinition* Definition);
	UFUNCTION(BlueprintPure, Category="AR|유물 연출", meta=(DisplayName="유물이 세트에 속함")) static bool IsRelicInSet(const UARItemDefinition* Definition, FName SetId);
	/** S19: 티어 종류. 저주·조건부 태그가 숫자 티어보다 먼저다. */
	UFUNCTION(BlueprintPure, Category="AR|유물 연출", meta=(DisplayName="유물 티어 종류")) static EARRelicTierKind GetRelicTierKind(const UARItemDefinition* Definition);
	/** 색·표시용 티어 번호: 1~5 = T1~T5, 6 = 저주, 7 = 조건부, 0 = 없음. 보상 비교에는 "유물 티어"(숫자)를 쓴다. */
	UFUNCTION(BlueprintPure, Category="AR|유물 연출", meta=(DisplayName="유물 표시 티어")) static int32 GetRelicDisplayTier(const UARItemDefinition* Definition);
	static TArray<FName> ParseSetIds(const TArray<FString>& Tags);
	static EARRelicTierKind ParseTierKind(const TArray<FString>& Tags);
	static int32 TierKindToDisplayTier(EARRelicTierKind Kind);
	UFUNCTION(BlueprintPure, Category="AR|유물 연출", meta=(DisplayName="유물 연출 설정")) static UARRelicPresentationSettings* GetSettings();

	static int32 ParseTier(const TArray<FString>& Tags);
	static FName ParseSetId(const TArray<FString>& Tags);
	/** Highest stage count reached with Count members; 0 when none. */
	static int32 ReachedStage(const FARRelicSetInfo& Set, int32 Count);
	static bool IsFinalStage(const FARRelicSetInfo& Set, int32 Stage);
	static const FARRelicSetStage* FindStage(const FARRelicSetInfo& Set, int32 Stage);
	/** Small tag beside a card/offer name: set name and the count after taking it ("혼불 2/5"); bReachesStage when that count is a stage. */
	static FText MakeSetLine(const FARRelicSetInfo& Set, int32 Owned, bool& bReachesStage);
	/** The relic's world sprite (SPR_Relic_N### / S_Relic_N###) found from its DA path; null when missing. */
	static UPaperSprite* FindRelicSprite(const UARItemDefinition* Definition);

	/**
	 * Reward card / shop offer decoration. Only touches widgets that exist in the Designer part:
	 * TierTop/TierBottom/TierLeft/TierRight and Name (tier colour), TierChip (kept hidden), SetLine+SetLineText (set name + hover tooltip).
	 * RevealDelay < 0: no animation; otherwise the tier edge lights up after the delay (the card itself is never hidden).
	 */
	static void DecorateRelicCard(UUserWidget* Card, const UARItemDefinition* Relic, const AARPlayerCharacter* Player, float RevealDelay, UARRunUIStyle* Style = nullptr);
	/** Shop offer cell (shop.offer): tier-colour edges (TierTop/Bottom/Left/Right) and name colour. Null relic = plain. */
	static void DecorateShopOffer(UUserWidget* Cell, const UARItemDefinition* Relic, UARRunUIStyle* Style);
	/** Shop detail panel: OfferTitle in tier colour; OfferSetLine(+Text) set pill with the set window in place of OfferType. */
	static void DecorateShopDetail(UUserWidget* Page, const UARItemDefinition* Relic, const AARPlayerCharacter* Player, UARRunUIStyle* Style);
};

/** Short-lived camera-facing Paper2D presentation: one moving sprite, or an expanding ring of dots. */
UCLASS(NotBlueprintable, NotPlaceable)
class ACTION_ROGUELIKE_API AARRelicFxActor : public AActor
{
	GENERATED_BODY()
public:
	AARRelicFxActor();
	virtual void Tick(float DeltaSeconds) override;

	/** Sprite moves from FromWorld to (Follow or FromWorld) + ToPixels on the camera plane (x right, y up). */
	void SetupSprite(UPaperSprite* Sprite, UMaterialInterface* Material, FLinearColor Tint, const FVector& FromWorld, AActor* InFollow, FVector2D FromPixels, FVector2D ToPixels, float MoveSeconds, float Duration, float FlickerPeriod, int32 Sort);
	void SetupRing(UPaperSprite* Dot, UMaterialInterface* Material, FLinearColor Tint, const FVector& Center, AActor* InFollow, FVector2D CenterPixels, int32 Count, float RadiusFrom, float RadiusTo, float Flat, int32 Skip, float Duration, float Delay, int32 Sort);

	/** 유물 아이콘처럼 1px 선이 많은 그림: 아이콘 1px = 화면 정수 px, 위치를 화면 픽셀 격자에 맞춘다(카메라 확대가 정수배가 아니어서 픽셀이 뭉개지던 것) */
	void SetPixelCrisp(bool bOn) { bCrisp = bOn; Place(); }

private:
	void Place();
	FQuat Facing(FVector& Right, FVector& Up) const;
	UPROPERTY(Transient) TArray<TObjectPtr<UPaperSpriteComponent>> Parts;
	TWeakObjectPtr<AActor> Follow;
	FVector From = FVector::ZeroVector;
	FVector2D FromPx = FVector2D::ZeroVector, ToPx = FVector2D::ZeroVector;
	FLinearColor Tint = FLinearColor::White;
	float Elapsed = 0, Delay = 0, Duration = 1, MoveSeconds = .35f, Flicker = 0, R0 = 0, R1 = 0, Flat = 1;
	int32 Skip = 0;
	bool bRing = false;
	bool bCrisp = false;
	/** bCrisp: 화면 픽셀 격자에 맞춘 위치와 정수배 크기 */
	FVector CrispPlace(const FVector& At, const FVector& Right, const FVector& Up, float& OutScale) const;
};


/**
 * Set window opened by hovering a reward card's set name; stays open while the mouse is on the name or on the window.
 * Designer widgets (all optional): ScaleRoot, Title, Count, Stages (ARRunRichText), OwnedLabel, OwnedList, MissingLabel, MissingList (WrapBox).
 */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicSetPanel : public UUserWidget
{
	GENERATED_BODY()
public:
	/** Verb: "이 카드를 고르면" (reward) or "사면" (shop). */
	void Populate(const FARRelicSetInfo& Set, const AARPlayerCharacter* Player, const UARItemDefinition* CardRelic, UARRunUIStyle* Style, const FString& Verb = TEXT("이 카드를 고르면"));
	void SetHost(UWidget* InHost) { Host = InHost; Away = 0; }
	UWidget* GetHost() const { return Host.Get(); }
protected:
	virtual void NativeTick(const FGeometry& Geometry, float DeltaTime) override;
private:
	UWidget* MakeEntry(const UARItemDefinition* Definition, bool bThisCard, UARRunUIStyle* Style);
	TWeakObjectPtr<UWidget> Host;
	float Away = 0;
};


/** Small UI icon that flies between two screen points (shop purchase -> owned slot). */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicFlyIcon : public UUserWidget
{
	GENERATED_BODY()
public:
	void Launch(UTexture2D* Icon, const FVector2D& FromPixel, const FVector2D& FromSize, const FVector2D& ToPixel, const FVector2D& ToSize, bool bLocalLift);
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& Geometry, float DeltaTime) override;
private:
	UPROPERTY(Transient) TObjectPtr<class UImage> Picture;
	FVector2D From = FVector2D::ZeroVector, FromSz = FVector2D(32, 32), To = FVector2D::ZeroVector, ToSz = FVector2D(32, 32);
	float Elapsed = 0;
	bool bLift = false;
};

/** Watches the local player's relics: chest light, acquisition ceremony and set stage-up. */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicPresentationSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool DoesSupportWorldType(EWorldType::Type WorldType) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	/** Banner timeouts and set-name hover also run while a menu pauses the game. */
	virtual bool IsTickableWhenPaused() const override { return true; }
	/** A reward card's set name: hovering it opens the set window. Returns false when no set window is configured. */
	bool RegisterSetHost(UWidget* Host, FName SetId, const UARItemDefinition* CardRelic, UARRunUIStyle* Style, bool bReachesStage, const FString& Verb = TEXT("이 카드를 고르면"));
	void UnregisterSetHost(UWidget* Host);
	/** Purchase icon, using absolute UI rects. Without a destination, lift the icon in place. */
	UARRelicFlyIcon* FlyIcon(UTexture2D* Icon, const FVector2D& FromAbs, const FVector2D& FromSize, const FVector2D& ToAbs, const FVector2D& ToSize, bool bLocalLift = false);
	/** Run UI scale (640x360 design -> current viewport), shared by the banner and the set window. */
	float UIScale() const;

	/** Called by the reward chest when its cards are first fixed; BestTier 0 = no relic card. */
	void NotifyChestOpened(AActor* Chest, int32 BestTier);

	/** For tests: how many acquisitions / stage-ups this subsystem announced. */
	int32 GetAnnouncedRelics() const { return AnnouncedRelics; }
	int32 GetAnnouncedStages() const { return AnnouncedStages; }

private:
	UFUNCTION() void HandleLoadoutChanged(int32 Revision);
	void Scan(bool bAnnounce);
	void PlayAcquire(const UARItemDefinition* Definition);
	void PlayStage(FName SetId, int32 Stage);
	void ShowBanner(bool bSet, const FText& Chip, const FText& Name, const FText& Description, FLinearColor Color, float Seconds);
	AARRelicFxActor* Spawn(const FVector& At);
	void Shake(float Scale) const;

	struct FSetHost
	{
		TWeakObjectPtr<UWidget> Host;
		FName SetId;
		TWeakObjectPtr<const UARItemDefinition> Relic;
		TWeakObjectPtr<UARRunUIStyle> Style;
		bool bReachesStage = false;
		bool bGlowOn = false;
		FString Verb;
	};
	struct FPendingStage { FName SetId; int32 Stage = 0; double Due = 0; };
	TArray<FPendingStage> PendingStages; // real-time queue so stage-ups also show while a shop pauses the game
	void OpenSetPanel(const FSetHost& Entry);
	TArray<FSetHost> SetHosts;
	UPROPERTY(Transient) TObjectPtr<UARRelicSetPanel> SetPanel;
	TWeakObjectPtr<AARPlayerCharacter> Player;
	TSet<FGuid> Known;
	TMap<FName, int32> Stages;
	TWeakObjectPtr<AActor> LastChest;
	double LastChestTime = -1000;
	UPROPERTY(Transient) TObjectPtr<UUserWidget> RelicBanner;
	UPROPERTY(Transient) TObjectPtr<UUserWidget> SetBanner;
	double RelicBannerUntil = 0, SetBannerUntil = 0;
	int32 AnnouncedRelics = 0, AnnouncedStages = 0;
	bool bBound = false;
};
