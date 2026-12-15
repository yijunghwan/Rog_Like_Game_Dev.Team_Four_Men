#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
// 0.11.0.1 S-A: 상자 없음 후보(저장·복원), 유물 칸 +3 보상(1회·저장·복원), 진화 정령 대화 회복(1회).
#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Acquisition/ARWorldRewardChest.h"
#include "Acquisition/ARPassiveSlotReward.h"
#include "Acquisition/ARFacilityServiceComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Combat/ARDamageTypes.h"

namespace ARPatch01101Tests
{
	struct FScope
	{
		UWorld* World; AARPlayerCharacter* Player;
		FScope()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false,
				FName(*FString::Printf(TEXT("ARPatch01101_%s"), *FGuid::NewGuid().ToString(EGuidFormats::Digits))), GetTransientPackage());
			World->AddToRoot(); GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
			Player = Spawn<AARPlayerCharacter>();
			Player->DispatchBeginPlay();
		}
		template <typename T> T* Spawn()
		{
			FActorSpawnParameters Params; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			return World->SpawnActor<T>(FVector::ZeroVector, FRotator::ZeroRotator, Params);
		}
		~FScope()
		{
			Player->RouteEndPlay(EEndPlayReason::EndPlayInEditor);
			GEngine->DestroyWorldContext(World); World->DestroyWorld(false); World->RemoveFromRoot();
		}
	};
	FARChestCandidate Candidate(const TCHAR* Id, double Weight, bool bNoChest)
	{
		FARChestCandidate C; C.Selection.Id = Id; C.Selection.Weight = Weight; C.bNoChest = bNoChest; return C;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARNoChestCandidateTest, "AR.Acquisition.Chest.NoChestCandidate",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARNoChestCandidateTest::RunTest(const FString& Parameters)
{
	using namespace ARPatch01101Tests;
	FScope S;
	AARChestSelector* A = S.Spawn<AARChestSelector>();
	A->Candidates = { Candidate(TEXT("NoChest"), 100, true) };
	TestTrue(TEXT("상자 없음 후보만 있어도 준비 성공"), A->PrepareMapReward_Implementation(NAME_None, nullptr, nullptr));
	TestTrue(TEXT("상자 없음이 뽑힘"), A->IsNoChestSelected());
	TestNull(TEXT("상자를 만들지 않음"), A->GetChest());
	UARMapActorState* Saved = nullptr;
	TestTrue(TEXT("빈 결과 저장"), A->CaptureMapActorState_Implementation(GetTransientPackage(), Saved));
	const UARChestSelectorState* State = Cast<UARChestSelectorState>(Saved);
	TestTrue(TEXT("저장 = 상자 없음 · 소비됨"), State && State->bNoChest && State->bConsumed && State->SelectedClass.IsNull());
	AARChestSelector* B = S.Spawn<AARChestSelector>();
	B->Candidates = A->Candidates;
	TestTrue(TEXT("빈 결과 복원"), B->RestoreMapActorState_Implementation(Saved));
	TestTrue(TEXT("복원 뒤에도 상자 없음(다시 굴리지 않음)"), B->IsNoChestSelected() && !B->GetChest());
	AARChestSelector* Bad = S.Spawn<AARChestSelector>();
	Bad->Candidates = { Candidate(TEXT("Missing"), 100, false) };
	TestFalse(TEXT("상자 BP 없는 보통 후보는 설정 오류 그대로"), Bad->PrepareMapReward_Implementation(NAME_None, nullptr, nullptr));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPassiveSlotRewardTest, "AR.Acquisition.PassiveSlotReward.ClaimOnce",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPassiveSlotRewardTest::RunTest(const FString& Parameters)
{
	using namespace ARPatch01101Tests;
	FScope S;
	AARPassiveSlotReward* A = S.Spawn<AARPassiveSlotReward>();
	TestTrue(TEXT("설정 없는 보상 준비"), A->PrepareMapReward_Implementation(NAME_None, nullptr, nullptr));
	const int32 Before = S.Player->GetMaxPassiveRelicCount();
	const FARRequestStatus First = A->Interact_Implementation(S.Player);
	TestTrue(TEXT("첫 획득 성공"), First.IsSuccess());
	TestEqual(TEXT("유물 칸 +3"), S.Player->GetMaxPassiveRelicCount(), Before + 3);
	TestTrue(TEXT("소비됨"), A->IsConsumed());
	const FARRequestStatus Second = A->Interact_Implementation(S.Player);
	TestFalse(TEXT("두 번째는 거절"), Second.IsSuccess());
	TestEqual(TEXT("두 번 지급 안 됨"), S.Player->GetMaxPassiveRelicCount(), Before + 3);
	UARMapActorState* Saved = nullptr;
	TestTrue(TEXT("상태 저장"), A->CaptureMapActorState_Implementation(GetTransientPackage(), Saved));
	TestTrue(TEXT("저장 = 소비됨"), Saved && Saved->bConsumed);
	AARPassiveSlotReward* B = S.Spawn<AARPassiveSlotReward>();
	TestTrue(TEXT("재방문 복원"), B->PrepareMapReward_Implementation(NAME_None, nullptr, Saved));
	FText Reason;
	TestTrue(TEXT("복원된 보상은 상호작용 불가"), B->IsConsumed() && !B->CanInteract_Implementation(S.Player, Reason));
	TestEqual(TEXT("재방문해도 칸 그대로"), S.Player->GetMaxPassiveRelicCount(), Before + 3);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAREvolutionTalkHealTest, "AR.Acquisition.Facility.EvolutionTalkHealOnce",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FAREvolutionTalkHealTest::RunTest(const FString& Parameters)
{
	using namespace ARPatch01101Tests;
	FScope S;
	AActor* Npc = S.Spawn<AActor>();
	auto* Service = NewObject<UARFacilityServiceComponent>(Npc);
	Service->RegisterComponent();
	auto* Health = S.Player->GetHealthComponent();
	auto Hurt = [&]()
	{
		FARCombatDamageResult Damage; Damage.Outcome = EARDamageOutcome::Applied;
		Damage.FinalDamage = Damage.HealthDamage = FMath::Min(30.f, Health->GetCurrentHealth() - 1.f);
		Health->ApplyResolvedDamage(Damage);
	};
	Hurt();
	const float Max = Health->GetMaxHealth();
	TestTrue(TEXT("체력이 깎임"), Health->GetCurrentHealth() < Max);
	// Open은 보상 목록 비동기 준비를 기다리므로, Open이 부르는 대화 회복 함수를 직접 검사한다
	TestTrue(TEXT("첫 대화 회복"), Service->TryEvolutionTalkHeal(S.Player));
	TestEqual(TEXT("대화 시작 때 체력 가득"), Health->GetCurrentHealth(), Max);
	TestTrue(TEXT("대화 회복 기록"), Service->GetRecord().bTalkHealed);
	Hurt();
	const float Hurt2 = Health->GetCurrentHealth();
	TestFalse(TEXT("두 번째 대화는 회복 없음"), Service->TryEvolutionTalkHeal(S.Player));
	TestEqual(TEXT("두 번째 대화 뒤 체력 그대로"), Health->GetCurrentHealth(), Hurt2);
	return true;
}
#endif
