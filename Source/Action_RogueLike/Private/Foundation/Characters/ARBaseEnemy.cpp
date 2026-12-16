#include "Foundation/Characters/ARBaseEnemy.h"

#include "Foundation/AI/ARAIController.h"
#include "Presentation/AREnemyHealthBarComponent.h"
#include "EngineUtils.h"

AARBaseEnemy::AARBaseEnemy()
{
	EnemyHealthBar = CreateDefaultSubobject<UAREnemyHealthBarComponent>(TEXT("EnemyHealthBar"));
	CombatTeam = EARCombatTeam::Enemy;
	AIControllerClass = AARAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
}

void AARBaseEnemy::BeginPlay()
{
	Super::BeginPlay();
	if (MaxAliveOfSameClass <= 0 || !GetWorld()) return;
	// 1.0.3.1: 같은 클래스가 최대 수를 넘으면 가장 오래된 것(먼저 생긴 것)부터 없앤다
	TArray<AARBaseEnemy*> Same;
	for (TActorIterator<AARBaseEnemy> It(GetWorld()); It; ++It)
		if (*It != this && It->GetClass() == GetClass() && !It->IsActorBeingDestroyed()) Same.Add(*It);
	const int32 Excess = Same.Num() + 1 - MaxAliveOfSameClass;
	if (Excess <= 0) return;
	Same.Sort([](const AARBaseEnemy& A, const AARBaseEnemy& B) { return A.GetGameTimeSinceCreation() > B.GetGameTimeSinceCreation(); });
	for (int32 I = 0; I < Excess && I < Same.Num(); ++I) Same[I]->Destroy();
}

