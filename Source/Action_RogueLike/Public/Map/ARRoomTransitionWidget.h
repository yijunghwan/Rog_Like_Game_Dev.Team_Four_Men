#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ARRoomTransitionWidget.generated.h"

class UCanvasPanel;
class UImage;
class UTextBlock;
class UPaperFlipbook;

/**
 * 0.8.0.2 black fade and '이동중' screen. Built in C++ when the tree is empty; a Widget Blueprint child may author the
 * named elements in the Designer instead: Black(Image), LoadingBox(CanvasPanel), LoadingDust(CanvasPanel),
 * LoadingRunner(Image), LoadingWord(TextBlock), LoadingDots(TextBlock), FloorLabel(TextBlock).
 * Times are driven by the room transition subsystem with real seconds.
 */
UCLASS(meta=(DisplayName="방 전환 화면"))
class ACTION_ROGUELIKE_API UARRoomTransitionWidget : public UUserWidget
{
	GENERATED_BODY()
public:
	void SetBlackAlpha(float Alpha);
	/** Shows/hides the moving screen. The animation clock restarts at 0 when shown. */
	void SetLoadingVisible(bool bVisible, int32 FloorNumber);
	/** Real seconds since the moving screen was shown. */
	void TickLoading(double SecondsShown);
	bool IsLoadingVisible() const { return bLoadingVisible; }

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& Geometry, float DeltaTime) override;

	UPROPERTY(Transient) TObjectPtr<UImage> Black;
	UPROPERTY(Transient) TObjectPtr<UCanvasPanel> LoadingBox;
	UPROPERTY(Transient) TObjectPtr<UCanvasPanel> LoadingDust;
	UPROPERTY(Transient) TObjectPtr<UImage> LoadingRunner;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> LoadingWord;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> LoadingDots;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> FloorLabel;
	UPROPERTY(Transient) TArray<TObjectPtr<UImage>> DustPool;
	UPROPERTY(Transient) TObjectPtr<UPaperFlipbook> RunnerBook;
	UPROPERTY(Transient) TObjectPtr<UPaperFlipbook> DustBook;

private:
	void BuildDefaultTree();
	void BindNamed();
	void ApplyLayout(const FGeometry& Geometry);
	void PlaceChild(class UWidget* Child, FVector2D TopLeftLogical, FVector2D SizeLogical);
	bool bLoadingVisible = false;
	int32 Floor = 1;
	int32 DotCount = -1;
	int32 RunnerFrame = -1;
	double Shown = 0;
	// Layout cache (local units per logical px, logical screen size).
	float Unit = 1.f, PixelToLocal = 1.f;
	FVector2D LogicalSize = FVector2D(640, 360);
	FVector2D LastLocalSize = FVector2D::ZeroVector;
	FVector2D RunnerTopLeft = FVector2D::ZeroVector;
	void UpdateDust(double Seconds);
};
