#include "Map/ARMapRoomHostComponent.h"
#include "ARMapLegacyBridge.h"
#include "ARMapStateSnapshot.h"
#include "UObject/StrongObjectPtr.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapLayoutGenerator.h"
#include "Map/ARMapEncounterComponent.h"
#include "Components/SceneComponent.h"
#include "GameFramework/Pawn.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

namespace
{
void EachActor(AActor* Root,TFunctionRef<void(AActor*)> Function)
{
	if (!IsValid(Root)) return;
	Function(Root); TArray<AActor*> Children; Root->GetAllChildActors(Children,true);
	for (AActor* Child : Children) if (IsValid(Child)) Function(Child);
}
}

bool UARMapRoomHostComponent::Prepare(UARMapRuntimeComponent* Runtime,UARMapRoomDefinition* Definition,
	const FARMapContext& Context,int32 Mask,const FARMapRoomRecord& Record,FARMapFailure& Failure)
{
	Manager = Runtime; RoomDefinition = Definition; RoomContext = Context;
	auto Fail = [&](const TCHAR* Message) { Failure = FARMapFailure::Make(TEXT("RoomPreparationFailed"),Message,Definition->VariantId); return false; };
	if (!ARMapLegacy::Object(GetOwner(),TEXT("StageExitManager"),Runtime->GetOwner())) return Fail(TEXT("기존 방의 관리자 연결을 찾을 수 없습니다."));
	ARMapLegacy::FCall Generate(GetOwner(),TEXT("GenerateRoomTiles"));
	if (!Generate.Value(TEXT("Room Coord"),Context.RoomKey.Coord) || !Generate.Byte(TEXT("Room Type"),uint8(Definition->RoomKind)) || !Generate.Invoke()) return Fail(TEXT("기존 타일 생성 함수의 계약이 다릅니다."));
	SetRoomActive(false); SetDoors(Mask);
	ARMapLegacy::Bool(GetOwner(),TEXT("EncounterActive"),false);
	ARMapLegacy::Bool(GetOwner(),TEXT("EnemySpawnInProgress"),false);
	ARMapLegacy::Bool(GetOwner(),TEXT("EncounterCleared"),Record.bCleared);
	// All named placements exist independently of combat or wave selection.
	if (!Definition->LayoutClass.IsNull())
	{
		UClass* Class = Definition->LayoutClass.LoadSynchronous();
		if (!Class) return Fail(TEXT("내부 배치 BP를 불러올 수 없습니다."));
		FActorSpawnParameters Params; Params.Owner = GetOwner(); Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Layout = GetWorld()->SpawnActor<AActor>(Class,GetOwner()->GetActorTransform(),Params);
		if (!Layout) return Fail(TEXT("내부 배치 BP 생성에 실패했습니다."));
		Layout->AttachToActor(GetOwner(),FAttachmentTransformRules::KeepWorldTransform);
		TArray<UARMapSpawnPointComponent*> Points; Layout->GetComponents(Points);
		for (const auto* Point : Points)
		{
			if (Point->MarkerId.IsNone() || Markers.Contains(Point->MarkerId)) return Fail(TEXT("배치 BP의 소환점 ID가 비어 있거나 중복됐습니다."));
			Markers.Add(Point->MarkerId,Point->GetComponentTransform()); MarkerRules.Add(Point->MarkerId,Point->RuleId);
		}
		TArray<UARMapPlacementComponent*> Placements; Layout->GetComponents(Placements);
		TSet<FName> PlacementIds;
		for (const auto* Placement : Placements)
		{
			if (Placement->PlacementId.IsNone() || PlacementIds.Contains(Placement->PlacementId)) return Fail(TEXT("배치 ID가 비어 있거나 중복됐습니다."));
			PlacementIds.Add(Placement->PlacementId);
			const auto* Saved = Record.Actors.FindByPredicate([&](const auto& S) { return S.LogicalId == Placement->PlacementId; });
			if (Saved && (Saved->bRemoved || (Saved->State && Saved->State->bConsumed))) continue;
			UClass* ActorClass = Placement->ActorClass.LoadSynchronous();
			if (!ActorClass) return Fail(TEXT("배치 객체 클래스를 불러올 수 없습니다."));
			AActor* Actor = GetWorld()->SpawnActor<AActor>(ActorClass,Saved ? Saved->Transform : Placement->GetComponentTransform(),Params);
			if (!Actor) return Fail(TEXT("상시 배치 객체 생성에 실패했습니다."));
			if (!RegisterActor(Actor,Placement->PlacementId,Placement->Role,Placement->bPersistentState,Failure)) { Actor->Destroy(); return false; }
			if (Saved && !RestoreActor(Actor,*Saved,Failure)) return false;
		}
	}
	if (Record.bRewardSelected && !SpawnClearReward(Record,Failure)) return false;
	SetRoomActive(false); return true;
}

bool UARMapRoomHostComponent::RegisterActor(AActor* Actor,FName Id,EARMapActorRole Role,bool bSave,FARMapFailure& Failure)
{
	if (!IsValid(Actor) || Actor == UGameplayStatics::GetPlayerPawn(this,0) || Actor->ActorHasTag(TEXT("Map.Persistent")) || Id.IsNone())
	{ Failure = FARMapFailure::Make(TEXT("InvalidActor"),TEXT("방 귀속 대상이나 논리 ID가 올바르지 않습니다."),Id); return false; }
	Owned.RemoveAll([&](const auto& Item) { return Item.Id == Id && !Item.Actor.IsValid() && Item.Role == EARMapActorRole::Combat; });
	for (const auto& Item : Owned) if (Item.Id == Id || Item.Actor == Actor)
	{
		if (Item.Id == Id && Item.Actor == Actor) return true;
		Failure = FARMapFailure::Make(TEXT("DuplicateActor"),TEXT("방 안의 논리 ID 또는 액터 등록이 중복됐습니다."),Id); return false;
	}
	if (bSave && !Actor->Implements<UARMapActorContract>())
	{ Failure = FARMapFailure::Make(TEXT("MissingStateContract"),TEXT("보존 객체에 맵 객체 계약 인터페이스가 필요합니다."),Id); return false; }
	FARMapOwnedActor Item; Item.Actor = Actor; Item.Id = Id; Item.Role = Role; Item.bSave = bSave; Owned.Add(Item);
	auto* Component = Actor->FindComponentByClass<UARMapActorContextComponent>();
	if (!Component) { Component = NewObject<UARMapActorContextComponent>(Actor); Actor->AddInstanceComponent(Component); Component->RegisterComponent(); }
	Component->Context = RoomContext; Component->LogicalId = Id;
	Component->Encounter = GetOwner()->FindComponentByClass<UARMapEncounterComponent>();
	return true;
}

bool UARMapRoomHostComponent::RestoreActor(AActor* Actor,const FARMapSavedActor& Saved,FARMapFailure& Failure)
{
	if (!Saved.State) return true;
	if (!ARMapState::Validate(Saved.State)) { Failure = FARMapFailure::Make(TEXT("InvalidState"),TEXT("보존 상태에 월드 객체 참조가 포함돼 있습니다."),Saved.LogicalId); return false; }
	TStrongObjectPtr<UARMapActorState> Copy(DuplicateObject<UARMapActorState>(Saved.State,Manager));
	if (!Actor->Implements<UARMapActorContract>() || !IARMapActorContract::Execute_RestoreMapActorState(Actor,Copy.Get()))
	{ Failure = FARMapFailure::Make(TEXT("RestoreFailed"),TEXT("방 객체 상태 복원에 실패했습니다."),Saved.LogicalId); return false; }
	return true;
}

bool UARMapRoomHostComponent::Capture(TArray<FARMapSavedActor>& States,FARMapFailure& Failure) const
{
	States.Empty();
	for (const auto& Entry : Owned) if (Entry.bSave)
	{
		FARMapSavedActor Saved; Saved.LogicalId = Entry.Id;
		AActor* Actor = Entry.Actor.Get(); Saved.bRemoved = !IsValid(Actor);
		if (Actor)
		{
			Saved.Transform = Actor->GetActorTransform(); UARMapActorState* State = nullptr;
			if (!IARMapActorContract::Execute_CaptureMapActorState(Actor,Manager,State) || !ARMapState::Validate(State))
			{ Failure = FARMapFailure::Make(TEXT("CaptureFailed"),TEXT("방 객체 상태 기록에 실패했습니다."),Entry.Id); return false; }
			Saved.State = DuplicateObject<UARMapActorState>(State,Manager);
		}
		States.Add(Saved);
	}
	return true;
}

void UARMapRoomHostComponent::SetRoomActive(bool bActive)
{
	auto Apply = [&](AActor* Actor)
	{
		Actor->SetActorHiddenInGame(!bActive); Actor->SetActorEnableCollision(bActive); Actor->SetActorTickEnabled(bActive);
		if (Actor->Implements<UARMapActorContract>()) IARMapActorContract::Execute_SetMapActorActive(Actor,bActive);
	};
	EachActor(GetOwner(),Apply); EachActor(Layout,Apply);
	for (const auto& E : Owned) EachActor(E.Actor.Get(),Apply);
}
void UARMapRoomHostComponent::ActivateTerrainOnly()
{
	GetOwner()->SetActorHiddenInGame(false);
	GetOwner()->SetActorEnableCollision(true);
	GetOwner()->SetActorTickEnabled(false);
}

void UARMapRoomHostComponent::CombatCleanup()
{
	for (const auto& Entry : Owned) if (Entry.Role == EARMapActorRole::Combat || Entry.Role == EARMapActorRole::Transient)
		if (AActor* Actor = Entry.Actor.Get())
		{
			if (Actor->Implements<UARMapActorContract>()) IARMapActorContract::Execute_BeginMapCleanup(Actor,TEXT("CombatEnded"));
			Actor->Destroy();
		}
}
void UARMapRoomHostComponent::Cleanup(FName Reason)
{
	for (const auto& Entry : Owned) if (AActor* Actor = Entry.Actor.Get())
	{
		if (Actor->Implements<UARMapActorContract>()) IARMapActorContract::Execute_BeginMapCleanup(Actor,Reason);
		Actor->Destroy();
	}
	Owned.Empty(); if (IsValid(Layout)) Layout->Destroy(); Layout = nullptr;
}
bool UARMapRoomHostComponent::EntryLocation(uint8 Direction,FVector& Location) const
{
	ARMapLegacy::FCall Call(GetOwner(),TEXT("GetSpawnLocationByDirection"));
	return Call.Byte(TEXT("Direction"),Direction) && Call.Invoke() && Call.Read(TEXT("SpawnLocation"),Location);
}
void UARMapRoomHostComponent::SetDoors(int32 Mask)
{
	for (uint8 Direction = 0; Direction < 4; ++Direction)
	{
		ARMapLegacy::FCall Call(GetOwner(),TEXT("SetDoorEnabled"));
		Call.Byte(TEXT("Direction"),Direction); Call.Value(TEXT("bEnabled"),(Mask & (1 << Direction)) != 0); Call.Invoke();
	}
}
void UARMapRoomHostComponent::SetLocked(bool bLocked)
{
	ARMapLegacy::FCall Call(GetOwner(),TEXT("SetCombatLocked")); Call.Value(TEXT("Locked"),bLocked); Call.Invoke();
}
bool UARMapRoomHostComponent::GetMarker(FName Id,FTransform& Transform) const
{
	const auto* Found = Markers.Find(Id); if (!Found) return false; Transform = *Found; return true;
}
TArray<FName> UARMapRoomHostComponent::FindMarkers(FName Rule) const
{
	TArray<FName> Result; for (const auto& P : MarkerRules) if (P.Value == Rule) Result.Add(P.Key);
	Result.Sort(FNameLexicalLess()); return Result;
}
bool UARMapRoomHostComponent::SpawnClearReward(const FARMapRoomRecord& Record,FARMapFailure& Failure)
{
	if (!Record.bRewardSelected || Owned.ContainsByPredicate([](const auto& E) { return E.Id == TEXT("ClearReward"); })) return true;
	const auto* Saved = Record.Actors.FindByPredicate([](const auto& S) { return S.LogicalId == TEXT("ClearReward"); });
	if (Saved && (Saved->bRemoved || (Saved->State && Saved->State->bConsumed))) return true;
	UClass* Class = RoomDefinition->ClearReward.ActorClass.LoadSynchronous(); FTransform Transform;
	if (Saved) Transform = Saved->Transform;
	else if (!GetMarker(RoomDefinition->ClearReward.MarkerId,Transform)) Transform = GetOwner()->GetActorTransform();
	FActorSpawnParameters Params; Params.Owner = GetOwner(); Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButDontSpawnIfColliding;
	AActor* Actor = Class ? GetWorld()->SpawnActor<AActor>(Class,Transform,Params) : nullptr;
	if (!Actor || !Actor->Implements<UARMapActorContract>())
	{ if (Actor) Actor->Destroy(); Failure = FARMapFailure::Make(TEXT("RewardPreparationFailed"),TEXT("보상 객체 생성 또는 보존 계약이 올바르지 않습니다.")); return false; }
	if (!RegisterActor(Actor,TEXT("ClearReward"),EARMapActorRole::Reward,true,Failure)) { Actor->Destroy(); return false; }
	TStrongObjectPtr<UARMapActorState> Copy(Saved && Saved->State ? DuplicateObject<UARMapActorState>(Saved->State,Manager) : nullptr);
	if (!IARMapActorContract::Execute_PrepareMapReward(Actor,TEXT("ClearReward"),RoomDefinition->ClearReward.Config,Copy.Get()) || (Saved && !RestoreActor(Actor,*Saved,Failure)))
	{ Actor->Destroy(); Failure = FARMapFailure::Make(TEXT("RewardPreparationFailed"),TEXT("보상 객체가 준비·복원을 거절했습니다.")); return false; }
	return true;
}
