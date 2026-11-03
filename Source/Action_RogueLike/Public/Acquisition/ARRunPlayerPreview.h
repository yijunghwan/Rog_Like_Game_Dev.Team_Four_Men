#pragma once
#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ARRunPlayerPreview.generated.h"
class UARRunUIComponent;
class UARRunUIStyle;
class UImage;
class UCanvasPanel;
class UARRunWeaponPreviewDefinition;
UCLASS()
class ACTION_ROGUELIKE_API UARRunPlayerPreview : public UUserWidget
{
	GENERATED_BODY()
public:
	void Configure(UARRunUIComponent* Connection,UARRunUIStyle* Theme);
	UFUNCTION(BlueprintPure, Category="런 UI", meta=(DisplayName="미리보기 시선 방향 번호")) int32 GetPreviewDirection() const { return PreviewDirection; }
protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& Geometry,float DeltaTime) override;
private:
	UPROPERTY(Transient) TObjectPtr<UARRunUIComponent> OwnerConnection;
	UPROPERTY(Transient) TObjectPtr<UARRunUIStyle> Style;
	UPROPERTY(Transient) TObjectPtr<UImage> Body;
	UPROPERTY(Transient) TObjectPtr<UImage> Blade;
	UPROPERTY(Transient) TObjectPtr<UCanvasPanel> PreviewCanvas;
	FGuid WeaponId;
	int32 PreviewDirection=4;
	UPROPERTY(Transient) TObjectPtr<UARRunWeaponPreviewDefinition> WeaponPose;
	float DisplayAngle=90;
	bool bAngleReady=false;
};
