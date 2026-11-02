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
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면 스타일", meta=(DisplayName="공통 스타일")) TObjectPtr<UARRunUIStyle> Style;
	static void BuildDefaultLayout(UWidgetTree* Tree,UARRunUIStyle* Style);
	static void ApplyViewportAnchors(UWidgetTree* Tree);
	static void ApplyReadabilityLayout(UWidgetTree* Tree,UARRunUIStyle* Theme);
protected:
	virtual void NativeConstruct() override;
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& Geometry,float DeltaTime) override;
private:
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
