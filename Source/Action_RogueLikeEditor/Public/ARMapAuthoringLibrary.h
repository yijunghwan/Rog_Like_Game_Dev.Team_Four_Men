#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ARMapAuthoringLibrary.generated.h"
class UBlueprint;
class UActorComponent;

UCLASS()
class ACTION_ROGUELIKEEDITOR_API UARMapAuthoringLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category="맵|제작 도구")
	static bool CopyMapPackages(const TMap<FString,FString>& Packages,FString& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|제작 도구")
	static bool RestoreCopiedMapTileDefaults();
	UFUNCTION(BlueprintCallable, Category="맵|제작 도구")
	static bool RelinkGameMapSoftReferences(const TArray<UObject*>& Assets,const TMap<FString,FString>& Paths);
	UFUNCTION(BlueprintCallable, Category="맵|제작 도구")
	static bool FixMapWorkspaceRedirectors();
	UFUNCTION(BlueprintCallable, Category="맵|제작 도구")
	static TArray<FString> DescribeProperties(UObject* Object);
	UFUNCTION(BlueprintCallable, Category="맵|제작 도구")
	static UActorComponent* EnsureMapComponent(UBlueprint* Blueprint, TSubclassOf<UActorComponent> ComponentClass, FName VariableName);
	// Adds an opt-in branch. All existing nodes and their internal links are preserved on False.
	UFUNCTION(BlueprintCallable, Category="맵|제작 도구")
	static bool AddMapFunctionAdapter(UBlueprint* Blueprint,FName GraphName,FName NativeFunction,const TMap<FName,FName>& InputPins,FName ReturnPin);
	UFUNCTION(BlueprintCallable, Category="맵|제작 도구")
	static bool AttachLayoutMarkersToOrigin(UBlueprint* Blueprint);
};
