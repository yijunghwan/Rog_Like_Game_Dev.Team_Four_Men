#include "Map/ARRoomTransitionSubsystem.h"
#include "Map/ARRoomTransitionWidget.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/UObjectGlobals.h"

UARRoomTransitionSettings::UARRoomTransitionSettings()
{
	MovingText = FText::FromString(TEXT("이동중"));
	FloorFormat = FText::FromString(TEXT("{0}층"));
	Font = FSoftObjectPath(TEXT("/Game/Game/UI/Fonts/FF_Galmuri11_Font.FF_Galmuri11_Font"));
	RunnerFlipbook = FSoftObjectPath(TEXT("/Game/Game/Art/Characters/Player/PixelV04/Flipbooks/Run/FB_Player_Run_E.FB_Player_Run_E"));
	DustFlipbook = FSoftObjectPath(TEXT("/Game/Game/Art/Characters/Player/GroundDust/Flipbooks/FB_Dust_Run_E.FB_Dust_Run_E"));
}

bool UARRoomTransitionSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE) && Super::ShouldCreateSubsystem(Outer);
}

TStatId UARRoomTransitionSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UARRoomTransitionSubsystem, STATGROUP_Tickables); }

UARRoomTransitionSubsystem* UARRoomTransitionSubsystem::Get(const UObject* WorldContext)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	return World ? World->GetSubsystem<UARRoomTransitionSubsystem>() : nullptr;
}

bool UARRoomTransitionSubsystem::CanPresent() const
{
	const UWorld* World = GetWorld();
	return GetDefault<UARRoomTransitionSettings>()->bEnabled && World && World->GetGameViewport() && World->GetFirstPlayerController() && World->GetFirstPlayerController()->IsLocalController();
}

void UARRoomTransitionSubsystem::Deinitialize()
{
	if (Widget) { Widget->RemoveFromParent(); Widget = nullptr; }
	Phase = EARRoomTransitionPhase::None; Runtime.Reset();
	Super::Deinitialize();
}

bool UARRoomTransitionSubsystem::EnsureWidget()
{
	if (Widget) return true;
	UWorld* World = GetWorld(); if (!World) return false;
	const auto* Settings = GetDefault<UARRoomTransitionSettings>();
	UClass* Class = Settings->WidgetClass.IsValid() ? Settings->WidgetClass.TryLoadClass<UARRoomTransitionWidget>() : nullptr;
	if (!Class) Class = UARRoomTransitionWidget::StaticClass();
	APlayerController* PC = World->GetFirstPlayerController();
	Widget = PC ? CreateWidget<UARRoomTransitionWidget>(PC, Class) : CreateWidget<UARRoomTransitionWidget>(World, Class);
	if (!Widget) return false;
	Widget->AddToViewport(Settings->ViewportZOrder);
	Widget->SetBlackAlpha(0); Widget->SetLoadingVisible(false, 1);
	return true;
}

void UARRoomTransitionSubsystem::SetAlpha(float Alpha) { if (Widget) Widget->SetBlackAlpha(FMath::Clamp(Alpha, 0.f, 1.f)); }

void UARRoomTransitionSubsystem::BeginTransition(UARMapRuntimeComponent* InRuntime, FGuid Id, int32 TargetFloor, bool bInstantCover, bool bFloorChange)
{
	const double Now = FPlatformTime::Seconds();
	if (!EnsureWidget()) return;
	Runtime = InRuntime; RequestId = Id; AcceptedAt = Now; PhaseStart = Now; LastTickAt = Now;
	Current = {}; Current.Serial = ++Serial; Current.bFloorChange = bFloorChange;
	StableFrames = 0; CoveredFrames = 0; bLoadingShown = false; bStageWasSuccessful = false;
	Widget->SetLoadingVisible(false, FMath::Max(1, TargetFloor));
	Floor = FMath::Max(1, TargetFloor);
	if (bInstantCover || GetDefault<UARRoomTransitionSettings>()->FadeOutSeconds <= 0)
	{ SetAlpha(1); Phase = EARRoomTransitionPhase::Covered; BlackAt = Now; Current.BlackMs = 0; }
	else Phase = EARRoomTransitionPhase::CoveringOut;
}

void UARRoomTransitionSubsystem::NotifyStageStarted(FGuid Id)
{
	if (Id != RequestId || Phase == EARRoomTransitionPhase::None) return;
	Phase = EARRoomTransitionPhase::Staging;
	Current.StageStartMs = Ms(FPlatformTime::Seconds());
}

void UARRoomTransitionSubsystem::NotifyStaged(FGuid Id, bool bSucceeded, const FString& RoomName, double AssetWaitSeconds)
{
	if (Id != RequestId || Phase == EARRoomTransitionPhase::None) return;
	const double Now = FPlatformTime::Seconds();
	Current.Room = RoomName; Current.AssetWaitMs = float(AssetWaitSeconds * 1000.0);
	if (Current.StageStartMs < 0) Current.StageStartMs = Ms(Now);
	Current.StageEndMs = Ms(Now); bStageWasSuccessful = bSucceeded;
	if (!bSucceeded) return; // NotifyRequestFinished reveals.
	Phase = EARRoomTransitionPhase::Settling; StagedAt = Now; StableFrames = 0;
	LastTickAt = Now; // The staging frame itself is not a settle frame.
}

void UARRoomTransitionSubsystem::NotifyRequestFinished(FGuid Id, bool bSucceeded)
{
	if (Id != RequestId || Phase == EARRoomTransitionPhase::None || bSucceeded) return;
	const double Now = FPlatformTime::Seconds();
	Current.bSucceeded = false; Current.ReadyLimitedBy = TEXT("failed");
	ShowLoading(false, Now); BeginReveal(Now);
}

void UARRoomTransitionSubsystem::ShowLoading(bool bShow, double Now)
{
	if (bShow == bLoadingShown || !Widget) return;
	bLoadingShown = bShow;
	if (bShow) { LoadingOnAt = Now; Current.LoadingOnMs = Ms(Now); }
	else Current.LoadingOffMs = Ms(Now);
	Widget->SetLoadingVisible(bShow, Floor);
}

void UARRoomTransitionSubsystem::BeginReveal(double Now)
{
	Phase = EARRoomTransitionPhase::RevealingIn; PhaseStart = Now;
	if (GetDefault<UARRoomTransitionSettings>()->FadeInSeconds <= 0) { SetAlpha(0); Finish(Now); }
}

void UARRoomTransitionSubsystem::Finish(double Now)
{
	Phase = EARRoomTransitionPhase::None; SetAlpha(0);
	Current.RevealedMs = Ms(Now);
	Last = Current;
	if (UARMapRuntimeComponent* Map = Runtime.Get()) Map->NotifyPresentationRevealed(RequestId, Current.bSucceeded);
}

void UARRoomTransitionSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const auto* S = GetDefault<UARRoomTransitionSettings>();
	// Background floor preload: give async loading extra time (much more while the screen is black and a room waits for it).
	if (const UARMapRuntimeComponent* Loading = Runtime.Get(); Loading && Loading->GetPendingPreloadCount() > 0)
	{
		const float BudgetMs = Loading->IsWaitingForRoomAssets() ? S->BlackLoadBudgetMs : S->BackgroundLoadBudgetMs;
		if (BudgetMs > 0 && IsAsyncLoading()) ProcessAsyncLoading(true, false, BudgetMs / 1000.0);
	}
	if (Phase == EARRoomTransitionPhase::None) return;
	const double Now = FPlatformTime::Seconds();
	const float FrameMs = float((Now - LastTickAt) * 1000.0); LastTickAt = Now;
	UARMapRuntimeComponent* Map = Runtime.Get();
	if (!Map || !Widget) { Phase = EARRoomTransitionPhase::None; SetAlpha(0); if (Widget) Widget->SetLoadingVisible(false, Floor); return; }

	if (Phase == EARRoomTransitionPhase::CoveringOut)
	{
		const float A = S->FadeOutSeconds > 0 ? float((Now - PhaseStart) / S->FadeOutSeconds) : 1.f;
		SetAlpha(A);
		const auto* Player = Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
		if (Player && Player->GetHealthComponent() && Player->GetHealthComponent()->IsDead())
		{ Map->CancelMapRequest(RequestId); return; } // Finish(false) → NotifyRequestFinished → reveal.
		if (A >= 1.f) { Phase = EARRoomTransitionPhase::Covered; BlackAt = Now; Current.BlackMs = Ms(Now); CoveredFrames = 0; }
		return;
	}
	if (Phase == EARRoomTransitionPhase::RevealingIn)
	{
		const float A = S->FadeInSeconds > 0 ? 1.f - float((Now - PhaseStart) / S->FadeInSeconds) : 0.f;
		SetAlpha(A);
		if (A <= 0.f) Finish(Now);
		return;
	}

	// Covered / Staging / Settling: the screen is black.
	if (Phase != EARRoomTransitionPhase::Covered) Current.LongestBlackFrameMs = FMath::Max(Current.LongestBlackFrameMs, FrameMs);
	if (!bLoadingShown && Now - BlackAt > S->LoadingDelaySeconds) ShowLoading(true, Now);
	if (bLoadingShown) Widget->TickLoading(Now - LoadingOnAt);

	if (Phase == EARRoomTransitionPhase::Covered)
	{
		// Let one fully black frame reach the screen before the heavy room swap runs in a later tick.
		if (++CoveredFrames == 2) Map->NotifyScreenCovered(RequestId);
		return;
	}
	if (Phase != EARRoomTransitionPhase::Settling) return;

	StableFrames = FrameMs <= S->StableFrameMaxMs ? StableFrames + 1 : 0;
	const bool bCapped = Now - StagedAt >= S->MaxStableWaitSeconds;
	const bool bStable = StableFrames >= S->StableFrameCount || bCapped;
	if (bStable && Current.StableMs < 0) { Current.StableMs = Ms(Now); Current.bStableCapped = bCapped && StableFrames < S->StableFrameCount; }
	const bool bMinBlack = Now - BlackAt >= S->MinBlackSeconds;
	const bool bMinShow = !bLoadingShown || Now - LoadingOnAt >= S->LoadingMinShowSeconds;
	if (!(bStable && bMinBlack && bMinShow)) return;

	// Which condition ended last (for the timing log).
	const float StageEnd = Current.StageEndMs, Stable = Current.StableMs, MinBlackAt = Ms(BlackAt + S->MinBlackSeconds);
	const float MinShowAt = bLoadingShown ? Ms(LoadingOnAt + S->LoadingMinShowSeconds) : -1;
	float Latest = StageEnd; Current.ReadyLimitedBy = Current.AssetWaitMs > 1 ? TEXT("assets") : TEXT("stage");
	if (Stable > Latest) { Latest = Stable; Current.ReadyLimitedBy = Current.bStableCapped ? TEXT("stable-cap") : TEXT("stable"); }
	if (MinBlackAt > Latest) { Latest = MinBlackAt; Current.ReadyLimitedBy = TEXT("min-black"); }
	if (MinShowAt > Latest) { Latest = MinShowAt; Current.ReadyLimitedBy = TEXT("min-show"); }
	Current.ReadyMs = Ms(Now); Current.bSucceeded = true;
	ShowLoading(false, Now);
	if (S->bLogReadyTimings)
		UE_LOG(LogTemp, Log, TEXT("Map room ready: room=%s floorChange=%d black=%.0f stage=%.0f-%.0f assetWait=%.0f stable=%.0f%s ready=%.0f by=%s loading=%.0f-%.0f longestBlackFrame=%.0f (ms from request)"),
			*Current.Room, Current.bFloorChange, Current.BlackMs, Current.StageStartMs, Current.StageEndMs, Current.AssetWaitMs, Current.StableMs,
			Current.bStableCapped ? TEXT("(cap)") : TEXT(""), Current.ReadyMs, *Current.ReadyLimitedBy, Current.LoadingOnMs, Current.LoadingOffMs, Current.LongestBlackFrameMs);
	Map->NotifyPresentationReady(RequestId);
	BeginReveal(Now);
}

FARRoomTransitionTimings UARRoomTransitionLibrary::GetLastRoomTransitionTimings(const UObject* WorldContext)
{
	const auto* T = UARRoomTransitionSubsystem::Get(WorldContext); return T ? T->GetLastTimings() : FARRoomTransitionTimings();
}
EARRoomTransitionPhase UARRoomTransitionLibrary::GetRoomTransitionPhase(const UObject* WorldContext)
{
	const auto* T = UARRoomTransitionSubsystem::Get(WorldContext); return T ? T->GetPhase() : EARRoomTransitionPhase::None;
}
