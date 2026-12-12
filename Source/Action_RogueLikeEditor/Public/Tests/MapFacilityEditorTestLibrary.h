#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "InputCoreTypes.h"
#include "MapFacilityEditorTestLibrary.generated.h"

class UUserWidget;

/** Editor-only Slate input for the facility PIE checks; never included in a game build. */
UCLASS()
class ACTION_ROGUELIKEEDITOR_API UMapFacilityEditorTestLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category="Map|Editor Tests") static void FocusViewport();
	UFUNCTION(BlueprintPure, Category="Map|Editor Tests") static int32 GetMouseCaptureMode(UObject* WorldContext);
	UFUNCTION(BlueprintCallable, Category="Map|Editor Tests") static bool SetMouseCaptureMode(UObject* WorldContext,int32 Mode);
	UFUNCTION(BlueprintCallable, Category="Map|Editor Tests") static bool SendKey(FName KeyName, bool bDown);
	UFUNCTION(BlueprintCallable, Category="Map|Editor Tests") static bool SendText(const FString& Text);
	UFUNCTION(BlueprintCallable, Category="Map|Editor Tests") static bool ClickViewportPoint(UObject* WorldContext,FVector2D Fraction);
	UFUNCTION(BlueprintCallable, Category="Map|Editor Tests") static void CaptureScreen(const FString& Filename);
	UFUNCTION(BlueprintCallable, Category="Map|Editor Tests") static bool ClickDesignPoint(UUserWidget* Widget, FVector2D DesignPoint);
	UFUNCTION(BlueprintCallable, Category="Map|Editor Tests") static bool ScrollDesignPoint(UUserWidget* Widget, FVector2D DesignPoint, float Delta);
	UFUNCTION(BlueprintPure, Category="Map|Editor Tests") static float ScrollOffset(UUserWidget* Widget, FName Region);
};
