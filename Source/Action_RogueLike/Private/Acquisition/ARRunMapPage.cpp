#include "Acquisition/ARRunMapScreen.h"
#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunTooltip.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/PanelWidget.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapRuntimeComponent.h"

namespace ARRunMapPrivate
{
// Same artwork scale as the minimap at zoom 1 (ARRunHUDWidget MapGridSpacing / MapNodeSize defaults).
constexpr float Step=16.f;
constexpr float NodeSize=14.f;
constexpr float DragThreshold=3.f;
const FName CompactTooltip(TEXT("tooltip.compact"));

void Place(UWidget* W,FVector2D Position,FVector2D Size)
{
	if (auto* S=Cast<UCanvasPanelSlot>(W?W->Slot:nullptr)) { S->SetAnchors(FAnchors(0,0,0,0)); S->SetPosition(Position); S->SetSize(Size); }
}
FName KindImage(EARMapRoomKind Kind)
{
	switch (Kind)
	{
	case EARMapRoomKind::Start: return TEXT("map.start");
	case EARMapRoomKind::Boss: return TEXT("map.boss");
	case EARMapRoomKind::Shop: return TEXT("map.shop");
	case EARMapRoomKind::Evolution: return TEXT("map.evolution");
	case EARMapRoomKind::Shrine: return TEXT("map.shrine");
	case EARMapRoomKind::Treasure: return TEXT("map.treasure");
	case EARMapRoomKind::Trap: return TEXT("map.trap");
	case EARMapRoomKind::Object: return TEXT("map.object");
	default: return TEXT("map.normal");
	}
}
}

FText UARRunMapScreen::RoomKindName(EARMapRoomKind Kind)
{
	// Enum display names are editor-only metadata; keep the shipped text explicit and identical.
	switch (Kind)
	{
	case EARMapRoomKind::Start: return FText::FromString(TEXT("시작방"));
	case EARMapRoomKind::Treasure: return FText::FromString(TEXT("보물방"));
	case EARMapRoomKind::Shop: return FText::FromString(TEXT("상점"));
	case EARMapRoomKind::Boss: return FText::FromString(TEXT("보스방"));
	case EARMapRoomKind::Trap: return FText::FromString(TEXT("함정방"));
	case EARMapRoomKind::Object: return FText::FromString(TEXT("오브젝트방"));
	case EARMapRoomKind::Evolution: return FText::FromString(TEXT("진화소"));
	case EARMapRoomKind::Shrine: return FText::FromString(TEXT("성소"));
	default: return FText::FromString(TEXT("일반방"));
	}
}

void UARRunMapScreen::Configure(UARRunUIComponent* Owner,UARRunUIStyle* Theme)
{
	Connection=Owner; Style=Theme; Zoom=DefaultZoom; Pan=FVector2D::ZeroVector; bPressed=bDragging=false;
	PressedRoom.Reset();
	// The viewport must be hit-testable so drag and wheel reach this page even between rooms.
	if (auto* Viewport=ARRunDesigner::Find(this,TEXT("MapViewport"))) Viewport->SetVisibility(ESlateVisibility::Visible);
	Rebuild();
}

UCanvasPanel* UARRunMapScreen::Nodes() const { return Cast<UCanvasPanel>(ARRunDesigner::Find(const_cast<UARRunMapScreen*>(this),TEXT("MapNodes"))); }

FVector2D UARRunMapScreen::ViewportSize() const
{
	const auto* Viewport=ARRunDesigner::Find(const_cast<UARRunMapScreen*>(this),TEXT("MapViewport"));
	const auto* ViewportSlot=Cast<UCanvasPanelSlot>(Viewport?Viewport->Slot:nullptr);
	return ViewportSlot?ViewportSlot->GetSize():FVector2D(460,304);
}

FVector2D UARRunMapScreen::Offset(FIntPoint C) const
{
	const FIntPoint D=C-Current;
	return (AxisX*D.X+AxisY*D.Y)*(ARRunMapPrivate::Step*Zoom);
}

void UARRunMapScreen::Rebuild()
{
	using namespace ARRunMapPrivate;
	auto* UI=Connection.Get(); auto* Host=Nodes(); if (!UI || !Style || !Host) return;
	ARRunDesigner::Text(this,TEXT("PageTitle"),FText::FromString(FString::Printf(TEXT("지도 · %d층"),UI->GetFloorNumber())));
	const auto* Runtime = UI->GetMapRuntime();
	MapContext = Runtime ? Runtime->GetContext() : FARMapContext{};
	int64 Seed = 0;
	const bool bHasSeed = Runtime && Runtime->GetRunSeed(Seed);
	ARRunDesigner::Text(this,TEXT("SeedLabel"),bHasSeed
		? FText::Format(NSLOCTEXT("ARRunMap","RunSeed","시드 {0}"),FText::FromString(FString::Printf(TEXT("%lld"),Seed)))
		: FText::GetEmpty());
	View=UI->GetMiniMap();
	for (const auto& N:View.Nodes) if (N.bCurrent) Current=N.Coordinate;
	const FVector2D X=UI->MiniMapScreenOffset({1,0}),Y=UI->MiniMapScreenOffset({0,1});
	AxisX=X.IsNearlyZero()?FVector2D(1,0):X; AxisY=Y.IsNearlyZero()?FVector2D(0,1):Y;

	// Edges first so rooms draw on top; widgets are reused by coordinate to keep tooltips stable.
	for (UUserWidget* E:EdgeCells) if (E) E->RemoveFromParent();
	EdgeCells.Reset();
	for (int32 I=0;I<View.Edges.Num();++I)
	{
		auto* V=ARRunDesigner::Create(this,Style,TEXT("map.edge")); if (!V) break;
		Host->AddChildToCanvas(V); V->SetVisibility(ESlateVisibility::HitTestInvisible); EdgeCells.Add(V);
	}
	TSet<FIntPoint> Live;
	for (const auto& N:View.Nodes)
	{
		Live.Add(N.Coordinate);
		TObjectPtr<UUserWidget>& V=RoomCells.FindOrAdd(N.Coordinate);
		if (!V) { V=ARRunDesigner::Create(this,Style,TEXT("map.node")); if (!V) continue; Host->AddChildToCanvas(V); }
		if (auto* S=Cast<UCanvasPanelSlot>(V->Slot)) S->SetZOrder(1);
		V->SetVisibility(ESlateVisibility::Visible); // hover target for the room tooltip
		V->SetRenderTransformPivot({.5f,.5f});
		ARRunDesigner::Show(V,TEXT("Current"),N.bCurrent); ARRunDesigner::Show(V,TEXT("MiniMapCurrentMarker"),N.bCurrent);
		UTexture2D* Icon=N.bVisited && N.Definition?N.Definition->MiniMapIcon.LoadSynchronous():nullptr;
		const FName Key=N.bVisited && N.Definition?KindImage(N.Definition->RoomKind):FName(TEXT("map.unknown"));
		if (!Icon) if (const auto* Found=Style->Images.Find(Key)) Icon=*Found;
		ARRunDesigner::Image(V,TEXT("Icon"),Icon);
		FString Tip;
		if (N.bVisited && N.Definition)
		{
			const FText Kind=RoomKindName(N.Definition->RoomKind);
			const FString Title=N.Definition->DisplayName.IsEmpty()?Kind.ToString():N.Definition->DisplayName.ToString();
			Tip=Title+TEXT("\n")+Kind.ToString()+(N.bCurrent?TEXT(" · 현재 위치"):TEXT(""));
			if (UI->CanTravelFromMap(MapContext,N.Coordinate)) Tip += TEXT("\n클릭 · 순간이동");
		}
		else Tip=TEXT("미발견 방");
		UARRunTooltip::Attach(V,Style,FText::FromString(Tip),CompactTooltip);
	}
	for (auto It=RoomCells.CreateIterator();It;++It) if (!Live.Contains(It.Key())) { if (It.Value()) It.Value()->RemoveFromParent(); It.RemoveCurrent(); }
	BuildLegend();
	ClampPan();
	Layout();
}

void UARRunMapScreen::BuildLegend()
{
	using namespace ARRunMapPrivate;
	auto* List=Cast<UPanelWidget>(ARRunDesigner::Find(this,TEXT("Legend"))); if (!List || !Style) return;
	List->ClearChildren(); LegendRows.Reset();
	ARRunDesigner::Show(this,TEXT("LegendFrame"),!Style->MapLegend.IsEmpty());
	if (auto* Frame=ARRunDesigner::Find(this,TEXT("LegendFrame"))) if (!Style->MapLegend.IsEmpty()) Frame->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	for (const auto& Entry:Style->MapLegend)
	{
		auto* Row=ARRunDesigner::Create(this,Style,TEXT("map.legend.row")); if (!Row) break;
		List->AddChild(Row); if (auto* S=Cast<UVerticalBoxSlot>(Row->Slot)) S->SetPadding({0,0,0,2});
		Row->SetVisibility(ESlateVisibility::Visible); // hover target for the description tooltip
		ARRunDesigner::Text(Row,TEXT("Name"),Entry.Name);
		const bool bRoom=Entry.Swatch!=EARRunMapLegendSwatch::Image;
		auto* SwatchHost=Cast<UPanelWidget>(ARRunDesigner::Find(Row,TEXT("Swatch")));
		if (SwatchHost) { SwatchHost->ClearChildren(); SwatchHost->SetVisibility(bRoom?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed); }
		ARRunDesigner::Image(Row,TEXT("Icon"),bRoom?nullptr:Entry.Icon.Get());
		if (bRoom && SwatchHost)
			if (auto* Cell=ARRunDesigner::Create(this,Style,TEXT("map.node")))
			{
				ARRunDesigner::Fill(SwatchHost,Cell); Cell->SetVisibility(ESlateVisibility::HitTestInvisible);
				const bool bCurrent=Entry.Swatch==EARRunMapLegendSwatch::CurrentRoom;
				ARRunDesigner::Show(Cell,TEXT("Current"),bCurrent); ARRunDesigner::Show(Cell,TEXT("MiniMapCurrentMarker"),bCurrent);
				ARRunDesigner::Image(Cell,TEXT("Icon"),bCurrent?nullptr:Entry.Icon.Get());
			}
		const FString Tip=Entry.Description.IsEmpty()?Entry.Name.ToString():Entry.Name.ToString()+TEXT("\n")+Entry.Description.ToString();
		UARRunTooltip::Attach(Row,Style,FText::FromString(Tip),CompactTooltip);
		LegendRows.Add(Row);
	}
}

void UARRunMapScreen::ClampPan()
{
	using namespace ARRunMapPrivate;
	if (View.Nodes.IsEmpty()) { Pan=FVector2D::ZeroVector; return; }
	// At least one room cell stays fully inside the viewport (2026-11-25 user decision: the map never
	// disappears). Pull the room needing the smallest correction back inside; others may leave the view.
	const FVector2D Inner=(ViewportSize()*.5f-FVector2D(NodeSize*Zoom*.5f)).ComponentMax(FVector2D::ZeroVector);
	FVector2D Best=FVector2D::ZeroVector; double BestSize=TNumericLimits<double>::Max();
	for (const auto& N:View.Nodes)
	{
		const FVector2D At=Pan+Offset(N.Coordinate);
		const FVector2D Fix(FMath::Clamp(At.X,-Inner.X,Inner.X)-At.X,FMath::Clamp(At.Y,-Inner.Y,Inner.Y)-At.Y);
		if (Fix.SizeSquared()<BestSize) { BestSize=Fix.SizeSquared(); Best=Fix; }
	}
	Pan+=Best;
}

void UARRunMapScreen::Layout()
{
	using namespace ARRunMapPrivate;
	const FVector2D Center=ViewportSize()*.5f+Pan;
	auto At=[&](FIntPoint C){ return Center+Offset(C); };
	for (int32 I=0;I<EdgeCells.Num() && I<View.Edges.Num();++I)
	{
		auto* V=EdgeCells[I].Get(); if (!V) continue;
		const FVector2D A=At(View.Edges[I].A),B=At(View.Edges[I].B),D=B-A;
		Place(V,(A+B)*.5f-FVector2D(D.Size()*.5f,1.f),{D.Size(),2.f});
		V->SetRenderTransformPivot({.5f,.5f}); V->SetRenderTransformAngle(FMath::RadiansToDegrees(FMath::Atan2(D.Y,D.X)));
	}
	for (const auto& Pair:RoomCells)
	{
		auto* V=Pair.Value.Get(); if (!V) continue;
		Place(V,At(Pair.Key)-FVector2D(NodeSize*.5f),{NodeSize,NodeSize});
		V->SetRenderScale(FVector2D(Zoom)); // same WBP_MapRoom art, whole-number scale
	}
}

bool UARRunMapScreen::PointerInViewport(const FPointerEvent& Event,FVector2D& Local) const
{
	const auto* Viewport=ARRunDesigner::Find(const_cast<UARRunMapScreen*>(this),TEXT("MapViewport")); if (!Viewport) return false;
	const FGeometry& G=Viewport->GetCachedGeometry();
	const FVector2D P=G.AbsoluteToLocal(Event.GetScreenSpacePosition()),Size=G.GetLocalSize();
	Local=P-Size*.5f;
	return P.X>=0 && P.Y>=0 && P.X<=Size.X && P.Y<=Size.Y;
}

TOptional<FIntPoint> UARRunMapScreen::RoomAt(FVector2D Local) const
{
	const float HalfSize = ARRunMapPrivate::NodeSize * Zoom * .5f;
	for (const auto& Node : View.Nodes)
	{
		if (!RoomCells.Contains(Node.Coordinate)) continue;
		const FVector2D Delta = Local - Pan - Offset(Node.Coordinate);
		if (FMath::Abs(Delta.X) <= HalfSize && FMath::Abs(Delta.Y) <= HalfSize) return Node.Coordinate;
	}
	return {};
}

FReply UARRunMapScreen::NativeOnMouseButtonDown(const FGeometry& Geometry,const FPointerEvent& Event)
{
	FVector2D Local=FVector2D::ZeroVector;
	if (Event.GetEffectingButton()!=EKeys::LeftMouseButton || !PointerInViewport(Event,Local)) return Super::NativeOnMouseButtonDown(Geometry,Event);
	bPressed=true; bDragging=false; PressAt=LastAt=Local;
	PressedRoom=RoomAt(Local);
	return FReply::Handled().CaptureMouse(TakeWidget());
}

FReply UARRunMapScreen::NativeOnMouseMove(const FGeometry& Geometry,const FPointerEvent& Event)
{
	if (!bPressed) return Super::NativeOnMouseMove(Geometry,Event);
	FVector2D Local=LastAt; PointerInViewport(Event,Local);
	if (!bDragging && FVector2D::Distance(Local,PressAt)>ARRunMapPrivate::DragThreshold) bDragging=true;
	if (bDragging) { Pan+=Local-LastAt; ClampPan(); Layout(); }
	LastAt=Local;
	return FReply::Handled();
}

FReply UARRunMapScreen::NativeOnMouseButtonUp(const FGeometry& Geometry,const FPointerEvent& Event)
{
	if (!bPressed || Event.GetEffectingButton()!=EKeys::LeftMouseButton) return Super::NativeOnMouseButtonUp(Geometry,Event);
	FVector2D Local;
	const TOptional<FIntPoint> ReleasedRoom = !bDragging && PressedRoom.IsSet() && PointerInViewport(Event,Local)
		&& FVector2D::Distance(Local,PressAt)<=ARRunMapPrivate::DragThreshold ? RoomAt(Local) : TOptional<FIntPoint>{};
	const bool bRoomClicked = ReleasedRoom.IsSet() && ReleasedRoom == PressedRoom;
	bPressed=bDragging=false;
	PressedRoom.Reset();
	if (bRoomClicked)
	{
		// Travel closes this widget. Copy the context before calling into the screen owner.
		const FARMapContext From = MapContext;
		if (auto* UI = Connection.Get()) UI->TravelFromMap(From,ReleasedRoom.GetValue());
	}
	return FReply::Handled().ReleaseMouseCapture();
}

void UARRunMapScreen::NativeOnMouseCaptureLost(const FCaptureLostEvent& Event)
{
	bPressed=bDragging=false;
	PressedRoom.Reset();
	Super::NativeOnMouseCaptureLost(Event);
}

FReply UARRunMapScreen::NativeOnMouseWheel(const FGeometry& Geometry,const FPointerEvent& Event)
{
	FVector2D Local=FVector2D::ZeroVector;
	if (!PointerInViewport(Event,Local) || FMath::IsNearlyZero(Event.GetWheelDelta())) return Super::NativeOnMouseWheel(Geometry,Event);
	PressedRoom.Reset();
	const int32 Next=FMath::Clamp(Zoom+(Event.GetWheelDelta()>0?1:-1),MinZoom,MaxZoom);
	if (Next!=Zoom)
	{
		// Keep the map point under the cursor fixed while the whole-number zoom changes.
		Pan=Local-(Local-Pan)*(static_cast<float>(Next)/Zoom);
		Zoom=Next; ClampPan(); Layout();
	}
	return FReply::Handled();
}

// ---- Root screen page ("map") ----
UARRunMapScreen* UARRunUIWidget::GetMapScreen() const { return bMap?Cast<UARRunMapScreen>(DesignerPage):nullptr; }

void UARRunUIWidget::RefreshDesignerMap()
{
	auto* Host=Cast<UPanelWidget>(GetWidgetFromName(TEXT("DesignerPageHost"))); if (!Host || !Connection) return;
	if (DesignerPageKey==TEXT("map") && IsValid(DesignerPage) && DesignerPage->GetParent()==Host)
	{
		if (auto* Page=Cast<UARRunMapScreen>(DesignerPage)) Page->Rebuild();
		return;
	}
	Bindings.Reset(); Host->ClearChildren(); DesignerPageKey=TEXT("map");
	DesignerPage=DesignerPart(TEXT("map.screen"),Host);
	auto* Page=Cast<UARRunMapScreen>(DesignerPage);
	if (!Page) { UE_LOG(LogTemp,Error,TEXT("전체 지도: map.screen 부품이 런 전체 지도 화면(ARRunMapScreen) 자식이 아닙니다.")); CloseByUser(); return; }
	DesignerBind(Page,TEXT("MapKeyHint"),EARRunUIAction::Close); DesignerBind(Page,TEXT("CloseKeyHint"),EARRunUIAction::Close);
	// Background dim is the root ScreenShade, the same as inventory/NPC screens (2026-11-25 user decision).
	// The page's own MapShade layer is transparent by default and only adds extra darkness if a designer raises it.
	Page->Configure(Connection,Style);
	Page->PresentationUpdated();
}

UUserWidget* UARRunMapScreen::GetRoomWidget(FIntPoint Coordinate) const { const auto* V=RoomCells.Find(Coordinate); return V?V->Get():nullptr; }
TArray<FIntPoint> UARRunMapScreen::GetRoomCoordinates() const { TArray<FIntPoint> Out; RoomCells.GetKeys(Out); return Out; }
TArray<UUserWidget*> UARRunMapScreen::GetLegendRows() const { TArray<UUserWidget*> Out; for (UUserWidget* R:LegendRows) Out.Add(R); return Out; }
