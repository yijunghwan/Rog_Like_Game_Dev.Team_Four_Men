#include "Menu/ARMenuFlowSubsystem.h"

#include "Acquisition/ARRunCursorView.h"
#include "Audio/ARMusicSubsystem.h"
#include "Components/AudioComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Framework/Application/IInputProcessor.h"
#include "Framework/Application/SlateApplication.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Map/ARRoomTransitionSubsystem.h"
#include "Menu/ARMenuRoutes.h"
#include "Misc/PackageName.h"
#include "Presentation/ARCombatPresentation.h"
#include "PaperFlipbook.h"
#include "Sound/SoundBase.h"
#include "UObject/UObjectGlobals.h"
#include "Widgets/SViewport.h"
#include "Widgets/SWindow.h"

DEFINE_LOG_CATEGORY_STATIC(LogARMenu, Log, All);

namespace
{
	constexpr double FadeOutSeconds = 0.30;
	constexpr double FadeInSeconds = 0.40;
	constexpr double WaitForWorldSeconds = 15.0;
	constexpr double DeathReturnDelaySeconds = 5.0;

	class FMenuInputObserver final : public IInputProcessor
	{
	public:
		FMenuInputObserver(TFunction<bool()> InHandleEscape, TFunction<void(const FPointerEvent&, bool)> InObservePointer)
			: HandleEscape(MoveTemp(InHandleEscape)), ObservePointer(MoveTemp(InObservePointer)) {}
		virtual void Tick(float, FSlateApplication&, TSharedRef<ICursor>) override {}

		virtual bool HandleKeyDownEvent(FSlateApplication&, const FKeyEvent& Event) override
		{
			return Event.GetKey() == EKeys::Escape && !Event.IsRepeat() && HandleEscape();
		}

		virtual bool HandleMouseButtonDownEvent(FSlateApplication&, const FPointerEvent& Event) override
		{
			ObservePointer(Event, true);
			return false;
		}

		virtual bool HandleMouseButtonDoubleClickEvent(FSlateApplication& App, const FPointerEvent& Event) override
		{
			return HandleMouseButtonDownEvent(App, Event);
		}

		virtual bool HandleMouseButtonUpEvent(FSlateApplication&, const FPointerEvent& Event) override
		{
			ObservePointer(Event, false);
			return false;
		}

	private:
		TFunction<bool()> HandleEscape;
		TFunction<void(const FPointerEvent&, bool)> ObservePointer;
	};
}

void UARMenuFlowSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	if (IsRunningDedicatedServer() || IsRunningCommandlet())
	{
		return;
	}

	Routes = GetDefault<UARMenuFlowSettings>()->Routes.LoadSynchronous();
	if (!Routes)
	{
		UE_LOG(LogARMenu, Warning, TEXT("Menu routes data asset is not assigned or failed to load."));
		return;
	}

	UE_LOG(LogARMenu, Display, TEXT("Loaded menu routes from %s"), *Routes->GetPathName());
	TickHandle = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &ThisClass::Tick));
	TravelFailureHandle = GEngine->OnTravelFailure().AddUObject(this, &ThisClass::HandleTravelFailure);
	WorldTearDownHandle = FWorldDelegates::OnWorldBeginTearDown.AddUObject(this, &ThisClass::HandleWorldTearDown);
	WorldCleanupHandle = FWorldDelegates::OnWorldCleanup.AddUObject(this, &ThisClass::HandleWorldCleanup);
	MapLoadedHandle = FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(this, &ThisClass::OnMapLoaded);
	PrepareBrushes();
}

void UARMenuFlowSubsystem::Deinitialize()
{
	FTSTicker::RemoveTicker(TickHandle);
	FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(MapLoadedHandle);
	FWorldDelegates::OnWorldBeginTearDown.Remove(WorldTearDownHandle);
	FWorldDelegates::OnWorldCleanup.Remove(WorldCleanupHandle);
	if (GEngine)
	{
		GEngine->OnTravelFailure().Remove(TravelFailureHandle);
	}
	if (InputProcessor && FSlateApplication::IsInitialized())
	{
		FSlateApplication::Get().UnregisterInputPreProcessor(InputProcessor);
	}
	InputProcessor.Reset();
	TrackPawn(nullptr);
	DetachLayers();
	Super::Deinitialize();
}

FString UARMenuFlowSubsystem::MapPackage(const UWorld* World)
{
	const FString Package = World ? World->GetOutermost()->GetName() : FString();
	return FPackageName::GetLongPackagePath(Package) + TEXT("/") +
		UWorld::RemovePIEPrefix(FPackageName::GetShortName(Package));
}

bool UARMenuFlowSubsystem::IsRoute(const UWorld* World, const TSoftObjectPtr<UWorld>& Target) const
{
	return World && !Target.IsNull() && MapPackage(World).Equals(Target.ToSoftObjectPath().GetLongPackageName(), ESearchCase::IgnoreCase);
}

bool UARMenuFlowSubsystem::Tick(float DeltaTime)
{
	UWorld* World = GetGameInstance()->GetWorld();
	APlayerController* PC = GetGameInstance()->GetFirstLocalPlayerController(World);
	if (!World || !World->HasBegunPlay() || !PC || !GetGameInstance()->GetGameViewportClient())
	{
		return true;
	}

	if (World != ActiveWorld.Get())
	{
		EnterWorld(*World, *PC);
	}
	if (!bManagedWorld)
	{
		return true;
	}

	LocalController = PC;
	const double Now = FPlatformTime::Seconds();
	TrackPawn(Cast<AARPlayerCharacter>(PC->GetPawn()));
	if (AARPlayerCharacter* Pawn = ActivePawn.Get())
	{
		if (Pawn->GetTopDownCamera() != ConfiguredCamera.Get())
		{
			ApplyAspect(Applied.Aspect);
		}
	}
	if (bDeathPending && Travel == ETravel::None)
	{
		ShowDeath(Now);
	}
	if (Page == EPage::ConfirmVideo && Now >= VideoDeadline)
	{
		RejectVideo();
	}
	if (Travel != ETravel::None)
	{
		TickTravel(*World, Now);
	}
	UpdateBrushes(Now);
	return true;
}

void UARMenuFlowSubsystem::OnMapLoaded(UWorld* World)
{
	if (!World || World == ActiveWorld.Get() || World->GetGameInstance() != GetGameInstance() ||
		!GetGameInstance()->GetGameViewportClient())
	{
		return;
	}
	if (APlayerController* PC = GetGameInstance()->GetFirstLocalPlayerController(World))
	{
		EnterWorld(*World, *PC);
	}
}

void UARMenuFlowSubsystem::EnterWorld(UWorld& World, APlayerController& PC)
{
	DetachLayers();
	TrackPawn(nullptr);
	ActiveWorld = &World;
	LocalController = &PC;
	ConfiguredCamera.Reset();
	UserMix = nullptr;
	DeathAudio = nullptr;
	bMenuPausedWorld = false;
	bHasMenuInput = false;
	bDeathPending = false;
	Page = EPage::None;
	ParentPage = EPage::None;
	ErrorText = FText::GetEmpty();
	bMainWorld = World.GetAuthGameMode<AARMenuGameMode>() != nullptr || IsRoute(&World, Routes->MainMenuMap);
	bManagedWorld = World.GetNetMode() == NM_Standalone &&
		(bMainWorld || IsRoute(&World, Routes->PlayMap) || IsRoute(&World, Routes->DemoMap));
	if (!bManagedWorld)
	{
		UE_LOG(LogARMenu, Verbose, TEXT("Skipping menu flow in %s (net mode %d)"), *MapPackage(&World), World.GetNetMode());
		Travel = ETravel::None;
		return;
	}
	UE_LOG(LogARMenu, Display, TEXT("Preparing menu flow for %s"), *MapPackage(&World));

	if (!InputProcessor && FSlateApplication::IsInitialized())
	{
		const TWeakObjectPtr<UARMenuFlowSubsystem> WeakThis(this);
		InputProcessor = MakeShared<FMenuInputObserver>([WeakThis]
		{
			return WeakThis.IsValid() && WeakThis->HandleEscape();
		}, [WeakThis](const FPointerEvent& Event, bool bPressed)
		{
			if (auto* Menu = WeakThis.Get())
			{
				Menu->ObserveMenuPointer(Event, bPressed);
			}
		});
		FSlateApplication::Get().RegisterInputPreProcessor(InputProcessor);
	}

	if (const auto* Settings = Cast<UARMenuUserSettings>(UGameUserSettings::GetGameUserSettings()))
	{
		Applied = ReadOptions(*Settings);
		ApplyMix(Applied);
	}

	AttachLayers();
	if (bMainWorld)
	{
		SetPage(EPage::Main);
		RequestMainMusic();
	}
	if (Travel == ETravel::Opening)
	{
		if (!bMainWorld)
		{
			RestoreGameplayInput(PC);
		}
		CoverAlpha = 1.0f;
		PhaseAt = FPlatformTime::Seconds();
		Travel = bMainWorld ? ETravel::Revealing : ETravel::WaitingForRoom;
	}
	UE_LOG(LogARMenu, Display, TEXT("Activated menu flow for %s"), *MapPackage(&World));
}

void UARMenuFlowSubsystem::TrackPawn(AARPlayerCharacter* Pawn)
{
	if (Pawn == ActivePawn.Get())
	{
		return;
	}
	if (AARPlayerCharacter* Previous = ActivePawn.Get())
	{
		Previous->OnCharacterDeath.RemoveDynamic(this, &ThisClass::PlayerDied);
	}
	ActivePawn = Pawn;
	if (Pawn)
	{
		Pawn->OnCharacterDeath.AddUniqueDynamic(this, &ThisClass::PlayerDied);
		bDeathPending = Pawn->GetHealthComponent()->IsDead();
	}
}

void UARMenuFlowSubsystem::PlayerDied(AARBaseCharacter* Character, const FARCombatDamageResult& Damage)
{
	if (Character == ActivePawn.Get() && Page != EPage::Death)
	{
		bDeathPending = true;
	}
}

bool UARMenuFlowSubsystem::HandleEscape()
{
	if (!bManagedWorld || !Controller() || !FSlateApplication::IsInitialized())
	{
		return false;
	}
	const auto* Client = LayerViewport.Get();
	const auto Viewport = Client ? Client->GetGameViewportWidget() : nullptr;
	FSlateApplication& Slate = FSlateApplication::Get();
	if (!Viewport || Slate.GetActiveTopLevelWindow() != Slate.FindWidgetWindow(Viewport.ToSharedRef()))
	{
		return false;
	}
	if (Travel != ETravel::None || Page == EPage::Death || bDeathPending)
	{
		return true;
	}

	switch (Page)
	{
	case EPage::ConfirmVideo: RejectVideo(); return true;
	case EPage::ConfirmExit: CancelExit(); return true;
	case EPage::Options: CancelOptions(); return true;
	case EPage::Pause: Resume(); return true;
	case EPage::Main: return true;
	default: break;
	}
	AARPlayerCharacter* Pawn = ActivePawn.Get();
	if (!Pawn || (!Viewport->HasKeyboardFocus() && !Viewport->HasFocusedDescendants()) ||
		Pawn->GetUIManagerComponent()->IsScreenOpen())
	{
		return false;
	}
	const UARRoomTransitionSubsystem* Transition = UARRoomTransitionSubsystem::Get(Pawn);
	if (Pawn->IsGameplayInputManuallyBlocked() || (Transition && Transition->IsPresenting()))
	{
		return true;
	}
	Pause();
	return true;
}

void UARMenuFlowSubsystem::Pause()
{
	APlayerController* PC = Controller();
	if (!PC || ActiveWorld->IsPaused())
	{
		return;
	}
	bMenuPausedWorld = PC->SetPause(true);
	if (bMenuPausedWorld)
	{
		SetPage(EPage::Pause);
	}
}

void UARMenuFlowSubsystem::Resume()
{
	if (bMenuPausedWorld && Controller())
	{
		Controller()->SetPause(false);
	}
	bMenuPausedWorld = false;
	SetPage(EPage::None);
}

void UARMenuFlowSubsystem::ShowDeath(double Now)
{
	bDeathPending = false;
	if (Page == EPage::Options || Page == EPage::ConfirmVideo)
	{
		CancelOptions();
	}
	if (AARPlayerCharacter* Pawn = ActivePawn.Get())
	{
		Pawn->GetUIManagerComponent()->CloseCurrentScreen();
	}
	if (!ActiveWorld->IsPaused())
	{
		Controller()->SetPause(true);
	}
	if (UARMusicSubsystem* Music = ActiveWorld->GetSubsystem<UARMusicSubsystem>())
	{
		Music->RequestMusic(nullptr);
	}
	DeathAt = Now;
	DeathMusicSeconds = 0.0;
	if (Routes->DeathMusic && !Routes->DeathMusic->IsLooping())
	{
		DeathMusicSeconds = FMath::Max(0.0, static_cast<double>(Routes->DeathMusic->GetDuration()));
		DeathAudio = UGameplayStatics::CreateSound2D(ActiveWorld.Get(), Routes->DeathMusic);
		if (DeathAudio)
		{
			DeathAudio->SoundClassOverride = MusicSoundClass;
			DeathAudio->bIsUISound = true;
			DeathAudio->Play();
		}
	}
	bDeathFocusAssigned = false;
	SetPage(EPage::Death);
}

float UARMenuFlowSubsystem::DeathTitleOpacity(double Now) const
{
	const double BeatLength = DeathMusicSeconds > 0.0 ? DeathMusicSeconds : 2.4;
	return static_cast<float>(FMath::SmoothStep(BeatLength * 0.08, BeatLength * 0.68, Now - DeathAt));
}

bool UARMenuFlowSubsystem::CanReturnFromDeath(double Now) const
{
	return Now - DeathAt >= DeathReturnDelaySeconds;
}

void UARMenuFlowSubsystem::RestoreGameplayInput(APlayerController& PC)
{
	// Forward the press that acquires the viewport after menu release or world travel.
	PC.SetInputMode(FInputModeGameOnly().SetConsumeCaptureMouseDown(false));
	if (FSlateApplication::IsInitialized())
	{
		FSlateApplication::Get().SetAllUserFocusToGameViewport(EFocusCause::SetDirectly);
	}
}

void UARMenuFlowSubsystem::SetMenuInput(bool bEnable)
{
	APlayerController* PC = Controller();
	if (!PC || bEnable == bHasMenuInput)
	{
		return;
	}
	bHasMenuInput = bEnable;
	if (bEnable)
	{
		bSavedCursor = PC->bShowMouseCursor;
		PC->bShowMouseCursor = true;
		InstallMenuCursor();
		PC->SetInputMode(FInputModeUIOnly().SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock));
		return;
	}
	PC->bShowMouseCursor = bSavedCursor;
	ReleaseMenuCursor();
	RestoreGameplayInput(*PC);
}

void UARMenuFlowSubsystem::PlayMenuClick()
{
	AActor* Owner = ActivePawn.Get();
	UARCombatPresentationLibrary::PlayWeaponCue(Owner ? Owner : Controller(), TEXT("UI.Click"));
}

void UARMenuFlowSubsystem::SetPage(EPage NewPage)
{
	Page = NewPage;
	SetMenuInput(Page != EPage::None);
	BuildPage();
	FocusMenu();
}

void UARMenuFlowSubsystem::RequestExit()
{
	ParentPage = Page;
	SetPage(EPage::ConfirmExit);
}

void UARMenuFlowSubsystem::CancelExit()
{
	RequestedFocus = EMenuFocus::Quit;
	SetPage(ParentPage);
}

void UARMenuFlowSubsystem::ConfirmExit()
{
	if (bMainWorld)
	{
		UKismetSystemLibrary::QuitGame(this, Controller(), EQuitPreference::Quit, false);
		return;
	}
	TravelTo(Routes->MainMenuMap);
}

bool UARMenuFlowSubsystem::TravelTo(const TSoftObjectPtr<UWorld>& Target)
{
	if (Travel != ETravel::None)
	{
		return false;
	}
	const FString Package = Target.ToSoftObjectPath().GetLongPackageName();
	if (Package.IsEmpty() || !FPackageName::DoesPackageExist(Package))
	{
		RecoverTravel(FString::Printf(TEXT("Map package missing: %s"), *Package));
		return false;
	}
	Destination = Package;
	PhaseAt = FPlatformTime::Seconds();
	CoverUntil = PhaseAt + FadeOutSeconds;
	CoverAlpha = 0.0f;
	Travel = ETravel::Covering;
	if (UARMusicSubsystem* Music = ActiveWorld->GetSubsystem<UARMusicSubsystem>())
	{
		if (bMainWorld && Music->GetRequestedMusic())
		{
			const double TitleFade = FMath::Clamp(static_cast<double>(GetDefault<UARMusicSettings>()->FadeOutSeconds), 0.0, 10.0);
			CoverUntil = FMath::Max(CoverUntil, PhaseAt + TitleFade);
		}
		Music->RequestMusic(nullptr);
	}
	if (DeathAudio)
	{
		DeathAudio->FadeOut(static_cast<float>(FadeOutSeconds), 0.0f);
	}
	return true;
}

void UARMenuFlowSubsystem::TickTravel(UWorld& World, double Now)
{
	switch (Travel)
	{
	case ETravel::Covering:
		CoverAlpha = static_cast<float>(FMath::Clamp((Now - PhaseAt) / FadeOutSeconds, 0.0, 1.0));
		if (CoverAlpha >= 1.0f && Now >= CoverUntil)
		{
			PhaseAt = Now;
			Travel = ETravel::Opening;
		}
		break;
	case ETravel::Opening:
		if (!Destination.IsEmpty())
		{
			// Let at least one Slate frame paint the fully opaque cover before scheduling travel.
			const FString Map = MoveTemp(Destination);
			UGameplayStatics::OpenLevel(&World, FName(*Map));
		}
		else if (Now - PhaseAt > WaitForWorldSeconds)
		{
			RecoverTravel(TEXT("Timed out waiting for world travel."));
		}
		break;
	case ETravel::WaitingForRoom:
		if (const UARRoomTransitionSubsystem* Room = UARRoomTransitionSubsystem::Get(&World); Room && Room->IsPresenting())
		{
			if (Room->GetPhase() != EARRoomTransitionPhase::CoveringOut)
			{
				Travel = ETravel::None;
				CoverAlpha = 0.0f;
				if (Page == EPage::None && Controller())
				{
					RestoreGameplayInput(*Controller());
				}
			}
		}
		else if (Now - PhaseAt >= 0.5)
		{
			Travel = ETravel::Revealing;
			PhaseAt = Now;
		}
		break;
	case ETravel::Revealing:
		CoverAlpha = 1.0f - static_cast<float>(FMath::Clamp((Now - PhaseAt) / FadeInSeconds, 0.0, 1.0));
		if (CoverAlpha <= 0.0f)
		{
			Travel = ETravel::None;
			if (Page == EPage::None && Controller())
			{
				RestoreGameplayInput(*Controller());
			}
			else
			{
				FocusMenu();
			}
		}
		break;
	default: break;
	}
}

void UARMenuFlowSubsystem::HandleTravelFailure(UWorld* World, ETravelFailure::Type Failure, const FString& Reason)
{
	if (World == ActiveWorld.Get() && Travel == ETravel::Opening)
	{
		RecoverTravel(Reason);
	}
}

void UARMenuFlowSubsystem::RecoverTravel(const FString& Reason)
{
	UE_LOG(LogARMenu, Warning, TEXT("Menu travel failed: %s"), *Reason);
	Destination.Reset();
	CoverAlpha = 0.0f;
	Travel = ETravel::None;
	ErrorText = NSLOCTEXT("ARMenu", "TravelFailed", "레벨을 열 수 없습니다.");
	BuildPage();
	FocusMenu();
	if (bMainWorld && Routes && !Routes->MainMenuOST.IsNull())
	{
		RequestMainMusic();
	}
}

void UARMenuFlowSubsystem::HandleWorldCleanup(UWorld* World, bool bSessionEnded, bool bCleanupResources)
{
	if (World != ActiveWorld.Get())
	{
		return;
	}
	if (UserMix)
	{
		UGameplayStatics::PopSoundMixModifier(World, UserMix);
		UserMix = nullptr;
	}
	if (DeathAudio)
	{
		DeathAudio->Stop();
		DeathAudio = nullptr;
	}
}

void UARMenuFlowSubsystem::HandleWorldTearDown(UWorld* World)
{
	if (World == ActiveWorld.Get())
	{
		ReleaseMenuCursor();
	}
}

void UARMenuFlowSubsystem::RequestMainMusic()
{
	if (Routes->MainMenuOST.IsNull())
	{
		UE_LOG(LogARMenu, Display, TEXT("Main menu OST is unassigned in %s"), *GetNameSafe(Routes));
		return;
	}
	if (UARMusicSubsystem* Music = ActiveWorld->GetSubsystem<UARMusicSubsystem>())
	{
		Music->RequestMusicAsset(Routes->MainMenuOST);
	}
}
