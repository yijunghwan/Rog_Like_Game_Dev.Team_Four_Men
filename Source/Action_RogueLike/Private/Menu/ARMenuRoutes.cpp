#include "Menu/ARMenuRoutes.h"

ASpectatorPawn* AARMenuPlayerController::SpawnSpectatorPawn()
{
	return nullptr;
}

AARMenuGameMode::AARMenuGameMode()
{
	PlayerControllerClass = AARMenuPlayerController::StaticClass();
	DefaultPawnClass = nullptr;
	HUDClass = nullptr;
}

void AARMenuGameMode::RestartPlayer(AController* NewPlayer)
{
	// The title screen uses the local controller and has no gameplay pawn.
}
