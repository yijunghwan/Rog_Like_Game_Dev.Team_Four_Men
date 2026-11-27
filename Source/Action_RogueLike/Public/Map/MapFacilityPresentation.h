#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Engine/EngineBaseTypes.h"
#include "Foundation/Interaction/ARItemPickupActors.h"
#include "Foundation/UI/ARUITypes.h"
#include "Map/ARMapActorContract.h"
#include "MapFacilityPresentation.generated.h"

class UTexture2D;
class UPaperFlipbook;
class UPaperFlipbookComponent;
class UPaperSprite;
class UPaperSpriteComponent;
class UWidgetComponent;
class UARUIManagerComponent;
class SConstraintCanvas;
class SScrollBox;
class SImage;
struct FSlateBrush;
struct FButtonStyle;
struct FScrollBarStyle;
class AMapFacilityNPC;
class UARFacilityServiceComponent;
class UARDialogueComponent;

UENUM(BlueprintType)
enum class EMapFacilityKind : uint8 { Shop UMETA(DisplayName="상점"), Evolution UMETA(DisplayName="진화 NPC"), Shrine UMETA(DisplayName="성소") };

/** Display data only. Keys and price text are supplied by the system owning the transaction. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FMapFacilityItemView
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FName Key;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) TObjectPtr<UTexture2D> Icon;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FText Name;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FText Description;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FText SkillDescription;
	UPROPERTY(EditAnywhere, BlueprintReadWrite) FText Price;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMapFacilityActionRequested, FName, Action, const FMapFacilityItemView&, Item);

UCLASS(Blueprintable)
class ACTION_ROGUELIKE_API UMapFacilityWidget : public UUserWidget
{
	GENERATED_BODY()
public:
	void Configure(AMapFacilityNPC* NPC, EMapFacilityKind Kind, const TMap<FName, TObjectPtr<UTexture2D>>& Images);
	UFUNCTION(BlueprintCallable, Category="Map|Facility|Presentation")
	void SetShopPresentation(const TArray<FMapFacilityItemView>& Goods, const TArray<FMapFacilityItemView>& Owned, FText Gold);
	UFUNCTION(BlueprintCallable, Category="Map|Facility|Presentation")
	void SetEvolutionPresentation(const FMapFacilityItemView& Before, const FMapFacilityItemView& After);
	UFUNCTION(BlueprintCallable, Category="Map|Facility|Presentation") void SelectShopItem(int32 Index, bool bInventory);
	UFUNCTION(BlueprintCallable, Category="Map|Facility|Presentation") void SetSelling(bool bSelling);
	UFUNCTION(BlueprintCallable, Category="Map|Facility|Presentation") void InvokeAction();
	UFUNCTION(BlueprintCallable, Category="Map|Facility|Presentation") void RequestClose();
	UFUNCTION(BlueprintPure, Category="Map|Facility|Presentation") bool IsSelling() const { return bSell; }
	UFUNCTION(BlueprintPure, Category="Map|Facility|Presentation") bool IsClosing() const { return bClosing; }
	UPROPERTY(BlueprintAssignable, Category="Map|Facility|Presentation") FMapFacilityActionRequested OnActionRequested;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& Geometry, float DeltaTime) override;
	virtual FReply NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
	virtual void NativeDestruct() override;
	virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
	TSharedRef<SWidget> BuildScreen();
	void PopulateShop();
	const FMapFacilityItemView& SelectedItem() const;
	const FSlateBrush* Brush(FName Name);
	const FSlateBrush* IconBrush(UTexture2D* Texture);
	const FButtonStyle* ButtonStyle(FName Name, bool bSelected = false);
	const FScrollBarStyle* ScrollStyle();
	TSharedRef<SWidget> MakeIcon(UTexture2D* Texture);
	TSharedRef<SWidget> MakeButton(FName Style, TAttribute<FText> Label, int32 FontSize, TFunction<void()> Click, TAttribute<bool> Enabled = true);
	void AddDescription(const TSharedRef<SConstraintCanvas>& Canvas, FVector4 Rect, TFunction<FText()> Text, int32 FontSize);
	UPROPERTY(Transient) TWeakObjectPtr<AMapFacilityNPC> OwnerNPC;
	UPROPERTY(Transient) TMap<FName, TObjectPtr<UTexture2D>> Images;
	UPROPERTY(Transient) TArray<FMapFacilityItemView> Goods;
	UPROPERTY(Transient) TArray<FMapFacilityItemView> Owned;
	UPROPERTY(Transient) FMapFacilityItemView Before;
	UPROPERTY(Transient) FMapFacilityItemView After;
	UPROPERTY(Transient) FText Gold;
	UPROPERTY(Transient) TArray<TObjectPtr<UTexture2D>> HeldIcons;
	EMapFacilityKind Kind = EMapFacilityKind::Shop;
	bool bSell = false;
	bool bInventorySelection = false;
	bool bClosing = false;
	int32 SelectedIndex = INDEX_NONE;
	float Transition = 0.0f;
	float ActionPulse = 0.0f;
	TSharedPtr<SConstraintCanvas> Canvas;
	TSharedPtr<SScrollBox> Products;
	TSharedPtr<SScrollBox> Inventory;
	TSharedPtr<SImage> SelectedIcon;
	TMap<FName, TSharedPtr<FSlateBrush>> Brushes;
	TMap<FName, TSharedPtr<FButtonStyle>> ButtonStyles;
	TSharedPtr<FScrollBarStyle> ScrollbarStyle;
};

UCLASS()
class ACTION_ROGUELIKE_API UMapInteractionPromptWidget : public UUserWidget
{
	GENERATED_BODY()
public:
	void SetFrames(const TArray<TObjectPtr<UTexture2D>>& InFrames);
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& Geometry, float DeltaTime) override;
	virtual void ReleaseSlateResources(bool bReleaseChildren) override;
private:
	UPROPERTY(Transient) TArray<TObjectPtr<UTexture2D>> Frames;
	TArray<TSharedPtr<FSlateBrush>> FrameBrushes;
	TSharedPtr<SImage> Image;
	float Elapsed = 0;
};

/** Uses the shared interaction contract; services and dialogue live on NPC components. */
UCLASS(Blueprintable)
class ACTION_ROGUELIKE_API AMapFacilityNPC : public AARItemPickupBase, public IARMapActorContract
{
	GENERATED_BODY()
public:
	AMapFacilityNPC();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual bool CanInteract_Implementation(AARPlayerCharacter* Interactor, FText& FailureReason) const override;
	virtual FARRequestStatus Interact_Implementation(AARPlayerCharacter* Interactor) override;
	virtual bool CaptureMapActorState_Implementation(UObject* Outer,UARMapActorState*& State) override;
	virtual bool RestoreMapActorState_Implementation(UARMapActorState* State) override;
	virtual void SetMapActorActive_Implementation(bool bActive) override;
	virtual void BeginMapCleanup_Implementation(FName Reason) override;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="NPC 서비스",meta=(DisplayName="상품·이용 설정")) TObjectPtr<UARFacilityServiceComponent> Services;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="NPC 서비스",meta=(DisplayName="조건 대사 설정")) TObjectPtr<UARDialogueComponent> Dialogue;
	UFUNCTION(BlueprintCallable, Category="Map|Facility") void ClosePresentation();
	UFUNCTION(BlueprintPure, Category="Map|Facility") bool IsPromptVisible() const;
	UFUNCTION(BlueprintImplementableEvent, Category="Map|Facility") void OnPresentationOpened(UMapFacilityWidget* Screen);
	UFUNCTION(BlueprintCallable, Category="Map|Facility", meta=(DefaultToSelf="Room"))
	static AMapFacilityNPC* AttachPresentation(AActor* Room, uint8 RoomType, TSubclassOf<AMapFacilityNPC> ShopClass, TSubclassOf<AMapFacilityNPC> EvolutionClass, TSubclassOf<AMapFacilityNPC> ShrineClass);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map|Facility") EMapFacilityKind Kind = EMapFacilityKind::Shop;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map|Facility") TObjectPtr<UPaperFlipbook> Idle;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map|Facility") TObjectPtr<UPaperSprite> PropsBack;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map|Facility") TObjectPtr<UPaperSprite> PropsFront;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map|Facility") FVector2D PropsTopLeftPixels;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map|Facility") float PromptHeightPixels = 70;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map|Facility") TMap<FName, TObjectPtr<UTexture2D>> UIImages;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map|Facility") TArray<TObjectPtr<UTexture2D>> PromptFrames;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Map|Facility") TSubclassOf<UMapFacilityWidget> ScreenClass;
	UPROPERTY(Transient, BlueprintReadOnly, Category="Map|Facility") TObjectPtr<UMapFacilityWidget> ActiveUI;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Map|Facility") TObjectPtr<UPaperFlipbookComponent> NPCSprite;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Map|Facility") TObjectPtr<UPaperSpriteComponent> BackSprite;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Map|Facility") TObjectPtr<UPaperSpriteComponent> FrontSprite;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Map|Facility") TObjectPtr<UWidgetComponent> Prompt;
private:
	void UpdateFacing(const AARPlayerCharacter* Player);
	UPROPERTY(VisibleAnywhere, Category="Map|Facility") TObjectPtr<class UBoxComponent> FootCollision;
	/** 0.8.0.3 Y 정렬: NPC 그림 앞뒤 값(액터 위치 기준). 그림 위치는 UpdateFacing이 정한다. */
	UPROPERTY(VisibleAnywhere, Category="Map|Facility") TObjectPtr<class UARYSortComponent> YSort;
	UFUNCTION() void HandleScreenClosed(EARUIScreen Screen);
	UFUNCTION() void HandleBack(EARUIScreen Screen);
	UPROPERTY(Transient) TWeakObjectPtr<UARUIManagerComponent> ObservedUI;
	TOptional<EMouseCaptureMode> PreviousMouseCaptureMode;
	bool bWasPaused = false;
	bool bOwnsPause = false;
	bool bFacilityActive = true;
};
