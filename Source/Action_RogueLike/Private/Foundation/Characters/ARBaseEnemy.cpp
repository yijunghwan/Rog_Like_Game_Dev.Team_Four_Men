#include "Foundation/Characters/ARBaseEnemy.h"

#include "Foundation/AI/ARAIController.h"
#include "Presentation/AREnemyHealthBarComponent.h"

AARBaseEnemy::AARBaseEnemy()
{
	EnemyHealthBar = CreateDefaultSubobject<UAREnemyHealthBarComponent>(TEXT("EnemyHealthBar"));
	CombatTeam = EARCombatTeam::Enemy;
	AIControllerClass = AARAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
}

