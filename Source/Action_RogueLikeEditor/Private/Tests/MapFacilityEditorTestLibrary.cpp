#include "Tests/MapFacilityEditorTestLibrary.h"

#include "Blueprint/UserWidget.h"
#include "Framework/Application/SlateApplication.h"
#include "Input/Events.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SViewport.h"
#include "UnrealClient.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"

namespace
{
FVector2D ScreenPoint(UUserWidget* Widget, FVector2D Design)
{
	const FGeometry& Geometry = Widget->GetCachedGeometry();
	const FVector2D Size = Geometry.GetLocalSize();
	const float Scale = FMath::Min(Size.X / 1920.0f, Size.Y / 1080.0f);
	return Geometry.LocalToAbsolute((Size - FVector2D(1920, 1080) * Scale) * 0.5f + Design * Scale);
}

TSharedPtr<SWidget> FindTagged(const TSharedRef<SWidget>& Widget, FName Tag)
{
	if (Widget->GetTag() == Tag) return Widget;
	FChildren* Children = Widget->GetChildren();
	for (int32 I = 0; I < Children->Num(); ++I)
	{
		if (TSharedPtr<SWidget> Found = FindTagged(Children->GetChildAt(I), Tag)) return Found;
	}
	return nullptr;
}

bool ClickPoint(FVector2D Point)
{
	TSet<FKey> Pressed;
	FSlateApplication& Slate = FSlateApplication::Get();
	Slate.ProcessMouseMoveEvent(FPointerEvent(0, Point, Point, Pressed, EKeys::Invalid, 0, FModifierKeysState()));
	Pressed.Add(EKeys::LeftMouseButton);
	const bool Down = Slate.ProcessMouseButtonDownEvent(nullptr, FPointerEvent(0, Point, Point, Pressed, EKeys::LeftMouseButton, 0, FModifierKeysState()));
	Pressed.Empty();
	const bool Up = Slate.ProcessMouseButtonUpEvent(FPointerEvent(0, Point, Point, Pressed, EKeys::LeftMouseButton, 0, FModifierKeysState()));
	return Down && Up;
}
}

void UMapFacilityEditorTestLibrary::FocusViewport()
{
	if (FSlateApplication::IsInitialized()) FSlateApplication::Get().SetAllUserFocusToGameViewport();
}

int32 UMapFacilityEditorTestLibrary::GetMouseCaptureMode(UObject* WorldContext)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext,EGetWorldErrorMode::ReturnNull) : nullptr;
	const UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
	return Viewport ? static_cast<int32>(Viewport->GetMouseCaptureMode()) : INDEX_NONE;
}

bool UMapFacilityEditorTestLibrary::SetMouseCaptureMode(UObject* WorldContext,int32 Mode)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext,EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
	if (!Viewport || Mode < 0 || Mode > static_cast<int32>(EMouseCaptureMode::CaptureDuringRightMouseDown)) return false;
	Viewport->SetMouseCaptureMode(static_cast<EMouseCaptureMode>(Mode)); return true;
}

bool UMapFacilityEditorTestLibrary::SendKey(FName KeyName, bool bDown)
{
	if (!FSlateApplication::IsInitialized()) return false;
	const FKey Key(KeyName);
	const FKeyEvent Event(Key, FModifierKeysState(), 0, false, 0, 0);
	return bDown ? FSlateApplication::Get().ProcessKeyDownEvent(Event) : FSlateApplication::Get().ProcessKeyUpEvent(Event);
}

bool UMapFacilityEditorTestLibrary::SendText(const FString& Text)
{
	if (!FSlateApplication::IsInitialized() || Text.IsEmpty()) return false;
	FSlateApplication& Slate = FSlateApplication::Get();
	for (TCHAR Character : Text)
	{
		if (!Slate.ProcessKeyCharEvent(FCharacterEvent(Character,FModifierKeysState(),0u,false))) return false;
	}
	return true;
}

bool UMapFacilityEditorTestLibrary::ClickViewportPoint(UObject* WorldContext,FVector2D Fraction)
{
	if (!FSlateApplication::IsInitialized()) return false;
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext,EGetWorldErrorMode::ReturnNull) : nullptr;
	const UGameViewportClient* Client = World && World->WorldType == EWorldType::PIE ? World->GetGameViewport() : nullptr;
	const TSharedPtr<SViewport> View = Client ? Client->GetGameViewportWidget() : nullptr;
	if (!View) return false;
	const FGeometry& Geometry = View->GetCachedGeometry();
	return ClickPoint(Geometry.LocalToAbsolute(Fraction * Geometry.GetLocalSize()));
}

void UMapFacilityEditorTestLibrary::CaptureScreen(const FString& Filename)
{
	FScreenshotRequest::RequestScreenshot(Filename, true, false);
}

bool UMapFacilityEditorTestLibrary::ClickDesignPoint(UUserWidget* Widget, FVector2D Design)
{
	if (!IsValid(Widget) || !FSlateApplication::IsInitialized()) return false;
	return ClickPoint(ScreenPoint(Widget, Design));
}

bool UMapFacilityEditorTestLibrary::ScrollDesignPoint(UUserWidget* Widget, FVector2D Design, float Delta)
{
	if (!IsValid(Widget) || !FSlateApplication::IsInitialized()) return false;
	const FVector2D Point = ScreenPoint(Widget, Design);
	const FPointerEvent Event(0, Point, Point, TSet<FKey>(), EKeys::Invalid, Delta, FModifierKeysState());
	return FSlateApplication::Get().ProcessMouseWheelOrGestureEvent(Event, nullptr);
}

float UMapFacilityEditorTestLibrary::ScrollOffset(UUserWidget* Widget, FName Region)
{
	if (!IsValid(Widget)) return -1;
	if (TSharedPtr<SWidget> Found = FindTagged(Widget->TakeWidget(), Region))
	{
		if (Found->GetType() == FName("SScrollBox")) return StaticCastSharedPtr<SScrollBox>(Found)->GetScrollOffset();
	}
	return -1;
}
