#pragma once
#include "CoreMinimal.h"
#include "Foundation/UI/ARResourceHUDWidget.h"
#include "ARRunHUDWidget.generated.h"
class UARRunUIStyle;
class UTextBlock;
class UImage;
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
 void RefreshResourceLayout(const FARPlayerHUDSnapshot& Data);
 UPROPERTY(Transient) TMap<FString,TObjectPtr<UUserWidget>> DesignerCells;
 TSet<FString> DesignerLiveCells;
 UUserWidget* DesignerCell(const FString& Id,FName Part,FName Host);
	bool bNarrow=false;
	bool bLayoutDirty=true;
	void ApplyResponsiveLayout();
	float RefreshDelay=0;
	TArray<FGuid> CachedSkills;
	TArray<FGuid> CachedResourceSkills;
	TArray<TWeakObjectPtr<UTextBlock>> SkillLabels;
	TArray<TWeakObjectPtr<UTextBlock>> ResourceSkillLabels;
	TArray<TWeakObjectPtr<UImage>> SkillMasks;
	TArray<FString> CachedEffects;
	TArray<TWeakObjectPtr<UTextBlock>> EffectTimes;
	FString CachedMap;
	FString CachedStateRows;
	FString CachedCounters;
	FGuid CachedWeapon;
	void RefreshRuntimeData();
};
