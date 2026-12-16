#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
// 1.0.1.1.2 유물·맵 C++ 자동 테스트. 임시 월드·임시 DA로 규칙만 검사한다(실제 에셋은 바꾸지 않는다).
// - 껍질: 유물마다 더하지 않고 최댓값(2) + 세트 2·3·4개 +1/+2/+3 → 1~4개 = 2·3·4·5 (세트 단계는 임시 세트 S98로 주입했다가 되돌린다)
// - N181 유리칼: 층별 500 · 2,000 · 4,000 · 4,000
// - N206 되받이칼: 회피 0.4초 · 감소 0.3초 · 쿨 0.7초 · 돌진 AP 1500%
// - 맵: 1층 시작방 무기 없음 → 문 잠금 판정, 진화소 다음 층 게이트 막힘·열림
#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Relics/ARRelicBehaviorsB.h"
#include "Relics/ARRelicPresentation.h"
#include "Relics/ARRelicRules.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapTravelNPC.h"

namespace ARPatch10112
{
	struct FScope
	{
		UWorld* World;
		AARPlayerCharacter* Player;
		UARRelicRuleSubsystem* Rules;
		FScope()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false,
				FName(*FString::Printf(TEXT("ARPatch10112_%s"), *FGuid::NewGuid().ToString(EGuidFormats::Digits))), GetTransientPackage());
			World->AddToRoot();
			GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			Player = World->SpawnActor<AARPlayerCharacter>(FVector::ZeroVector, FRotator::ZeroRotator, Params);
			Player->DispatchBeginPlay();
			Rules = World->GetSubsystem<UARRelicRuleSubsystem>();
			if (Rules) { Rules->SetPlayerOverrideForTest(Player); Rules->bHeadlessRemovalForTest = true; Rules->TickRulesForTest(0.f); }
		}
		~FScope()
		{
			Player->RouteEndPlay(EEndPlayReason::EndPlayInEditor);
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
			World->RemoveFromRoot();
		}
	};

	UARItemDefinition* Item(FGameplayTag Type, int32 Id, FName Name = NAME_None)
	{
		auto* D = NewObject<UARItemDefinition>(GetTransientPackage(), Name);
		D->ItemTypeTag = Type; D->ItemId = Id;
		D->RuntimeBehaviorClass = UARLoadoutItemInstance::StaticClass();
		return D;
	}

	/** 유물 연출 설정 DA에 임시 세트를 넣고, 범위를 벗어나면 꼭 되돌린다(에셋은 저장하지 않는다). */
	struct FTempSet
	{
		UARRelicPresentationSettings* Settings = nullptr;
		FName Id;
		FTempSet(FName InId, const TArray<int32>& StageCounts) : Id(InId)
		{
			Settings = UARRelicPresentationLibrary::GetSettings();
			if (!Settings) return;
			FARRelicSetInfo Set; Set.SetId = Id; Set.MemberCount = 4;
			for (int32 Count : StageCounts)
			{
				FARRelicSetStage Stage; Stage.Count = Count;
				FARRelicSetStageRule Rule; Rule.Kind = EARRelicSetRuleKind::ShellStacksOnEnter; Rule.Amount = 1;
				Stage.Rules.Add(Rule);
				Set.Stages.Add(Stage);
			}
			Settings->Sets.Add(Set);
		}
		~FTempSet() { if (Settings) Settings->Sets.RemoveAll([this](const FARRelicSetInfo& S) { return S.SetId == Id; }); }
	};
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPatch10112ShellTest, "AR.Relic.Patch10112.ShellMaxPlusSet", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPatch10112ShellTest::RunTest(const FString&)
{
	using namespace ARPatch10112;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	// 세트 S19 1.0.1.1.3 값과 같은 모양: 2개 +1 · 3개 +1 · 4개 +1(누적 +1/+2/+3)
	FTempSet Set(TEXT("S98"), { 2, 3, 4 });
	if (!TestNotNull(TEXT("유물 연출 설정 DA"), Set.Settings)) return false;
	const int32 Expected[] = { 2, 3, 4, 5 };
	for (int32 N = 1; N <= 4; ++N)
	{
		auto* D = Item(ARGameplayTags::Item_Type_PassiveRelic, 98000 + N);
		D->AdditionalTags = { TEXT("T2"), TEXT("Set.S98") };
		D->RelicRules.Shell.StacksOnCombatRoomEnter = 2;
		TestNotNull(FString::Printf(TEXT("껍질 유물 %d 지급"), N), S.Rules->GrantRelicDirect(D));
		S.Rules->TickRulesForTest(.1f);
		TestEqual(FString::Printf(TEXT("세트 수 %d"), N), S.Rules->GetSetCount(TEXT("S98")), N);
		S.Rules->SimulateRoomEnteredForTest(true);
		TestEqual(FString::Printf(TEXT("껍질 유물 %d개 → 입장 껍질"), N), S.Rules->GetShellStacks(), Expected[N - 1]);
		S.Rules->SimulateRoomClearedForTest();
		TestEqual(TEXT("클리어하면 0"), S.Rules->GetShellStacks(), 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPatch10112ShellNoSetTest, "AR.Relic.Patch10112.ShellMaxNoStacking", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPatch10112ShellNoSetTest::RunTest(const FString&)
{
	using namespace ARPatch10112;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	// 세트 없는 껍질 유물 둘(2 · 3)은 더하지 않고 큰 쪽
	auto* A = Item(ARGameplayTags::Item_Type_PassiveRelic, 98101); A->RelicRules.Shell.StacksOnCombatRoomEnter = 2;
	auto* B = Item(ARGameplayTags::Item_Type_PassiveRelic, 98102); B->RelicRules.Shell.StacksOnCombatRoomEnter = 3;
	S.Rules->GrantRelicDirect(A); S.Rules->GrantRelicDirect(B);
	S.Rules->TickRulesForTest(.1f);
	S.Rules->SimulateRoomEnteredForTest(true);
	TestEqual(TEXT("최댓값(2·3 → 3), 합 5가 아님"), S.Rules->GetShellStacks(), 3);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPatch10112RelicValuesTest, "AR.Relic.Patch10112.GlassBladeAndParryValues", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPatch10112RelicValuesTest::RunTest(const FString&)
{
	TestEqual(TEXT("N181 0층(안전값) = 1층"), UARRelicB_N181::DamageForFloor(0), 500.f);
	TestEqual(TEXT("N181 1층"), UARRelicB_N181::DamageForFloor(1), 500.f);
	TestEqual(TEXT("N181 2층"), UARRelicB_N181::DamageForFloor(2), 2000.f);
	TestEqual(TEXT("N181 3층"), UARRelicB_N181::DamageForFloor(3), 4000.f);
	TestEqual(TEXT("N181 4층"), UARRelicB_N181::DamageForFloor(4), 4000.f);
	TestEqual(TEXT("N181 5층 이상"), UARRelicB_N181::DamageForFloor(5), 4000.f);
	TestEqual(TEXT("N206 확정 회피(성공 판정) 0.4초"), UARRelicB_N206::EvadeSeconds, .4f);
	TestEqual(TEXT("N206 받는 피해 감소 0.3초"), UARRelicB_N206::GuardSeconds, .3f);
	TestEqual(TEXT("N206 패링 쿨 0.7초"), UARRelicB_N206::ParryCooldown, .7);
	TestEqual(TEXT("N206 돌진 AP 1500%"), UARRelicB_N206::DashAttackPower, 15.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPatch10112MapGateTest, "AR.Map.Patch10112.StartLockAndEvolutionGate", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPatch10112MapGateTest::RunTest(const FString&)
{
	using namespace ARPatch10112;
	FScope S;
	UARLoadoutComponent* L = S.Player ? S.Player->GetLoadoutComponent() : nullptr;
	if (!TestNotNull(TEXT("loadout"), L)) return false;

	// Q14 1층 시작방: 무기 없음
	TestTrue(TEXT("1층 시작방 무기 없음 → 잠금"), UARMapRuntimeComponent::ShouldLockStartRoomForWeapon(1, true, false, L));
	TestFalse(TEXT("2층 시작방은 잠그지 않음"), UARMapRuntimeComponent::ShouldLockStartRoomForWeapon(2, true, false, L));
	TestFalse(TEXT("시작방이 아니면 잠그지 않음"), UARMapRuntimeComponent::ShouldLockStartRoomForWeapon(1, false, false, L));
	TestFalse(TEXT("점검방은 잠그지 않음"), UARMapRuntimeComponent::ShouldLockStartRoomForWeapon(1, true, true, L));
	TestFalse(TEXT("플레이어 없음"), UARMapRuntimeComponent::ShouldLockStartRoomForWeapon(1, true, false, nullptr));
	// Q15 무기 없음 → 진화할 것이 없어 열림
	TestFalse(TEXT("무기 없음 → 다음 층 열림"), AARMapTravelNPC::IsBlockedByEvolution(true, true, L));

	const FName Group(TEXT("Test.Patch10112"));
	auto* Stage1 = Item(ARGameplayTags::Item_Type_Weapon, 98201, TEXT("TestPatch10112Weapon1"));
	auto* Stage2 = Item(ARGameplayTags::Item_Type_Weapon, 98202, TEXT("TestPatch10112Weapon2"));
	Stage1->EvolutionGroupId = Group; Stage1->EvolutionStage = 1;
	Stage2->EvolutionGroupId = Group; Stage2->EvolutionStage = 2;
	Stage1->NextEvolutionCandidates.Add(Stage2);
	const auto Pending = L->BeginLoadoutAcquisition(Stage1);
	FARRequestStatus Status;
	TestTrue(TEXT("1단계 무기 장착"), Pending.Status.IsSuccess() && L->CommitLoadoutAcquisition(Pending.Token, Status) && L->GetEquippedWeapon());

	TestFalse(TEXT("무기를 들면 시작방 잠금 풀림"), UARMapRuntimeComponent::ShouldLockStartRoomForWeapon(1, true, false, L));
	TestTrue(TEXT("진화소 + 진화 가능 → 다음 층 막힘"), AARMapTravelNPC::IsBlockedByEvolution(true, true, L));
	TestFalse(TEXT("점검방 밖이면 막지 않음"), AARMapTravelNPC::IsBlockedByEvolution(true, false, L));
	TestFalse(TEXT("중간 점검방 이동 NPC는 막지 않음"), AARMapTravelNPC::IsBlockedByEvolution(false, true, L));
	TestFalse(TEXT("안내 문구 있음"), AARMapTravelNPC::GetEvolutionBlockedMessage().IsEmpty());
	TestFalse(TEXT("1.0.3.1 이 방 진화 정령에서 진화함 → 다음 단계가 남아도 열림"), AARMapTravelNPC::IsBlockedByEvolution(true, true, L, true));

	const FARWeaponEvolutionResult Evolved = L->RequestWeaponEvolution();
	TestTrue(TEXT("진화"), Evolved.Status.IsSuccess() && L->GetEquippedWeapon() && L->GetEquippedWeapon()->GetItemDefinition() == Stage2);
	TestFalse(TEXT("최종 단계 → 다음 층 열림"), AARMapTravelNPC::IsBlockedByEvolution(true, true, L));
	return true;
}
#endif
