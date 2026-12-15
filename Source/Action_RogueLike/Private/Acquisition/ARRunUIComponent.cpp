#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunUIWidget.h"
#include "Acquisition/ARRunHUDWidget.h"
#include "Acquisition/ARRewardSessionComponent.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARRewardAssetCache.h"
#include "Acquisition/ARFacilityServiceComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapRoomHostComponent.h"
#include "TimerManager.h"
#include "EnhancedInputComponent.h"
#include "InputAction.h"

UARRunUIComponent::UARRunUIComponent()
{
	PrimaryComponentTick.bCanEverTick=true; PrimaryComponentTick.bTickEvenWhenPaused=true;
}
AARPlayerCharacter* UARRunUIComponent::Player() const { return Cast<AARPlayerCharacter>(GetOwner()); }
bool UARRunUIComponent::UsesRunHUD(AActor* Actor)
{
	const auto* UI=IsValid(Actor)?Actor->FindComponentByClass<UARRunUIComponent>():nullptr;
	return UI && UI->bEnabled && UI->HUDClass;
}
int32 UARRunUIComponent::GetFloorNumber() const { return IsValid(Map)?Map->GetFloorNumber():0; }
FVector2D UARRunUIComponent::MiniMapScreenOffset(FIntPoint Delta) const
{
	FVector GraphX=FVector::ForwardVector,GraphY=FVector::RightVector;
	if (Map && Map->GetCurrentHost())
	{
		FVector North,South,West,East; const auto* Host=Map->GetCurrentHost();
		if (Host->EntryLocation(0,North) && Host->EntryLocation(1,South) && Host->EntryLocation(2,West) && Host->EntryLocation(3,East))
		{ GraphX=(East-West).GetSafeNormal(); GraphY=(North-South).GetSafeNormal(); }
	}
	FRotator Camera(-90,0,0); FVector Location;
	if (Player()) if (auto* PC=Cast<APlayerController>(Player()->GetController())) PC->GetPlayerViewPoint(Location,Camera);
	const FRotationMatrix Basis(Camera); const FVector World=GraphX*Delta.X+GraphY*Delta.Y;
	return {FVector::DotProduct(World,Basis.GetUnitAxis(EAxis::Y)),-FVector::DotProduct(World,Basis.GetUnitAxis(EAxis::Z))};
}
void UARRunUIComponent::BeginPlay()
{
	Super::BeginPlay(); if (!bEnabled || !Player()) { SetComponentTickEnabled(false); return; }
	if (auto* Assets=GetWorld()->GetSubsystem<UARRewardAssetCache>()) Assets->RequestCatalog();
	auto* P=Player(); auto* UI=P->GetUIManagerComponent();
	UI->OnScreenOpenRequested.AddDynamic(this,&UARRunUIComponent::Opened);
	UI->OnScreenCloseRequested.AddDynamic(this,&UARRunUIComponent::Closed);
	UI->OnScreenBackRequested.AddDynamic(this,&UARRunUIComponent::Back);
	P->GetLoadoutComponent()->OnLoadoutChanged.AddDynamic(this,&UARRunUIComponent::LoadoutChanged);
	P->GetStatsComponent()->OnFinalStatChanged.AddDynamic(this,&UARRunUIComponent::StatChanged);
	P->OnPassiveRelicCapacityChanged.AddDynamic(this,&UARRunUIComponent::CapacityChanged);
	if (auto* View=GetWorld()->GetGameViewport()) LastGameCapture=View->GetMouseCaptureMode();
	FindMap();
}
void UARRunUIComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	ForceClose();
	ReleasePixelCursor();
	ReleaseMapInput();
	if (auto* P=Player())
	{
		P->GetUIManagerComponent()->OnScreenOpenRequested.RemoveDynamic(this,&UARRunUIComponent::Opened);
		P->GetUIManagerComponent()->OnScreenCloseRequested.RemoveDynamic(this,&UARRunUIComponent::Closed);
		P->GetUIManagerComponent()->OnScreenBackRequested.RemoveDynamic(this,&UARRunUIComponent::Back);
		P->GetLoadoutComponent()->OnLoadoutChanged.RemoveDynamic(this,&UARRunUIComponent::LoadoutChanged);
		P->GetStatsComponent()->OnFinalStatChanged.RemoveDynamic(this,&UARRunUIComponent::StatChanged);
		P->OnPassiveRelicCapacityChanged.RemoveDynamic(this,&UARRunUIComponent::CapacityChanged);
	}
	if (IsValid(Map)) { Map->OnFloorChanged.RemoveDynamic(this,&UARRunUIComponent::FloorChanged); Map->OnRoomEntered.RemoveDynamic(this,&UARRunUIComponent::RoomChanged); }
	Super::EndPlay(Reason);
}
void UARRunUIComponent::FindMap()
{
	if (Map || !GetWorld()) return;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It) if (auto* Found=It->FindComponentByClass<UARMapRuntimeComponent>())
	{
		Map=Found; Map->OnFloorChanged.AddDynamic(this,&UARRunUIComponent::FloorChanged); Map->OnRoomEntered.AddDynamic(this,&UARRunUIComponent::RoomChanged);
		FloorChanged(Map->GetFloorNumber(),Map->GetCurrentFloor());
		if (Map->GetFloorNumber()>0) RoomChanged(Map->GetContext(),Map->GetRoomDefinitionAt(Map->GetContext().RoomKey.Coord)); break;
	}
}
void UARRunUIComponent::TickComponent(float Delta,ELevelTick Tick,FActorComponentTickFunction* Function)
{
	Super::TickComponent(Delta,Tick,Function);
	if (!bEnabled || !Player()) { ReleasePixelCursor(); return; }
	UpdatePixelCursor();
	UpdateMapInput();
	if (!Map) { MapSearchDelay-=Delta; if (MapSearchDelay<=0) { MapSearchDelay=1; FindMap(); } }
	if (!Player()->GetUIManagerComponent()->IsScreenOpen())
		if (auto* View=GetWorld()->GetGameViewport()) LastGameCapture=View->GetMouseCaptureMode();
	if (bOwnsScreen && Root)
	{
		if (Player()->GetHealthComponent()->IsDead()) { ForceClose(); return; }
		auto* C=Cast<UARRewardSessionComponent>(Player()->GetUIManagerComponent()->GetCurrentContext());
		if (C && (!IsValid(C->GetOwner()) || C->GetOwner()->IsActorBeingDestroyed())) ForceClose();
		const auto* S=Cast<UARFacilityServiceComponent>(Player()->GetUIManagerComponent()->GetCurrentContext());
		if (S && (!IsValid(S->GetOwner()) || S->GetOwner()->IsActorBeingDestroyed())) ForceClose();
	}
}
bool UARRunUIComponent::OpenFacility(UARFacilityServiceComponent* Service,EARFacilityType Kind)
{
	if (!bEnabled || !Player() || !IsValid(Service) || Player()->GetUIManagerComponent()->IsScreenOpen()) return false;
	FText Error; if (!Service->Open(Player(),Kind,Error))
	{ UE_LOG(LogTemp,Warning,TEXT("NPC 화면 준비: %s / %s"),*Error.ToString(),*Service->GetPathName()); return false; }
	if (auto* View=GetWorld()->GetGameViewport()) LastGameCapture=View->GetMouseCaptureMode();
	const bool Open=Player()->GetUIManagerComponent()->OpenScreen(Kind==EARFacilityType::Shop?EARUIScreen::Shop:EARUIScreen::Custom,Service).IsSuccess() && bOwnsScreen;
	if (!Open) Service->Close(); return Open;
}
bool UARRunUIComponent::OpenReward(UARRewardSessionComponent* Chest,int32 Seed)
{
	if (!bEnabled || !Player() || !IsValid(Chest) || Player()->GetUIManagerComponent()->IsScreenOpen()) return false;
	FText Error; if (!Chest->Open(Player(),Seed,Error)) return false;
	if (auto* View=GetWorld()->GetGameViewport()) LastGameCapture=View->GetMouseCaptureMode();
	return Player()->GetUIManagerComponent()->OpenScreen(EARUIScreen::Custom,Chest).IsSuccess() && bOwnsScreen;
}
void UARRunUIComponent::Opened(EARUIScreen Screen,UObject* Value)
{
	if (!bEnabled || !Player() || bOwnsScreen) return;
	const bool bMapScreen=Value && Value==Map;
	if (Screen != EARUIScreen::Inventory && !Cast<UARRewardSessionComponent>(Value) && !Cast<UARFacilityServiceComponent>(Value) && !bMapScreen) return;
	auto* PC=Cast<APlayerController>(Player()->GetController());
	if (!PC || !PC->IsLocalController()) { Player()->GetUIManagerComponent()->CloseCurrentScreen(); return; }
	RestoreCapture=LastGameCapture;
	bWasPaused=UGameplayStatics::IsGamePaused(this); bOwnsPause=false;
	const auto* DesignerRoot=Style && Style->bUseDesignerViews?Style->DesignerParts.Find(TEXT("root")):nullptr;
	Root=CreateWidget<UARRunUIWidget>(PC,DesignerRoot?DesignerRoot->LoadSynchronous():RootClass.Get() ? RootClass.Get() : UARRunUIWidget::StaticClass());
	if (!Root) { Player()->GetUIManagerComponent()->CloseCurrentScreen(); return; }
	bOwnsScreen=true; Root->Style=Style; Root->Configure(this,Value); Root->AddToViewport(60);
	if ((Cast<UARFacilityServiceComponent>(Value) || bMapScreen) && !bWasPaused) { bOwnsPause=true; UGameplayStatics::SetGamePaused(this,true); }
	if (IsValid(Root) && bOwnsScreen) Root->SetKeyboardFocus();
}
void UARRunUIComponent::Closed(EARUIScreen Screen)
{
	if (!bOwnsScreen) return;
	bOwnsScreen=false;
	if (Root) { Root->RemoveFromParent(); Root=nullptr; }
	if (bOwnsPause) { UGameplayStatics::SetGamePaused(this,bWasPaused); bOwnsPause=false; }
	if (RestoreCapture.IsSet() && GetWorld())
	{
		const auto Desired=RestoreCapture.GetValue(); RestoreCapture.Reset();
		const TWeakObjectPtr<AARPlayerCharacter> P=Player();
		GetWorld()->GetTimerManager().SetTimerForNextTick([P,Desired]()
		{
			auto* Owner=P.Get(); if (!Owner || Owner->IsActorBeingDestroyed() || Owner->GetUIManagerComponent()->IsScreenOpen()) return;
			auto* PC=Cast<APlayerController>(Owner->GetController()); auto* World=Owner->GetWorld();
			if (!PC || !PC->IsLocalController() || PC->GetPawn()!=Owner || !World || World->bIsTearingDown) return;
			// Match the existing NPC safeguard: another input owner may have changed capture meanwhile.
			if (auto* View=World->GetGameViewport(); View && View->GetMouseCaptureMode()==EMouseCaptureMode::CapturePermanently) View->SetMouseCaptureMode(Desired);
		});
	}
}
void UARRunUIComponent::Back(EARUIScreen Screen) { if (Root) Root->Back(); }
void UARRunUIComponent::ForceClose() { if (bOwnsScreen && Player()) Player()->GetUIManagerComponent()->CloseCurrentScreen(); }
void UARRunUIComponent::LoadoutChanged(int32 Revision) { if (Root) Root->MarkDirty(); OnRefresh.Broadcast(); }
void UARRunUIComponent::StatChanged(AActor* Actor,EARStatType Stat,float Old,float New) { if (Root) Root->MarkDirty(); OnRefresh.Broadcast(); }
void UARRunUIComponent::CapacityChanged(int32 Maximum) { if (Root) Root->MarkDirty(); }
void UARRunUIComponent::RoomChanged(const FARMapContext& Context,UARMapRoomDefinition* Room)
{
	if (Context.FloorRunId!=DiscoveryFloor) { VisitedRooms.Reset(); DiscoveryFloor=Context.FloorRunId; }
	if (Room && !Context.RoomKey.bCheckpoint) VisitedRooms.Add(Context.RoomKey.Coord,Room);
	ForceClose(); OnRefresh.Broadcast();
}
FARRunMapView UARRunUIComponent::GetMiniMap() const
{
	FARRunMapView Out; if (!IsValid(Map) || Map->GetFloorNumber()<1) return Out;
	const auto Context=Map->GetContext(); if (Context.RoomKey.bCheckpoint) return Out;
	const auto Layout=Map->GetLayout(); TSet<FIntPoint> Visited;
	if (Context.FloorRunId==DiscoveryFloor) for (const auto& Entry:VisitedRooms) Visited.Add(Entry.Key);
	Visited.Add(Context.RoomKey.Coord); TSet<FIntPoint> Visible=Visited;
	for (const auto& Edge:Layout.Edges) { if (Visited.Contains(Edge.A)) Visible.Add(Edge.B); if (Visited.Contains(Edge.B)) Visible.Add(Edge.A); }
	for (const auto& Room:Layout.Rooms) if (Visible.Contains(Room.Coord))
	{
		auto& Node=Out.Nodes.AddDefaulted_GetRef(); Node.Coordinate=Room.Coord; Node.bVisited=Visited.Contains(Room.Coord); Node.bCurrent=Room.Coord==Context.RoomKey.Coord;
		if (Node.bVisited) Node.Definition=Map->GetRoomDefinitionAt(Room.Coord);
	}
	for (const auto& Edge:Layout.Edges) if (Visible.Contains(Edge.A) && Visible.Contains(Edge.B) && (Visited.Contains(Edge.A) || Visited.Contains(Edge.B))) Out.Edges.Add(Edge);
	return Out;
}
void UARRunUIComponent::FloorChanged(int32 Number,UARMapFloorDefinition* Floor)
{
	ForceClose(); OnRefresh.Broadcast();
}
TArray<FGuid> UARRunUIComponent::GetPassiveOrder()
{
	if (!Player()) return {};
	TArray<FGuid> Current;
	for (const auto& Item:Player()->GetLoadoutComponent()->GetLoadoutInventory()) if (Item.Kind==EARLoadoutItemKind::PassiveRelic) Current.Add(Item.InstanceId);
	PassiveOrder.RemoveAll([&](FGuid Id){return !Current.Contains(Id);});
	for (FGuid Id:Current) PassiveOrder.AddUnique(Id);
	return PassiveOrder;
}
bool UARRunUIComponent::ReorderPassive(FGuid Source,FGuid Target)
{
	GetPassiveOrder(); const int32 A=PassiveOrder.Find(Source),B=PassiveOrder.Find(Target);
	if (A==INDEX_NONE || B==INDEX_NONE || A==B) return false;
	PassiveOrder.RemoveAt(A); PassiveOrder.Insert(Source,B); LoadoutChanged(0); return true;
}
bool UARRunUIComponent::CanOpenMap() const
{
	auto* P=Player(); if (!bEnabled || !P || !IsValid(Map) || !Style || !Style->bUseDesignerViews || !Style->DesignerParts.Contains(TEXT("map.screen"))) return false;
	if (P->GetUIManagerComponent()->IsScreenOpen() || P->GetHealthComponent()->IsDead()) return false;
	// Not during a room transition, before the first floor, or in a checkpoint room (no grid map there).
	return Map->GetFloorNumber()>0 && !Map->IsBusy() && !Map->IsTransitionPresenting() && Map->GetCurrentHost() && !Map->GetContext().RoomKey.bCheckpoint;
}
bool UARRunUIComponent::ToggleMap()
{
	auto* P=Player(); if (!P) return false;
	if (bOwnsScreen && Root && Root->IsMapPage()) { ForceClose(); return true; }
	if (!CanOpenMap()) return false;
	if (auto* View=GetWorld()->GetGameViewport()) LastGameCapture=View->GetMouseCaptureMode();
	return P->GetUIManagerComponent()->OpenScreen(EARUIScreen::Custom,Map).IsSuccess() && bOwnsScreen;
}

const UARMapRuntimeComponent* UARRunUIComponent::GetMapRuntime() const { return Map.Get(); }

bool UARRunUIComponent::CanTravelFromMap(const FARMapContext& From,FIntPoint Coordinate) const
{
	const auto* P = Player();
	if (!P || !IsValid(Map) || !bOwnsScreen || !Root || !Root->IsMapPage()
		|| P->GetUIManagerComponent()->GetCurrentContext() != Map
		|| (UGameplayStatics::IsGamePaused(this) && !bOwnsPause)) return false;
	FARMapFailure Failure;
	return Map->CanTravelToVisitedRoom(From,Coordinate,Failure);
}

bool UARRunUIComponent::TravelFromMap(const FARMapContext& From,FIntPoint Coordinate)
{
	if (!CanTravelFromMap(From,Coordinate)) return false;
	const TWeakObjectPtr<UARMapRuntimeComponent> Runtime(Map.Get());
	ForceClose();
	return Runtime.IsValid() && Runtime->RequestVisitedRoom(From,Coordinate).bAccepted;
}

void UARRunUIComponent::HandleMapInput() { ToggleMap(); }
void UARRunUIComponent::UpdateMapInput()
{
	auto* PC=Player()?Cast<APlayerController>(Player()->GetController()):nullptr;
	if (!PC || !PC->IsLocalController() || !MapAction) { ReleaseMapInput(); return; }
	if (MapInput && MapInputController.Get()==PC) return;
	ReleaseMapInput();
	MapInput=NewObject<UEnhancedInputComponent>(GetOwner(),TEXT("ARRunMapInput"),RF_Transient);
	MapInput->bBlockInput=false;
	MapInput->BindAction(MapAction,ETriggerEvent::Started,this,&UARRunUIComponent::HandleMapInput);
	PC->PushInputComponent(MapInput); MapInputController=PC;
}
void UARRunUIComponent::ReleaseMapInput()
{
	if (MapInput) if (auto* PC=MapInputController.Get()) PC->PopInputComponent(MapInput);
	MapInput=nullptr; MapInputController.Reset();
}
