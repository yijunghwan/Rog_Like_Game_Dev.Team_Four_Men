#include "Foundation/Player/ARPlayerController.h"

#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "Foundation/UI/ARResourceHUDWidget.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARRunHUDWidget.h"
#include "Components/InputComponent.h"
#include "Foundation/Components/ARCameraFollowComponent.h"
#include "InputCoreTypes.h"
#include "Camera/PlayerCameraManager.h"
#include "Presentation/AREnemyHealthBarWidget.h"

AARPlayerController::AARPlayerController()
{
	bShowMouseCursor = true;
	bEnableClickEvents = false;
	bEnableMouseOverEvents = false;
	ResourceHUDClass = TSoftClassPtr<UARResourceHUDWidget>(FSoftObjectPath(TEXT("/Game/Game/Tests/UI/WBP_TestResourceHUD.WBP_TestResourceHUD_C")));
}

void AARPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	if (InputComponent) InputComponent->BindAxisKey(EKeys::MouseWheelAxis, this, &AARPlayerController::HandleCameraZoom);
}

void AARPlayerController::HandleCameraZoom(float WheelDelta)
{
	if (!FMath::IsNearlyZero(WheelDelta))
		if (auto* Follow = GetPawn() ? GetPawn()->FindComponentByClass<UARCameraFollowComponent>() : nullptr) Follow->AddZoomInput(WheelDelta);
}

void AARPlayerController::UpdateCameraManager(float DeltaSeconds)
{
	Super::UpdateCameraManager(DeltaSeconds);
	if (PlayerCameraManager && GetPawn() && GetViewTarget() == GetPawn())
		if (const auto* Follow = GetPawn()->FindComponentByClass<UARCameraFollowComponent>())
		{
			FMinimalViewInfo View = PlayerCameraManager->GetCameraCacheView();
			if (Follow->CorrectBoundedView(View)) PlayerCameraManager->FillCameraCache(View);
		}
}

void AARPlayerController::BeginPlay()
{
	Super::BeginPlay();
	if (PlayerMappingContext)
	{
		if (UEnhancedInputLocalPlayerSubsystem* InputSubsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
		{
			InputSubsystem->AddMappingContext(PlayerMappingContext, MappingPriority);
		}
	}
	RefreshResourceHUD();
}

void AARPlayerController::RefreshResourceHUD()
{
	if (!IsLocalController() || !HasActorBegunPlay() || !bShowResourceHUD || !GetLocalPlayer()) return;
	UClass* DesiredClass=nullptr;
	if (const auto* Connection=GetPawn()?GetPawn()->FindComponentByClass<UARRunUIComponent>():nullptr)
		if (Connection->bEnabled && Connection->HUDClass) DesiredClass=Connection->HUDClass.Get();
	if (!DesiredClass) DesiredClass=ResourceHUDClass.IsNull()?nullptr:ResourceHUDClass.LoadSynchronous();
	if (!DesiredClass) DesiredClass=UARResourceHUDWidget::StaticClass();
	if (ResourceHUD && ResourceHUD->GetClass()!=DesiredClass) { ResourceHUD->RemoveFromParent(); ResourceHUD=nullptr; }
	if (!ResourceHUD)
	{
		ResourceHUD = CreateWidget<UARResourceHUDWidget>(this, DesiredClass);
		if (ResourceHUD) ResourceHUD->AddToViewport(10);
	}
	if (ResourceHUD) ResourceHUD->ObservePawn(GetPawn());
	if (!EnemyHealthBars)
	{
		EnemyHealthBars = CreateWidget<UAREnemyHealthBarStackWidget>(this);
		if (EnemyHealthBars)
		{
			EnemyHealthBars->SetVisibility(ESlateVisibility::HitTestInvisible);
			EnemyHealthBars->AddToPlayerScreen(9);
		}
	}
}

void AARPlayerController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	RefreshResourceHUD();
}

void AARPlayerController::OnRep_Pawn()
{
	Super::OnRep_Pawn();
	RefreshResourceHUD();
}

void AARPlayerController::OnUnPossess()
{
	Super::OnUnPossess();
	if (ResourceHUD) ResourceHUD->ObservePawn(nullptr);
}

void AARPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (EnemyHealthBars)
	{
		EnemyHealthBars->RemoveFromParent();
		EnemyHealthBars = nullptr;
	}
	if (ResourceHUD)
	{
		ResourceHUD->ObservePawn(nullptr);
		ResourceHUD->RemoveFromParent();
		ResourceHUD = nullptr;
	}
	Super::EndPlay(EndPlayReason);
}

bool AARPlayerController::ProjectMouseToGameplayPlane(float PlaneZ, FVector& WorldPoint) const
{
	FVector WorldOrigin;
	FVector WorldDirection;
	if (!DeprojectMousePositionToWorld(WorldOrigin, WorldDirection) || FMath::IsNearlyZero(WorldDirection.Z))
	{
		return false;
	}
	const float Distance = (PlaneZ - WorldOrigin.Z) / WorldDirection.Z;
	if (Distance < 0.0f)
	{
		return false;
	}
	WorldPoint = WorldOrigin + WorldDirection * Distance;
	return true;
}

void AARPlayerController::SetGameplayUIInputMode(bool bUIOpen)
{
	if (bUIOpen)
	{
		FInputModeGameAndUI InputMode;
		InputMode.SetHideCursorDuringCapture(false);
		InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		SetInputMode(InputMode);
	}
	else
	{
		SetInputMode(FInputModeGameOnly());
	}
	bShowMouseCursor = true;
}
