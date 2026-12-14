#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "Foundation/Combat/ARDamageResolver.h"
#include "Foundation/Components/ARStatsComponent.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARDamageFormulaTest,
	"AR.Foundation.Combat.DamageFormula",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARDamageFormulaTest::RunTest(const FString& Parameters)
{
	FARCombatDamageRequest Request;
	Request.BaseDamage = 100.0f;
	Request.AttackPowerCoefficient = 1.0f;
	Request.bCanCrit = false;

	FAROffensiveStatSnapshot Offense;
	Offense.AttackPower = 50.0f;
	Offense.OverallAmplification = 10.0f;
	Offense.DeliveryAmplification = 20.0f;
	Offense.AttributeAmplification = 30.0f;
	Offense.DefensePenetration = 50.0f;

	FARDefensiveStatSnapshot Defense;
	Defense.AttributeDefense = 100.0f;
	Defense.AttributeDamageTakenIncrease = 25.0f;
	Defense.OverallRemainingDamageMultiplier = 0.5f;
	Defense.AttributeRemainingDamageMultiplier = 0.5f;

	FRandomStream Random(12345);
	const FARCombatDamageResult Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestEqual(TEXT("Formula order produces expected final damage"), Result.FinalDamage, 50);
	TestEqual(TEXT("Damage is applied"), Result.Outcome, EARDamageOutcome::Applied);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARVoidDamageRulesTest,
	"AR.Foundation.Combat.VoidRules",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARVoidDamageRulesTest::RunTest(const FString& Parameters)
{
	FARCombatDamageRequest Request;
	Request.Attribute = EARDamageAttribute::Void;
	Request.BaseDamage = 100.0f;
	Request.bCanCrit = false;

	FAROffensiveStatSnapshot Offense;
	Offense.OverallAmplification = 50.0f;
	FARDefensiveStatSnapshot Defense;
	Defense.AttributeDefense = 9999.0f;
	Defense.AttributeDamageTakenIncrease = 999.0f;
	Defense.OverallDamageTakenIncrease = 999.0f;
	Defense.OverallRemainingDamageMultiplier = 0.0f;
	Defense.DeliveryRemainingDamageMultiplier = 0.0f;
	Defense.AttributeRemainingDamageMultiplier = 0.0f;
	Defense.bGuaranteedInvulnerability = true;

	FRandomStream Random(7);
	const FARCombatDamageResult Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestEqual(TEXT("Void ignores defense, reductions, vulnerability, and normal invulnerability"), Result.FinalDamage, 150);
	TestEqual(TEXT("Void damage is applied"), Result.Outcome, EARDamageOutcome::Applied);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAROverallTakenDamageTest,
	"AR.Foundation.Combat.OverallDamageTakenIncrease",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FAROverallTakenDamageTest::RunTest(const FString& Parameters)
{
	FARCombatDamageRequest Request;
	Request.BaseDamage = 100.0f;
	Request.bCanCrit = false;
	FAROffensiveStatSnapshot Offense;
	FARDefensiveStatSnapshot Defense;
	FRandomStream Random(42);
	TestEqual(TEXT("New stat default zero preserves old damage"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 100);
	Defense.OverallDamageTakenIncrease = 50.0f;
	TestEqual(TEXT("Overall 50 alone gives 150 damage"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 150);
	Defense.AttributeDamageTakenIncrease = 20.0f;
	for (EARDamageAttribute Attribute : { EARDamageAttribute::Physical, EARDamageAttribute::Fire, EARDamageAttribute::Magic })
	{
		Request.Attribute = Attribute;
		for (EARDamageDelivery Delivery : { EARDamageDelivery::Direct, EARDamageDelivery::DamageOverTime })
		{
			Request.Delivery = Delivery;
			TestEqual(TEXT("Overall 50 plus attribute 20 is additive (170), not multiplicative (180)"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 170);
		}
	}
	Offense.OverallAmplification = 50;
	TestEqual(TEXT("Outgoing and incoming totals remain separate factors"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 255);
	Offense.OverallAmplification = 0;
	Defense.AttributeDefense = 100;
	Defense.OverallRemainingDamageMultiplier = 0.5f;
	TestEqual(TEXT("Incoming sum applies after defense and before reductions"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 42);
	Request.bApplyAmplification = false;
	TestEqual(TEXT("Amplification toggle bypasses incoming increases, not defense/reductions"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 25);
	Request.bApplyAmplification = true;
	Request.Attribute = EARDamageAttribute::Void;
	TestEqual(TEXT("Void keeps existing incoming-vulnerability bypass rule"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 100);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAREvasionAndMinimumDamageTest,
	"AR.Foundation.Combat.EvasionAndMinimum",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FAREvasionAndMinimumDamageTest::RunTest(const FString& Parameters)
{
	FARCombatDamageRequest Request;
	Request.BaseDamage = 0.1f;
	Request.bCanCrit = false;
	FAROffensiveStatSnapshot Offense;
	FARDefensiveStatSnapshot Defense;
	FRandomStream Random(1);

	FARCombatDamageResult Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestEqual(TEXT("Positive damage is floored with minimum one"), Result.FinalDamage, 1);

	Defense.bGuaranteedEvasion = true;
	Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestEqual(TEXT("Guaranteed evasion wins when hit is not guaranteed"), Result.Outcome, EARDamageOutcome::Evaded);

	Request.bGuaranteedHit = true;
	Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestEqual(TEXT("Guaranteed hit bypasses guaranteed evasion"), Result.Outcome, EARDamageOutcome::Applied);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARGuaranteedCriticalTest,
	"AR.Foundation.Combat.GuaranteedCritical",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARGuaranteedCriticalTest::RunTest(const FString& Parameters)
{
	FARCombatDamageRequest Request;
	Request.BaseDamage = 100.0f;
	FAROffensiveStatSnapshot Offense;
	Offense.CriticalChance = 0.0f;
	Offense.CriticalDamage = 200.0f;
	FARDefensiveStatSnapshot Defense;
	FRandomStream Random(17);
	TestFalse(TEXT("New requests preserve random critical behavior by default"), Request.bGuaranteedCritical);
	TestEqual(TEXT("Zero chance still yields normal damage"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 100);
	Request.bGuaranteedCritical = true;
	// Isolate the critical draw: the ordinary evasion check still consumes RNG.
	Request.bGuaranteedHit = true;
	const int32 SeedBefore = Random.GetCurrentSeed();
	FARCombatDamageResult Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestTrue(TEXT("This request guarantees the existing critical result"), Result.bCritical);
	TestEqual(TEXT("The existing critical multiplier applies once"), Result.FinalDamage, 200);
	TestEqual(TEXT("Guaranteed critical does not roll another random number"), Random.GetCurrentSeed(), SeedBefore);
	TestEqual(TEXT("Attacker critical chance is never changed"), Offense.CriticalChance, 0.0f);
	Request.bCanCrit = false;
	Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestFalse(TEXT("Can Crit=false explicitly prohibits even guaranteed critical"), Result.bCritical);
	TestEqual(TEXT("Critical-disabled request remains normal damage"), Result.FinalDamage, 100);
	Request.bCanCrit = true;
	Request.bGuaranteedHit = false;
	Defense.bGuaranteedEvasion = true;
	Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestEqual(TEXT("Guaranteed critical does not bypass evasion"), Result.Outcome, EARDamageOutcome::Evaded);
	Request.bGuaranteedHit = true;
	Defense.bGuaranteedInvulnerability = true;
	Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestEqual(TEXT("Guaranteed critical does not bypass ordinary invulnerability"), Result.Outcome, EARDamageOutcome::Blocked);
	Request.Attribute = EARDamageAttribute::Void;
	Result = FARDamageResolver::Resolve(Request, Offense, Defense, Random);
	TestTrue(TEXT("Void keeps its existing bypass rule and supports guaranteed critical"), Result.WasApplied() && Result.bCritical);
	Request.BaseDamage = 0.0f;
	TestFalse(TEXT("Guaranteed critical cannot manufacture a valid zero-damage hit"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).WasApplied());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARStatModifierFormulaTest,
	"AR.Foundation.Stats.ModifierFormula",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARStatModifierFormulaTest::RunTest(const FString& Parameters)
{
	UARStatsComponent* Stats = NewObject<UARStatsComponent>();
	Stats->SetBaseStat(EARStatType::AttackPower, 100.0f);
	bool bSuccess = false;

	FARStatModifierSpec Flat;
	Flat.StatType = EARStatType::AttackPower;
	Flat.Operation = EARStatModifierOperation::Flat;
	Flat.Value = 20.0f;
	Flat.Duration = -1.0f;
	Stats->AddStatModifier(Flat, bSuccess);
	TestTrue(TEXT("Flat modifier accepted"), bSuccess);

	FARStatModifierSpec Additive = Flat;
	Additive.Operation = EARStatModifierOperation::AdditivePercent;
	Additive.Value = 50.0f;
	Stats->AddStatModifier(Additive, bSuccess);

	FARStatModifierSpec Multiplicative = Flat;
	Multiplicative.Operation = EARStatModifierOperation::Multiplicative;
	Multiplicative.Value = 2.0f;
	Stats->AddStatModifier(Multiplicative, bSuccess);
	TestEqual(TEXT("(Base + Flat) * additive * multiplicative"), Stats->GetFinalStat(EARStatType::AttackPower), 360.0f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARDeliveryReductionStatsTest,
	"AR.Foundation.Stats.DeliveryReductionCompatibility",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARDeliveryReductionStatsTest::RunTest(const FString& Parameters)
{
	// Serialized IDs 0..47 are a compatibility contract for existing BP/DA assets.
	const EARStatType ExistingIds[] = {
		EARStatType::MaxHealth, EARStatType::RecoveryPower, EARStatType::PhysicalDefense,
		EARStatType::FireDefense, EARStatType::MagicDefense, EARStatType::OverallDamageReduction,
		EARStatType::PhysicalDamageReduction, EARStatType::FireDamageReduction, EARStatType::MagicDamageReduction,
		EARStatType::Evasion, EARStatType::AttackPower, EARStatType::SpellPower, EARStatType::StaggerPower,
		EARStatType::MoveSpeed, EARStatType::AttackSpeed, EARStatType::Range, EARStatType::CriticalChance,
		EARStatType::CriticalDamage, EARStatType::DefensePenetration, EARStatType::Absorption,
		EARStatType::OverallDamageAmplification, EARStatType::DirectDamageAmplification,
		EARStatType::DamageOverTimeAmplification, EARStatType::PhysicalDamageAmplification,
		EARStatType::FireDamageAmplification, EARStatType::MagicDamageAmplification, EARStatType::GroggyDamageAmplification,
		EARStatType::PhysicalDamageTakenIncrease, EARStatType::FireDamageTakenIncrease, EARStatType::MagicDamageTakenIncrease,
		EARStatType::Tenacity, EARStatType::StaggerResistance, EARStatType::MaxGroggy,
		EARStatType::GroggyRecoveryDelay, EARStatType::GroggyRecoveryPerSecond, EARStatType::Luck,
		EARStatType::MaxStamina, EARStatType::StaminaRecoveryPerSecond, EARStatType::StaminaRecoveryDelay,
		EARStatType::RollStaminaCost, EARStatType::RollDistance, EARStatType::RollEvasionDuration,
		EARStatType::MaxMana, EARStatType::ManaRecoveryPerSecond, EARStatType::MaxConsumableSlots,
		EARStatType::CooldownReduction, EARStatType::OverallDamageTakenIncrease, EARStatType::Money
	};
	for (int32 Id = 0; Id < UE_ARRAY_COUNT(ExistingIds); ++Id)
	{
		TestEqual(*FString::Printf(TEXT("Existing serialized stat %d remains unchanged"), Id), static_cast<int32>(ExistingIds[Id]), Id);
	}
	TestEqual(TEXT("Direct reduction appends ID 48"), static_cast<int32>(EARStatType::DirectDamageReduction), 48);
	TestEqual(TEXT("DOT reduction appends ID 49"), static_cast<int32>(EARStatType::DamageOverTimeReduction), 49);
	TestEqual(TEXT("Passive capacity appends ID 54"), static_cast<int32>(EARStatType::MaxPassiveRelicCount), 54);
	TestEqual(TEXT("Roll cooldown appends ID 55"), static_cast<int32>(EARStatType::RollCooldown), 55);
	TestEqual(TEXT("Public stat count includes all appended IDs"), static_cast<int32>(EARStatType::Count), 56);
	const UEnum* Enum = StaticEnum<EARStatType>();
	const int32 GroupIndex = Enum->GetIndexByValue(static_cast<int64>(EARStatType::OverallDamageReduction));
	TestEqual(TEXT("Authoring direct entry is beside overall reduction"), Enum->GetIndexByValue(48), GroupIndex + 1);
	TestEqual(TEXT("Authoring DOT entry follows direct reduction"), Enum->GetIndexByValue(49), GroupIndex + 2);
	TestEqual(TEXT("Attribute reductions stay in the same authoring group"), Enum->GetIndexByValue(6), GroupIndex + 3);
	for (const EARStatType Type : { EARStatType::DirectDamageReduction, EARStatType::DamageOverTimeReduction })
	{
		UARStatsComponent* Stats = NewObject<UARStatsComponent>();
		TestEqual(TEXT("New stat defaults to zero reduction"), Stats->GetFinalStat(Type), 0.0f);
		TestEqual(TEXT("Default is a neutral damage factor"), Stats->GetDamageRemainingMultiplier(Type), 1.0f);
		FARStatModifierSpec Spec;
		Spec.StatType = Type;
		Spec.Value = 20.0f;
		bool bSuccess = false;
		const FARStatModifierHandle Flat = Stats->AddStatModifier(Spec, bSuccess);
		TestTrue(TEXT("Flat percent-point modifier is accepted"), bSuccess && Flat.IsValid());
		Spec.Operation = EARStatModifierOperation::AdditivePercent;
		Spec.Value = 50.0f;
		const FARStatModifierHandle Percent = Stats->AddStatModifier(Spec, bSuccess);
		TestTrue(TEXT("Additive scaling is accepted"), bSuccess);
		Spec.Operation = EARStatModifierOperation::Multiplicative;
		Spec.Value = 2.0f;
		const FARStatModifierHandle Multiplier = Stats->AddStatModifier(Spec, bSuccess);
		TestTrue(TEXT("Multiplicative scaling is accepted"), bSuccess);
		Spec.Operation = EARStatModifierOperation::IndependentDamageReduction;
		Spec.Value = 50.0f;
		const FARStatModifierHandle Independent = Stats->AddStatModifier(Spec, bSuccess);
		TestTrue(TEXT("Independent reduction is accepted for both new stats"), bSuccess);
		TestTrue(TEXT("20 * 1.5 * 2 reduction plus independent 50 leaves 20 percent damage"), FMath::IsNearlyEqual(Stats->GetDamageRemainingMultiplier(Type), 0.2f, UE_KINDA_SMALL_NUMBER));
		TestTrue(TEXT("Displayed combined reduction is 80 percent"), FMath::IsNearlyEqual(Stats->GetFinalStat(Type), 80.0f));
		for (const FARStatModifierHandle Handle : { Flat, Percent, Multiplier, Independent })
		{
			TestTrue(TEXT("New stat modifiers use normal reversible handles"), Stats->RemoveStatModifier(Handle));
		}
		TestEqual(TEXT("Removing modifiers restores the neutral factor"), Stats->GetDamageRemainingMultiplier(Type), 1.0f);
		TestTrue(TEXT("Permanent Flat uses the existing base-value path"), Stats->ApplyPermanentFlat(Type, 50.0f));
		TestEqual(TEXT("Permanent 50 is a 50 percent reduction"), Stats->GetDamageRemainingMultiplier(Type), 0.5f);
		Stats->SetBaseStat(Type, 100.0f);
		TestEqual(TEXT("Full reduction gives zero remaining damage"), Stats->GetDamageRemainingMultiplier(Type), 0.0f);
		const TArray<FARFinalStatView> Views = Stats->GetAllFinalStatViews();
		TestTrue(TEXT("Stat views include the new entry"), Views.ContainsByPredicate([Type](const FARFinalStatView& View) { return View.StatType == Type; }));
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARDeliveryTakenIncreaseTest,
	"AR.Foundation.Stats.DeliveryTakenIncrease",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARDeliveryTakenIncreaseTest::RunTest(const FString& Parameters)
{
	TestEqual(TEXT("Direct vulnerability appends ID 50"), static_cast<int32>(EARStatType::DirectDamageTakenIncrease), 50);
	TestEqual(TEXT("DOT vulnerability appends ID 51"), static_cast<int32>(EARStatType::DamageOverTimeTakenIncrease), 51);
	const UEnum* Enum = StaticEnum<EARStatType>();
	const int32 Overall = Enum->GetIndexByValue(static_cast<int64>(EARStatType::OverallDamageTakenIncrease));
	TestEqual(TEXT("Direct vulnerability follows overall in the authoring menu"), Enum->GetIndexByValue(50), Overall + 1);
	TestEqual(TEXT("DOT vulnerability follows direct in the authoring menu"), Enum->GetIndexByValue(51), Overall + 2);
	TestEqual(TEXT("Physical vulnerability follows delivery entries with its old ID"), Enum->GetIndexByValue(27), Overall + 3);
	for (const EARStatType Type : { EARStatType::DirectDamageTakenIncrease, EARStatType::DamageOverTimeTakenIncrease })
	{
		UARStatsComponent* Stats = NewObject<UARStatsComponent>();
		TestEqual(TEXT("New vulnerability defaults to zero"), Stats->GetFinalStat(Type), 0.0f);
		Stats->SetBaseStat(Type, -30.0f);
		TestEqual(TEXT("Vulnerability follows the existing nonnegative safety rule"), Stats->GetFinalStat(Type), 0.0f);
		Stats->SetBaseStat(Type, 0.0f);
		FARStatModifierSpec Spec;
		Spec.StatType = Type;
		Spec.Value = 30.0f;
		bool Success = false;
		const FARStatModifierHandle Flat = Stats->AddStatModifier(Spec, Success);
		TestTrue(TEXT("Flat percent-point increase is accepted"), Success);
		Spec.Operation = EARStatModifierOperation::AdditivePercent; Spec.Value = 50.0f;
		const FARStatModifierHandle Percent = Stats->AddStatModifier(Spec, Success);
		TestTrue(TEXT("Additive scaling is accepted"), Success);
		Spec.Operation = EARStatModifierOperation::Multiplicative; Spec.Value = 2.0f;
		const FARStatModifierHandle Multiplier = Stats->AddStatModifier(Spec, Success);
		TestTrue(TEXT("Multiplicative scaling is accepted"), Success);
		TestEqual(TEXT("General modifier formula also applies to delivery vulnerability"), Stats->GetFinalStat(Type), 90.0f);
		for (const FARStatModifierHandle Handle : { Flat, Percent, Multiplier }) TestTrue(TEXT("Normal handles remove the effects"), Stats->RemoveStatModifier(Handle));
		TestEqual(TEXT("Removal restores zero"), Stats->GetFinalStat(Type), 0.0f);
		TestTrue(TEXT("Permanent Flat supports delivery vulnerability"), Stats->ApplyPermanentFlat(Type, 50.0f));
		TestEqual(TEXT("Permanent change updates the base"), Stats->GetFinalStat(Type), 50.0f);
		TestTrue(TEXT("Stat views include the new type"), Stats->GetAllFinalStatViews().ContainsByPredicate([Type](const FARFinalStatView& View) { return View.StatType == Type; }));
	}
	FARCombatDamageRequest Request;
	Request.BaseDamage = 100.0f; Request.bCanCrit = false; Request.bGuaranteedHit = true;
	FAROffensiveStatSnapshot Offense;
	FARDefensiveStatSnapshot Defense;
	Defense.OverallDamageTakenIncrease = 20.0f;
	Defense.DeliveryDamageTakenIncrease = 30.0f;
	Defense.AttributeDamageTakenIncrease = 40.0f;
	FRandomStream Random(1);
	TestEqual(TEXT("Overall, delivery and attribute vulnerability add rather than multiply"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 190);
	Defense.AttributeDefense = 100.0f;
	TestEqual(TEXT("Vulnerability is applied after attribute defense"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 95);
	Request.bIgnoreDefense = true;
	TestEqual(TEXT("Ignore Defense does not bypass vulnerability"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 190);
	Request.bApplyAmplification = false;
	TestEqual(TEXT("Existing amplification toggle skips all taken-increase terms"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 100);
	Request.bApplyAmplification = true; Request.Attribute = EARDamageAttribute::Void;
	TestEqual(TEXT("Void bypasses delivery vulnerability too"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 100);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARDeliveryReductionFormulaTest,
	"AR.Foundation.Combat.DeliveryReductionFormula",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARDeliveryReductionFormulaTest::RunTest(const FString& Parameters)
{
	FARCombatDamageRequest Request;
	Request.BaseDamage = 100.0f;
	Request.bCanCrit = false;
	Request.bGuaranteedHit = true;
	FAROffensiveStatSnapshot Offense;
	FARDefensiveStatSnapshot Defense;
	FRandomStream Random(1);
	for (const EARDamageDelivery Delivery : { EARDamageDelivery::Direct, EARDamageDelivery::DamageOverTime })
	{
		Request.Delivery = Delivery;
		TestEqual(TEXT("Default delivery reduction preserves existing damage"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 100);
	}
	Defense.OverallRemainingDamageMultiplier = 0.8f;
	Defense.DeliveryRemainingDamageMultiplier = 0.5f;
	TestEqual(TEXT("Overall 20 and delivery 50 combine to 60 percent reduction"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 40);
	Defense.AttributeRemainingDamageMultiplier = 0.5f;
	TestEqual(TEXT("Attribute factor also multiplies the remaining damage"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 20);
	Request.bApplyAmplification = false;
	Request.bIgnoreDefense = true;
	TestEqual(TEXT("Amplification/defense toggles do not bypass reductions"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 20);
	Defense.DeliveryRemainingDamageMultiplier = 0.0f;
	TestEqual(TEXT("Full reduction blocks rather than creating minimum-one damage"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).Outcome, EARDamageOutcome::Blocked);
	Request.Attribute = EARDamageAttribute::Void;
	TestEqual(TEXT("Void also bypasses the delivery-specific reduction"), FARDamageResolver::Resolve(Request, Offense, Defense, Random).FinalDamage, 100);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARIndependentReductionTest,
	"AR.Foundation.Stats.IndependentReduction",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARIndependentReductionTest::RunTest(const FString& Parameters)
{
	UARStatsComponent* Stats = NewObject<UARStatsComponent>();
	bool bSuccess = false;
	FARStatModifierSpec Reduction;
	Reduction.StatType = EARStatType::OverallDamageReduction;
	Reduction.Operation = EARStatModifierOperation::IndependentDamageReduction;
	Reduction.Value = 50.0f;
	Reduction.Duration = -1.0f;
	Stats->AddStatModifier(Reduction, bSuccess);
	Stats->AddStatModifier(Reduction, bSuccess);
	TestEqual(TEXT("Two independent 50 percent reductions leave 25 percent damage"), Stats->GetDamageRemainingMultiplier(EARStatType::OverallDamageReduction), 0.25f);
	TestEqual(TEXT("Displayed final reduction is 75 percent"), Stats->GetFinalStat(EARStatType::OverallDamageReduction), 75.0f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARIndependentEvasionCooldownTest,
	"AR.Foundation.Stats.IndependentEvasionCooldown",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

// 0.10.0.7: Evasion and CooldownReduction stack multiplicatively like damage reductions; caps 50/40 stay.
bool FARIndependentEvasionCooldownTest::RunTest(const FString& Parameters)
{
	UARStatsComponent* Stats = NewObject<UARStatsComponent>();
	TestTrue(TEXT("Evasion uses multiplicative stacking"), UARStatsComponent::UsesIndependentStacking(EARStatType::Evasion));
	TestTrue(TEXT("Cooldown reduction uses multiplicative stacking"), UARStatsComponent::UsesIndependentStacking(EARStatType::CooldownReduction));
	TestTrue(TEXT("Damage reductions still stack multiplicatively"), UARStatsComponent::UsesIndependentStacking(EARStatType::PhysicalDamageReduction));
	TestFalse(TEXT("Attack power does not"), UARStatsComponent::UsesIndependentStacking(EARStatType::AttackPower));
	const auto Add = [Stats](EARStatType Type, EARStatModifierOperation Operation, float Value)
	{
		FARStatModifierSpec Spec;
		Spec.StatType = Type;
		Spec.Operation = Operation;
		Spec.Value = Value;
		Spec.Duration = -1.0f;
		bool bSuccess = false;
		const FARStatModifierHandle Handle = Stats->AddStatModifier(Spec, bSuccess);
		return bSuccess ? Handle : FARStatModifierHandle();
	};
	constexpr EARStatModifierOperation Independent = EARStatModifierOperation::IndependentDamageReduction;
	TArray<FARStatModifierHandle> Handles;
	Handles.Add(Add(EARStatType::Evasion, Independent, 10.0f));
	Handles.Add(Add(EARStatType::Evasion, Independent, 10.0f));
	Handles.Add(Add(EARStatType::Evasion, Independent, 20.0f));
	TestTrue(TEXT("Independent evasion sources are accepted"), Handles[0].IsValid() && Handles[1].IsValid() && Handles[2].IsValid());
	TestTrue(TEXT("Evasion 10 · 10 · 20 stacks to 35.2 (0.9 x 0.9 x 0.8 hit chance)"), FMath::IsNearlyEqual(Stats->GetFinalStat(EARStatType::Evasion), 35.2f, 0.001f));
	const FARStatModifierHandle Flat = Add(EARStatType::Evasion, EARStatModifierOperation::Flat, 10.0f);
	TestTrue(TEXT("Flat evasion is one combined source before independent ones"), FMath::IsNearlyEqual(Stats->GetFinalStat(EARStatType::Evasion), 41.68f, 0.001f));
	Handles.Add(Add(EARStatType::Evasion, Independent, 40.0f));
	TestEqual(TEXT("Evasion cap 50 still applies"), Stats->GetFinalStat(EARStatType::Evasion), 50.0f);
	for (const FARStatModifierHandle Handle : Handles) Stats->RemoveStatModifier(Handle);
	TestEqual(TEXT("Only the flat source remains"), Stats->GetFinalStat(EARStatType::Evasion), 10.0f);
	Stats->RemoveStatModifier(Flat);
	TestEqual(TEXT("Removing all sources restores zero evasion"), Stats->GetFinalStat(EARStatType::Evasion), 0.0f);

	const FARStatModifierHandle FirstCooldown = Add(EARStatType::CooldownReduction, Independent, 20.0f);
	Add(EARStatType::CooldownReduction, Independent, 20.0f);
	TestTrue(TEXT("Cooldown reduction 20 · 20 stacks to 36"), FMath::IsNearlyEqual(Stats->GetFinalStat(EARStatType::CooldownReduction), 36.0f, 0.001f));
	Add(EARStatType::CooldownReduction, Independent, 20.0f);
	TestEqual(TEXT("Cooldown reduction cap 40 still applies"), Stats->GetFinalStat(EARStatType::CooldownReduction), 40.0f);
	Stats->RemoveStatModifier(FirstCooldown);
	TestTrue(TEXT("Removing one source recomputes below the cap"), FMath::IsNearlyEqual(Stats->GetFinalStat(EARStatType::CooldownReduction), 36.0f, 0.001f));

	AddExpectedError(TEXT("multiplicative stacking) operation is only valid"), EAutomationExpectedErrorFlags::Contains, 1, false);
	TestFalse(TEXT("Independent operation is still rejected for attack power"), Add(EARStatType::AttackPower, Independent, 10.0f).IsValid());
	return true;
}

#endif
