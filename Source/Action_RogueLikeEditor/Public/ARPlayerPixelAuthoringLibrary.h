#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ARPlayerPixelAuthoringLibrary.generated.h"

class UBlueprint;
class UEdGraphNode;

/** Editor-only authoring bridge. No generated runtime graph calls this class. */
UCLASS()
class ACTION_ROGUELIKEEDITOR_API UARPlayerPixelAuthoringLibrary : public UBlueprintFunctionLibrary
{

	GENERATED_BODY()
public:
	/** Restricted to the new pixel player and its presentation-only interface. */
	UFUNCTION(BlueprintCallable, Category="AR|Editor|Player Pixel")
	static bool ImplementBodyAnimationInterface(UBlueprint* Blueprint, UBlueprint* InterfaceBlueprint);

	/** Creates a real interface message, not a concrete-player cast or interface CDO call. */
	UFUNCTION(BlueprintCallable, Category="AR|Editor|Player Pixel")
	static UEdGraphNode* AddBodyAnimationMessage(UBlueprint* Blueprint, FName GraphName, UBlueprint* InterfaceBlueprint, FName FunctionName);
};
