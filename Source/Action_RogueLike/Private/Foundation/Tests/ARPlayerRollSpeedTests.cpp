#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Components/ARActionComponent.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPlayerRollSpeedTest, "AR.Foundation.Player.RollSpeed",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPlayerRollSpeedTest::RunTest(const FString& Parameters)
{
	TestEqual(TEXT("Persisted RollDistance"), uint8(EARStatType::RollDistance), uint8(40));
	TestEqual(TEXT("Persisted RollEvasionDuration"), uint8(EARStatType::RollEvasionDuration), uint8(41));
	TestEqual(TEXT("Persisted MaxMana"), uint8(EARStatType::MaxMana), uint8(42));
	TestEqual(TEXT("RollSpeed appended"), uint8(EARStatType::RollSpeed), uint8(53));
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, NAME_None, GetTransientPackage());
	World->AddToRoot(); GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	AARPlayerCharacter* P = World->SpawnActor<AARPlayerCharacter>(); P->DispatchBeginPlay();
	P->GetStatsComponent()->SetBaseStat(EARStatType::RollCooldown, 0); P->GetStatsComponent()->SetBaseStat(EARStatType::RollStaminaCost, 0);
	TestFalse(TEXT("Existing pawn opts out"), P->bUseRollSpeedStat);
	TestEqual(TEXT("Legacy duration preserved"), P->GetCalculatedRollDuration(), .2f);
	P->bUseRollSpeedStat = true;
	for (float Speed : {350.f, 700.f, 1400.f})
	{
		P->GetStatsComponent()->SetBaseStat(EARStatType::RollSpeed, Speed);
		TestEqual(TEXT("Duration = distance/speed"), P->GetCalculatedRollDuration(), 350.f / Speed);
		TestTrue(TEXT("Accepted"), P->TryStartRoll());
		const auto Motion = P->GetCharacterMovement()->GetRootMotionSourceByID(P->RollRootMotionId);
		TestTrue(TEXT("Real motion duration"), Motion.IsValid() && FMath::IsNearlyEqual(Motion->Duration, 350.f / Speed));
		P->GetStatsComponent()->SetBaseStat(EARStatType::RollSpeed, 2000);
		TestTrue(TEXT("In-flight snapshot preserved"), Motion.IsValid() && FMath::IsNearlyEqual(Motion->Duration, 350.f / Speed));
		P->GetActionComponent()->CancelAction(P->ActiveRollHandle, EARActionCancelReason::Death);
		TestFalse(TEXT("Cancelled clears roll"), P->IsRolling());
		TestEqual(TEXT("Cancelled clears progress"), P->GetActiveRollProgress(), 0.f);
	}
	P->GetStatsComponent()->SetBaseStat(EARStatType::RollSpeed, 0);
	TestFalse(TEXT("Zero speed rejected without action"), P->TryStartRoll());
	P->GetStatsComponent()->SetBaseStat(EARStatType::RollSpeed, -10);
	TestEqual(TEXT("Negative final speed clamped"), P->GetStatsComponent()->GetFinalStat(EARStatType::RollSpeed), 0.f);
	P->GetStatsComponent()->SetBaseStat(EARStatType::RollSpeed, 700);
	P->GetStatsComponent()->SetBaseStat(EARStatType::RollDistance, 700);
	TestEqual(TEXT("Changed distance used by next roll"), P->GetCalculatedRollDuration(), 1.f);
	// RollCooldown stat: milliseconds (1000 = 1 Player second), counted from the roll's end or cancel.
	TestEqual(TEXT("RollCooldown appended"), uint8(EARStatType::RollCooldown), uint8(55));
	TestEqual(TEXT("Default roll cooldown 500 ms"), GetDefault<UARStatsComponent>()->GetBaseStat(EARStatType::RollCooldown), 500.f);
	P->GetStatsComponent()->SetBaseStat(EARStatType::RollCooldown, 1000);
	TestEqual(TEXT("1000 ms = 1 s"), P->GetRollCooldownSeconds(), 1.f);
	TestTrue(TEXT("Roll accepted"), P->TryStartRoll());
	P->GetActionComponent()->CancelAction(P->ActiveRollHandle, EARActionCancelReason::Death);
	TestTrue(TEXT("Cooldown from stat after roll end"), FMath::IsNearlyEqual(P->GetRollCooldownRemaining(), 1.f, .01f));
	TestFalse(TEXT("Roll blocked during cooldown"), P->TryStartRoll());
	P->GetStatsComponent()->SetBaseStat(EARStatType::RollCooldown, -50);
	TestEqual(TEXT("Negative cooldown clamped"), P->GetRollCooldownSeconds(), 0.f);
	P->RouteEndPlay(EEndPlayReason::EndPlayInEditor); GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false); World->RemoveFromRoot(); return true;
}
#endif
