#pragma once
#include "CoreMinimal.h"
#include "Acquisition/ARRunDesignerView.h"
#include "Acquisition/ARRunUIComponent.h"
#include "ARRunMapScreen.generated.h"
class UARRunUIStyle;
class UCanvasPanel;

/**
 * M full map page (Designer part "map.screen"). Drag pans, wheel zooms around the cursor,
 * and clicking an eligible visited room requests travel through the run UI.
 */
UCLASS(Blueprintable, meta=(DisplayName="런 전체 지도 화면"))
class ACTION_ROGUELIKE_API UARRunMapScreen : public UARRunDesignerView
{
	GENERATED_BODY()
public:
	void Configure(UARRunUIComponent* Owner,UARRunUIStyle* Theme);
	/** Rebuilds nodes, edges and legend from current data, keeping the current zoom and pan. */
	void Rebuild();

	UFUNCTION(BlueprintPure,Category="런 UI|지도",meta=(DisplayName="지도 배율")) int32 GetZoom() const { return Zoom; }
	UFUNCTION(BlueprintPure,Category="런 UI|지도",meta=(DisplayName="지도 이동량",ToolTip="지도 영역 가운데에서 현재 방이 떨어진 거리(640×360 화면 기준 픽셀)입니다.")) FVector2D GetPan() const { return Pan; }
	UFUNCTION(BlueprintPure,Category="런 UI|지도",meta=(DisplayName="방 칸 위젯 조회",ToolTip="검사용. 좌표의 방 칸 위젯입니다.")) UUserWidget* GetRoomWidget(FIntPoint Coordinate) const;
	UFUNCTION(BlueprintPure,Category="런 UI|지도",meta=(DisplayName="방 칸 좌표 목록")) TArray<FIntPoint> GetRoomCoordinates() const;
	UFUNCTION(BlueprintPure,Category="런 UI|지도",meta=(DisplayName="범례 줄 위젯 목록")) TArray<UUserWidget*> GetLegendRows() const;
	UFUNCTION(BlueprintPure,Category="런 UI|지도",meta=(DisplayName="연결선 수")) int32 GetEdgeCount() const { return EdgeCells.Num(); }

	static constexpr int32 MinZoom=1;
	static constexpr int32 MaxZoom=4;
	static constexpr int32 DefaultZoom=2;
	static FText RoomKindName(EARMapRoomKind Kind);

protected:
	virtual FReply NativeOnMouseButtonDown(const FGeometry& Geometry,const FPointerEvent& Event) override;
	virtual FReply NativeOnMouseMove(const FGeometry& Geometry,const FPointerEvent& Event) override;
	virtual FReply NativeOnMouseButtonUp(const FGeometry& Geometry,const FPointerEvent& Event) override;
	virtual FReply NativeOnMouseWheel(const FGeometry& Geometry,const FPointerEvent& Event) override;
	virtual void NativeOnMouseCaptureLost(const FCaptureLostEvent& Event) override;

private:
	TWeakObjectPtr<UARRunUIComponent> Connection;
	UPROPERTY(Transient) TObjectPtr<UARRunUIStyle> Style;
	UPROPERTY(Transient) TMap<FIntPoint,TObjectPtr<UUserWidget>> RoomCells;
	UPROPERTY(Transient) TArray<TObjectPtr<UUserWidget>> EdgeCells;
	UPROPERTY(Transient) TArray<TObjectPtr<UUserWidget>> LegendRows;
	FARRunMapView View;
	FARMapContext MapContext;
	FIntPoint Current=FIntPoint::ZeroValue;
	FVector2D AxisX=FVector2D(1,0),AxisY=FVector2D(0,1);
	int32 Zoom=DefaultZoom;
	FVector2D Pan=FVector2D::ZeroVector;
	bool bPressed=false,bDragging=false;
	TOptional<FIntPoint> PressedRoom;
	FVector2D PressAt=FVector2D::ZeroVector,LastAt=FVector2D::ZeroVector;

	UCanvasPanel* Nodes() const;
	FVector2D ViewportSize() const;
	/** Design-space (640x360 logical) position of a graph coordinate relative to the viewport centre. */
	FVector2D Offset(FIntPoint Coordinate) const;
	/** Pointer position in viewport-local design units, relative to the viewport centre. */
	bool PointerInViewport(const FPointerEvent& Event,FVector2D& Local) const;
	TOptional<FIntPoint> RoomAt(FVector2D Local) const;
	void ClampPan();
	void Layout();
	void BuildLegend();
};
