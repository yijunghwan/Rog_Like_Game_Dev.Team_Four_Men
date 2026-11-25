#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Foundation/Blueprint/ARStatsBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Characters/ARBaseEnemy.h"
#include "Foundation/Components/ARActionComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Interaction/ARItemPickupActors.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include <limits>

namespace ARPermanentStatTests
{
	struct FWorldScope
	{
		UWorld* World;
		FWorldScope()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false,
				FName(*FString::Printf(TEXT("ARPermanentStat_%s"), *FGuid::NewGuid().ToString())), GetTransientPackage());
			World->AddToRoot();
			GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
		}
		~FWorldScope()
		{
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
			World->RemoveFromRoot();
		}
		template<class T> T* Spawn()
		{
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			T* Actor = World->SpawnActor<T>(FVector::ZeroVector, FRotator::ZeroRotator, Params);
			Actor->DispatchBeginPlay();
			return Actor;
		}
	};
	FARStatModifierSpec Permanent(EARStatType Type, float Value)
	{
		FARStatModifierSpec Spec;
		Spec.StatType = Type;
		Spec.Operation = EARStatModifierOperation::PermanentFlat;
		Spec.Value = Value;
		Spec.Source.SourceId = TEXT("PermanentTest");
		return Spec;
	}
	bool Apply(AActor* Actor, const FARStatModifierSpec& Spec)
	{
		bool bSuccess = false;
		UARStatsBlueprintLibrary::ApplyStatModifier(Actor, Spec, bSuccess);
		return bSuccess;
	}
	bool HasMoneyView(UARStatsComponent* Stats)
	{
		return Stats->GetAllFinalStatViews().ContainsByPredicate([](const FARFinalStatView& View) { return View.StatType == EARStatType::Money; });
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARResourceRecoveryTest, "AR.Foundation.Stats.ResourceRecovery",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARResourceRecoveryTest::RunTest(const FString& Parameters)
{
	using namespace ARPermanentStatTests;
	FWorldScope Scope;
	auto* Player = Scope.Spawn<AARPlayerCharacter>();
	auto* Stats = Player->GetStatsComponent();
	auto* Health = Player->GetHealthComponent();
	FARCombatDamageResult Damage;
	Damage.Outcome = EARDamageOutcome::Applied;
	Damage.FinalDamage = Damage.HealthDamage = 70;
	TestTrue(TEXT("Start with missing HP"), Health->ApplyResolvedDamage(Damage));

	FARSourceInfo Source;
	Source.SourceId = TEXT("RecoveryTest");
	Stats->SetBaseStat(EARStatType::RecoveryPower, -20.0f);
	TestEqual(TEXT("Negative recovery power uses neutral multiplier"), Health->RestoreHealth(10.0f, Source), 10.0f);
	Stats->SetBaseStat(EARStatType::RecoveryPower, 20.0f);
	TestEqual(TEXT("Regular recovery is scaled once"), Health->RestoreHealth(10.0f, Source), 12.0f);
	TestEqual(TEXT("Absorption uses same recovery power"), Health->RestoreHealthWithCause(10.0f, Source, EARHealthRestoreCause::Absorption), 12.0f);

	FARShieldSpec Shield;
	Shield.Source = Source;
	Shield.Duration = 10.0f;
	Shield.Amount = 50.0f;
	Shield.bReplaceTimedShieldsFromSameSource = true;
	bool bApplied = false;
	const auto OldShield = Health->ApplyShield(Shield, bApplied);
	TestTrue(TEXT("New shield is granted"), bApplied && OldShield.IsValid());
	TestEqual(TEXT("Shield is scaled once at grant"), Health->GetCurrentShield(), 60.0f);
	Stats->SetBaseStat(EARStatType::RecoveryPower, 50.0f);
	TestEqual(TEXT("Existing shield is unchanged by later recovery power"), Health->GetCurrentShield(), 60.0f);
	Shield.Amount = 0.0f;
	Health->ApplyShield(Shield, bApplied);
	TestFalse(TEXT("Zero replacement is rejected"), bApplied);
	TestEqual(TEXT("Invalid replacement preserves existing shield"), Health->GetCurrentShield(), 60.0f);
	Shield.Amount = 20.0f;
	Health->ApplyShield(Shield, bApplied);
	TestEqual(TEXT("Valid replacement updates only once"), Health->GetCurrentShield(), 30.0f);

	auto Growth = Permanent(EARStatType::MaxHealth, 20.0f);
	const float BeforeGrowth = Health->GetCurrentHealth();
	TestTrue(TEXT("Permanent max HP growth succeeds"), Apply(Player, Growth));
	TestEqual(TEXT("Max HP growth recovers unscaled amount"), Health->GetCurrentHealth(), BeforeGrowth + 20.0f);
	Growth.bRecoverMaxHealthIncrease = false;
	TestTrue(TEXT("Opt-out growth succeeds"), Apply(Player, Growth));
	TestEqual(TEXT("Opt-out leaves current HP"), Health->GetCurrentHealth(), BeforeGrowth + 20.0f);

	Growth.Operation = EARStatModifierOperation::Flat;
	Growth.Duration = 10.0f;
	Growth.bRecoverMaxHealthIncrease = true;
	const auto Timed = Stats->AddStatModifier(Growth, bApplied);
	TestTrue(TEXT("Timed max HP growth succeeds"), bApplied && Timed.IsValid());
	TestEqual(TEXT("Timed growth recovers exact increase"), Health->GetCurrentHealth(), BeforeGrowth + 40.0f);
	Stats->RemoveStatModifier(Timed);
	TestEqual(TEXT("Removal changes only the upper limit if current HP fits"), Health->GetCurrentHealth(), BeforeGrowth + 40.0f);
	Health->RestoreHealthWithCause(0.0f, Source, EARHealthRestoreCause::FullRestore);
	TestEqual(TEXT("Explicit full restoration reaches maximum"), Health->GetCurrentHealth(), Health->GetMaxHealth());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARItemAcquisitionHealthRecoveryTest, "AR.Foundation.Stats.ItemAcquisitionHealthRecovery",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARItemAcquisitionHealthRecoveryTest::RunTest(const FString& Parameters)
{
	using namespace ARPermanentStatTests;
	FWorldScope Scope;
	auto* Player = Scope.Spawn<AARPlayerCharacter>();
	auto* Health = Player->GetHealthComponent();
	auto* Stats = Player->GetStatsComponent();
	FARCombatDamageResult Damage;
	Damage.Outcome = EARDamageOutcome::Applied;
	Damage.FinalDamage = Damage.HealthDamage = 70;
	TestTrue(TEXT("Injure the player"), Health->ApplyResolvedDamage(Damage));
	Stats->SetBaseStat(EARStatType::RecoveryPower, 50.0f);
	Stats->SetBaseStat(EARStatType::Money, 20.0f);

	auto MakeRelic = [](int32 Id) {
		auto* Definition = NewObject<UARItemDefinition>();
		Definition->ItemId = Id;
		Definition->ItemTypeTag = ARGameplayTags::Item_Type_PassiveRelic;
		Definition->RuntimeBehaviorClass = UARLoadoutItemInstance::StaticClass();
		return Definition;
	};
	FARStatModifierSpec Flat;
	Flat.StatType = EARStatType::MaxHealth;
	Flat.Value = 20.0f;
	TestTrue(TEXT("Item DA default is checked (0.7.1.3 follow-up)"), Flat.bRecoverMaxHealthOnItemAcquisition);
	FARStatModifierSpec Checked = Flat;
	Flat.bRecoverMaxHealthOnItemAcquisition = false;
	FARStatModifierSpec Percent = Flat;
	Percent.Operation = EARStatModifierOperation::AdditivePercent;
	Percent.Value = 50.0f;
	auto* PickupRelic = MakeRelic(9101);
	PickupRelic->DefaultStatModifiers = {Checked, Percent};
	auto* Pickup = Scope.Spawn<AARLoadoutItemPickup>();
	Pickup->AssignItemDefinition(PickupRelic);
	TestTrue(TEXT("World pickup commits the checked relic"), Pickup->Interact_Implementation(Player).IsSuccess());
	TestEqual(TEXT("Both DA rows raise the maximum"), Health->GetMaxHealth(), 180.0f);
	TestEqual(TEXT("Checked contribution is thirty HP, without recovery-power scaling"), Health->GetCurrentHealth(), 60.0f);

	FARResolvedReward Reward;
	Reward.Kind = EARRewardKind::Relic;
	Reward.Relic = MakeRelic(9102);
	Reward.Relic->DefaultStatModifiers = {Flat};
	auto* Acquisition = Player->GetAcquisitionComponent();
	TestTrue(TEXT("Unchecked relic purchase succeeds"), Acquisition->ExecuteReward(Reward, 5, FGuid::NewGuid()).IsSuccess());
	TestEqual(TEXT("Unchecked DA increases only the maximum"), Health->GetMaxHealth(), 210.0f);
	TestEqual(TEXT("Unchecked DA grants no HP"), Health->GetCurrentHealth(), 60.0f);

	Reward.Relic = MakeRelic(9103);
	Reward.Relic->DefaultStatModifiers = {Checked};
	TestFalse(TEXT("Unaffordable checked purchase fails"), Acquisition->ExecuteReward(Reward, 99, FGuid::NewGuid()).IsSuccess());
	TestEqual(TEXT("Failed purchase grants no HP"), Health->GetCurrentHealth(), 60.0f);
	const FGuid Request = FGuid::NewGuid();
	TestTrue(TEXT("Checked purchase commits"), Acquisition->ExecuteReward(Reward, 5, Request).IsSuccess());
	TestEqual(TEXT("Transaction grants checked increase exactly once"), Health->GetCurrentHealth(), 90.0f);
	TestTrue(TEXT("Duplicate request returns the committed result"), Acquisition->ExecuteReward(Reward, 5, Request).IsSuccess());
	TestEqual(TEXT("Duplicate request does not heal again"), Health->GetCurrentHealth(), 90.0f);

	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARItemAcquisitionDefaultRecoveryTest, "AR.Foundation.Stats.ItemAcquisitionDefaultRecovery",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARItemAcquisitionDefaultRecoveryTest::RunTest(const FString& Parameters)
{
	using namespace ARPermanentStatTests;
	// Rows that never saved the field (e.g. N045) follow the default (on). Dropping and picking up again recovers again.
	FWorldScope Scope;
	auto* Player = Scope.Spawn<AARPlayerCharacter>();
	auto* Health = Player->GetHealthComponent();
	auto* Loadout = Player->GetLoadoutComponent();
	FARCombatDamageResult Damage;
	Damage.Outcome = EARDamageOutcome::Applied;
	Damage.FinalDamage = Damage.HealthDamage = 30;
	TestTrue(TEXT("Injure the player to 70/100"), Health->ApplyResolvedDamage(Damage));
	FARStatModifierSpec DefaultRow;
	DefaultRow.StatType = EARStatType::MaxHealth;
	DefaultRow.Value = 15.0f;
	TestTrue(TEXT("Default-constructed row is checked"), DefaultRow.bRecoverMaxHealthOnItemAcquisition);
	auto* Relic = NewObject<UARItemDefinition>();
	Relic->ItemId = 9104;
	Relic->ItemTypeTag = ARGameplayTags::Item_Type_PassiveRelic;
	Relic->RuntimeBehaviorClass = UARLoadoutItemInstance::StaticClass();
	Relic->DefaultStatModifiers = {DefaultRow};
	auto* Pickup = Scope.Spawn<AARLoadoutItemPickup>();
	Pickup->AssignItemDefinition(Relic);
	TestTrue(TEXT("Default-row relic pickup commits"), Pickup->Interact_Implementation(Player).IsSuccess());
	TestEqual(TEXT("70/100 -> maximum 115"), Health->GetMaxHealth(), 115.0f);
	TestEqual(TEXT("70/100 -> current 85"), Health->GetCurrentHealth(), 85.0f);
	FGuid Instance;
	for (const FARLoadoutItemSnapshot& Item : Loadout->GetLoadoutInventory()) if (Item.Definition == Relic) Instance = Item.InstanceId;
	FARLoadoutDropRequest Drop; FARRequestStatus DropStatus;
	TestTrue(TEXT("Relic can be dropped"), Instance.IsValid() && Loadout->DiscardLoadoutItem(Instance, Drop, DropStatus));
	TestEqual(TEXT("Drop lowers maximum to 100"), Health->GetMaxHealth(), 100.0f);
	Damage.FinalDamage = Damage.HealthDamage = 20;
	TestTrue(TEXT("Injure again to 65/100"), Health->ApplyResolvedDamage(Damage));
	auto* Again = Scope.Spawn<AARLoadoutItemPickup>();
	Again->AssignItemDefinition(Relic);
	TestTrue(TEXT("Re-acquisition commits"), Again->Interact_Implementation(Player).IsSuccess());
	TestEqual(TEXT("Re-acquisition recovers again (allowed): 65/100 -> 80/115"), Health->GetCurrentHealth(), 80.0f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARMaxHealthRewardExactIncreaseTest, "AR.Foundation.Stats.MaxHealthRewardExactIncrease",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARMaxHealthRewardExactIncreaseTest::RunTest(const FString& Parameters)
{
	using namespace ARPermanentStatTests;
	// Regression for "max HP +3 reward lowered 200 to 199": a PermanentFlat +3 reward raises the base exactly by 3,
	// with or without an Excalibur-like owned Flat +100 row, at base 100 and 500.
	struct FCase { const TCHAR* Name; float Base; float OwnedFlat; float OwnedPercent; float Expected; };
	const FCase Cases[] = {
		{TEXT("No weapon, base 100"), 100.0f, 0.0f, 0.0f, 103.0f},
		{TEXT("Excalibur-like Flat +100, base 100"), 100.0f, 100.0f, 0.0f, 203.0f},
		{TEXT("No weapon, base 500"), 500.0f, 0.0f, 0.0f, 503.0f},
		{TEXT("Additive +50%, base 100"), 100.0f, 0.0f, 50.0f, 154.5f},
	};
	for (const FCase& Case : Cases)
	{
		FWorldScope Scope;
		auto* Player = Scope.Spawn<AARPlayerCharacter>();
		auto* Health = Player->GetHealthComponent();
		auto* Stats = Player->GetStatsComponent();
		Stats->SetBaseStat(EARStatType::MaxHealth, Case.Base);
		auto AddOwned = [&](EARStatModifierOperation Operation, float Value)
		{
			FARStatModifierSpec Spec;
			Spec.StatType = EARStatType::MaxHealth;
			Spec.Operation = Operation;
			Spec.Value = Value;
			bool bApplied = false;
			Stats->AddStatModifier(Spec, bApplied);
			TestTrue(FString::Printf(TEXT("%s: owned modifier applied"), Case.Name), bApplied);
		};
		if (Case.OwnedFlat != 0.0f) AddOwned(EARStatModifierOperation::Flat, Case.OwnedFlat);
		if (Case.OwnedPercent != 0.0f) AddOwned(EARStatModifierOperation::AdditivePercent, Case.OwnedPercent);
		Health->RestoreHealthWithCause(0.0f, FARSourceInfo(), EARHealthRestoreCause::FullRestore);
		const float Before = Health->GetMaxHealth();

		FARResolvedReward Reward;
		Reward.Kind = EARRewardKind::Stat;
		Reward.Stat.RewardId = TEXT("Example_Health");
		Reward.Stat.Modifier = Permanent(EARStatType::MaxHealth, 3.0f);
		TestTrue(FString::Printf(TEXT("%s: reward commits"), Case.Name),
			Player->GetAcquisitionComponent()->ExecuteReward(Reward, 0, FGuid::NewGuid()).IsSuccess());
		TestEqual(FString::Printf(TEXT("%s: maximum %.1f -> %.1f"), Case.Name, Before, Case.Expected), Health->GetMaxHealth(), Case.Expected);
		TestTrue(FString::Printf(TEXT("%s: maximum never decreases"), Case.Name), Health->GetMaxHealth() > Before);
		TestEqual(FString::Printf(TEXT("%s: base raised by exactly 3"), Case.Name), Stats->GetBaseStat(EARStatType::MaxHealth), Case.Base + 3.0f);
		TestEqual(FString::Printf(TEXT("%s: current HP recovers the increase"), Case.Name), Health->GetCurrentHealth(), Case.Expected);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPermanentStatBaseTest, "AR.Foundation.Stats.PermanentFlat.BaseAndLifetime",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPermanentStatBaseTest::RunTest(const FString& Parameters)
{
	using namespace ARPermanentStatTests;
	FWorldScope Scope;
	AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>();
	UARStatsComponent* Stats = Player->GetStatsComponent();
	Stats->SetBaseStat(EARStatType::AttackPower, 10.0f);
	FARStatModifierSpec Percent;
	Percent.StatType = EARStatType::AttackPower;
	Percent.Operation = EARStatModifierOperation::AdditivePercent;
	Percent.Value = 50.0f;
	bool bSuccess = false;
	const FARStatModifierHandle PercentHandle = UARStatsBlueprintLibrary::ApplyStatModifier(Player, Percent, bSuccess);
	TestTrue(TEXT("Legacy percent produces reversible handle"), bSuccess && PercentHandle.IsValid());
	FARStatModifierSpec Spec = Permanent(EARStatType::AttackPower, 10.0f);
	Spec.Duration = 0.0f; // Ignored, unlike a recorded modifier.
	Spec.HUDDisplay = EARStatEffectDisplay::Buff;
	Spec.bAffectedByTenacity = true;
	const FARStatModifierHandle Handle = UARStatsBlueprintLibrary::ApplyStatModifier(Player, Spec, bSuccess);
	TestTrue(TEXT("Permanent operation succeeds without a handle"), bSuccess && !Handle.IsValid());
	TestEqual(TEXT("Base is directly changed"), Stats->GetBaseStat(EARStatType::AttackPower), 20.0f);
	TestEqual(TEXT("Existing percent still applies"), Stats->GetFinalStat(EARStatType::AttackPower), 30.0f);
	TestFalse(TEXT("Source query finds no permanent record"), Stats->GetModifiersBySource(EARModifierSourceCategory::All, Spec.Source.SourceId).bExists);
	TestTrue(TEXT("No HUD buff record"), Stats->GetVisibleStatEffects().IsEmpty());
	TestFalse(TEXT("There is no removable handle"), UARStatsBlueprintLibrary::RemoveStatModifier(Player, Handle));
	TestEqual(TEXT("Source removal cannot undo base edit"), UARStatsBlueprintLibrary::RemoveStatModifiersBySource(Player, EARModifierSourceCategory::All, Spec.Source.SourceId), 0);
	Stats->RemoveStatModifier(PercentHandle);
	TestEqual(TEXT("Removing percent leaves new base"), Stats->GetFinalStat(EARStatType::AttackPower), 20.0f);
	for (int32 Index = 0; Index < 200; ++Index) Apply(Player, Permanent(EARStatType::AttackPower, 1.0f));
	TestEqual(TEXT("Repeated growth accumulates only the value"), Stats->GetBaseStat(EARStatType::AttackPower), 220.0f);
	TestEqual(TEXT("No modifier entries accumulated"), Stats->ClearModifiers(), 0);
	TestFalse(TEXT("Permanent-only changes do not enable tick"), Stats->IsComponentTickEnabled());
	TestTrue(TEXT("Negative permanent change succeeds"), Apply(Player, Permanent(EARStatType::AttackPower, -20.0f)));
	TestEqual(TEXT("Negative delta subtracts"), Stats->GetBaseStat(EARStatType::AttackPower), 200.0f);
	Spec = Permanent(EARStatType::AttackPower, 1.0f);
	Spec.bStackOnly = true;
	TestFalse(TEXT("Stack-only incompatible"), Apply(Player, Spec));
	Spec.bStackOnly = false;
	Spec.bGuaranteeEvasion = true;
	TestFalse(TEXT("Guarantees incompatible"), Apply(Player, Spec));
	TestFalse(TEXT("Null target is safe"), Apply(nullptr, Permanent(EARStatType::AttackPower, 1.0f)));
	TestFalse(TEXT("Non-finite delta rejected"), Apply(Player, Permanent(EARStatType::AttackPower, std::numeric_limits<float>::infinity())));
	TestFalse(TEXT("Invalid stat rejected"), Apply(Player, Permanent(EARStatType::Count, 1.0f)));
	Stats->SetBaseStat(EARStatType::AttackPower, std::numeric_limits<float>::max());
	TestFalse(TEXT("Overflow rejected atomically"), Apply(Player, Permanent(EARStatType::AttackPower, std::numeric_limits<float>::max())));
	TestEqual(TEXT("Overflow leaves base intact"), Stats->GetBaseStat(EARStatType::AttackPower), std::numeric_limits<float>::max());
	TestTrue(TEXT("Existing final clamp still applies"), Apply(Player, Permanent(EARStatType::MaxHealth, -200.0f)));
	TestEqual(TEXT("Max health final minimum preserved"), Stats->GetFinalStat(EARStatType::MaxHealth), 1.0f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARMoneyStatTest, "AR.Foundation.Stats.Money.PlayerOnlyBalance",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARMoneyStatTest::RunTest(const FString& Parameters)
{
	using namespace ARPermanentStatTests;
	static_assert(static_cast<uint8>(EARStatModifierOperation::Flat) == 0);
	static_assert(static_cast<uint8>(EARStatModifierOperation::IndependentDamageReduction) == 3);
	static_assert(static_cast<uint8>(EARStatModifierOperation::PermanentFlat) == 4);
	static_assert(static_cast<uint8>(EARStatType::OverallDamageTakenIncrease) == 46);
	static_assert(static_cast<uint8>(EARStatType::Money) == 47);
	FWorldScope Scope;
	AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>();
	UARStatsComponent* Stats = Player->GetStatsComponent();
	TestEqual(TEXT("Money defaults to zero"), Stats->GetFinalStat(EARStatType::Money), 0.0f);
	TestTrue(TEXT("Player list includes Money"), HasMoneyView(Stats));
	TestTrue(TEXT("Earn money"), Apply(Player, Permanent(EARStatType::Money, 100.0f)));
	TestTrue(TEXT("Spend money"), Apply(Player, Permanent(EARStatType::Money, -30.0f)));
	TestEqual(TEXT("Money balance"), Stats->GetFinalStat(EARStatType::Money), 70.0f);
	TestFalse(TEXT("Overdraft rejected"), Apply(Player, Permanent(EARStatType::Money, -71.0f)));
	TestEqual(TEXT("Failed spend leaves balance intact"), Stats->GetBaseStat(EARStatType::Money), 70.0f);
	Stats->SetBaseStat(EARStatType::Money, -1.0f);
	TestEqual(TEXT("Direct setter cannot make negative money"), Stats->GetBaseStat(EARStatType::Money), 70.0f);
	TestTrue(TEXT("Exact spend allowed"), Apply(Player, Permanent(EARStatType::Money, -70.0f)));
	TestEqual(TEXT("Exact spend ends at zero"), Stats->GetFinalStat(EARStatType::Money), 0.0f);
	AARBaseEnemy* Enemy = Scope.Spawn<AARBaseEnemy>();
	TestFalse(TEXT("Enemy cannot receive money"), Apply(Enemy, Permanent(EARStatType::Money, 100.0f)));
	TestFalse(TEXT("Enemy list excludes money"), HasMoneyView(Enemy->GetStatsComponent()));
	Enemy->GetStatsComponent()->SetBaseStat(EARStatType::Money, 100.0f);
	TestFalse(TEXT("Money is not stored on enemy"), Enemy->GetStatsComponent()->BaseStats.Contains(EARStatType::Money));
	TestEqual(TEXT("Enemy money query returns zero"), Enemy->GetStatsComponent()->GetFinalStat(EARStatType::Money), 0.0f);
	FARStatModifierSpec Legacy = Permanent(EARStatType::Money, 10.0f);
	Legacy.Operation = EARStatModifierOperation::Flat;
	bool bSuccess = false;
	TestFalse(TEXT("Recorded money also rejects enemy"), UARStatsBlueprintLibrary::ApplyStatModifier(Enemy, Legacy, bSuccess).IsValid());
	TestFalse(TEXT("Recorded money reports failure"), bSuccess);
	const FARStatModifierHandle MoneyBuff = UARStatsBlueprintLibrary::ApplyStatModifier(Player, Legacy, bSuccess);
	TestTrue(TEXT("Player can still use reversible money adjustment"), bSuccess && MoneyBuff.IsValid());
	TestEqual(TEXT("Temporary money changes final value"), Stats->GetFinalStat(EARStatType::Money), 10.0f);
	TestFalse(TEXT("Temporary money cannot fund a base overdraft"), Apply(Player, Permanent(EARStatType::Money, -10.0f)));
	Stats->RemoveStatModifier(MoneyBuff);
	TestTrue(TEXT("Money uses existing fractional stat representation"), Apply(Player, Permanent(EARStatType::Money, 0.5f)));
	TestEqual(TEXT("Money is not implicitly rounded"), Stats->GetFinalStat(EARStatType::Money), 0.5f);
	AARPlayerCharacter* AuthoredPlayer = Scope.World->SpawnActor<AARPlayerCharacter>();
	AuthoredPlayer->GetStatsComponent()->BaseStats.Add(EARStatType::Money, -50.0f);
	AuthoredPlayer->DispatchBeginPlay();
	TestEqual(TEXT("Invalid authored starting money normalizes to zero"), AuthoredPlayer->GetStatsComponent()->GetBaseStat(EARStatType::Money), 0.0f);
	AActor* Environment = Scope.World->SpawnActor<AActor>();
	UARStatsComponent* EnvironmentalStats = NewObject<UARStatsComponent>(Environment);
	Environment->AddInstanceComponent(EnvironmentalStats);
	EnvironmentalStats->RegisterComponent();
	TestFalse(TEXT("Environment cannot receive money"), Apply(Environment, Permanent(EARStatType::Money, 100.0f)));
	TestFalse(TEXT("Environment list excludes money"), HasMoneyView(EnvironmentalStats));
	TestTrue(TEXT("Non-player ordinary stats permit permanent changes"), Apply(Enemy, Permanent(EARStatType::AttackPower, 20.0f)));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPermanentOwnershipTest, "AR.Foundation.Stats.PermanentFlat.OwnershipGuards",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPermanentOwnershipTest::RunTest(const FString& Parameters)
{
	using namespace ARPermanentStatTests;
	FWorldScope Scope;
	AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>();
	UARStatsComponent* Stats = Player->GetStatsComponent();
	FARStatModifierSpec Spec = Permanent(EARStatType::AttackPower, 10.0f);
	bool bSuccess = true;
	TestFalse(TEXT("Recorded component path rejects Permanent Flat"), Stats->AddStatModifier(Spec, bSuccess).IsValid());
	TestFalse(TEXT("Recorded path reports failure"), bSuccess);
	FARRequestStatus Start;
	const FARActionHandle Action = Player->GetActionComponent()->TryStartAction(FARActionRequest(), Start);
	TestTrue(TEXT("Action starts"), Action.IsValid());
	TestFalse(TEXT("Action-owned permanent rejected"), Player->GetActionComponent()->ApplyActionStatModifier(Action, Spec, bSuccess).IsValid());
	TestFalse(TEXT("Action-owned reports failure"), bSuccess);
	UARItemDefinition* Definition = NewObject<UARItemDefinition>(Player);
	UARLoadoutItemInstance* Item = NewObject<UARLoadoutItemInstance>(Player);
	Item->InitializeInstance(Player, Definition);
	TestTrue(TEXT("Empty item registers"), Item->RegisterItem());
	TestFalse(TEXT("Item-owned permanent rejected"), Item->ApplyItemStatModifier(Spec, bSuccess).IsValid());
	TestFalse(TEXT("Item-owned reports failure"), bSuccess);
	TestEqual(TEXT("Rejected owned calls do not modify base"), Stats->GetBaseStat(EARStatType::AttackPower), 0.0f);
	TestTrue(TEXT("General node in item content can apply permanent"), Apply(Item->GetItemOwner(), Spec));
	Player->GetActionComponent()->EndAction(Action);
	Item->UnregisterItem(EARItemRemovalReason::Discarded);
	TestEqual(TEXT("Owner cleanup does not undo permanent"), Stats->GetFinalStat(EARStatType::AttackPower), 10.0f);
	Definition->DefaultStatModifiers.Add(Spec);
	UARLoadoutItemInstance* InvalidItem = NewObject<UARLoadoutItemInstance>(Player);
	InvalidItem->InitializeInstance(Player, Definition);
	AddExpectedError(TEXT("Failed to apply default modifier"), EAutomationExpectedErrorFlags::Contains, 1);
	TestFalse(TEXT("DA default permanent rejected without irreversible mutation"), InvalidItem->RegisterItem());
	TestEqual(TEXT("Failed DA registration leaves base intact"), Stats->GetBaseStat(EARStatType::AttackPower), 10.0f);
	return true;
}

#endif
