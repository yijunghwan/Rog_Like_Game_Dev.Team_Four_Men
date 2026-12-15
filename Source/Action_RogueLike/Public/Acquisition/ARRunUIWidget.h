#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Acquisition/ARAcquisitionTypes.h"
#include "Styling/SlateTypes.h"
#include "ARRunUIWidget.generated.h"
class UARRunUIComponent;
class UARRunUIStyle;
class UARRewardSessionComponent;
class UARFacilityServiceComponent;
class UTextBlock;
class UPanelWidget;
class UButton;
class UCanvasPanel;
class UImage;
class UBorder;
class UARRelicFlyIcon;
class UTexture2D;
class UScrollBox;
class UARRunUIWidget;
class UARRunRichText;
class UARItemDefinition;

UENUM()
enum class EARRunUIAction : uint8 { Close,Inventory,Character,SelectItem,ChooseReward,RerollReward,SkipReward,ConfirmDiscard,Cancel,SelectStat,
	FacilitySelect,FacilityBuy,FacilityReroll,FacilityEvolve,FacilityHeal,FacilityRemove,FacilityGift,FacilitySelectPassive,FacilityConfirmPassive,FacilityOwnedItem,SelectStatGroup,SelectItemTab,FacilityContinue,
	OpenSetEffects,CloseSetEffects,ExpandSetEffect,ShopPassivePage,
	// 1.0.1.1.5: 인벤토리 액티브 유물 E·R 자리 바꾸기
	SwapActiveRelics };

/** Carries a stable item/card key rather than relying on the current widget index. */
UCLASS()
class ACTION_ROGUELIKE_API UARRunUIActionBinding : public UObject
{
	GENERATED_BODY()
public:
	TWeakObjectPtr<UARRunUIWidget> Screen;
	EARRunUIAction Action=EARRunUIAction::Close;
	FGuid Id;
	int32 Revision=0;
	TWeakObjectPtr<UButton> Button;
	UFUNCTION() void Invoke();
};

UCLASS(Blueprintable, meta=(DisplayName="런 기본 화면"))
class ACTION_ROGUELIKE_API UARRunUIWidget : public UUserWidget
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면 스타일", meta=(DisplayName="공통 스타일")) TObjectPtr<UARRunUIStyle> Style;
	void Configure(UARRunUIComponent* Owner,UObject* Context);
	void Back();
	void ToggleInventory();
	UFUNCTION() void MarkDirty() { bDirty=true; }
	void ShowDiscardConfirmation(FGuid Id);
	void Dispatch(EARRunUIAction Action,FGuid Id=FGuid(),int32 Revision=0);
	UARRunUIComponent* GetConnection() const { return Connection; }
	static void BuildDefaultLayout(UWidgetTree* Tree,UARRunUIStyle* Style);
	static void ApplyReadabilityLayout(UWidgetTree* Tree,UARRunUIStyle* Style);
	UButton* RewardButton(int32 Index,bool bReroll) const;
	UFUNCTION(BlueprintPure, Category="런 UI", meta=(DisplayName="인벤토리 페이지 표시 중")) bool IsInventoryPage() const { return bInventory; }
	UFUNCTION(BlueprintPure, Category="런 UI", meta=(DisplayName="전체 지도 페이지 표시 중")) bool IsMapPage() const { return bMap; }
	UFUNCTION(BlueprintPure, Category="런 UI", meta=(DisplayName="전체 지도 화면")) class UARRunMapScreen* GetMapScreen() const;
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& Geometry,float DeltaTime) override;
	virtual FReply NativeOnPreviewKeyDown(const FGeometry& Geometry,const FKeyEvent& Event) override;
private:
	UPROPERTY(Transient) TObjectPtr<UARRunUIComponent> Connection;
 UPROPERTY(Transient) TObjectPtr<UUserWidget> DesignerPage;
 FName DesignerPageKey;
 bool UsesDesigner() const;
 void RefreshDesigner();
 void RefreshDesignerFacility();
 void RefreshDesignerInventory();
 UUserWidget* InventoryPart(FName CacheKey,FName PartKey);
 bool RefreshDesignerStatDetail();
 void PrepareInventoryLayout();
 UPROPERTY(Transient) TMap<FName,TObjectPtr<UUserWidget>> InventoryParts;
 TMap<FName,FText> InventoryTexts;
 FString InventoryEquipmentKey;
 float InventoryDetailElapsed=0;
 void RefreshDesignerReward();
 void RefreshSetEffectsControls();
 void CloseSetEffects(bool bRestoreFocus = true);
 void RefreshSetEffectsList();
 UButton* SetEffectsAction(const FText& Label,EARRunUIAction Action,int32 Index=0);
 UPROPERTY(Transient) TObjectPtr<UButton> SetEffectsButton;
 UPROPERTY(Transient) TObjectPtr<UButton> SetEffectsDismiss;
 UPROPERTY(Transient) TObjectPtr<UBorder> SetEffectsPanel;
 UPROPERTY(Transient) TObjectPtr<UScrollBox> SetEffectsList;
 UPROPERTY(Transient) TObjectPtr<UButton> SetEffectsCloseButton;
 UPROPERTY(Transient) TArray<TObjectPtr<UARRunUIActionBinding>> SetEffectsActions;
 TArray<TWeakObjectPtr<UButton>> SetEffectsHosts;
 TMap<FName,TWeakObjectPtr<UWidget>> SetEffectsBodies;
 TSet<FName> ExpandedSets;
 TArray<FGuid> SetEffectsInventory;
 void ClearSetEffectsRows();
 static FText RewardRelicKind(const UARItemDefinition* Definition);
 static FText RewardRelicTooltip(const UARItemDefinition* Definition,const UARRunUIStyle* InStyle=nullptr);
 /** 0.10.0.7 5부 후속: 유물 스킬의 비용·쿨타임 한 줄("<약함>비용 ·</> 마나 25 · 쿨타임 6초") */
 static FString SkillCostText(const struct FARSkillDefinition& Skill);
 /** 0.10.0.7 5부 후속: "<강조>제공 스탯</>" 묶음(없으면 빈칸). 인벤토리 상세와 같은 글 */
 static FString ProvidedStatsText(const TArray<struct FARStatModifierSpec>& Modifiers,const UARRunUIStyle* InStyle);
 UUserWidget* DesignerPart(FName Key,UPanelWidget* Host);
 void DesignerBind(UUserWidget* View,FName Name,EARRunUIAction Action,FGuid Id=FGuid(),int32 Revision=0,bool bEnabled=true);
	UPROPERTY(Transient) TObjectPtr<UARRewardSessionComponent> Reward;
	UPROPERTY(Transient) TObjectPtr<UARFacilityServiceComponent> Facility;
	UPROPERTY(Transient) TObjectPtr<UCanvasPanel> FacilityIntroPage;
	UPROPERTY(Transient) TObjectPtr<UButton> FacilityIntroClick;
	UPROPERTY(Transient) TObjectPtr<UARRunRichText> FacilityIntroText;
	TArray<FString> FacilityIntroLines;
	int32 FacilityIntroIndex=0;
	bool bFacilityIntroFinished=false;
	bool ShowFacilityIntro();
	void ContinueFacilityIntro();
	TWeakObjectPtr<UARRunRichText> FacilityRevealText;
	FText FacilityRevealFullText;
	TArray<FString> FacilityRevealSteps;
	float FacilityRevealElapsed=0;
	int32 FacilityRevealCount=0;
	void StartFacilityReveal(UARRunRichText* Text);
	void TickFacilityReveal(float DeltaTime);
	void CompleteFacilityReveal();
	UPROPERTY(Transient) TMap<FGuid,TObjectPtr<UARItemDefinition>> FacilityCandidates;
	FGuid SelectedOffer,RemovalTarget;
	/** RelicRework: the reward session whose card reveal already played (reveal plays once per session). */
	FGuid PresentedRewardSession;
	int32 SelectedOfferRevision=0;
	bool bRemoving=false;
	void RefreshFacility();
	FString FacilityStructureKey() const;
	bool RefreshFacilityValues();
	void SetFacilityText(FName Key,const FText& Value);
	void SetFacilityAction(FName Key,const FText& Label,bool bEnabled,FGuid Id=FGuid(),int32 Revision=0);
	void SetFacilityImage(FName Key,UTexture2D* Texture);
	void ResetFacilityView();
	void ArrangeShopOffer(UCanvasPanel* Content,UTextBlock* Name,UTextBlock* Price,FGuid Id);
	TArray<FGuid> VisibleShopPassives();
	void AddShopPageButtons(UCanvasPanel* Canvas,FVector2D Position);
	static constexpr int32 ShopPassiveSlotsPerPage=3;
	int32 ShopPassivePage=0;
	int32 ShopPassivePageCount=1;
	struct FShopFeedback
	{
		TWeakObjectPtr<UTexture2D> Icon;
		FGuid OfferId;
		FGuid OwnedId;
		FVector2D From = FVector2D::ZeroVector;
		FVector2D Size = FVector2D::ZeroVector;
		double QueuedAt=0;
	};
	void BuyShopOffer(FGuid Id,int32 Revision,FGuid Target=FGuid());
	void TickShopFeedback();
	void ClearShopFeedback();
	TArray<FShopFeedback> PendingShopFeedback;
	TArray<TWeakObjectPtr<UARRelicFlyIcon>> ActiveShopFeedback;
	TArray<TWeakObjectPtr<class UARRunFloatingNumber>> ActiveShopNumbers;
	void ShowShopPayout(int32 Gold,const FVector2D& IconAbs,const FVector2D& IconAbsSize);
	/** 0.10.0.7: shop is a 3x3 grid of 76x51 cells (4 gap) inside the 236x172 offer area; icon 24. */
	static constexpr float ShopOfferWidth=76;
	static constexpr float ShopOfferHeight=51;
	static constexpr float ShopOfferGap=4;
	static constexpr float ShopOfferIconSize=24;
	static constexpr int32 ShopOfferColumns=3;
	void PrepareLayout();
	void CloseFacilityTooltip() const;
	// Shared value targets for all NPCs. The key changes only when the widget structure changes.
	FString FacilityViewKey;
	TMap<FName,TWeakObjectPtr<UWidget>> FacilityValues;
	TMap<FName,FText> FacilityTexts;
	bool DispatchFacility(EARRunUIAction Action,FGuid Id,int32 Revision);
	bool BackFacility();
	UPROPERTY(Transient) TArray<TObjectPtr<UARRunUIActionBinding>> Bindings;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> ChoiceButtons;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> RerollButtons;
	UPROPERTY(Transient) TObjectPtr<UObject> Context;
	UPROPERTY(Transient) FText Message;
	UPROPERTY(Transient) TMap<EARStatType,TObjectPtr<UTextBlock>> VitalLabels;
	FGuid SelectedItem,DiscardItem;
	TOptional<EARStatType> SelectedStat;
 // -1: primary stats, -2: additional category picker, >=0: selected category.
 int32 SelectedStatGroup=-1;
 // Item detail tab: 0 item info, 1 skills/effects. Reset when another item is selected.
 int32 SelectedItemTab=0;
 TMap<TWeakObjectPtr<UButton>,FButtonStyle> TabOriginalStyles;
 void SetTabSelected(UButton* Button,bool bSelected);
	bool bInventory=true;
	// M full map: opened with the map runtime as context. Esc/M close it; I is ignored.
	bool bMap=false;
	void RefreshDesignerMap();
	bool bDirty=true;
	void Refresh();
	void RefreshInventory();
	void RefreshReward();
	void RefreshConfirmation();
	UTextBlock* Text(UPanelWidget* Parent,const FText& Value,int32 Size=0);
	UARRunRichText* Rich(UPanelWidget* Parent,const FText& Value,int32 Size=0);
	FText StatInfo(EARStatType Type,bool bFull) const;
	UButton* Button(UPanelWidget* Parent,const FText& Value,EARRunUIAction Action,FGuid Id=FGuid(),int32 Revision=0,bool bEnabled=true);
	void Bind(UButton* Button,EARRunUIAction Action,FGuid Id=FGuid(),int32 Revision=0);
	void ShowResult(const FARAcquisitionResult& Result);
	void CloseByUser();
	UButton* ActionAt(class UCanvasPanel* Canvas,FVector2D Position,FVector2D Size,const FText& Label,EARRunUIAction Action,FGuid Id=FGuid(),int32 Revision=0,bool bEnabled=true,bool bChrome=true);
	/** 1.0.1.1.5: R 칸 오른쪽 E·R 자리 바꾸기 버튼. Background는 칸과 같은 테두리 위젯(없으면 slot.normal 붓으로 그린다) */
	UButton* AddActiveSwapButton(class UWidgetTree* Tree,class UCanvasPanel* Host,FVector2D Position,FVector2D Size,UWidget* Background);
};

/** Mouse interactions only reorder passive display IDs; item registration is untouched. */
UCLASS()
class ACTION_ROGUELIKE_API UARRunItemSlot : public UUserWidget
{
	GENERATED_BODY()
public:
	void Configure(UARRunUIWidget* Screen,FGuid InstanceId,bool bPassive);
	UFUNCTION(BlueprintPure, Category="런 UI", meta=(DisplayName="소지품 칸 인스턴스 식별자")) FGuid GetInstanceId() const { return Id; }
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& Geometry,const FPointerEvent& Event) override;
	virtual FReply NativeOnMouseButtonUp(const FGeometry& Geometry,const FPointerEvent& Event) override;
	virtual void NativeOnDragDetected(const FGeometry& Geometry,const FPointerEvent& Event,UDragDropOperation*& Operation) override;
	virtual bool NativeOnDrop(const FGeometry& Geometry,const FDragDropEvent& Event,UDragDropOperation* Operation) override;
private:
	UPROPERTY(Transient) TWeakObjectPtr<UARRunUIWidget> Screen;
	FGuid Id;
	bool bPassive=false;
};
