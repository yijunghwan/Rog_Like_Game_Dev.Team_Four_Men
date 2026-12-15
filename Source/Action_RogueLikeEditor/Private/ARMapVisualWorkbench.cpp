#include "ARMapVisualWorkbench.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapLayoutActor.h"
#include "Map/ARMapRoomHostComponent.h"
#include "Map/ARMapTemplateTiles.h"
#include "Foundation/Characters/ARBaseEnemy.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "PaperSpriteComponent.h"
#include "PaperTileMapComponent.h"
#include "PaperTileMap.h"
#include "PaperTileLayer.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Subsystems/AssetEditorSubsystem.h"
#include "Misc/PackageName.h"
#include "Engine/Blueprint.h"
#include "Engine/SimpleConstructionScript.h"
#include "Engine/Selection.h"
#include "Engine/TargetPoint.h"
#include "Engine/World.h"
#include "Editor.h"
#include "FileHelpers.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "ScopedTransaction.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

namespace
{
USCS_Node* FindLocalPlacementNode(const UARMapPlacementComponent& Placement)
{
	if (Placement.CreationMethod != EComponentCreationMethod::SimpleConstructionScript) return nullptr;
	const UBlueprint* BP = Cast<UBlueprint>(Placement.GetOwner()->GetClass()->ClassGeneratedBy);
	return BP && BP->SimpleConstructionScript
		? BP->SimpleConstructionScript->FindSCSNode(Placement.GetFName())
		: nullptr;
}

bool GenerateRoom(AActor* Room, EARMapRoomKind Kind)
{
	UFunction* Function = Room ? Room->FindFunction(TEXT("GenerateRoomTiles")) : nullptr;
	if (!Function) return false;
	FStructOnScope Params(Function);
	FProperty* Coord = Function->FindPropertyByName(TEXT("Room Coord"));
	FProperty* Type = Function->FindPropertyByName(TEXT("Room Type"));
	if (!Coord || Coord->GetSize() != sizeof(FIntPoint) || !Type) return false;
	const FIntPoint Origin(0,0);
	Coord->CopyCompleteValue(Coord->ContainerPtrToValuePtr<void>(Params.GetStructMemory()),&Origin);
	if (auto* Enum = CastField<FEnumProperty>(Type)) Enum->GetUnderlyingProperty()->SetIntPropertyValue(Enum->ContainerPtrToValuePtr<void>(Params.GetStructMemory()),uint64(Kind));
	else if (auto* Numeric = CastField<FNumericProperty>(Type)) Numeric->SetIntPropertyValue(Numeric->ContainerPtrToValuePtr<void>(Params.GetStructMemory()),uint64(Kind));
	else return false;
	Room->ProcessEvent(Function,Params.GetStructMemory());
	return true;
}
}

AARMapVisualWorkbench::AARMapVisualWorkbench()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("WorkbenchOrigin"));
	bIsEditorOnlyActor = true;
	PrimaryActorTick.bCanEverTick = false;
}

void AARMapVisualWorkbench::Report(const FString& Message)
{
	Status = FText::FromString(Message);
	UE_LOG(LogTemp, Display, TEXT("맵 제작 도구: %s"), *Message);
}

bool AARMapVisualWorkbench::CheckEditor()
{
	if (!GetWorld() || GetWorld()->WorldType != EWorldType::Editor || !GEditor || GEditor->PlayWorld)
	{ Report(TEXT("에디터 제작 레벨에서 플레이를 종료한 뒤 사용하세요.")); return false; }
	return true;
}

void AARMapVisualWorkbench::Destroyed()
{
	if (!IsEngineExitRequested() && GetWorld() && !GetWorld()->bIsTearingDown) ClearPreview();
	Super::Destroyed();
}

AActor* AARMapVisualWorkbench::GetSpawnHandle(FName Id) const
{ const auto* Actor = SpawnHandles.Find(Id); return Actor ? Actor->Get() : nullptr; }

AActor* AARMapVisualWorkbench::GetPlacementHandle(FName Id) const
{ const auto* Actor = PlacementHandles.Find(Id); return Actor ? Actor->Get() : nullptr; }

void AARMapVisualWorkbench::SelectHandle()
{
	if (!CheckEditor()) return;
	AActor* Handle = bSelectPlacement ? GetPlacementHandle(SelectId) : GetSpawnHandle(SelectId);
	if (!IsValid(Handle)) { Report(TEXT("선택할 ID의 표시점을 찾지 못했습니다.")); return; }
	GEditor->SelectNone(false,true); GEditor->SelectActor(Handle,true,true);
	Report(TEXT("표시점을 선택했습니다. 뷰포트 이동 도구로 위치를 조정하세요."));
}

void AARMapVisualWorkbench::DeleteSelectedId()
{
	if (!CheckEditor()) return;
	auto* Layout=Cast<AARMapLayoutActor>(PreviewLayout);
	if (!IsValid(Layout)) { Report(TEXT("맵 내부 배치 BP 기반의 방 미리보기를 먼저 여세요.")); return; }
	auto& Handles=bSelectPlacement?PlacementHandles:SpawnHandles;
	const auto* Found=Handles.Find(SelectId);
	if (SelectId.IsNone() || !Found) { Report(TEXT("선택할 ID와 객체 배치 선택 여부를 확인하세요. 삭제할 항목이 없습니다.")); return; }
	AActor* Handle=Found->Get();
	bool bRemovedLocalPlacement = false;
	Layout->Modify();
	if (bSelectPlacement)
	{
		UARMapPlacementComponent* Placement = FindPlacement(SelectId);
		if (!Placement) { Report(TEXT("해당 ID의 객체 배치 컴포넌트를 찾지 못했습니다.")); return; }
		bRemovedLocalPlacement = Placement->CreationMethod == EComponentCreationMethod::Instance || FindLocalPlacementNode(*Placement);
		if (bRemovedLocalPlacement) RemoveOwnedPlacement(*Placement);
		else Layout->ExcludedPlacementIds.AddUnique(SelectId);
	}
	else
	{
		Layout->ExcludedSpawnPointIds.AddUnique(SelectId);
		TArray<UARMapSpawnPointComponent*> Points;
		Layout->GetComponents(Points);
		for (auto* Point : Points) if (Point->MarkerId == SelectId) Point->DestroyComponent();
	}
	GEditor->SelectNone(false,true);
	for (AActor* Visual:VisualActors)
		if (IsValid(Visual) && IsValid(Handle) && Visual->GetAttachParentActor()==Handle) GetWorld()->EditorDestroyActor(Visual,false);
	VisualActors.RemoveAll([](const auto& Visual) { return !IsValid(Visual.Get()); });
	if (IsValid(Handle)) GetWorld()->EditorDestroyActor(Handle,false);
	Handles.Remove(SelectId);
	GEditor->SelectActor(this,true,true);
	if (bRemovedLocalPlacement)
		Report(FString::Printf(TEXT("객체 배치 '%s'를 삭제했습니다. 같은 ID를 다시 쓸 수 있습니다. 배치 BP에 반영하고 저장으로 확정하세요."), *SelectId.ToString()));
	else
		Report(FString::Printf(TEXT("%s '%s'를 이 BP에서 제외했습니다. 배치 BP에 반영하고 저장으로 확정하세요. 방 DA의 소환 규칙·보상 위치 ID는 자동 변경하지 않습니다."), bSelectPlacement ? TEXT("객체 배치") : TEXT("소환점"), *SelectId.ToString()));
}

void AARMapVisualWorkbench::RestorePlacement()
{
	if (!CheckEditor()) return;
	auto* Layout = Cast<AARMapLayoutActor>(PreviewLayout);
	if (!IsValid(Layout)) { Report(TEXT("맵 내부 배치 BP 기반의 방 미리보기를 먼저 여세요.")); return; }
	if (!Layout->ExcludedPlacementIds.Contains(SelectId)) { Report(TEXT("선택할 ID에 제외한 객체 배치 ID를 입력하세요.")); return; }
	const UARMapPlacementComponent* Placement = FindPlacement(SelectId);
	if (!Placement) { Report(TEXT("원본 배치를 찾을 수 없습니다. 이 ID로 새 객체 배치를 추가할 수 있습니다.")); return; }
	if (!ShowPlacement(*Placement)) { Report(TEXT("객체 배치 표시점 복원에 실패했습니다.")); return; }
	Layout->Modify();
	Layout->ExcludedPlacementIds.Remove(SelectId);
	Report(FString::Printf(TEXT("객체 배치 '%s'를 원래 위치에 복원했습니다. 배치 BP에 반영하고 저장으로 확정하세요."), *SelectId.ToString()));
}

void AARMapVisualWorkbench::OpenRoomBlueprint()
{
	if (!CheckEditor() || !RoomDefinition) { Report(TEXT("먼저 편집할 방 DA를 선택하세요.")); return; }
	UClass* Class = RoomDefinition->RoomHostClass.LoadSynchronous();
	UBlueprint* BP = Class ? Cast<UBlueprint>(Class->ClassGeneratedBy) : nullptr;
	if (!BP || !GEditor->GetEditorSubsystem<UAssetEditorSubsystem>()->OpenEditorForAsset(BP)) { Report(TEXT("방 템플릿 BP를 열 수 없습니다.")); return; }
	Report(TEXT("방 템플릿 BP를 열었습니다. 저장한 뒤 미리보기를 다시 여세요."));
}

void AARMapVisualWorkbench::OpenLayoutBlueprint()
{
	if (!CheckEditor() || !RoomDefinition) { Report(TEXT("먼저 편집할 방 DA를 선택하세요.")); return; }
	UClass* Class = RoomDefinition->LayoutClass.LoadSynchronous();
	UBlueprint* BP = Class ? Cast<UBlueprint>(Class->ClassGeneratedBy) : nullptr;
	if (!BP || !GEditor->GetEditorSubsystem<UAssetEditorSubsystem>()->OpenEditorForAsset(BP)) { Report(TEXT("배치 BP를 열 수 없습니다.")); return; }
	Report(TEXT("배치 BP를 열었습니다. 저장한 뒤 미리보기를 다시 여세요."));
}

void AARMapVisualWorkbench::ClearPreview()
{
	if (!GetWorld() || GetWorld()->WorldType != EWorldType::Editor) return;
	auto Destroy = [this](AActor* Actor) { if (IsValid(Actor)) GetWorld()->EditorDestroyActor(Actor,false); };
	for (AActor* Actor : VisualActors) Destroy(Actor);
	for (const auto& Pair : SpawnHandles) Destroy(Pair.Value);
	for (const auto& Pair : PlacementHandles) Destroy(Pair.Value);
	Destroy(PreviewLayout); Destroy(PreviewRoom);
	VisualActors.Empty(); SpawnHandles.Empty(); PlacementHandles.Empty(); PendingDecorations.Empty();
	PendingPlacementNodeRemovals.Reset();
	PreviewLayout = nullptr; PreviewRoom = nullptr;
	Report(TEXT("미리보기를 닫았습니다. 반영하지 않은 변경은 저장되지 않습니다."));
}

AActor* AARMapVisualWorkbench::SpawnHandle(FName Id,const FTransform& Transform,const TCHAR* Kind)
{
	FActorSpawnParameters Params; Params.ObjectFlags = RF_Transient; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ATargetPoint* Handle = GetWorld()->SpawnActor<ATargetPoint>(ATargetPoint::StaticClass(),Transform,Params);
	if (!Handle) return nullptr;
	Handle->bIsEditorOnlyActor = true;
	Handle->SetActorLabel(FString::Printf(TEXT("%s_%s"),Kind,*Id.ToString()));
	return Handle;
}

void AARMapVisualWorkbench::SpawnVisual(UClass* Class,AActor* Handle)
{
	if (!Class || !IsValid(Handle) || Class->HasAnyClassFlags(CLASS_Abstract)) return;
	FActorSpawnParameters Params; Params.ObjectFlags = RF_Transient; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AActor* Visual = GetWorld()->SpawnActor<AActor>(Class,Handle->GetActorTransform(),Params);
	if (!Visual) return;
	Visual->bIsEditorOnlyActor = true; Visual->SetActorEnableCollision(false); Visual->SetActorTickEnabled(false);
	Visual->SetActorLabel(FString::Printf(TEXT("미리보기_%s"),*Handle->GetActorLabel()));
	Visual->AttachToActor(Handle,FAttachmentTransformRules::KeepWorldTransform);
	VisualActors.Add(Visual);
}

UARMapPlacementComponent* AARMapVisualWorkbench::FindPlacement(FName Id) const
{
	TArray<UARMapPlacementComponent*> Placements;
	PreviewLayout->GetComponents(Placements);
	for (auto* Placement : Placements)
		if (Placement->PlacementId == Id) return Placement;
	return nullptr;
}

AActor* AARMapVisualWorkbench::ShowPlacement(const UARMapPlacementComponent& Placement)
{
	AActor* Handle = SpawnHandle(Placement.PlacementId, Placement.GetComponentTransform(), TEXT("배치"));
	if (Handle)
	{
		PlacementHandles.Add(Placement.PlacementId, Handle);
		SpawnVisual(Placement.ActorClass.LoadSynchronous(), Handle);
	}
	return Handle;
}

void AARMapVisualWorkbench::RemoveOwnedPlacement(UARMapPlacementComponent& Placement)
{
	Placement.Modify();
	if (Placement.CreationMethod == EComponentCreationMethod::Instance)
		PreviewLayout->RemoveInstanceComponent(&Placement);
	else
		PendingPlacementNodeRemovals.Add(Placement.GetFName());
	Placement.DestroyComponent();
}

void AARMapVisualWorkbench::BuildPreview()
{
	if (!CheckEditor()) return;
	if (!RoomDefinition) { Report(TEXT("먼저 편집할 방 DA를 선택하세요.")); return; }
	UClass* RoomClass = RoomDefinition->RoomHostClass.LoadSynchronous();
	UClass* LayoutClass = RoomDefinition->LayoutClass.LoadSynchronous();
	if (!RoomClass || !LayoutClass) { Report(TEXT("방 DA에 방 호스트와 배치 BP가 모두 필요합니다.")); return; }
	ClearPreview();
	FActorSpawnParameters Params; Params.ObjectFlags = RF_Transient; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	PreviewRoom = GetWorld()->SpawnActor<AActor>(RoomClass,GetActorTransform(),Params);
	// Keep excluded placements on the workbench instance so they can be restored in place.
	TArray<FName> ExcludedPlacements;
	Params.CustomPreSpawnInitialization = [&ExcludedPlacements](AActor* Actor)
	{
		if (auto* Layout = Cast<AARMapLayoutActor>(Actor))
			ExcludedPlacements = MoveTemp(Layout->ExcludedPlacementIds);
	};
	PreviewLayout = GetWorld()->SpawnActor<AActor>(LayoutClass,GetActorTransform(),Params);
	auto* Layout = Cast<AARMapLayoutActor>(PreviewLayout);
	if (Layout) Layout->ExcludedPlacementIds = MoveTemp(ExcludedPlacements);
	if (!PreviewRoom || !PreviewLayout) { ClearPreview(); Report(TEXT("방 또는 배치 미리보기 생성에 실패했습니다.")); return; }
	PreviewRoom->bIsEditorOnlyActor = true; PreviewLayout->bIsEditorOnlyActor = true;
	PreviewRoom->SetActorLabel(TEXT("미리보기_방템플릿")); PreviewLayout->SetActorLabel(TEXT("미리보기_배치BP"));
	FARMapFailure TemplateFailure;
	if (!UARMapTemplateTiles::EnsureRoomTileSource(PreviewRoom,RoomDefinition,TemplateFailure)) { ClearPreview(); Report(TemplateFailure.Message.ToString()); return; }
	if (!GenerateRoom(PreviewRoom,RoomDefinition->RoomKind)) { ClearPreview(); Report(TEXT("방의 타일 생성 함수를 실행할 수 없습니다.")); return; }
	if (!UARMapTemplateTiles::ApplyRoomTiles(PreviewRoom,RoomDefinition,TemplateFailure)) { ClearPreview(); Report(TemplateFailure.Message.ToString()); return; }
	if (auto* Host = PreviewRoom->FindComponentByClass<UARMapRoomHostComponent>()) Host->SetDoors(DoorMask);
	TArray<FARMapSpawnRule> Rules; FARMapFailure Failure;
	RoomDefinition->CollectRules(Rules,Failure);
	TArray<UARMapSpawnPointComponent*> Points; PreviewLayout->GetComponents(Points);
	for (auto* Point : Points)
	{
		if (Point->MarkerId.IsNone() || SpawnHandles.Contains(Point->MarkerId)) { ClearPreview(); Report(TEXT("소환점 ID가 비었거나 중복됐습니다.")); return; }
		AActor* Handle = SpawnHandle(Point->MarkerId,Point->GetComponentTransform(),TEXT("소환점"));
		if (!Handle) { ClearPreview(); Report(TEXT("소환점 표시 생성 실패")); return; }
		SpawnHandles.Add(Point->MarkerId,Handle);
		for (const auto& Rule : Rules) if ((Rule.MarkerIds.IsEmpty() && Rule.RuleId == Point->RuleId) || Rule.MarkerIds.Contains(Point->MarkerId))
		{
			for (const auto& Candidate : Rule.Candidates) if (Candidate.Weight > 0) { SpawnVisual(Candidate.EnemyClass.LoadSynchronous(),Handle); break; }
			break;
		}
	}
	TArray<UARMapPlacementComponent*> Placements; PreviewLayout->GetComponents(Placements);
	for (auto* Placement : Placements)
	{
		if (Layout && Layout->ExcludedPlacementIds.Contains(Placement->PlacementId)) continue;
		if (Placement->PlacementId.IsNone() || PlacementHandles.Contains(Placement->PlacementId)) { ClearPreview(); Report(TEXT("배치 ID가 비었거나 중복됐습니다.")); return; }
		if (!ShowPlacement(*Placement)) { ClearPreview(); Report(TEXT("배치 표시 생성 실패")); return; }
	}
	Report(TEXT("방과 배치를 열었습니다. 표시점을 뷰포트에서 움직인 뒤 저장 버튼을 누르세요."));
}

void AARMapVisualWorkbench::AddSpawnPoint()
{
	if (!CheckEditor() || !IsValid(PreviewLayout)) { Report(TEXT("먼저 방 미리보기를 여세요.")); return; }
	if (NewMarkerId.IsNone() || SpawnHandles.Contains(NewMarkerId)) { Report(TEXT("새 소환점 ID가 비었거나 이미 존재합니다.")); return; }
	if (auto* Layout=Cast<AARMapLayoutActor>(PreviewLayout); Layout && Layout->ExcludedSpawnPointIds.Contains(NewMarkerId))
	{ Report(TEXT("제외한 소환점 ID입니다. 새 ID를 사용하거나 배치 BP의 제외한 소환점 ID 목록에서 복원하세요.")); return; }
	PreviewLayout->Modify();
	auto* Point = NewObject<UARMapSpawnPointComponent>(PreviewLayout,MakeUniqueObjectName(PreviewLayout,UARMapSpawnPointComponent::StaticClass(),TEXT("SpawnPoint")),RF_Transactional);
	PreviewLayout->AddInstanceComponent(Point); Point->SetupAttachment(PreviewLayout->GetRootComponent()); Point->MarkerId = NewMarkerId; Point->RuleId = NewRuleId; Point->RegisterComponent();
	AActor* Handle = SpawnHandle(NewMarkerId,Point->GetComponentTransform(),TEXT("소환점"));
	if (!Handle) { Point->DestroyComponent(); Report(TEXT("소환점 표시 생성 실패")); return; }
	SpawnHandles.Add(NewMarkerId,Handle); GEditor->SelectNone(false,true); GEditor->SelectActor(Handle,true,true);
	Report(TEXT("새 소환점을 끌어 놓고 배치 BP 저장 버튼을 누르세요."));
}

void AARMapVisualWorkbench::AddPlacement()
{
	if (!CheckEditor() || !IsValid(PreviewLayout)) { Report(TEXT("먼저 방 미리보기를 여세요.")); return; }
	UClass* Class = NewPlacementClass.LoadSynchronous();
	if (NewPlacementId.IsNone() || PlacementHandles.Contains(NewPlacementId) || !Class || NewPlacementRole == EARMapActorRole::Combat)
	{ Report(TEXT("고유 배치 ID와 객체 클래스를 설정하세요. 적은 소환점으로 배치합니다.")); return; }
	auto* Layout = Cast<AARMapLayoutActor>(PreviewLayout);
	const bool bWasExcluded = Layout && Layout->ExcludedPlacementIds.Contains(NewPlacementId);
	UARMapPlacementComponent* OldPlacement = bWasExcluded ? FindPlacement(NewPlacementId) : nullptr;
	if (OldPlacement && !FindLocalPlacementNode(*OldPlacement))
	{ Report(TEXT("상속된 객체에 쓰인 ID입니다. 선택할 ID에 입력한 뒤 객체 배치 복원 버튼을 사용하거나 새 ID를 쓰세요.")); return; }
	PreviewLayout->Modify();
	auto* Placement = NewObject<UARMapPlacementComponent>(PreviewLayout,MakeUniqueObjectName(PreviewLayout,UARMapPlacementComponent::StaticClass(),TEXT("Placement")),RF_Transactional);
	PreviewLayout->AddInstanceComponent(Placement); Placement->SetupAttachment(PreviewLayout->GetRootComponent());
	Placement->PlacementId = NewPlacementId; Placement->ActorClass = NewPlacementClass; Placement->Role = NewPlacementRole; Placement->bPersistentState = bNewPlacementPersistent; Placement->RegisterComponent();
	AActor* Handle = ShowPlacement(*Placement);
	if (!Handle)
	{
		PreviewLayout->RemoveInstanceComponent(Placement);
		Placement->DestroyComponent();
		Report(TEXT("객체 표시 생성 실패"));
		return;
	}
	if (OldPlacement) RemoveOwnedPlacement(*OldPlacement);
	if (bWasExcluded) Layout->ExcludedPlacementIds.Remove(NewPlacementId);
	GEditor->SelectNone(false,true); GEditor->SelectActor(Handle,true,true);
	Report(TEXT("새 배치를 끌어 놓고 배치 BP 저장 버튼을 누르세요."));
}

void AARMapVisualWorkbench::SelectComponent(UActorComponent* Component)
{
	GEditor->SelectNone(false,true); GEditor->SelectActor(PreviewRoom,true,false); GEditor->SelectComponent(Component,true,true);
}

void AARMapVisualWorkbench::AddMeshDecoration()
{
	if (!CheckEditor() || !IsValid(PreviewRoom) || !DecorationMesh) { Report(TEXT("미리보기를 열고 정적 메시를 선택하세요.")); return; }
	PreviewRoom->Modify(); auto* Comp = NewObject<UStaticMeshComponent>(PreviewRoom,NAME_None,RF_Transactional);
	PreviewRoom->AddInstanceComponent(Comp); Comp->SetupAttachment(PreviewRoom->GetRootComponent()); Comp->SetStaticMesh(DecorationMesh); Comp->RegisterComponent(); PendingDecorations.Add(Comp); SelectComponent(Comp);
	Report(TEXT("장식 컴포넌트를 배치한 뒤 방 템플릿 저장 버튼을 누르세요."));
}

void AARMapVisualWorkbench::AddSpriteDecoration()
{
	if (!CheckEditor() || !IsValid(PreviewRoom) || !DecorationSprite) { Report(TEXT("미리보기를 열고 스프라이트를 선택하세요.")); return; }
	PreviewRoom->Modify(); auto* Comp = NewObject<UPaperSpriteComponent>(PreviewRoom,NAME_None,RF_Transactional);
	PreviewRoom->AddInstanceComponent(Comp); Comp->SetupAttachment(PreviewRoom->GetRootComponent()); Comp->SetSprite(DecorationSprite); Comp->RegisterComponent(); PendingDecorations.Add(Comp); SelectComponent(Comp);
	Report(TEXT("도트 장식을 배치한 뒤 방 템플릿 저장 버튼을 누르세요."));
}

void AARMapVisualWorkbench::CreateTileTemplate()
{
	if (!CheckEditor() || !IsValid(PreviewRoom) || !RoomDefinition) { Report(TEXT("먼저 방 미리보기를 여세요.")); return; }
	if (!RoomDefinition->GetOutermost()->GetName().StartsWith(TEXT("/Game/Game/Maps/")))
	{ Report(TEXT("Game/Maps 폴더의 방 DA만 변경할 수 있습니다.")); return; }
	if (!RoomDefinition->TemplateTileMap.IsNull()) { Report(TEXT("이미 타일맵이 연결됐습니다. 기존 타일맵 열기 버튼을 사용하세요.")); return; }
	const FString Name = NewTileName.ToString();
	const FString PackageName = TEXT("/Game/Game/Maps/Authoring/Tilemaps/") + Name;
	if (NewTileName.IsNone() || !FPackageName::IsValidLongPackageName(PackageName) || FPackageName::DoesPackageExist(PackageName) || FindPackage(nullptr,*PackageName))
	{ Report(TEXT("사용 가능한 새 타일맵 이름을 지정하세요. 기존 에셋은 덮어쓰지 않습니다.")); return; }
	auto* Tile = PreviewRoom->FindComponentByClass<UPaperTileMapComponent>();
	if (!Tile || !Tile->TileMap) { Report(TEXT("미리보기 방에 타일맵이 없습니다.")); return; }
	UPackage* Package = CreatePackage(*PackageName);
	auto* Asset = DuplicateObject<UPaperTileMap>(Tile->TileMap,Package,*Name);
	if (!Asset) { Report(TEXT("타일맵 사본을 만들지 못했습니다.")); return; }
	Asset->ClearFlags(RF_Transient); Asset->SetFlags(RF_Public | RF_Standalone | RF_Transactional);
	for (const auto& LayerEntry : Asset->TileLayers)
	{
		if (auto* Layer = LayerEntry.Get()) { Layer->ClearFlags(RF_Transient); Layer->SetFlags(RF_Transactional); }
	}
	FAssetRegistryModule::AssetCreated(Asset); Package->MarkPackageDirty();
	if (!UEditorLoadingAndSavingUtils::SavePackages({Package},false)) { Report(TEXT("타일맵 파일 저장에 실패했습니다.")); return; }
	RoomDefinition->Modify(); RoomDefinition->TemplateTileMap = Asset; RoomDefinition->MarkPackageDirty();
	if (!UEditorLoadingAndSavingUtils::SavePackages({RoomDefinition->GetOutermost()},false))
	{ Report(TEXT("타일맵은 생성됐지만 방 DA 저장에 실패했습니다. 방 DA 저장 상태를 확인하세요.")); return; }
	Report(TEXT("방 타일맵을 만들고 DA에 연결했습니다. 타일맵 열기 버튼으로 편집하세요."));
}

void AARMapVisualWorkbench::OpenTileTemplate()
{
	if (!CheckEditor() || !RoomDefinition) return;
	auto* Asset = RoomDefinition->TemplateTileMap.LoadSynchronous();
	if (!Asset) { Report(TEXT("연결된 타일맵이 없습니다. 먼저 사본을 만드세요.")); return; }
	auto* Editors = GEditor->GetEditorSubsystem<UAssetEditorSubsystem>();
	if (!Editors || !Editors->OpenEditorForAsset(Asset)) { Report(TEXT("타일맵 편집기를 열 수 없습니다.")); return; }
	Report(TEXT("타일맵을 저장한 뒤 미리보기를 다시 열면 변경을 확인할 수 있습니다."));
}

bool AARMapVisualWorkbench::SaveLayoutBlueprint()
{
	UBlueprint* BP = Cast<UBlueprint>(PreviewLayout->GetClass()->ClassGeneratedBy);
	if (!BP || !BP->GetOutermost()->GetName().StartsWith(TEXT("/Game/Game/Maps/")))
	{ Report(TEXT("Game/Maps 폴더의 BP만 저장할 수 있습니다.")); return false; }
	if (!PreviewLayout->GetActorTransform().Equals(GetActorTransform()))
	{ Report(TEXT("방/BP 전체 원점은 움직이지 말고 개별 장식이나 표시점만 움직이세요.")); return false; }
	for (FName NodeName : PendingPlacementNodeRemovals)
		if (!BP->SimpleConstructionScript || !BP->SimpleConstructionScript->FindSCSNode(NodeName))
		{ Report(TEXT("배치 BP가 편집 중 변경됐습니다. 미리보기를 다시 열고 삭제할 항목을 확인하세요.")); return false; }

	const int32 Changed = FKismetEditorUtilities::ApplyInstanceChangesToBlueprint(PreviewLayout);
	if (Changed > 0)
	{
		PreviewLayout = nullptr;
		for (FSelectionIterator It(*GEditor->GetSelectedActors()); It; ++It)
			if (AActor* Selected = Cast<AActor>(*It); Selected && Selected->GetClass()->ClassGeneratedBy == BP) { PreviewLayout = Selected; break; }
		if (!PreviewLayout) { Report(TEXT("BP는 반영됐지만 미리보기 교체를 찾지 못했습니다. 저장 상태를 확인하세요.")); return false; }
		PreviewLayout->SetFlags(RF_Transient);
		PreviewLayout->bIsEditorOnlyActor = true;
	}
	if (!PendingPlacementNodeRemovals.IsEmpty())
	{
		const FScopedTransaction Transaction(NSLOCTEXT("ARMapVisualWorkbench", "RemoveOwnedPlacements", "Remove room placements"));
		USimpleConstructionScript* SCS = BP->SimpleConstructionScript;
		BP->Modify();
		SCS->Modify();
		for (FName NodeName : PendingPlacementNodeRemovals)
			if (USCS_Node* Node = SCS->FindSCSNode(NodeName)) SCS->RemoveNodeAndPromoteChildren(Node);
		PendingPlacementNodeRemovals.Reset();
		FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
		FKismetEditorUtilities::CompileBlueprint(BP);
	}
	if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()},true)) { Report(TEXT("BP 저장에 실패했습니다. 저장 창과 읽기 전용 상태를 확인하세요.")); return false; }
	return true;
}

void AARMapVisualWorkbench::SaveLayout()
{
	if (!CheckEditor() || !IsValid(PreviewLayout)) { Report(TEXT("먼저 방 미리보기를 여세요.")); return; }
	TArray<UARMapSpawnPointComponent*> Points; PreviewLayout->GetComponents(Points);
	for (auto* Point : Points) if (const auto* Handle = SpawnHandles.Find(Point->MarkerId))
	{
		if (!IsValid(Handle->Get())) { Report(TEXT("소환점 표시점이 사라졌습니다. ID 삭제 버튼을 사용하거나 미리보기를 다시 여세요.")); return; }
		Point->Modify(); Point->SetWorldTransform((*Handle)->GetActorTransform());
	}
	TArray<UARMapPlacementComponent*> Placements; PreviewLayout->GetComponents(Placements);
	for (auto* Placement : Placements) if (const auto* Handle = PlacementHandles.Find(Placement->PlacementId))
	{
		if (!IsValid(Handle->Get())) { Report(TEXT("객체 배치 표시점이 사라졌습니다. ID 삭제 버튼을 사용하거나 미리보기를 다시 여세요.")); return; }
		Placement->Modify(); Placement->SetWorldTransform((*Handle)->GetActorTransform());
	}
	if (!SaveLayoutBlueprint()) return;
	BuildPreview();
	if (IsValid(PreviewRoom) && IsValid(PreviewLayout)) Report(TEXT("배치 BP에 반영하고 저장했습니다."));
}

void AARMapVisualWorkbench::SaveTemplate()
{
	if (!CheckEditor() || !IsValid(PreviewRoom)) { Report(TEXT("먼저 방 미리보기를 여세요.")); return; }
	UBlueprint* BP = Cast<UBlueprint>(PreviewRoom->GetClass()->ClassGeneratedBy);
	if (!BP || !BP->GetOutermost()->GetName().StartsWith(TEXT("/Game/Game/Maps/")))
	{ Report(TEXT("Game/Maps 폴더의 방 템플릿만 저장할 수 있습니다.")); return; }
	TArray<UActorComponent*> Components;
	for (const auto& Item : PendingDecorations) if (IsValid(Item)) Components.Add(Item.Get());
	if (Components.IsEmpty()) { Report(TEXT("새로 추가한 장식이 없습니다. 기존 장식은 방 템플릿 BP에서 편집하세요.")); return; }
	BP->Modify();
	FKismetEditorUtilities::AddComponentsToBlueprint(BP,Components);
	FKismetEditorUtilities::CompileBlueprint(BP);
	if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()},true)) { Report(TEXT("방 템플릿 저장에 실패했습니다.")); return; }
	BuildPreview();
	if (IsValid(PreviewRoom) && IsValid(PreviewLayout)) Report(TEXT("새 장식을 방 템플릿 BP에 반영하고 저장했습니다."));
}
