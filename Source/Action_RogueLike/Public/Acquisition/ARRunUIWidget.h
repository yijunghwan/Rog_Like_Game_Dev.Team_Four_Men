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
class UScrollBox;
class UARRunUIWidget;
class UARRunRichText;

UENUM()
enum class EARRunUIAction : uint8 { Close,Inventory,Character,SelectItem,ChooseReward,RerollReward,SkipReward,ConfirmDiscard,Cancel,SelectStat,
	FacilitySelect,FacilityBuy,FacilityReroll,FacilityEvolve,FacilityHeal,FacilityRemove,FacilityGift,FacilitySelectPassive,FacilityConfirmPassive,FacilityOwnedItem,SelectStatGroup,SelectItemTab,FacilityContinue };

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
