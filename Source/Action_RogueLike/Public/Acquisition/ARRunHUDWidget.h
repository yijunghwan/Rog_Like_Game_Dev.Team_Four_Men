#pragma once
#include "CoreMinimal.h"
#include "Foundation/UI/ARResourceHUDWidget.h"
#include "ARRunHUDWidget.generated.h"
class UARRunUIStyle;
class UTextBlock;
class UImage;
class UTexture2D;
class UCanvasPanel;
UCLASS(Blueprintable, meta=(DisplayName="런 HUD 기본"))
class ACTION_ROGUELIKE_API UARRunHUDWidget : public UARResourceHUDWidget
{
	GENERATED_BODY()
public:
 virtual void ApplySnapshot(const FARPlayerHUDSnapshot& Snapshot) override;
 UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="미니맵 디자인",meta=(DisplayName="방 사이 표시 간격")) FVector2D MapGridSpacing=FVector2D(16,16);
 UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="미니맵 디자인",meta=(DisplayName="방 표시 크기")) FVector2D MapNodeSize=FVector2D(14,14);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면 스타일", meta=(DisplayName="공통 스타일")) TObjectPtr<UARRunUIStyle> Style;
	static void BuildDefaultLayout(UWidgetTree* Tree,UARRunUIStyle* Style);
	static void ApplyViewportAnchors(UWidgetTree* Tree);
	static void ApplyReadabilityLayout(UWidgetTree* Tree,UARRunUIStyle* Theme);
protected:
	virtual void NativeConstruct() override;
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& Geometry,float DeltaTime) override;
private:
 FString CompactComposition;
 TMap<FString,float> EffectDurationPeaks;
 void RefreshDesignerHUD();
 bool IsSkillReadyForHUD(const FARRegisteredSkillUIData& Skill) const;
 FString RelicChargeText(const FARRegisteredSkillUIData& Skill) const;
 /** 0.10.0.7 5부 후속: 유물이 주는 칸 게이지(0~1, 없으면 음수). 쿨타임이 아니라 사용을 막지 않는다 */
 float RelicSlotGauge(const FARRegisteredSkillUIData& Skill) const;
 void RefreshResourceLayout(const FARPlayerHUDSnapshot& Data);
 UPROPERTY(Transient) TMap<FString,TObjectPtr<UUserWidget>> DesignerCells;
 TSet<FString> DesignerLiveCells;
 UUserWidget* DesignerCell(const FString& Id,FName Part,FName Host);
 /** Weapon-chosen skill icons (FARUIStateDisplayDefinition::HUDSkillIcons). Next-turn slot images live in the skill strip. */
 UPROPERTY(Transient) TMap<FString,TObjectPtr<UImage>> SkillNextSlotImages;
 void ShowSkillNextSlot(class UCanvasPanel* Host,const FString& Key,FVector2D At,UTexture2D* Frame,UTexture2D* Icon,TSet<FString>& Live);
 UImage* ShowSkillOverlay(UCanvasPanel* Host,const FString& Key,FVector2D At,FVector2D Size,UTexture2D* Texture,FLinearColor Tint,int32 ZOrder,TSet<FString>& Live);
 void HideUnusedSkillNextSlots(const TSet<FString>& Live);
 /** Per skill slot: last drawn current/next icons, to animate advance, swap and merge (compact HUD). */
 struct FSkillCardTrack { TWeakObjectPtr<UTexture2D> Current,Next,PrevCurrent,PrevNext; bool bGlow=false; bool bInitialised=false; uint8 Kind=0; double ChangedAt=-10; };
 TMap<FName,FSkillCardTrack> SkillCardTracks;
 void UpdateSkillCardFx(UCanvasPanel* Host,const FString& CellId,UUserWidget* Cell,FVector2D CellAt,FName SkillId,UTexture2D* Current,const TPair<UTexture2D*,UTexture2D*>* Next,bool bGlow,TSet<FString>& Live);
 FString CachedSkillIcons;
	bool bNarrow=false;
	bool bLayoutDirty=true;
	void ApplyResponsiveLayout();
	float RefreshDelay=0;
	TArray<FGuid> CachedSkills;
	TArray<FGuid> CachedResourceSkills;
	TArray<TWeakObjectPtr<UTextBlock>> SkillLabels;
	TArray<TWeakObjectPtr<UTextBlock>> ResourceSkillLabels;
	TArray<TWeakObjectPtr<UImage>> SkillMasks;
	TArray<TWeakObjectPtr<UTextBlock>> SkillChargeLabels;
	TArray<FString> CachedEffects;
	TArray<TWeakObjectPtr<UTextBlock>> EffectTimes;
	FString CachedMap;
	FString CachedStateRows;
	FString CachedCounters;
	FGuid CachedWeapon;
	void RefreshRuntimeData();
};
