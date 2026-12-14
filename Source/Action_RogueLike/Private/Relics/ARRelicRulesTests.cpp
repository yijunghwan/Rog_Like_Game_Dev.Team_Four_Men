#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Acquisition/ARAcquisitionLibrary.h"
#include "Relics/ARRelicCombatHub.h"
#include "Relics/ARRelicPresentation.h"
#include "Relics/ARRelicRules.h"

// 0.10.0.7 1-C 유물 공용 규칙 자동 테스트. 실제 DA·맵 없이 임시 플레이어·임시 DA로 규칙만 검사한다.
namespace ARRelicRuleTests
{
	struct FScope
	{
		UWorld* World;
		AARPlayerCharacter* Player;
		UARRelicRuleSubsystem* Rules;
		FScope()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false,
				FName(*FString::Printf(TEXT("ARRelicRules_%s"), *FGuid::NewGuid().ToString(EGuidFormats::Digits))), GetTransientPackage());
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
		float Stat(EARStatType T) const { return Player->GetStatsComponent()->GetFinalStat(T); }
	};
	UARItemDefinition* Def(int32 Id, FGameplayTag Type = ARGameplayTags::Item_Type_PassiveRelic)
	{
		auto* D = NewObject<UARItemDefinition>();
		D->ItemTypeTag = Type; D->ItemId = Id;
		D->RuntimeBehaviorClass = UARLoadoutItemInstance::StaticClass();
		return D;
	}
	UARLoadoutItemInstance* Acquire(AARPlayerCharacter* Player, UARItemDefinition* D)
	{
		auto* L = Player->GetLoadoutComponent();
		const auto Pending = L->BeginLoadoutAcquisition(D);
		if (!Pending.Status.IsSuccess()) return nullptr;
		FARRequestStatus Status;
		return L->CommitLoadoutAcquisition(Pending.Token, Status);
	}
	FARRelicStatLine Line(EARStatType T, float V, EARStatModifierOperation Op = EARStatModifierOperation::Flat)
	{
		FARRelicStatLine L; L.StatType = T; L.Value = V; L.Operation = Op; return L;
	}
	FARCombatDamageResult Hit(AActor* Target, int32 Damage)
	{
		FARCombatDamageResult R; R.Outcome = EARDamageOutcome::Applied; R.FinalDamage = Damage; R.HealthDamage = Damage; R.HitContext.Target = Target; return R;
	}
	FARCombatDamageRequest Incoming(AActor* Target)
	{
		FARCombatDamageRequest Q; Q.Target = Target; Q.Attribute = EARDamageAttribute::Physical; return Q;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicTierSetTagsTest, "AR.Relic.Rules.TierAndSetTags", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicTierSetTagsTest::RunTest(const FString&)
{
	using L = UARRelicPresentationLibrary;
	TestEqual(TEXT("S19 T5 number"), L::ParseTier({ TEXT("T5") }), 5);
	TestEqual(TEXT("S19 curse wins over T1"), L::ParseTierKind({ TEXT("T1"), TEXT("Curse") }), EARRelicTierKind::Curse);
	TestEqual(TEXT("S19 conditional"), L::ParseTierKind({ TEXT(" conditional ") }), EARRelicTierKind::Conditional);
	TestEqual(TEXT("S19 display tier curse"), L::TierKindToDisplayTier(EARRelicTierKind::Curse), 6);
	TestEqual(TEXT("S19 curse keeps numeric reward tier"), L::ParseTier({ TEXT("T2"), TEXT("Curse") }), 2);
	const TArray<FName> Ids = L::ParseSetIds({ TEXT("T1"), TEXT("Set.S15"), TEXT("set.s14"), TEXT("Set.S15") });
	TestEqual(TEXT("S11 two sets, no duplicate"), Ids.Num(), 2);
	TestEqual(TEXT("S11 first set id kept"), L::ParseSetId({ TEXT("Set.S15"), TEXT("Set.S14") }), FName(TEXT("S15")));
	UARRelicPresentationSettings* Settings = NewObject<UARRelicPresentationSettings>();
	TestNotEqual(TEXT("S19 curse colour differs from T1"), Settings->TierColor(6), Settings->TierColor(1));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicMultiSetCountTest, "AR.Relic.Rules.MultiSetCount", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicMultiSetCountTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	auto* A = Def(1); A->AdditionalTags = { TEXT("T1"), TEXT("Set.S90"), TEXT("Set.S91") };
	auto* B = Def(2); B->AdditionalTags = { TEXT("T1"), TEXT("Set.S91") };
	Acquire(S.Player, A); Acquire(S.Player, B);
	S.Rules->TickRulesForTest(.5f);
	TestEqual(TEXT("relic counts for both sets"), S.Rules->GetSetCount(TEXT("S90")), 1);
	TestEqual(TEXT("shared set counted twice"), S.Rules->GetSetCount(TEXT("S91")), 2);
	TestTrue(TEXT("membership"), UARRelicPresentationLibrary::IsRelicInSet(A, TEXT("S91")));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicCombatRoomTest, "AR.Relic.Rules.CombatRoomRecord", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicCombatRoomTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	S.Rules->SimulateRoomEnteredForTest(false);
	TestFalse(TEXT("cleared/non-combat room does not count"), S.Rules->IsInCombatRoom());
	TestFalse(TEXT("once-per-room only in combat room"), S.Rules->TryOncePerRoom(TEXT("N010")));
	S.Rules->SimulateRoomEnteredForTest(true);
	TestTrue(TEXT("uncleared combat room"), S.Rules->IsInCombatRoom());
	TestTrue(TEXT("first once"), S.Rules->TryOncePerRoom(TEXT("N010")));
	TestFalse(TEXT("second once blocked"), S.Rules->TryOncePerRoom(TEXT("N010")));
	TestFalse(TEXT("no health damage yet"), S.Rules->HasTakenHealthDamageThisRoom());
	S.Rules->DamageReceivedForTest(S.Player, Hit(S.Player, 3));
	TestTrue(TEXT("health damage recorded"), S.Rules->HasTakenHealthDamageThisRoom());
	S.Rules->SimulateRoomClearedForTest();
	TestFalse(TEXT("left combat after clear"), S.Rules->IsInCombatRoom());
	S.Rules->SimulateRoomEnteredForTest(true);
	TestTrue(TEXT("once resets next room"), S.Rules->TryOncePerRoom(TEXT("N010")));
	TestFalse(TEXT("damage flag resets"), S.Rules->HasTakenHealthDamageThisRoom());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicShellTest, "AR.Relic.Rules.ShellStacks", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicShellTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	auto* D = Def(1);
	D->RelicRules.Shell.StacksOnCombatRoomEnter = 2;
	D->RelicRules.Shell.PerStack.Add(Line(EARStatType::AttackPower, 5));
	D->RelicRules.Incoming.bShellNullifyFirstHitPerRoom = true;
	Acquire(S.Player, D);
	const float Base = S.Stat(EARStatType::AttackPower);
	S.Rules->SimulateRoomEnteredForTest(true);
	TestEqual(TEXT("2 shells on entry"), S.Rules->GetShellStacks(), 2);
	TestEqual(TEXT("AP +5 per shell"), S.Stat(EARStatType::AttackPower), Base + 10.f);
	// 첫 피격: 껍질 1을 써서 무효(N166)
	FARCombatDamageRequest Q = Incoming(S.Player); FARCombatDamageResult R = Hit(S.Player, 7);
	S.Rules->PreApplyForTest(Q, R);
	TestEqual(TEXT("first hit nullified"), R.FinalDamage, 0);
	TestEqual(TEXT("shell spent"), S.Rules->GetShellStacks(), 1);
	R = Hit(S.Player, 7); S.Rules->PreApplyForTest(Q, R);
	TestEqual(TEXT("second hit not nullified"), R.FinalDamage, 7);
	S.Rules->DamageReceivedForTest(S.Player, R);
	TestEqual(TEXT("hit removes a shell"), S.Rules->GetShellStacks(), 0);
	TestEqual(TEXT("AP back to base"), S.Stat(EARStatType::AttackPower), Base);
	S.Rules->SimulateRoomClearedForTest();
	TestEqual(TEXT("clear resets"), S.Rules->GetShellStacks(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicDynamicStatTest, "AR.Relic.Rules.DynamicAndGoldStats", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicDynamicStatTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FARRelicDynamicStat Step; Step.Step = 2; Step.ValuePerStep = 1; Step.MaxValue = 10;
	TestEqual(TEXT("floor steps"), UARRelicRuleSubsystem::EvaluateDynamicValue(Step, 7.f), 3.f);
	TestEqual(TEXT("max cap"), UARRelicRuleSubsystem::EvaluateDynamicValue(Step, 100.f), 10.f);
	FARRelicDynamicStat Below; Below.Step = 0; Below.Threshold = 10; Below.bBelowThreshold = true; Below.ValuePerStep = 50;
	TestEqual(TEXT("below threshold on"), UARRelicRuleSubsystem::EvaluateDynamicValue(Below, 3.f), 50.f);
	TestEqual(TEXT("below threshold off"), UARRelicRuleSubsystem::EvaluateDynamicValue(Below, 10.f), 0.f);

	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	// N149 형태: 골드 3%만큼 AP, 300골드 이상이면 주는 피해 +20
	auto* D = Def(1);
	FARRelicDynamicStat PerGold; PerGold.Source = EARRelicDynamicSource::Gold; PerGold.Step = 1; PerGold.ValuePerStep = .03f; PerGold.Stat = Line(EARStatType::AttackPower, 0);
	FARRelicDynamicStat Rich; Rich.Source = EARRelicDynamicSource::Gold; Rich.Step = 0; Rich.Threshold = 300; Rich.ValuePerStep = 20; Rich.Stat = Line(EARStatType::OverallDamageAmplification, 0);
	D->RelicRules.DynamicStats = { PerGold, Rich };
	Acquire(S.Player, D);
	const float AP = S.Stat(EARStatType::AttackPower), Amp = S.Stat(EARStatType::OverallDamageAmplification);
	S.Rules->ChangeGold(200); S.Rules->TickRulesForTest(.5f);
	TestEqual(TEXT("gold 200 -> AP +6"), S.Stat(EARStatType::AttackPower), AP + 6.f);
	TestEqual(TEXT("below 300 no amp"), S.Stat(EARStatType::OverallDamageAmplification), Amp);
	S.Rules->ChangeGold(100); S.Rules->TickRulesForTest(.5f);
	TestEqual(TEXT("gold 300 -> AP +9"), S.Stat(EARStatType::AttackPower), AP + 9.f);
	TestEqual(TEXT("300 gold amp"), S.Stat(EARStatType::OverallDamageAmplification), Amp + 20.f);
	FARRequestStatus Status;
	S.Player->GetLoadoutComponent()->DestroyOwnedRelicWithReason(S.Player->GetLoadoutComponent()->GetPassiveRelics()[0]->GetInstanceId(), EARLoadoutItemKind::PassiveRelic, EARItemRemovalReason::Manual, Status);
	S.Rules->TickRulesForTest(.5f);
	TestEqual(TEXT("removed relic -> AP restored"), S.Stat(EARStatType::AttackPower), AP);
	TestEqual(TEXT("removed relic -> amp restored"), S.Stat(EARStatType::OverallDamageAmplification), Amp);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicConversionTest, "AR.Relic.Rules.StatConversion", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicConversionTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	auto* Bonus = Def(1);
	FARStatModifierSpec SP; SP.StatType = EARStatType::SpellPower; SP.Value = 20; SP.Duration = -1; Bonus->DefaultStatModifiers.Add(SP);
	Acquire(S.Player, Bonus);
	const float AP = S.Stat(EARStatType::AttackPower), SPv = S.Stat(EARStatType::SpellPower);
	auto* D = Def(2);
	FARRelicStatConversion C; C.From = EARStatType::SpellPower; C.To = EARStatType::AttackPower; C.Fraction = 1.f;
	D->RelicRules.Conversions.Add(C);
	Acquire(S.Player, D);
	S.Rules->TickRulesForTest(.5f);
	S.Rules->TickRulesForTest(.5f);  // 두 번 돌려도 같은 값(전환 출처는 입력에서 빠진다)
	TestEqual(TEXT("SP moved to AP"), S.Stat(EARStatType::AttackPower), AP + SPv);
	TestEqual(TEXT("SP becomes 0"), S.Stat(EARStatType::SpellPower), 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicRemovalTest, "AR.Relic.Rules.RemovalReasonsAndScreen", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicRemovalTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	S.Rules->ChangePassiveSlots(2);  // 기본 3칸 → 5칸(유물 4개를 담는다)
	auto* Bank = Def(1); Bank->RelicRules.OnDiscarded.GoldPerFloor = 150;  // N135
	auto* Curse = Def(2); Curse->RelicRules.bCannotDiscard = true;
	auto* Tagged = Def(3); Tagged->AdditionalTags = { TEXT("NoDiscard") };
	auto* Plain = Def(4); Plain->RelicRules.OnDiscarded.Gold = 90;
	Acquire(S.Player, Bank); Acquire(S.Player, Curse); Acquire(S.Player, Tagged);
	auto* PlainI = Acquire(S.Player, Plain);
	TestEqual(TEXT("NoDiscard and flag excluded"), S.Rules->GetDiscardableRelics(true).Num(), 2);
	// 부서짐은 버리기 보상이 없다
	const int32 G0 = S.Rules->GetGold();
	S.Rules->RemoveRelic(PlainI, EARItemRemovalReason::Destroyed);
	TestEqual(TEXT("destroyed: no payout"), S.Rules->GetGold(), G0);
	// 범용 제거 화면(화면 없이): 저금통 버리기 = 층(1) × 150
	TestTrue(TEXT("request opens"), S.Rules->RequestRelicRemoval(1, false, FText(), true));
	TestEqual(TEXT("one pending"), S.Rules->GetPendingRemovalCount(), 1);
	const FGuid BankId = S.Rules->GetDiscardableRelics(true)[0]->GetInstanceId();
	S.Rules->ConfirmRemoval(BankId);
	TestEqual(TEXT("finished"), S.Rules->GetPendingRemovalCount(), 0);
	TestEqual(TEXT("discard payout gold"), S.Rules->GetGold(), G0 + 150);
	TestFalse(TEXT("nothing left to remove -> no screen"), S.Rules->RequestRelicRemoval(1, false, FText(), true));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicIncomingTest, "AR.Relic.Rules.IncomingAndDeathPrevention", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicIncomingTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	auto* Armor = Def(1); Armor->RelicRules.Incoming.FlatReduction = 3;  // N153
	Acquire(S.Player, Armor);
	FARCombatDamageRequest Q = Incoming(S.Player);
	FARCombatDamageResult R = Hit(S.Player, 10); S.Rules->PreApplyForTest(Q, R);
	TestEqual(TEXT("flat -3"), R.FinalDamage, 7);
	R = Hit(S.Player, 2); S.Rules->PreApplyForTest(Q, R);
	TestEqual(TEXT("min 1 remains"), R.FinalDamage, 1);
	auto* Angel = Def(2); Angel->RelicRules.bPreventDeathOnce = true;  // N210
	Acquire(S.Player, Angel);
	UARHealthComponent* H = S.Player->GetHealthComponent();
	R = Hit(S.Player, FMath::CeilToInt(H->GetCurrentHealth() + H->GetCurrentShield()) + 50); S.Rules->PreApplyForTest(Q, R);
	TestEqual(TEXT("lethal hit prevented"), R.FinalDamage, 0);
	TestFalse(TEXT("angel consumed"), S.Rules->OwnsRelic(Angel));
	TestEqual(TEXT("healed to full"), H->GetCurrentHealth(), H->GetMaxHealth());
	S.Rules->KillPlayer(TEXT("Test"));
	TestTrue(TEXT("instant death ignores everything"), H->IsDead());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicSlotsGrantTest, "AR.Relic.Rules.SlotsGrantAndTransform", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicSlotsGrantTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	auto* L = S.Player->GetLoadoutComponent();
	const int32 Max = S.Player->GetMaxPassiveRelicCount();
	if (Max >= 0)
	{
		TestEqual(TEXT("empty slots = max"), S.Rules->GetEmptyPassiveSlots(), Max);
		S.Rules->ChangePassiveSlots(1);
		TestEqual(TEXT("slot +1"), S.Player->GetMaxPassiveRelicCount(), Max + 1);
		S.Rules->ChangePassiveSlots(-1);
	}
	// 조건부 지급은 칸 제한을 무시한다
	S.Player->GetStatsComponent()->ApplyPermanentFlat(EARStatType::MaxPassiveRelicCount, -float(FMath::Max(0, S.Player->GetMaxPassiveRelicCount())));
	auto* Cond = Def(9); Cond->AdditionalTags = { TEXT("Conditional") };
	TestNotNull(TEXT("grant ignores full slots"), S.Rules->GrantRelicDirect(Cond));
	TestTrue(TEXT("owned"), S.Rules->OwnsRelic(Cond));
	// N202 형태: 피격 2회 → 다른 유물로 바뀜
	auto* Into = Def(11);
	auto* Deal = Def(10); Deal->RelicRules.Transform.Trigger = EARRelicCounterTrigger::HitsTaken; Deal->RelicRules.Transform.Count = 2; Deal->RelicRules.Transform.Into = Into;
	TestNotNull(TEXT("deal granted"), S.Rules->GrantRelicDirect(Deal));
	S.Rules->DamageReceivedForTest(S.Player, Hit(S.Player, 1));
	S.Rules->TickRulesForTest(.1f);
	TestTrue(TEXT("not yet"), S.Rules->OwnsRelic(Deal));
	S.Rules->DamageReceivedForTest(S.Player, Hit(S.Player, 1));
	S.Rules->TickRulesForTest(.1f);
	TestFalse(TEXT("deal transformed"), S.Rules->OwnsRelic(Deal));
	TestTrue(TEXT("into granted"), S.Rules->OwnsRelic(Into));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicRandomPermanentTest, "AR.Relic.Rules.RandomAndPermanentStats", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicRandomPermanentTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	const float AP = S.Stat(EARStatType::AttackPower);
	// N139 형태: 상자 열 때 런 영구
	auto* Recycle = Def(1); Recycle->RelicRules.RandomStats.Trigger = EARRelicRandomStatTrigger::ChestOpened;
	Recycle->RelicRules.RandomStats.Pool = { Line(EARStatType::AttackPower, 3) };
	auto* RI = Acquire(S.Player, Recycle);
	S.Rules->NotifyChestOpened();
	TestEqual(TEXT("chest -> AP +3"), S.Stat(EARStatType::AttackPower), AP + 3.f);
	S.Rules->RemoveRelic(RI, EARItemRemovalReason::Discarded);
	TestEqual(TEXT("run stat stays after discard"), S.Stat(EARStatType::AttackPower), AP + 3.f);
	// N198 형태: 전투방 매초, 방마다 최대 2회, 방 클리어 때 사라짐
	auto* Storm = Def(2); auto& RS = Storm->RelicRules.RandomStats;
	RS.Trigger = EARRelicRandomStatTrigger::CombatRoomSecond; RS.MaxPerRoom = 2; RS.Lifetime = EARRelicStatLifetime::UntilRoomCleared;
	RS.Pool = { Line(EARStatType::SpellPower, 2) };
	Acquire(S.Player, Storm);
	const float SP = S.Stat(EARStatType::SpellPower);
	S.Rules->SimulateRoomEnteredForTest(true);
	S.Rules->TickRulesForTest(3.5f);
	TestEqual(TEXT("capped at 2 per room"), S.Stat(EARStatType::SpellPower), SP + 4.f);
	S.Rules->SimulateRoomClearedForTest();
	TestEqual(TEXT("room stats removed"), S.Stat(EARStatType::SpellPower), SP);
	// 얻을 때 영구 스탯·골드(첫 획득만)
	auto* Bag = Def(3); Bag->RelicRules.OnAcquired.Gold = 50; Bag->RelicRules.OnAcquired.PermanentStats = { Line(EARStatType::MaxMana, 10) };
	const int32 G = S.Rules->GetGold();
	auto* BI = Acquire(S.Player, Bag);
	TestEqual(TEXT("acquire gold"), S.Rules->GetGold(), G + 50);
	S.Rules->RemoveRelic(BI, EARItemRemovalReason::Discarded);
	Acquire(S.Player, Bag);
	TestEqual(TEXT("second acquire no gold"), S.Rules->GetGold(), G + 50);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicActiveModeTest, "AR.Relic.Rules.ActiveChargesAndUses", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicActiveModeTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	auto* D = Def(1, ARGameplayTags::Item_Type_ActiveRelic);
	FARSkillDefinition Skill; Skill.SkillId = TEXT("Use"); Skill.InputMode = EARSkillInputMode::ActiveRelicSlot;
	Skill.ChargeMode = EARSkillChargeMode::PerFloor; Skill.MaxCharges = 3; Skill.MaxUses = 17;
	D->SkillDefinitions.Add(Skill);
	auto* I = Acquire(S.Player, D);
	if (!TestNotNull(TEXT("active acquired"), I)) return false;
	TestEqual(TEXT("starts with max charges"), S.Rules->GetSkillCharges(I, TEXT("Use")), 3);
	TestEqual(TEXT("uses left"), S.Rules->GetSkillUsesLeft(I, TEXT("Use")), 17);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicDistanceTest, "AR.Relic.Rules.DistanceRange", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicDistanceTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	FActorSpawnParameters Params; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AActor* Near = S.World->SpawnActor<AARPlayerCharacter>(FVector(100, 0, 0), FRotator::ZeroRotator, Params);
	AActor* Mid = S.World->SpawnActor<AARPlayerCharacter>(FVector(300, 0, 0), FRotator::ZeroRotator, Params);
	TestFalse(TEXT("100cm outside 250~350"), S.Rules->IsTargetInDistanceRange(Near, 250, 350));
	TestTrue(TEXT("300cm inside 250~350"), S.Rules->IsTargetInDistanceRange(Mid, 250, 350));
	return true;
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicExcludedTagTest, "AR.Relic.Rules.ExcludedTagLeavesRewardPool", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicExcludedTagTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	auto* D = Def(1); D->AdditionalTags = { TEXT("T1") };
	FARItemTagFilter F; F.TypeFilter = D->ItemTypeTag; F.Tags = { TEXT("T1") };
	TestTrue(TEXT("normal relic in pool"), UARAcquisitionLibrary::MatchesItemFilter(D, F));
	D->AdditionalTags.Add(TEXT(" excluded "));
	TestFalse(TEXT("Excluded relic out of every pool"), UARAcquisitionLibrary::MatchesItemFilter(D, F));
	return true;
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicSlotOverflowTest, "AR.Relic.Rules.SlotOverflowForcesDiscard", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicSlotOverflowTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	const int32 Max = S.Player->GetMaxPassiveRelicCount();
	if (!TestEqual(TEXT("default 3 slots"), Max, 3)) return false;
	auto* Keep = Def(1); Keep->RelicRules.bCannotDiscard = true;
	auto* Bank = Def(2); Bank->RelicRules.OnDiscarded.Gold = 40;
	auto* Plain = Def(3);
	auto* Active = Def(4, ARGameplayTags::Item_Type_ActiveRelic);
	Acquire(S.Player, Keep); Acquire(S.Player, Bank); Acquire(S.Player, Plain); Acquire(S.Player, Active);
	S.Rules->TickRulesForTest(.1f);
	TestEqual(TEXT("no overflow at 3/3"), S.Rules->GetPendingRemovalCount(), 0);
	S.Rules->ChangePassiveSlots(-2);  // 3개 보유, 1칸 → 2개 넘침
	TestEqual(TEXT("overflow 2"), S.Rules->GetPassiveOverflow(), 2);
	S.Rules->TickRulesForTest(.1f);
	TestEqual(TEXT("forced screen for 2"), S.Rules->GetPendingRemovalCount(), 2);
	S.Rules->CancelRemoval();
	TestEqual(TEXT("cannot close"), S.Rules->GetPendingRemovalCount(), 2);
	const TArray<UARLoadoutItemInstance*> List = S.Rules->GetDiscardableRelics(false);
	TestEqual(TEXT("passives only, NoDiscard excluded"), List.Num(), 2);
	const int32 G = S.Rules->GetGold();
	for (UARLoadoutItemInstance* I : List) if (I->GetItemDefinition() == Bank) S.Rules->ConfirmRemoval(I->GetInstanceId());
	TestEqual(TEXT("one left"), S.Rules->GetPendingRemovalCount(), 1);
	TestEqual(TEXT("discard payout paid"), S.Rules->GetGold(), G + 40);
	S.Rules->TickRulesForTest(.1f);
	TestEqual(TEXT("tick keeps count"), S.Rules->GetPendingRemovalCount(), 1);
	S.Rules->ConfirmRemoval(S.Rules->GetDiscardableRelics(false)[0]->GetInstanceId());
	TestEqual(TEXT("done"), S.Rules->GetPendingRemovalCount(), 0);
	TestEqual(TEXT("no overflow"), S.Rules->GetPassiveOverflow(), 0);
	TestTrue(TEXT("NoDiscard kept"), S.Rules->OwnsRelic(Keep));
	TestTrue(TEXT("active untouched"), S.Rules->OwnsRelic(Active));
	S.Rules->TickRulesForTest(.1f);
	TestEqual(TEXT("not reopened"), S.Rules->GetPendingRemovalCount(), 0);
	return true;
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicFreeManaOrderTest, "AR.Relic.Rules.FreeManaSkipsFractionCost", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicFreeManaOrderTest::RunTest(const FString&)
{
	using namespace ARRelicRuleTests;
	FScope S; if (!TestNotNull(TEXT("rules"), S.Rules)) return false;
	UARRelicCombatHub* Hub = S.World->GetSubsystem<UARRelicCombatHub>();
	if (!TestNotNull(TEXT("hub"), Hub)) return false;
	auto* D = Def(1, ARGameplayTags::Item_Type_ActiveRelic);
	FARSkillDefinition Ratio; Ratio.SkillId = TEXT("Ratio"); Ratio.InputMode = EARSkillInputMode::ActiveRelicSlot; Ratio.ResourceCost.Mana = 10.f; Ratio.ManaCostFractionOfCurrent = .5f;
	FARSkillDefinition Fixed; Fixed.SkillId = TEXT("Fixed"); Fixed.InputMode = EARSkillInputMode::ActiveRelicSlot; Fixed.SlotSkillIndex = 2; Fixed.ResourceCost.Mana = 10.f;
	D->SkillDefinitions = { Ratio, Fixed };
	UARLoadoutItemInstance* I = Acquire(S.Player, D);
	if (!TestNotNull(TEXT("active acquired"), I)) return false;
	const float Current = S.Player->GetManaComponent()->GetCurrent();
	TestTrue(TEXT("player has mana"), Current > 0.f);
	Hub->SetNextManaSkillFree(TEXT("N064"), true);
	// N222형: 현재 마나 비율 비용은 무료가 적용되지 않고, 무료 상태가 남는다.
	FARResourceCost C1 = Ratio.ResourceCost;
	Hub->SkillCostForTest(I, TEXT("Ratio"), C1);
	TestEqual(TEXT("ratio cost = current x 0.5"), C1.Mana, Current * .5f);
	TestTrue(TEXT("free state kept"), Hub->IsNextManaSkillFree(TEXT("N064")));
	// 고정 비용 스킬은 0이 되고 무료 상태를 쓴다.
	FARResourceCost C2 = Fixed.ResourceCost;
	Hub->SkillCostForTest(I, TEXT("Fixed"), C2);
	TestEqual(TEXT("fixed cost becomes 0"), C2.Mana, 0.f);
	TestFalse(TEXT("free state used"), Hub->IsNextManaSkillFree(TEXT("N064")));
	FARResourceCost C3 = Fixed.ResourceCost;
	Hub->SkillCostForTest(I, TEXT("Fixed"), C3);
	TestEqual(TEXT("next fixed pays again"), C3.Mana, 10.f);
	return true;
}
#endif
