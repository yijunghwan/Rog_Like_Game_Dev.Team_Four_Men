#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
// 0.10.0.7.2 (1-B): guaranteed card slot, empty-group exclusion, bundle stat cards, shrine price steps, extra clear rewards.
#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARAcquisitionLibrary.h"
#include "Acquisition/ARFacilityServiceComponent.h"
#include "Acquisition/ARRewardSessionComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Map/ARMapDefinition.h"

namespace ARRewardRulesTests
{
	struct FScope
	{
		UWorld* World; AARPlayerCharacter* Player;
		FScope()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false,
				FName(*FString::Printf(TEXT("ARRewardRules_%s"), *FGuid::NewGuid().ToString(EGuidFormats::Digits))), GetTransientPackage());
			World->AddToRoot(); GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
			FActorSpawnParameters Params; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			Player = World->SpawnActor<AARPlayerCharacter>(FVector::ZeroVector, FRotator::ZeroRotator, Params);
			Player->DispatchBeginPlay();
		}
		~FScope()
		{
			Player->RouteEndPlay(EEndPlayReason::EndPlayInEditor);
			GEngine->DestroyWorldContext(World); World->DestroyWorld(false); World->RemoveFromRoot();
		}
	};
	FARRewardStatDefinition Stat(const TCHAR* Id, EARStatType Type, float Value, bool bSpecial = false,
		EARStatModifierOperation Op = EARStatModifierOperation::PermanentFlat)
	{
		FARRewardStatDefinition D; D.RewardId = Id; D.Name = FText::FromString(Id); D.Description = FText::FromString(FString(Id) + TEXT(" 설명"));
		D.Modifier.StatType = Type; D.Modifier.Value = Value; D.Modifier.Operation = Op; D.bSpecial = bSpecial; return D;
	}
	FARRewardGroupDefinition Group(const TCHAR* Id, EARRewardKind Kind, double Weight)
	{
		FARRewardGroupDefinition G; G.Selection.Id = Id; G.Selection.Weight = Weight; G.Kind = Kind; G.Gold.Minimum = 1; G.Gold.Maximum = 3; return G;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARGuaranteedCardTest, "AR.Acquisition.Chest.GuaranteedCardAndReroll",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARGuaranteedCardTest::RunTest(const FString& Parameters)
{
	using namespace ARRewardRulesTests;
	FScope S; auto* P = S.Player;
	for (int32 Seed = 1; Seed <= 20; ++Seed)
	{
		auto* C = NewObject<UARRewardSessionComponent>(P);
		// The guaranteed group has weight 0: it can only appear through the guaranteed slot.
		auto Fixed = Group(TEXT("Fixed"), EARRewardKind::Stat, 0);
		for (int32 I = 0; I < 12; ++I) Fixed.StatPool.Add(Stat(*FString::Printf(TEXT("S%d"), I), EARStatType::AttackPower, 1 + I));
		// Same stat type is fine for single-stat cards; ids differ.
		C->Settings.Groups = {Fixed, Group(TEXT("Gold"), EARRewardKind::Gold, 1)};
		C->Settings.GuaranteedGroupId = TEXT("Fixed"); C->Settings.SkipGold.Minimum = C->Settings.SkipGold.Maximum = 1;
		P->GetStatsComponent()->SetBaseStat(EARStatType::Luck, 15);
		FText Error; if (!TestTrue(TEXT("Open"), C->Open(P, Seed, Error))) return false;
		auto V = C->GetSession();
		TestTrue(TEXT("Slot 0 is the guaranteed group"), V.Cards[0].bGuaranteed && V.Cards[0].GroupId == FName(TEXT("Fixed")) && V.Cards[0].Kind == EARRewardKind::Stat);
		TestTrue(TEXT("Other slots use group weights"), !V.Cards[1].bGuaranteed && V.Cards[1].GroupId == FName(TEXT("Gold")) && V.Cards[2].GroupId == FName(TEXT("Gold")));
		TestEqual(TEXT("Luck 15 -> 3 rerolls"), V.RerollsRemaining, 3);
		for (int32 R = 0; R < 3; ++R)
		{
			const auto Card = C->GetSession().Cards[0];
			TestTrue(TEXT("Reroll guaranteed card"), C->Reroll(V.SessionId, Card.CardId, Card.Revision).IsSuccess());
			const auto After = C->GetSession().Cards[0];
			TestTrue(TEXT("Reroll keeps the guaranteed group"), After.bGuaranteed && After.GroupId == FName(TEXT("Fixed")) && After.Kind == EARRewardKind::Stat);
		}
	}
	// A wrong guaranteed id is a settings error.
	auto* Bad = NewObject<UARRewardSessionComponent>(P);
	Bad->Settings.Groups = {Group(TEXT("Gold"), EARRewardKind::Gold, 1)}; Bad->Settings.GuaranteedGroupId = TEXT("Missing");
	FText Error; TestFalse(TEXT("Unknown guaranteed group rejected"), Bad->Open(P, 1, Error));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAREmptyGroupTest, "AR.Acquisition.Chest.EmptyGroupSkipped",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FAREmptyGroupTest::RunTest(const FString& Parameters)
{
	using namespace ARRewardRulesTests;
	FScope S; auto* P = S.Player;
	auto* C = NewObject<UARRewardSessionComponent>(P);
	auto Curse = Group(TEXT("Curse"), EARRewardKind::Relic, 1000);
	Curse.RelicFilter.TypeFilter = ARGameplayTags::Item_Type_PassiveRelic; Curse.RelicFilter.Tags = {TEXT("NoSuchTag_10072")};
	auto One = Group(TEXT("Stat"), EARRewardKind::Stat, 1); One.Stat = Stat(TEXT("Only"), EARStatType::AttackPower, 2);
	C->Settings.Groups = {Curse, One, Group(TEXT("Gold"), EARRewardKind::Gold, 1)};
	FText Error; if (!TestTrue(TEXT("Open"), C->Open(P, 7, Error))) return false;
	const auto V = C->GetSession();
	int32 StatCards = 0;
	for (const auto& Card : V.Cards)
	{
		TestNotEqual(TEXT("A group without candidates is left out of the draw"), Card.GroupId, FName(TEXT("Curse")));
		StatCards += Card.Kind == EARRewardKind::Stat ? 1 : 0;
	}
	TestEqual(TEXT("The single stat appears once, then its group is empty too"), StatCards, 1);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARBundleStatTest, "AR.Acquisition.Chest.BundleStatCards",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARBundleStatTest::RunTest(const FString& Parameters)
{
	using namespace ARRewardRulesTests;
	FScope S; auto* P = S.Player;
	auto Pool = Group(TEXT("Stat"), EARRewardKind::Stat, 1); Pool.StatsPerCard = 2;
	Pool.StatPool = {Stat(TEXT("AP"), EARStatType::AttackPower, 7), Stat(TEXT("SP"), EARStatType::SpellPower, 7),
		Stat(TEXT("HP"), EARStatType::MaxHealth, 14), Stat(TEXT("Crit"), EARStatType::CriticalChance, 13),
		Stat(TEXT("Move"), EARStatType::MoveSpeed, 8, false, EARStatModifierOperation::AdditivePercent), Stat(TEXT("AS"), EARStatType::AttackSpeed, 22),
		Stat(TEXT("Stam"), EARStatType::MaxStamina, 32), Stat(TEXT("Def"), EARStatType::PhysicalDefense, 9),
		Stat(TEXT("Eva"), EARStatType::Evasion, 6, true, EARStatModifierOperation::IndependentDamageReduction),
		Stat(TEXT("CDR"), EARStatType::CooldownReduction, 10, true, EARStatModifierOperation::IndependentDamageReduction),
		Stat(TEXT("Regen"), EARStatType::RecoveryPower, 11, true), Stat(TEXT("Abs"), EARStatType::Absorption, 23, true)};
	for (int32 Seed = 1; Seed <= 40; ++Seed)
	{
		auto* C = NewObject<UARRewardSessionComponent>(P); C->Settings.Groups = {Pool};
		FText Error; if (!TestTrue(TEXT("Open"), C->Open(P, Seed, Error))) return false;
		TSet<FName> Ids;
		for (const auto& Card : C->GetSession().Cards)
		{
			if (!TestEqual(TEXT("Card is a stat card"), Card.Kind, EARRewardKind::Stat)) return false;
			if (!TestEqual(TEXT("Two stats per card"), Card.ExtraStats.Num(), 1)) return false;
			const auto& A = Card.Stat; const auto& B = Card.ExtraStats[0];
			TestNotEqual(TEXT("Different stat types"), uint8(A.Modifier.StatType), uint8(B.Modifier.StatType));
			TestFalse(TEXT("At most one special stat"), A.bSpecial && B.bSpecial);
			TestFalse(TEXT("No stat repeated across cards"), Ids.Contains(A.RewardId) || Ids.Contains(B.RewardId));
			Ids.Add(A.RewardId); Ids.Add(B.RewardId);
			TestTrue(TEXT("Bundle name lists both"), UARAcquisitionLibrary::GetRewardStatName(Card).ToString().Contains(B.Name.ToString()));
		}
	}
	// Choosing a bundle applies both stats.
	auto* C = NewObject<UARRewardSessionComponent>(P);
	auto Defense = Stat(TEXT("Def"), EARStatType::PhysicalDefense, 9); Defense.AlsoStats = {EARStatType::FireDefense, EARStatType::MagicDefense};
	auto Two = Pool; Two.StatPool = {Stat(TEXT("AP"), EARStatType::AttackPower, 7), Defense};
	auto Gold = Group(TEXT("Gold"), EARRewardKind::Gold, 1);
	C->Settings.Groups = {Two, Gold}; C->Settings.GuaranteedGroupId = TEXT("Stat");
	P->GetStatsComponent()->SetBaseStat(EARStatType::Money, 0);
	auto* St = P->GetStatsComponent();
	const float BaseAP = St->GetBaseStat(EARStatType::AttackPower), BasePhys = St->GetBaseStat(EARStatType::PhysicalDefense),
		BaseFire = St->GetBaseStat(EARStatType::FireDefense), BaseMagic = St->GetBaseStat(EARStatType::MagicDefense);
	FText Error; if (!TestTrue(TEXT("Open bundle"), C->Open(P, 3, Error))) return false;
	const auto Card = C->GetSession().Cards[0];
	TestTrue(TEXT("Choose bundle"), C->Choose(C->GetSession().SessionId, Card.CardId, Card.Revision).IsSuccess());
	TestEqual(TEXT("AP applied"), P->GetStatsComponent()->GetBaseStat(EARStatType::AttackPower), BaseAP + 7);
	TestEqual(TEXT("Physical defense applied"), St->GetBaseStat(EARStatType::PhysicalDefense), BasePhys + 9);
	TestEqual(TEXT("Fire defense applied together"), St->GetBaseStat(EARStatType::FireDefense), BaseFire + 9);
	TestEqual(TEXT("Magic defense applied together"), St->GetBaseStat(EARStatType::MagicDefense), BaseMagic + 9);
	TestEqual(TEXT("Card gold once"), P->GetAcquisitionComponent()->GetMoney(), double(Card.Gold));
	// A lone fire-defense candidate never pairs with the all-defense candidate (shared stat type).
	for (int32 Seed = 1; Seed <= 20; ++Seed)
	{
		auto* D = NewObject<UARRewardSessionComponent>(P);
		auto Pair = Pool; Pair.StatPool = {Defense, Stat(TEXT("Fire"), EARStatType::FireDefense, 3), Stat(TEXT("AP"), EARStatType::AttackPower, 7)};
		D->Settings.Groups = {Pair};
		if (!TestTrue(TEXT("Open defense pool"), D->Open(P, Seed, Error))) return false;
		const auto& First = D->GetSession().Cards[0];
		TArray<FName> Ids = {First.Stat.RewardId}; for (const auto& E : First.ExtraStats) Ids.Add(E.RewardId);
		TestFalse(TEXT("All-defense and fire defense never share a card"), Ids.Contains(FName(TEXT("Def"))) && Ids.Contains(FName(TEXT("Fire"))));
	}
	// Bad bundle settings: fewer distinct types than stats per card.
	auto* Bad = NewObject<UARRewardSessionComponent>(P);
	auto Same = Pool; Same.StatPool = {Stat(TEXT("A1"), EARStatType::AttackPower, 1), Stat(TEXT("A2"), EARStatType::AttackPower, 2)};
	Bad->Settings.Groups = {Same};
	TestFalse(TEXT("Bundle needs two stat types"), Bad->Open(P, 1, Error));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARShrinePriceTest, "AR.Acquisition.Shrine.PriceSteps",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARShrinePriceTest::RunTest(const FString& Parameters)
{
	FARFacilitySettings V;
	TestEqual(TEXT("First use free"), UARFacilityServiceComponent::CalculateShrinePrice(V, 0), 0);
	TestEqual(TEXT("Second use 150"), UARFacilityServiceComponent::CalculateShrinePrice(V, 1), 150);
	TestEqual(TEXT("Third use 200"), UARFacilityServiceComponent::CalculateShrinePrice(V, 2), 200);
	TestEqual(TEXT("Fourth use 250"), UARFacilityServiceComponent::CalculateShrinePrice(V, 3), 250);
	TestEqual(TEXT("Fifth use keeps +50 when no cap"), UARFacilityServiceComponent::CalculateShrinePrice(V, 4), 300);
	V.ShrineRepeatPriceMax = 250;
	TestEqual(TEXT("Cap"), UARFacilityServiceComponent::CalculateShrinePrice(V, 4), 250);
	V.ShrineRepeatPriceStep = MAX_int32;
	TestTrue(TEXT("No overflow"), UARFacilityServiceComponent::CalculateShrinePrice(V, MAX_int32) >= 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARShopSharedSlotTest, "AR.Acquisition.Shop.SharedChestSlot",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARShopSharedSlotTest::RunTest(const FString& Parameters)
{
	FARFacilitySettings V; V.OfferCount = 6;
	auto Add = [&V](const TCHAR* Id, EARShopProduct Kind, int32 Min, int32 Max, double Weight, FName Set)
	{
		FARShopGroup G; G.Id = Id; G.Kind = Kind; G.Minimum = Min; G.Maximum = Max; G.Weight = Weight; G.ExclusiveGroupId = Set; V.Groups.Add(G);
	};
	Add(TEXT("Remove"), EARShopProduct::Removal, 1, 1, 1, NAME_None);
	Add(TEXT("Stat"), EARShopProduct::RandomStat, 1, 5, 1, NAME_None);
	for (const TCHAR* Id : {TEXT("ChestBronze"), TEXT("ChestSilver"), TEXT("ChestGold")}) Add(Id, EARShopProduct::Chest, 1, 1, 100, TEXT("Chest"));
	int32 Seen[3] = {};
	for (int32 Seed = 1; Seed <= 300; ++Seed)
	{
		FRandomStream R(Seed); TArray<FARShopOffer> Offers; FText Error;
		if (!TestTrue(TEXT("Allocate"), UARFacilityServiceComponent::AllocateOffers(V, R, Offers, Error))) return false;
		int32 Chests = 0;
		for (const auto& O : Offers)
			for (int32 I = 0; I < 3; ++I) if (O.GroupId == V.Groups[2 + I].Id) { ++Chests; ++Seen[I]; }
		if (!TestEqual(TEXT("Exactly one chest in the shared slot despite heavy weights"), Chests, 1)) return false;
		TestEqual(TEXT("Six offers"), Offers.Num(), 6);
	}
	TestTrue(TEXT("Every chest tier appears"), Seen[0] > 50 && Seen[1] > 50 && Seen[2] > 50);
	V.Groups[2].Minimum = 2; V.Groups[2].Maximum = 2; TArray<FARShopOffer> Offers; FText Error; FRandomStream R(1);
	TestFalse(TEXT("Shared set member minimum above 1 rejected"), UARFacilityServiceComponent::AllocateOffers(V, R, Offers, Error));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARShopCountLimitTest, "AR.Acquisition.Shop.NineSlotCountLimits",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARShopCountLimitTest::RunTest(const FString& Parameters)
{
	// 0.10.0.7 shop: 9 offers, relics 5~8 (T1 2~4, T2 1~3, T3 0~2, T4 0~1), others 1~4 (each at most 1, chests share one slot).
	FARFacilitySettings V; V.OfferCount = 9;
	V.CountLimits = {{}, {}}; V.CountLimits[0].Id = TEXT("Relic"); V.CountLimits[0].Minimum = 5; V.CountLimits[0].Maximum = 8;
	V.CountLimits[1].Id = TEXT("Other"); V.CountLimits[1].Minimum = 1; V.CountLimits[1].Maximum = 4;
	auto Add = [&V](const TCHAR* Id, EARShopProduct Kind, int32 Min, int32 Max, FName Count, FName Set = NAME_None)
	{
		FARShopGroup G; G.Id = Id; G.Kind = Kind; G.Minimum = Min; G.Maximum = Max; G.Weight = 1; G.CountGroupId = Count; G.ExclusiveGroupId = Set;
		if (Kind == EARShopProduct::Relic) { G.RelicFilter.TypeFilter = ARGameplayTags::Item_Type_PassiveRelic; G.RelicFilter.Tags = {Id}; }
		V.Groups.Add(G);
	};
	Add(TEXT("T1"), EARShopProduct::Relic, 2, 4, TEXT("Relic")); Add(TEXT("T2"), EARShopProduct::Relic, 1, 3, TEXT("Relic"));
	Add(TEXT("T3"), EARShopProduct::Relic, 0, 2, TEXT("Relic")); Add(TEXT("T4"), EARShopProduct::Relic, 0, 1, TEXT("Relic"));
	Add(TEXT("Remove"), EARShopProduct::Removal, 0, 1, TEXT("Other")); Add(TEXT("Stat"), EARShopProduct::RandomStat, 0, 1, TEXT("Other"));
	Add(TEXT("Gamble"), EARShopProduct::RandomGold, 0, 1, TEXT("Other"));
	for (const TCHAR* Id : {TEXT("ChestBronze"), TEXT("ChestSilver"), TEXT("ChestGold")}) Add(Id, EARShopProduct::Chest, 0, 1, TEXT("Other"), TEXT("Chest"));
	TSet<int32> RelicTotals;
	for (int32 Seed = 1; Seed <= 500; ++Seed)
	{
		FRandomStream R(Seed); TArray<FARShopOffer> Offers; FText Error;
		if (!TestTrue(TEXT("Allocate"), UARFacilityServiceComponent::AllocateOffers(V, R, Offers, Error))) { AddError(Error.ToString()); return false; }
		TMap<FName, int32> Count; for (const auto& O : Offers) ++Count.FindOrAdd(O.GroupId);
		const int32 Relics = Count.FindRef(TEXT("T1")) + Count.FindRef(TEXT("T2")) + Count.FindRef(TEXT("T3")) + Count.FindRef(TEXT("T4"));
		const int32 Chests = Count.FindRef(TEXT("ChestBronze")) + Count.FindRef(TEXT("ChestSilver")) + Count.FindRef(TEXT("ChestGold"));
		const int32 Others = Count.FindRef(TEXT("Remove")) + Count.FindRef(TEXT("Stat")) + Count.FindRef(TEXT("Gamble")) + Chests;
		if (!TestEqual(TEXT("Nine offers"), Offers.Num(), 9)) return false;
		if (!TestTrue(TEXT("Relics 5~8"), Relics >= 5 && Relics <= 8) || !TestTrue(TEXT("Others 1~4"), Others >= 1 && Others <= 4)) return false;
		TestTrue(TEXT("Tier ranges"), Count.FindRef(TEXT("T1")) >= 2 && Count.FindRef(TEXT("T1")) <= 4 && Count.FindRef(TEXT("T2")) >= 1 && Count.FindRef(TEXT("T2")) <= 3
			&& Count.FindRef(TEXT("T3")) <= 2 && Count.FindRef(TEXT("T4")) <= 1);
		TestTrue(TEXT("Each other kind at most once, one chest slot"), Count.FindRef(TEXT("Remove")) <= 1 && Count.FindRef(TEXT("Stat")) <= 1 && Count.FindRef(TEXT("Gamble")) <= 1 && Chests <= 1);
		RelicTotals.Add(Relics);
	}
	TestTrue(TEXT("Both 5 and 8 relic shops occur"), RelicTotals.Contains(5) && RelicTotals.Contains(8));
	V.Groups[0].CountGroupId = TEXT("Missing"); TArray<FARShopOffer> Offers; FText Error; FRandomStream R(1);
	TestFalse(TEXT("Unknown count group rejected"), UARFacilityServiceComponent::AllocateOffers(V, R, Offers, Error));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARExtraClearRewardTest, "AR.Map.Rewards.ExtraClearRewardsValidation",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARExtraClearRewardTest::RunTest(const FString& Parameters)
{
	auto* D = NewObject<UARMapRoomDefinition>();
	D->VariantId = TEXT("BossTest"); D->RoomHostClass = AActor::StaticClass();
	FARMapFailure F;
	TestTrue(TEXT("No extras is valid"), D->ValidateDefinition(F));
	FARMapRewardDefinition Extra; D->ExtraClearRewards.Add(Extra);
	TestFalse(TEXT("Extra without class rejected"), D->ValidateDefinition(F));
	D->ExtraClearRewards[0].ActorClass = AActor::StaticClass(); D->ExtraClearRewards[0].LocationOffset = FVector(120, 0, 0);
	TestTrue(TEXT("Extra with class and offset valid"), D->ValidateDefinition(F));
	return true;
}
#endif
