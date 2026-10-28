#include "ARPlayerPixelAuthoringLibrary.h"

#include "Engine/Blueprint.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "EdGraph/EdGraph.h"
#include "K2Node_Message.h"

bool UARPlayerPixelAuthoringLibrary::ImplementBodyAnimationInterface(UBlueprint* Blueprint, UBlueprint* InterfaceBlueprint)
{
	const FString Root(TEXT("/Game/Game/Objects/Characters/Player/"));
	if (!Blueprint || !InterfaceBlueprint || !InterfaceBlueprint->GeneratedClass
		|| InterfaceBlueprint->BlueprintType != BPTYPE_Interface
		|| !Blueprint->GetPathName().StartsWith(Root)
		|| !InterfaceBlueprint->GetPathName().StartsWith(Root + TEXT("Animation/")))
	{
		return false;
	}
	// Existing test players, maps, weapons and unrelated assets are never accepted.
	if (Blueprint->GeneratedClass && Blueprint->GeneratedClass->ImplementsInterface(InterfaceBlueprint->GeneratedClass))
	{
		return true;
	}
	return FBlueprintEditorUtils::ImplementNewInterface(Blueprint, FTopLevelAssetPath(InterfaceBlueprint->GeneratedClass));
}

UEdGraphNode* UARPlayerPixelAuthoringLibrary::AddBodyAnimationMessage(UBlueprint* Blueprint, FName GraphName, UBlueprint* InterfaceBlueprint, FName FunctionName)
{
	const FString WeaponRoot(TEXT("/Game/Game/Objects/Items/Weapons/Excalibur/"));
	if (!Blueprint || !Blueprint->GetPathName().StartsWith(WeaponRoot)
		|| !InterfaceBlueprint || !InterfaceBlueprint->GeneratedClass
		|| (InterfaceBlueprint->GetPathName() != TEXT("/Game/Game/Objects/Characters/Player/Animation/BPI_PlayerBodyAnimation.BPI_PlayerBodyAnimation")
			&& InterfaceBlueprint->GetPathName() != TEXT("/Game/Game/Objects/Characters/Player/Animation/BPI_PlayerPresentation.BPI_PlayerPresentation")))
	{
		return nullptr;
	}
	UFunction* Function = InterfaceBlueprint->GeneratedClass->FindFunctionByName(FunctionName);
	if (!Function) return nullptr;
	TArray<UEdGraph*> Graphs;
	Blueprint->GetAllGraphs(Graphs);
	for (UEdGraph* Graph : Graphs)
	{
		if (Graph && Graph->GetFName() == GraphName)
		{
			UK2Node_Message* Message = NewObject<UK2Node_Message>(Graph);
			Graph->AddNode(Message, false, false);
			Message->CreateNewGuid();
			Message->SetFromFunction(Function);
			Message->PostPlacedNewNode();
			Message->AllocateDefaultPins();
			FBlueprintEditorUtils::MarkBlueprintAsModified(Blueprint);
			return Message;
		}
	}
	return nullptr;
}
