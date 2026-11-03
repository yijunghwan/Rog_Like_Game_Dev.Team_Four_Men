#include "ARMapAuthoringLibrary.h"
#include "Components/ActorComponent.h"
#include "Engine/Blueprint.h"
#include "Engine/SCS_Node.h"
#include "Engine/SimpleConstructionScript.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "UObject/UnrealType.h"
#include "EdGraph/EdGraph.h"
#include "EdGraphSchema_K2.h"
#include "K2Node_CallFunction.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_FunctionResult.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_Self.h"
#include "Map/ARMapBlueprintLibrary.h"
#include "Map/ARMapLayoutActor.h"
#include "Components/SceneComponent.h"
#include "AssetToolsModule.h"
#include "IAssetTools.h"
#include "Misc/PackageName.h"
#include "Engine/InheritableComponentHandler.h"
#include "PaperTileMapComponent.h"
#include "PaperTileMap.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "UObject/ObjectRedirector.h"
#include "ObjectTools.h"

bool UARMapAuthoringLibrary::CopyMapPackages(const TMap<FString,FString>& Packages,FString& Failure)
{
	if (Packages.IsEmpty()) { Failure = TEXT("복제할 맵 패키지가 없습니다."); return false; }
	for (const auto& Pair : Packages)
	{
		if ((!Pair.Key.StartsWith(TEXT("/Game/Map/")) && !Pair.Key.StartsWith(TEXT("/Game/Game/Maps/")) && Pair.Key != TEXT("/Game/Game/Tests/Blueprints/BP_TestPlayer")) || !Pair.Value.StartsWith(TEXT("/Game/MAPS/")) || FPackageName::DoesPackageExist(Pair.Value))
		{ Failure = TEXT("맵 원본과 비어 있는 /Game/MAPS 대상만 허용합니다: ") + Pair.Value; return false; }
	}
	const bool Result = FModuleManager::LoadModuleChecked<FAssetToolsModule>(TEXT("AssetTools")).Get().AdvancedCopyPackages(Packages,false,false);
	if (!Result) Failure = TEXT("참조를 재연결하는 맵 복제가 실패했습니다.");
	return Result;
}

bool UARMapAuthoringLibrary::RestoreCopiedMapTileDefaults()
{
	// Advanced Copy can lose a child's inherited SCS overrides during reparenting.
	// Restore only the copied room's authored tile plane/map, never the source BP.
	auto* SourceBP = LoadObject<UBlueprint>(nullptr,TEXT("/Game/Map/BP_RoomBase_XY.BP_RoomBase_XY"));
	auto* TargetBP = LoadObject<UBlueprint>(nullptr,TEXT("/Game/MAPS/BP_RoomBase_XY.BP_RoomBase_XY"));
	if (!SourceBP || !TargetBP || !SourceBP->GeneratedClass || !TargetBP->GeneratedClass) return false;
	auto FindTileNode = [](UClass* Class) -> USCS_Node*
	{
		for (; Class; Class = Class->GetSuperClass())
			if (auto* BP = Cast<UBlueprint>(Class->ClassGeneratedBy))
				if (BP->SimpleConstructionScript) if (auto* Node = BP->SimpleConstructionScript->FindSCSNode(TEXT("TileMap"))) return Node;
		return nullptr;
	};
	auto* SourceNode = FindTileNode(SourceBP->GeneratedClass); auto* TargetNode = FindTileNode(TargetBP->GeneratedClass);
	if (!SourceNode || !TargetNode) return false;
	auto* Source = Cast<UPaperTileMapComponent>(SourceNode->GetActualComponentTemplate(Cast<UBlueprintGeneratedClass>(SourceBP->GeneratedClass.Get())));
	if (!Source || !Source->TileMap) return false;
	FString NewMapPath = Source->TileMap->GetPathName().Replace(TEXT("/Game/Map/"),TEXT("/Game/MAPS/"));
	auto* TileMap = LoadObject<UPaperTileMap>(nullptr,*NewMapPath); if (!TileMap) return false;
	TargetBP->Modify(); auto* Handler = TargetBP->GetInheritableComponentHandler(true);
	const FComponentKey Key(TargetNode);
	auto* Target = Cast<UPaperTileMapComponent>(Handler->GetOverridenComponentTemplate(Key));
	if (!Target) Target = Cast<UPaperTileMapComponent>(Handler->CreateOverridenComponentTemplate(Key));
	if (!Target) return false;
	Target->Modify(); Target->SetRelativeTransform(Source->GetRelativeTransform()); Target->SetTileMap(TileMap);
	FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(TargetBP); return true;
}

TArray<FString> UARMapAuthoringLibrary::DescribeProperties(UObject* Object)
{
	TArray<FString> Result;
	if (!Object) return Result;
	for (TFieldIterator<FProperty> It(Object->GetClass()); It; ++It)
	{
		FString Value; It->ExportText_InContainer(0,Value,Object,Object,Object,PPF_None);
		Result.Add(It->GetName() + TEXT("|") + It->GetCPPType() + TEXT("|") + Value);
	}
	return Result;
}

bool UARMapAuthoringLibrary::RelinkGameMapSoftReferences(const TArray<UObject*>& Assets,const TMap<FString,FString>& Paths)
{
	TArray<UPackage*> Packages; TMap<FSoftObjectPath,FSoftObjectPath> Redirects;
	for (auto* Asset : Assets)
	{
		if (!Asset || !Asset->GetOutermost()->GetName().StartsWith(TEXT("/Game/Game/Maps/"))) return false;
		Packages.AddUnique(Asset->GetOutermost());
	}
	for (const auto& Pair : Paths)
	{
		if ((!Pair.Key.StartsWith(TEXT("/Game/MAPS/")) && !Pair.Key.StartsWith(TEXT("/Game/Map/"))) || !Pair.Value.StartsWith(TEXT("/Game/Game/Maps/"))) return false;
		Redirects.Add(FSoftObjectPath(Pair.Key),FSoftObjectPath(Pair.Value));
	}
	FModuleManager::LoadModuleChecked<FAssetToolsModule>(TEXT("AssetTools")).Get().RenameReferencingSoftObjectPaths(Packages,Redirects);
	return true;
}

bool UARMapAuthoringLibrary::FixMapWorkspaceRedirectors()
{
	TArray<FAssetData> Assets;
	auto& Registry = FModuleManager::LoadModuleChecked<FAssetRegistryModule>(TEXT("AssetRegistry")).Get();
	Registry.GetAssetsByPath(TEXT("/Game/MAPS"),Assets,true);
	TArray<UObject*> Redirectors; TSet<FName> RedirectorPackages;
	for (const auto& Asset : Assets)
	{
		auto* Redirector = Cast<UObjectRedirector>(Asset.GetAsset());
		if (!Redirector) return false; // Never remove a surviving asset or user content.
		Redirectors.Add(Redirector); RedirectorPackages.Add(Asset.PackageName);
	}
	// UE5.8 FixupReferencers always opens its Slate report, even in unattended
	// mode. References were explicitly relinked/saved first; prove nothing outside
	// this owned redirector set still depends on it before the normal delete API.
	for (FName Package : RedirectorPackages)
	{
		TArray<FName> Referencers; Registry.GetReferencers(Package,Referencers);
		for (FName Referencer : Referencers) if (!RedirectorPackages.Contains(Referencer))
		{ UE_LOG(LogTemp,Warning,TEXT("Map redirector is still referenced by %s"),*Referencer.ToString()); return false; }
	}
	return Redirectors.IsEmpty() || ObjectTools::DeleteObjects(Redirectors,false) == Redirectors.Num();
}

UActorComponent* UARMapAuthoringLibrary::EnsureMapComponent(UBlueprint* BP, TSubclassOf<UActorComponent> Class, FName Name)
{
	if (!BP || !BP->SimpleConstructionScript || !Class || !Class->GetName().StartsWith(TEXT("ARMap")) ||
		(!BP->GetPathName().StartsWith(TEXT("/Game/Map/")) && !BP->GetPathName().StartsWith(TEXT("/Game/Game/Maps/")) && !BP->GetPathName().StartsWith(TEXT("/Game/MAPS/")))) return nullptr;
	for (USCS_Node* Node : BP->SimpleConstructionScript->GetAllNodes())
		if (Node->GetVariableName() == Name) return Node->ComponentClass == Class ? Node->ComponentTemplate.Get() : nullptr;
	BP->Modify();
	USCS_Node* Node = BP->SimpleConstructionScript->CreateNode(Class,Name);
	BP->SimpleConstructionScript->AddNode(Node);
	FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
	return Node->ComponentTemplate;
}
bool UARMapAuthoringLibrary::AttachLayoutMarkersToOrigin(UBlueprint* BP)
{
	if (!BP || !BP->GeneratedClass || !BP->GeneratedClass->IsChildOf(AARMapLayoutActor::StaticClass()) || !BP->SimpleConstructionScript || (!BP->GetPathName().StartsWith(TEXT("/Game/Game/Maps/Layouts/")) && !BP->GetPathName().StartsWith(TEXT("/Game/Game/Maps/Rewards/")) && !BP->GetPathName().StartsWith(TEXT("/Game/MAPS/Layouts/")))) return false;
	auto* Default = BP->GeneratedClass->GetDefaultObject<AActor>();
	auto* Origin = Default->GetRootComponent();
	if (!Origin || Origin->CreationMethod != EComponentCreationMethod::Native) return false;
	const TArray<USCS_Node*> Nodes = BP->SimpleConstructionScript->GetAllNodes();
	for (USCS_Node* Node : Nodes)
	{
		if (!Node->ComponentClass->GetName().StartsWith(TEXT("ARMap")) || !Node->ComponentClass->IsChildOf(USceneComponent::StaticClass())) continue;
		// Preserve every node and its authored local transform; change only attachment edges.
		for (USCS_Node* PreviousParent : Nodes)
			if (PreviousParent->GetChildNodes().Contains(Node)) PreviousParent->RemoveChildNode(Node);
		if (!BP->SimpleConstructionScript->GetRootNodes().Contains(Node)) BP->SimpleConstructionScript->AddNode(Node);
		Node->SetParent(Origin);
	}
	FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); return true;
}

bool UARMapAuthoringLibrary::AddMapFunctionAdapter(UBlueprint* BP,FName GraphName,FName NativeFunction,const TMap<FName,FName>& Inputs,FName ReturnPin)
{
	if (!BP || (BP->GetPathName() != TEXT("/Game/Map/BP_RoomManager.BP_RoomManager") && BP->GetPathName() != TEXT("/Game/Map/BP_RoomBase_XY.BP_RoomBase_XY") &&
		BP->GetPathName() != TEXT("/Game/MAPS/BP_RoomManager.BP_RoomManager") && BP->GetPathName() != TEXT("/Game/MAPS/BP_RoomBase_XY.BP_RoomBase_XY") &&
		BP->GetPathName() != TEXT("/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager") && BP->GetPathName() != TEXT("/Game/Game/Maps/Rooms/BP_RoomBase_XY.BP_RoomBase_XY"))) return false;
	TArray<UEdGraph*> Graphs; BP->GetAllGraphs(Graphs);
	UEdGraph* Graph = nullptr; for (auto* G : Graphs) if (G->GetFName() == GraphName) { Graph = G; break; }
	if (!Graph) return false;
	UK2Node_FunctionEntry* Entry = nullptr; UK2Node_FunctionResult* OriginalResult = nullptr;
	for (UEdGraphNode* N : Graph->Nodes)
	{
		if (N->NodeComment == TEXT("ARMapRuntimeAdapterV1")) return true;
		if (auto* E = Cast<UK2Node_FunctionEntry>(N)) Entry = E;
		if (!OriginalResult) OriginalResult = Cast<UK2Node_FunctionResult>(N);
	}
	UFunction* Function = NativeFunction.IsNone() ? nullptr : UARMapBlueprintLibrary::StaticClass()->FindFunctionByName(NativeFunction);
	if (!Entry || (!NativeFunction.IsNone() && !Function)) return false;
	auto* OriginalExec = Entry->FindPin(UEdGraphSchema_K2::PN_Then); if (!OriginalExec) return false;
	const TArray<UEdGraphPin*> OriginalTargets = OriginalExec->LinkedTo;
	BP->Modify(); Graph->Modify();
	const auto* Schema = Graph->GetSchema();
	auto* Branch = NewObject<UK2Node_IfThenElse>(Graph); Graph->AddNode(Branch,false,false); Branch->CreateNewGuid(); Branch->AllocateDefaultPins();
	Branch->NodeComment = TEXT("ARMapRuntimeAdapterV1"); Branch->bCommentBubbleVisible = true;
	Branch->NodePosX = Entry->NodePosX + 220; Branch->NodePosY = Entry->NodePosY - 350;
	Branch->GetConditionPin()->DefaultValue = TEXT("true");
	// The only legacy link changed is entry->first node. False reconnects that same first node.
	OriginalExec->BreakAllPinLinks();
	if (!Schema->TryCreateConnection(OriginalExec,Branch->GetExecPin())) return false;
	for (auto* Target : OriginalTargets) if (!Schema->TryCreateConnection(Branch->GetElsePin(),Target)) return false;
	UEdGraphPin* Exec = Branch->GetThenPin(); UK2Node_CallFunction* Call = nullptr;
	if (Function)
	{
		Call = NewObject<UK2Node_CallFunction>(Graph); Graph->AddNode(Call,false,false); Call->CreateNewGuid();
		Call->SetFromFunction(Function); Call->AllocateDefaultPins(); Call->NodePosX = Branch->NodePosX + 250; Call->NodePosY = Branch->NodePosY;
		auto* Self = NewObject<UK2Node_Self>(Graph); Graph->AddNode(Self,false,false); Self->CreateNewGuid(); Self->AllocateDefaultPins();
		Self->NodePosX = Branch->NodePosX; Self->NodePosY = Branch->NodePosY + 150;
		if (!Schema->TryCreateConnection(Self->FindPinChecked(UEdGraphSchema_K2::PN_Self),Call->FindPinChecked(TEXT("Manager")))) return false;
		for (const auto& P : Inputs)
		{
			auto* From = Entry->FindPin(P.Key); auto* To = Call->FindPin(P.Value);
			if (!From || !To || !Schema->TryCreateConnection(From,To)) return false;
		}
		if (Call->FindPin(UEdGraphSchema_K2::PN_Execute))
		{
			if (!Schema->TryCreateConnection(Exec,Call->FindPin(UEdGraphSchema_K2::PN_Execute))) return false;
			Exec = Call->FindPin(UEdGraphSchema_K2::PN_Then);
		}
	}
	if (OriginalResult)
	{
		auto* Result = DuplicateObject<UK2Node_FunctionResult>(OriginalResult,Graph);
		Graph->AddNode(Result,false,false); Result->CreateNewGuid();
		for (auto* P : Result->Pins) P->LinkedTo.Empty(); // Duplicated proxy links only; original node is untouched.
		Result->NodePosX = Branch->NodePosX + 600; Result->NodePosY = Branch->NodePosY;
		if (!Schema->TryCreateConnection(Exec,Result->FindPinChecked(UEdGraphSchema_K2::PN_Execute))) return false;
		if (!ReturnPin.IsNone())
		{
			auto* Target = Result->FindPin(ReturnPin);
			if (!Target || !Call || !Schema->TryCreateConnection(Call->FindPinChecked(UEdGraphSchema_K2::PN_ReturnValue),Target)) return false;
		}
	}
	FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); return true;
}
