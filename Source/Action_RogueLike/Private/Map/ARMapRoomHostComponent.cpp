#include "Map/ARMapRoomHostComponent.h"
#include "ARMapLegacyBridge.h"
#include "ARMapStateSnapshot.h"
#include "ARMapPlacement.h"
#include "UObject/StrongObjectPtr.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapLayoutGenerator.h"
#include "Map/ARMapTemplateTiles.h"
#include "Map/MapFacilityPresentation.h"
#include "Map/ARMapEncounterComponent.h"
#include "Map/ARMapRoomArt.h"
#include "Foundation/Characters/ARBaseEnemy.h"
#include "Components/SceneComponent.h"
#include "Components/ChildActorComponent.h"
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
	TGuardValue<bool> PreparingGuard(bPreparing,true);
	TSet<FName> PlacementIds;
	auto Fail = [&](const TCHAR* Message) { Failure = FARMapFailure::Make(TEXT("RoomPreparationFailed"),Message,Definition->VariantId); return false; };
	if (!ARMapLegacy::Object(GetOwner(),TEXT("StageExitManager"),Runtime->GetOwner())) return Fail(TEXT("기존 방의 관리자 연결을 찾을 수 없습니다."));
	if (!UARMapTemplateTiles::EnsureRoomTileSource(GetOwner(),Definition,Failure)) return false;
	ARMapLegacy::FCall Generate(GetOwner(),TEXT("GenerateRoomTiles"));
	if (!Generate.Value(TEXT("Room Coord"),Context.RoomKey.Coord) || !Generate.Byte(TEXT("Room Type"),uint8(Definition->RoomKind)) || !Generate.Invoke()) return Fail(TEXT("기존 타일 생성 함수의 계약이 다릅니다."));
	if (!UARMapTemplateTiles::ApplyRoomTiles(GetOwner(),Definition,Failure)) return false;
	if (!Definition->RoomArt.IsNull())
	{
		UARMapRoomArt* ArtData = Definition->RoomArt.LoadSynchronous();
		if (!ArtData) return Fail(TEXT("방 그림 자료를 불러올 수 없습니다."));
		Art = NewObject<UARMapRoomArtComponent>(GetOwner(),MakeUniqueObjectName(GetOwner(),UARMapRoomArtComponent::StaticClass(),TEXT("MapRoomArt")));
		GetOwner()->AddInstanceComponent(Art); Art->RegisterComponent();
		if (!Art->Setup(ArtData,Failure)) return false;
	}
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
		for (const auto* Placement : Placements)
		{
			if (Placement->PlacementId.IsNone() || PlacementIds.Contains(Placement->PlacementId)) return Fail(TEXT("배치 ID가 비어 있거나 중복됐습니다."));
			PlacementIds.Add(Placement->PlacementId);
			const auto* Saved = Record.Actors.FindByPredicate([&](const auto& S) { return S.LogicalId == Placement->PlacementId; });
			if (Saved && (Saved->bRemoved || (Saved->State && Saved->State->bConsumed))) continue;
			UClass* ActorClass = Placement->ActorClass.LoadSynchronous();
			if (!ActorClass) return Fail(TEXT("배치 객체 클래스를 불러올 수 없습니다."));
			if (Placement->Role == EARMapActorRole::Combat || ActorClass->IsChildOf(AARBaseEnemy::StaticClass())) return Fail(TEXT("적은 객체 배치 대신 소환점과 소환 규칙을 사용하세요."));
			const FTransform Transform = Saved ? Saved->Transform : Placement->GetComponentTransform();
			AActor* Actor = GetWorld()->SpawnActorDeferred<AActor>(ActorClass,Transform,GetOwner(),nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			if (!Actor) return Fail(TEXT("상시 배치 객체 생성에 실패했습니다."));
			if (!RegisterActor(Actor,Placement->PlacementId,Placement->Role,Placement->bPersistentState,Failure)) { Actor->Destroy(); return false; }
			UGameplayStatics::FinishSpawningActor(Actor,Transform);
			if (!IsValid(Actor)) return Fail(TEXT("상시 배치 객체가 초기화 중 제거됐습니다."));
			if (Saved && !RestoreActor(Actor,*Saved,Failure)) return false;
		}
	}
	TArray<FARMapSpawnRule> Rules;
	if (!Definition->CollectRules(Rules,Failure)) return false;
	for (const auto& Rule : Rules) if (Definition->bUseCombat && Rule.RequestedCount > 0 && Rule.SpawnChance > 0)
	{
		const auto Ids = Rule.MarkerIds.IsEmpty() ? FindMarkers(Rule.RuleId) : Rule.MarkerIds;
		// A pattern used only by a summoner may have no fixed marker; initial wave rules may not.
		const bool Initial = Definition->Waves.ContainsByPredicate([&](const auto& W) { return W.SpawnRuleIds.Contains(Rule.RuleId); });
		if (Initial && (Ids.IsEmpty() || Ids.ContainsByPredicate([&](FName Id) { return !Markers.Contains(Id); })))
		{ Failure = FARMapFailure::Make(TEXT("MissingMarker"),TEXT("초기 웨이브 소환점이 배치 BP에 없습니다."),Rule.RuleId); return false; }
		for (const auto& Candidate : Rule.Candidates) if (Candidate.Weight > 0 && !Candidate.EnemyClass.LoadSynchronous()) return Fail(TEXT("소환할 적 클래스를 불러올 수 없습니다."));
	}
	// Existing template child NPCs receive the same per-room state contract as layout placements.
	bool FacilitiesValid=true;
	EachActor(GetOwner(),[&](AActor* Actor)
	{
		auto* NPC=Cast<AMapFacilityNPC>(Actor); if (!NPC || !FacilitiesValid) return;
		if (const auto* C=NPC->FindComponentByClass<UARMapActorContextComponent>(); C && !C->LogicalId.IsNone()) return;
		FString Path;
		for (AActor* Child=NPC;Child && Child!=GetOwner();Child=Child->GetParentActor())
		{
			const auto* Parent=Child->GetParentComponent(); if (!Parent) break;
			Path=Parent->GetName()+(Path.IsEmpty()?FString():TEXT("/")+Path);
		}
		const FName Id(*(TEXT("TemplateFacility/")+(Path.IsEmpty()?NPC->GetName():Path))); PlacementIds.Add(Id);
		if (!RegisterActor(NPC,Id,EARMapActorRole::NPC,true,Failure)) { FacilitiesValid=false; return; }
		if (const auto* Saved=Record.Actors.FindByPredicate([&](const auto& S){return S.LogicalId==Id;}))
			FacilitiesValid=RestoreActor(NPC,*Saved,Failure);
	});
	if (!FacilitiesValid) return false;
	for (const auto& Saved : Record.Actors)
	{
		if (PlacementIds.Contains(Saved.LogicalId) || Saved.Role == EARMapActorRole::Reward || Saved.bRemoved || (Saved.State && Saved.State->bConsumed)) continue;
		UClass* Class = Saved.ActorClass.LoadSynchronous();
		if (!Class) return Fail(TEXT("동적 보존 객체의 클래스를 불러올 수 없습니다."));
		AActor* Actor = GetWorld()->SpawnActorDeferred<AActor>(Class,Saved.Transform,GetOwner(),nullptr,ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (!Actor) return Fail(TEXT("동적 보존 객체 재생성에 실패했습니다."));
		if (!RegisterActor(Actor,Saved.LogicalId,Saved.Role,true,Failure)) { Actor->Destroy(); return false; }
		UGameplayStatics::FinishSpawningActor(Actor,Saved.Transform);
		if (!IsValid(Actor) || !RestoreActor(Actor,Saved,Failure)) return false;
	}
	if (Record.bRewardSelected && !SpawnClearReward(Record,Failure)) return false;
	for (const auto& Reward : Record.KillRewards) if (!SpawnManagedReward(Reward,Record,Failure)) return false;
	SetRoomActive(false); return true;
}

bool UARMapRoomHostComponent::RegisterActor(AActor* Actor,FName Id,EARMapActorRole Role,bool bSave,FARMapFailure& Failure)
{
	if (bCleaning || bCapturing) { Failure = FARMapFailure::Make(TEXT("ActorLifecycleBusy"),TEXT("정리·기록 콜백 중에는 방 객체 등록을 변경할 수 없습니다."),Id); return false; }
	if (!Manager || (!bPreparing && !Manager->IsCurrent(RoomContext))) { Failure = FARMapFailure::Make(TEXT("StaleContext"),TEXT("종료된 방에는 객체를 등록할 수 없습니다."),Id); return false; }
	if (Role == EARMapActorRole::Combat && bSave) { Failure = FARMapFailure::Make(TEXT("CombatStateDenied"),TEXT("적의 HP·전투 상태는 배치 상태로 보존하지 않습니다."),Id); return false; }
	if (!IsValid(Actor) || Actor == UGameplayStatics::GetPlayerPawn(this,0) || Actor->ActorHasTag(TEXT("Map.Persistent")) || Id.IsNone())
	{ Failure = FARMapFailure::Make(TEXT("InvalidActor"),TEXT("방 귀속 대상이나 논리 ID가 올바르지 않습니다."),Id); return false; }
	Owned.RemoveAll([&](const auto& Item) { return Item.Id == Id && !Item.Actor.IsValid() && Item.Role == EARMapActorRole::Combat; });
	for (const auto& Item : Owned) if (Item.Id == Id || Item.Actor == Actor)
	{
		if (Item.Id == Id && Item.Actor == Actor && Item.Role == Role && Item.bSave == bSave) return true;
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
bool UARMapRoomHostComponent::UnregisterActor(AActor* Actor,FName Id,AActor* NewOwner,FARMapFailure& F)
{
	if (bCleaning || bCapturing) { F = FARMapFailure::Make(TEXT("ActorLifecycleBusy"),TEXT("정리·기록 콜백 중에는 이관할 수 없습니다."),Id); return false; }
	const int32 Index = Owned.IndexOfByPredicate([&](const auto& E) { return E.Id == Id && E.Actor == Actor; });
	if (Index == INDEX_NONE || !IsValid(Actor) || NewOwner == GetOwner())
	{ F = FARMapFailure::Make(TEXT("InvalidRegistration"),TEXT("해제할 객체와 원래 등록을 확인하세요."),Id); return false; }
	if (Owned[Index].Role == EARMapActorRole::Combat)
	{ F = FARMapFailure::Make(TEXT("CombatUnregisterDenied"),TEXT("생존 적은 이관 노드로 전투 집계에서 제거할 수 없습니다."),Id); return false; }
	Owned.RemoveAt(Index); Actor->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform); Actor->SetOwner(NewOwner);
	if (auto* Context = Actor->FindComponentByClass<UARMapActorContextComponent>()) { Context->Context = {}; Context->Encounter.Reset(); Context->LogicalId = NAME_None; }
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
	if (bCapturing || bCleaning) { Failure = FARMapFailure::Make(TEXT("CaptureInProgress"),TEXT("객체 기록 중 다시 기록하거나 정리할 수 없습니다.")); return false; }
	TGuardValue<bool> CaptureGuard(bCapturing,true);
	States.Empty();
	const auto Snapshot = Owned;
	for (const auto& Entry : Snapshot) if (Entry.bSave)
	{
		FARMapSavedActor Saved; Saved.LogicalId = Entry.Id; Saved.Role = Entry.Role;
		AActor* Actor = Entry.Actor.Get(); Saved.bRemoved = !IsValid(Actor);
		if (Actor)
		{
			Saved.ActorClass = Actor->GetClass();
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
	if (Art) Art->SetRoomActive(bActive);
}
void UARMapRoomHostComponent::ActivateTerrainOnly()
{
	GetOwner()->SetActorHiddenInGame(false);
	GetOwner()->SetActorEnableCollision(true);
	GetOwner()->SetActorTickEnabled(false);
	if (Art) Art->SetRoomActive(true);
}

void UARMapRoomHostComponent::CombatCleanup()
{
	if (bCleaning) return;
	TGuardValue<bool> CleaningGuard(bCleaning,true);
	const auto Snapshot = Owned;
	for (const auto& Entry : Snapshot) if (Entry.Role == EARMapActorRole::Combat || Entry.Role == EARMapActorRole::Transient)
		if (AActor* Actor = Entry.Actor.Get())
		{
			if (Actor->Implements<UARMapActorContract>()) IARMapActorContract::Execute_BeginMapCleanup(Actor,TEXT("CombatEnded"));
			Actor->Destroy();
		}
}
void UARMapRoomHostComponent::Cleanup(FName Reason)
{
	if (bCleaning) return;
	TGuardValue<bool> CleaningGuard(bCleaning,true);
	const auto Snapshot = Owned;
	for (const auto& Entry : Snapshot) if (AActor* Actor = Entry.Actor.Get())
	{
		if (Actor->Implements<UARMapActorContract>()) IARMapActorContract::Execute_BeginMapCleanup(Actor,Reason);
		Actor->Destroy();
	}
	Owned.Empty(); if (IsValid(Layout)) Layout->Destroy(); Layout = nullptr;
	if (Art) Art->DestroyBodies();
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
	// Copy first: reward callbacks may touch the definition's owner arrays.
	TArray<FARMapRewardDefinition> All = {RoomDefinition->ClearReward};
	All.Append(RoomDefinition->ExtraClearRewards);
	bool bOk = true;
	for (int32 I=0; I<All.Num(); ++I)
	{
		FARMapSavedReward Reward; Reward.Key = I == 0 ? FName(TEXT("ClearReward")) : FName(*FString::Printf(TEXT("ClearReward/%d"),I));
		Reward.Definition = All[I]; Reward.bSelected = Record.bRewardSelected;
		if (!GetMarker(Reward.Definition.MarkerId,Reward.Transform)) Reward.Transform = GetOwner()->GetActorTransform();
		// 2026-12-12 보물방 장식: 그림 자료가 보상 자리를 정하면 그 그림 px(받침대 윗면)로 옮긴다. 높이는 그대로.
		if (Art && Art->GetArt() && Art->GetArt()->bUseRewardPixel)
		{
			const FIntPoint Px = Art->GetArt()->RewardPixel;
			FVector At = GetOwner()->GetActorTransform().TransformPosition(Art->PixelToLocal(Px.X,Px.Y,0.0));
			At.Z = Reward.Transform.GetLocation().Z;
			Reward.Transform.SetLocation(At);
		}
		Reward.Transform.AddToTranslation(Reward.Definition.LocationOffset);
		FARMapFailure One;
		if (!SpawnManagedReward(Reward,Record,One)) { if (bOk) Failure = One; bOk = false; }
	}
	return bOk;
}
bool UARMapRoomHostComponent::SpawnManagedReward(const FARMapSavedReward& InReward,const FARMapRoomRecord& Record,FARMapFailure& Failure)
{
	// Reward BP callbacks may append records; never retain pointers into those arrays.
	const FARMapSavedReward Reward = InReward;
	if (!Reward.bSelected || Owned.ContainsByPredicate([&](const auto& E) { return E.Id == Reward.Key; })) return true;
	if (AttemptedRewards.Contains(Reward.Key)) { Failure = FARMapFailure::Make(TEXT("RewardSpawnPreviouslyFailed"),TEXT("이 방 인스턴스에서 이미 시도한 보상입니다."),Reward.Key); return false; }
	AttemptedRewards.Add(Reward.Key);
	const auto* Found = Record.Actors.FindByPredicate([&](const auto& S) { return S.LogicalId == Reward.Key; });
	if (Found && (Found->bRemoved || (Found->State && Found->State->bConsumed))) return true;
	FARMapSavedActor SavedValue;
	TStrongObjectPtr<UARMapActorState> SavedRoot;
	if (Found) { SavedValue = *Found; SavedRoot.Reset(Found->State ? DuplicateObject<UARMapActorState>(Found->State,Manager) : nullptr); SavedValue.State = SavedRoot.Get(); }
	const FARMapSavedActor* Saved = Found ? &SavedValue : nullptr;
	UClass* Class = Reward.Definition.ActorClass.LoadSynchronous();
	if (!Class || !Class->ImplementsInterface(UARMapActorContract::StaticClass()))
	{ Failure = FARMapFailure::Make(TEXT("RewardPreparationFailed"),TEXT("보상 객체 클래스에 보존 계약이 필요합니다."),Reward.Key); return false; }
	AActor* Actor = ARMapPlacement::SpawnDeferred(GetWorld(),Class,Saved ? Saved->Transform : Reward.Transform,GetOwner(),Reward.Definition.Safety,Failure);
	if (!Actor) return false;
	if (!RegisterActor(Actor,Reward.Key,EARMapActorRole::Reward,true,Failure)) { Actor->Destroy(); return false; }
	TStrongObjectPtr<UARMapActorState> Copy(Saved && Saved->State ? DuplicateObject<UARMapActorState>(Saved->State,Manager) : nullptr);
	if (!IARMapActorContract::Execute_PrepareMapReward(Actor,Reward.Key,Reward.Definition.Config,Copy.Get()))
	{ Owned.RemoveAll([&](const auto& E) { return E.Id == Reward.Key; }); Actor->Destroy(); Failure = FARMapFailure::Make(TEXT("RewardPreparationFailed"),TEXT("보상 객체가 준비를 거절했습니다."),Reward.Key); return false; }
	UGameplayStatics::FinishSpawningActor(Actor,Actor->GetActorTransform());
	if (!IsValid(Actor) || (Saved && !RestoreActor(Actor,*Saved,Failure)))
	{ Owned.RemoveAll([&](const auto& E) { return E.Id == Reward.Key; }); if (IsValid(Actor)) Actor->Destroy(); return false; }
	if (Manager->IsCurrent(RoomContext)) IARMapActorContract::Execute_SetMapActorActive(Actor,true);
	return true;
}
