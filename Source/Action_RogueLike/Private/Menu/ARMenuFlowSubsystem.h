#pragma once

#include "CoreMinimal.h"
#include "Containers/Ticker.h"
#include "Engine/EngineBaseTypes.h"
#include "GameFramework/GameUserSettings.h"
#include "InputCoreTypes.h"
#include "Menu/ARMenuUserSettings.h"
#include "Fonts/SlateFontInfo.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "ARMenuFlowSubsystem.generated.h"

class AARBaseCharacter;
class AARPlayerCharacter;
class IInputProcessor;
class SButton;
class SARMenuLayer;
class SVerticalBox;
class SWidget;
struct EVisibility;
class UARMenuRoutes;
class UAudioComponent;
class UCameraComponent;
class UGameViewportClient;
class UARRunCursorView;
class USoundClass;
class USoundMix;
struct FARCombatDamageResult;
struct FARCustomLevelRoute;
struct FPointerEvent;

UCLASS()
class UARMenuFlowSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	bool TryReadRunSeed(const UWorld& World,int64& Seed) const;

private:
	enum class EPage { None, Main, Custom, Pause, Options, ConfirmExit, ConfirmVideo, Death };
	enum class ERunStart { Default, Play, Custom, Demo };
	enum class ETravel { None, Covering, Opening, WaitingForRoom, Revealing };
	enum class EOptionTab { Sound, Display, Frame };
	enum class EMenuFocus { First, Settings, Quit };

	struct FOptions
	{
		float Master = 1.0f;
		float Music = 1.0f;
		float Effects = 1.0f;
		float FrameLimit = 60.0f;
		FIntPoint Resolution = FIntPoint::ZeroValue;
		EWindowMode::Type Mode = EWindowMode::Windowed;
		EARMenuAspect Aspect = EARMenuAspect::Fit;
		bool VideoDiffers(const FOptions& Other) const;
	};

	static FString MapPackage(const UWorld* World);
	static FOptions ReadOptions(const UARMenuUserSettings& Settings);
	bool IsRoute(const UWorld* World, const TSoftObjectPtr<UWorld>& Target) const;
	bool Tick(float DeltaTime);
	void OnMapLoaded(UWorld* World);
	void EnterWorld(UWorld& World, APlayerController& Controller);
	void TrackPawn(AARPlayerCharacter* Pawn);
	APlayerController* Controller() const { return LocalController.Get(); }
	UFUNCTION() void PlayerDied(AARBaseCharacter* Character, const FARCombatDamageResult& Damage);
	bool HandleEscape();
	void Pause();
	void Resume();
	void ShowDeath(double Now);
	float DeathTitleOpacity(double Now) const;
	bool CanReturnFromDeath(double Now) const;
	void SetMenuInput(bool bEnable);
	void RestoreGameplayInput(APlayerController& PC);
	void ObserveMenuPointer(const FPointerEvent& Event, bool bPressed);
	void InstallMenuCursor();
	void ReleaseMenuCursor();
	void PlayMenuClick();
	void SetPage(EPage NewPage);
	void RequestExit();
	void CancelExit();
	void ConfirmExit();
	void LoadCustomLevels();
	void OpenCustom();
	void CloseCustom();
	void StartCustom();
	const FARCustomLevelRoute* SelectedCustomLevel() const;
	bool TravelTo(const TSoftObjectPtr<UWorld>& Target,ERunStart Start = ERunStart::Default,TOptional<int64> Seed = {});
	void TickTravel(UWorld& World, double Now);
	void RecoverTravel(const FString& Reason);
	void HandleTravelFailure(UWorld* World, ETravelFailure::Type Failure, const FString& Reason);
	void HandleWorldTearDown(UWorld* World);
	void HandleWorldCleanup(UWorld* World, bool bSessionEnded, bool bCleanupResources);
	void RequestMainMusic();

	void OpenOptions();
	void CancelOptions();
	void ApplyOptions();
	void KeepOptions();
	void RejectVideo();
	void CloseOptions();
	void SetVideo(const FOptions& Options);
	void ShowOptionsError(const FText& Message);
	void ApplyMix(const FOptions& Options);
	void ApplyAspect(EARMenuAspect Aspect);
	void ChangeMode();
	void RefreshResolutions();
	void ChangeResolution(int32 Direction);
	void ChangeAspect(int32 Direction);

	void AttachLayers();
	void DetachLayers();
	void BuildPage();
	void FocusMenu();
	void PrepareBrushes();
	void UpdateBrushes(double Now);
	TSharedRef<SVerticalBox> BuildOptions();
	TSharedRef<SVerticalBox> BuildCustom();
	TSharedRef<SWidget> MakeButton(const FText& Label, TFunction<void()> Action, bool bFirst = false,
		const FButtonStyle* Style = nullptr, TSharedPtr<SWidget> Content = nullptr);
	TSharedRef<SWidget> MakeStepper(const FText& Label, TAttribute<FText> Value, TFunction<void(int32)> Step);
	FSlateFontInfo MenuFont(int32 Size) const;
	EVisibility MenuHitTest() const;

	UPROPERTY(Transient) TObjectPtr<UARMenuRoutes> Routes;
	UPROPERTY(Transient) TObjectPtr<USoundMix> UserMix;
	UPROPERTY(Transient) TObjectPtr<USoundClass> DefaultSoundClass;
	UPROPERTY(Transient) TObjectPtr<USoundClass> MusicSoundClass;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> DeathAudio;
	UPROPERTY(Transient) TObjectPtr<UARRunCursorView> MenuCursor;
	TWeakObjectPtr<UWorld> ActiveWorld;
	TWeakObjectPtr<APlayerController> LocalController;
	TWeakObjectPtr<AARPlayerCharacter> ActivePawn;
	bool bDemoGoldPending = false;
	TWeakObjectPtr<UCameraComponent> ConfiguredCamera;
	TWeakObjectPtr<UGameViewportClient> LayerViewport;
	TSharedPtr<IInputProcessor> InputProcessor;
	FTSTicker::FDelegateHandle TickHandle;
	FDelegateHandle TravelFailureHandle;
	FDelegateHandle WorldTearDownHandle;
	FDelegateHandle WorldCleanupHandle;
	FDelegateHandle MapLoadedHandle;
	TSharedPtr<SARMenuLayer> MenuLayer;
	TSharedPtr<SWidget> CoverLayer;
	TWeakPtr<SButton> InitialFocus;
	TMap<EMouseCursor::Type, TSharedPtr<SWidget>> PreviousSoftwareCursors;

	FSlateBrush BackgroundBrush;
	FSlateBrush TorchBrush;
	FSlateBrush IdleBrush;
	FSlateBrush DeathBrush;
	FSlateBrush DividerBrush;
	FSlateBrush PanelBrush;
	FSlateBrush SelectorArrowBrush;
	FButtonStyle ButtonStyle;
	FButtonStyle TabStyle;
	FButtonStyle SelectedTabStyle;
	FProgressBarStyle SliderTrackStyle;
	FSliderStyle SliderKnobStyle;
	FText ErrorText;
	FText CustomSeedText;
	TArray<int32> CustomLevelIndices;
	int32 CustomSelection = 0;
	TArray<FIntPoint> Resolutions;
	FOptions Original;
	FOptions Draft;
	FOptions Applied;
	FString Destination;
	FString DestinationOptions;
	EPage Page = EPage::None;
	EPage ParentPage = EPage::None;
	ETravel Travel = ETravel::None;
	EOptionTab OptionTab = EOptionTab::Sound;
	EMenuFocus RequestedFocus = EMenuFocus::First;
	double PhaseAt = 0;
	double CoverUntil = 0;
	double DeathAt = 0;
	double CursorPressedAt = -1;
	double CursorReleasedAt = -1;
	float CursorClickDuration = 0.18f;
	double VideoDeadline = 0;
	float CoverAlpha = 0;
	bool bManagedWorld = false;
	bool bMainWorld = false;
	bool bMenuPausedWorld = false;
	bool bDeathPending = false;
	bool bHasMenuInput = false;
	bool bSavedCursor = false;
	bool bPreviouslyUsingSoftwareCursors = false;
	bool bDeathFocusAssigned = false;
	FKey CursorButton;
	float CameraInitialAspect = 0.0f;
};
