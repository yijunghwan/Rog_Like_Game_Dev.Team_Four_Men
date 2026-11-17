#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Interaction/ARItemPickupActors.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Acquisition/ARRewardSessionComponent.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Foundation/Blueprint/ARResourceBlueprintLibrary.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARStaminaComponent.h"

namespace ARAcquisitionTests
{
	struct FScope
	{
		UWorld* World;
		AARPlayerCharacter* Player;
		FScope()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false,
				FName(*FString::Printf(TEXT("ARAcquisition_%s"), *FGuid::NewGuid().ToString(EGuidFormats::Digits))), GetTransientPackage());
			World->AddToRoot();
			GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			Player = World->SpawnActor<AARPlayerCharacter>(FVector::ZeroVector, FRotator::ZeroRotator, Params);
			Player->DispatchBeginPlay();
		}
		~FScope()
		{
			Player->RouteEndPlay(EEndPlayReason::EndPlayInEditor);
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
			World->RemoveFromRoot();
		}
	};
	UARItemDefinition* Definition(int32 Id, FGameplayTag Type = ARGameplayTags::Item_Type_PassiveRelic)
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
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPassiveCapacityTest, "AR.Acquisition.Foundation.PassiveCapacity",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPassiveCapacityTest::RunTest(const FString& Parameters)
{
	using namespace ARAcquisitionTests;
	FScope S; auto* P = S.Player; auto* L = P->GetLoadoutComponent();
	TestEqual(TEXT("Player defaults to three passive slots"), P->GetMaxPassiveRelicCount(), 3);
	TestFalse(TEXT("Invalid capacity rejected"), P->SetMaxPassiveRelicCount(-2));
	TestTrue(TEXT("Limit can exceed seven"), P->SetMaxPassiveRelicCount(12));
	for (int32 I = 0; I < 12; ++I) TestNotNull(TEXT("Acquire up to configured limit"), Acquire(P, Definition(I + 1)));
	TestEqual(TEXT("Twelve real inventory entries"), L->GetPassiveRelicCount(), 12);
	TestEqual(TEXT("Thirteenth rejected at reservation"), L->BeginLoadoutAcquisition(Definition(13)).Status.Result, EARRequestResult::SlotFull);
	P->SetMaxPassiveRelicCount(20);
	for (int32 I = 12; I < 20; ++I) TestNotNull(TEXT("Increased limit permits more"), Acquire(P, Definition(I + 1)));
	P->SetMaxPassiveRelicCount(3);
	TestEqual(TEXT("Lowering does not destroy owned relics"), L->GetPassiveRelicCount(), 20);
	TestEqual(TEXT("Lowered limit blocks new acquisitions"), L->BeginLoadoutAcquisition(Definition(21)).Status.Result, EARRequestResult::SlotFull);
	TestNotNull(TEXT("Active slots are independent"), Acquire(P, Definition(22, ARGameplayTags::Item_Type_ActiveRelic)));
	TestFalse(TEXT("Negative legacy sentinel is no longer a stat capacity"), P->SetMaxPassiveRelicCount(-1));
	FARStatModifierSpec Bonus; Bonus.StatType=EARStatType::MaxPassiveRelicCount; Bonus.Value=30; Bonus.Duration=-1;
	bool bCapacityBonusSuccess=false;
	const auto Handle=P->GetStatsComponent()->AddStatModifier(Bonus,bCapacityBonusSuccess);
	TestTrue(TEXT("Capacity supports ordinary stat modifiers"),bCapacityBonusSuccess);
	TestEqual(TEXT("Normal stat modifier expands capacity"),P->GetMaxPassiveRelicCount(),33);
	TestNotNull(TEXT("Expanded stat permits another passive"), Acquire(P, Definition(23)));
	P->GetStatsComponent()->RemoveStatModifier(Handle);
	TestEqual(TEXT("Removing capacity bonus preserves owned passives"),L->GetPassiveRelicCount(),21);
	TestEqual(TEXT("Capacity returns to the base stat"),P->GetMaxPassiveRelicCount(),3);
	P->GetStatsComponent()->ApplyPermanentFlat(EARStatType::MaxPassiveRelicCount,2);
	TestEqual(TEXT("Permanent flat advances base capacity"),P->GetMaxPassiveRelicCount(),5);
	P->GetStatsComponent()->SetBaseStat(EARStatType::MaxPassiveRelicCount,7.9f);
	TestEqual(TEXT("Capacity floors fractional values"),P->GetMaxPassiveRelicCount(),7);
	P->GetStatsComponent()->SetBaseStat(EARStatType::MaxPassiveRelicCount,-2);
	TestEqual(TEXT("Negative capacity clamps to zero"),P->GetMaxPassiveRelicCount(),0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPassiveCapacityCommitTest, "AR.Acquisition.Foundation.PassiveCapacityCommit",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPassiveCapacityCommitTest::RunTest(const FString& Parameters)
{
	using namespace ARAcquisitionTests;
	FScope S; auto* P = S.Player; auto* L = P->GetLoadoutComponent();
	P->SetMaxPassiveRelicCount(1);
	const auto Pending = L->BeginLoadoutAcquisition(Definition(1));
	TestTrue(TEXT("Initially valid reservation"), Pending.Status.IsSuccess());
	P->SetMaxPassiveRelicCount(0);
	FARRequestStatus Status;
	TestNull(TEXT("Commit rechecks changed capacity"), L->CommitLoadoutAcquisition(Pending.Token, Status));
	TestEqual(TEXT("Rejected with slot-full reason"), Status.Result, EARRequestResult::SlotFull);
	TestEqual(TEXT("No partially acquired item"), L->GetPassiveRelicCount(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARDestroyOwnedRelicTest, "AR.Acquisition.Foundation.DestroyWithoutPickup",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARDestroyOwnedRelicTest::RunTest(const FString& Parameters)
{
	using namespace ARAcquisitionTests;
	FScope S; auto* P = S.Player; auto* L = P->GetLoadoutComponent();
	auto* D = Definition(1);
	FARStatModifierSpec Bonus; Bonus.StatType = EARStatType::AttackPower; Bonus.Value = 10; Bonus.Duration = -1;
	D->DefaultStatModifiers.Add(Bonus);
	const auto* Passive = Acquire(P, D);
	const FGuid Id = Passive->GetInstanceId();
	TestEqual(TEXT("Owned bonus applied"), P->GetStatsComponent()->GetFinalStat(EARStatType::AttackPower), 10.f);
	FARRequestStatus Status;
	TestFalse(TEXT("Wrong type cannot remove target"), L->DestroyOwnedRelic(Id, EARLoadoutItemKind::ActiveRelic, Status));
	TestTrue(TEXT("Passive removed through new route"), L->DestroyOwnedRelic(Id, EARLoadoutItemKind::PassiveRelic, Status));
	TestEqual(TEXT("Owned bonus removed"), P->GetStatsComponent()->GetFinalStat(EARStatType::AttackPower), 0.f);
	TestEqual(TEXT("Inventory changed"), L->GetPassiveRelicCount(), 0);
	TestFalse(TEXT("Duplicate removal rejected"), L->DestroyOwnedRelic(Id, EARLoadoutItemKind::PassiveRelic, Status));
	int32 Pickups = 0; for (TActorIterator<AARLoadoutItemPickup> It(S.World); It; ++It) ++Pickups;
	TestEqual(TEXT("No world pickup created"), Pickups, 0);
	const auto* Active = Acquire(P, Definition(2, ARGameplayTags::Item_Type_ActiveRelic));
	TestFalse(TEXT("Passive service does not remove active"), L->DestroyOwnedRelic(Active->GetInstanceId(), EARLoadoutItemKind::PassiveRelic, Status));
	TestTrue(TEXT("Active confirmation can destroy active"), L->DestroyOwnedRelic(Active->GetInstanceId(), EARLoadoutItemKind::ActiveRelic, Status));
	const auto* Weapon = Acquire(P, Definition(3, ARGameplayTags::Item_Type_Weapon));
	TestFalse(TEXT("Equipped weapon is not removable"), L->DestroyOwnedRelic(Weapon->GetInstanceId(), EARLoadoutItemKind::Weapon, Status));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAREvolutionPreviewTest, "AR.Acquisition.Foundation.ReadOnlyEvolutionPreview",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FAREvolutionPreviewTest::RunTest(const FString& Parameters)
{
	using namespace ARAcquisitionTests;
	FScope S; auto* P = S.Player; auto* L = P->GetLoadoutComponent();
	auto* First = Definition(1, ARGameplayTags::Item_Type_Weapon);
	auto* Second = Definition(2, ARGameplayTags::Item_Type_Weapon);
	First->EvolutionGroupId = Second->EvolutionGroupId = TEXT("PreviewTest");
	Second->EvolutionStage = 2; First->NextEvolutionCandidates.Add(Second);
	const auto* Weapon = Acquire(P, First);
	const auto Preview = L->GetWeaponEvolutionPreview();
	TestTrue(TEXT("Preview has a valid next stage"), Preview.Status.IsSuccess());
	TestEqual(TEXT("One preview candidate"), Preview.Candidates.Num(), 1);
	TestFalse(TEXT("Preview creates no execution token"), Preview.Token.Id.IsValid());
	TestTrue(TEXT("Opening preview keeps weapon instance"), L->GetEquippedWeapon() == Weapon);
	const auto Actual = L->RequestWeaponEvolution();
	TestTrue(TEXT("Explicit request still auto-commits one candidate"), Actual.Status.IsSuccess());
	TestNotNull(TEXT("Actual evolution result"), Actual.EvolvedInstance.Get());
	TestEqual(TEXT("Equipped next stage"), L->GetEquippedWeapon()->GetItemDefinition(), static_cast<const UARItemDefinition*>(Second));
	return true;
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARAcquisitionReceiptTest, "AR.Acquisition.Transactions.RewardAndReceipts",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARAcquisitionReceiptTest::RunTest(const FString& Parameters)
{
	using namespace ARAcquisitionTests;
	FScope S; auto* P = S.Player; auto* A = P->GetAcquisitionComponent(); auto* Stats = P->GetStatsComponent();
	P->SetMaxPassiveRelicCount(1); Stats->SetBaseStat(EARStatType::Money,100);
	FARResolvedReward Reward; Reward.Kind = EARRewardKind::Relic; Reward.Relic = Definition(1); Reward.Gold = 15;
	const FGuid Request = FGuid::NewGuid();
	TestTrue(TEXT("Real relic and gold purchase"), A->ExecuteReward(Reward,30,Request).IsSuccess());
	TestEqual(TEXT("Cost and reward share authoritative Money"), A->GetMoney(),85.0);
	TestEqual(TEXT("One owned instance"), P->GetLoadoutComponent()->GetPassiveRelicCount(),1);
	TestTrue(TEXT("Duplicate receipt returned"), A->ExecuteReward(Reward,30,Request).IsSuccess());
	TestEqual(TEXT("Duplicate applies no second debit/reward"), A->GetMoney(),85.0);
	Reward.Gold = 16;
	TestEqual(TEXT("Changed payload cannot reuse receipt"), A->ExecuteReward(Reward,30,Request).Status.Result,EARRequestResult::StaleRequest);
	Reward.Relic = Definition(2);
	const auto Full = A->ExecuteReward(Reward,20,FGuid::NewGuid());
	TestEqual(TEXT("Full reason preserved"), Full.Status.Result,EARRequestResult::SlotFull);
	TestEqual(TEXT("Failed purchase charges nothing"), A->GetMoney(),85.0);
	const FGuid Owned = P->GetLoadoutComponent()->GetLoadoutInventory()[0].InstanceId;
	TestFalse(TEXT("Wrong service kind is not charged"), A->ExecuteRelicRemoval(Owned,EARLoadoutItemKind::ActiveRelic,20,FGuid::NewGuid()).IsSuccess());
	TestEqual(TEXT("Wrong target cost preserved"), A->GetMoney(),85.0);
	TestTrue(TEXT("Confirmed removal pays once"), A->ExecuteRelicRemoval(Owned,EARLoadoutItemKind::PassiveRelic,20,FGuid::NewGuid()).IsSuccess());
	TestEqual(TEXT("Removal cost"), A->GetMoney(),65.0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARAcquisitionStatTest, "AR.Acquisition.Transactions.StatFailureAndHealing",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARAcquisitionStatTest::RunTest(const FString& Parameters)
{
	using namespace ARAcquisitionTests;
	FScope S; auto* P = S.Player; auto* A = P->GetAcquisitionComponent(); auto* Stats = P->GetStatsComponent();
	Stats->SetBaseStat(EARStatType::Money,100);
	FARResolvedReward R; R.Kind = EARRewardKind::Stat; R.Gold = 5; R.Stat.RewardId = TEXT("PowerReward");
	R.Stat.Modifier.StatType = EARStatType::AttackPower; R.Stat.Modifier.Value = 8;
	TestTrue(TEXT("Permanent stat with companion gold"), A->ExecuteReward(R,0,FGuid::NewGuid()).IsSuccess());
	TestEqual(TEXT("Real base power changed"), Stats->GetBaseStat(EARStatType::AttackPower),8.f);
	TestEqual(TEXT("Companion gold"), A->GetMoney(),105.0);
	R.Stat.Modifier.Operation = EARStatModifierOperation::IndependentDamageReduction;
	TestFalse(TEXT("Invalid stat operation rejected"), A->ExecuteReward(R,40,FGuid::NewGuid()).IsSuccess());
	TestEqual(TEXT("Failed stat purchase cost restored"), A->GetMoney(),105.0);
	FARSourceInfo Source; float Remaining;
	UARResourceBlueprintLibrary::TryConsumeMana(P,35,Source,Remaining);
	UARResourceBlueprintLibrary::TryConsumeStamina(P,20,Source,Remaining);
	const FGuid Healing = FGuid::NewGuid();
	TestTrue(TEXT("Healing service"), A->ExecuteHealing(EARHealthRestoreMode::Fixed,30,80,Healing).IsSuccess());
	TestEqual(TEXT("Healing charge"), A->GetMoney(),25.0);
	TestEqual(TEXT("Mana restored fully"), P->GetManaComponent()->GetCurrent(),P->GetManaComponent()->GetMax());
	TestEqual(TEXT("Stamina restored fully"), P->GetStaminaComponent()->GetCurrent(),P->GetStaminaComponent()->GetMax());
	TestTrue(TEXT("Repeated healing receipt"), A->ExecuteHealing(EARHealthRestoreMode::Fixed,30,80,Healing).IsSuccess());
	TestEqual(TEXT("No double healing charge"), A->GetMoney(),25.0);
	return true;
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRewardSessionTest, "AR.Acquisition.Chest.FrozenCardsAndReroll",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRewardSessionTest::RunTest(const FString& Parameters)
{
	using namespace ARAcquisitionTests;
	FScope S; auto* P=S.Player;
	auto* C=NewObject<UARRewardSessionComponent>(P);
	FARRewardGroupDefinition G; G.Kind=EARRewardKind::Stat; G.Selection.Id=TEXT("Power");
	G.Stat.RewardId=TEXT("Power"); G.Stat.Modifier.Value=7; G.Gold.Minimum=10; G.Gold.Maximum=30;
	C->Settings.Groups.Add(G); C->Settings.SkipGold.Minimum=C->Settings.SkipGold.Maximum=4;
	P->GetStatsComponent()->SetBaseStat(EARStatType::Luck,10);
	P->GetStatsComponent()->SetBaseStat(EARStatType::Money,0);
	FText Error; TestTrue(TEXT("First opening"),C->Open(P,912,Error));
	const auto First=C->GetSession();
	TestEqual(TEXT("Three cards"),First.Cards.Num(),3);
	TestEqual(TEXT("Luck grants two local rerolls"),First.RerollsRemaining,2);
	TestEqual(TEXT("No duplicate stat reward on second card"),First.Cards[1].Kind,EARRewardKind::Gold);
	TestEqual(TEXT("Third card also falls back to group gold"),First.Cards[2].Kind,EARRewardKind::Gold);
	P->GetStatsComponent()->SetBaseStat(EARStatType::Luck,100);
	C->Settings.SkipGold.Minimum=C->Settings.SkipGold.Maximum=999;
	TestTrue(TEXT("Viewing again"),C->Open(P,124,Error));
	TestEqual(TEXT("Viewing keeps frozen luck"),C->GetSession().Luck,10.0);
	TestEqual(TEXT("Viewing keeps skip gold"),C->GetSession().SkipGold,4);
	TestEqual(TEXT("Viewing consumes no random draw"),C->GetSession().Random.GetCurrentSeed(),First.Random.GetCurrentSeed());
	const auto Target=First.Cards[0];
	TestTrue(TEXT("One-card reroll"),C->Reroll(First.SessionId,Target.CardId,Target.Revision).IsSuccess());
	const auto Rerolled=C->GetSession();
	TestEqual(TEXT("Token consumed once"),Rerolled.RerollsRemaining,1);
	TestEqual(TEXT("Only selected revision changes"),Rerolled.Cards[0].Revision,1);
	TestEqual(TEXT("Second card ID preserved"),Rerolled.Cards[1].CardId,First.Cards[1].CardId);
	TestEqual(TEXT("Second card gold preserved"),Rerolled.Cards[1].Gold,First.Cards[1].Gold);
	TestEqual(TEXT("Skip is not rerolled"),Rerolled.SkipGold,First.SkipGold);
	TestFalse(TEXT("Old card revision cannot consume token"),C->Reroll(First.SessionId,Target.CardId,0).IsSuccess());
	TestEqual(TEXT("Stale request leaves tokens"),C->GetSession().RerollsRemaining,1);
	FARRewardSession Saved; FARRewardChestSettings Frozen; C->Capture(Saved,Frozen);
	auto* Restored=NewObject<UARRewardSessionComponent>(P);
	TestTrue(TEXT("Restore after forced close/room reconstruction"),Restored->Restore(Saved,Frozen));
	TestTrue(TEXT("Same-run reaccess"),Restored->Open(P,0,Error));
	TestEqual(TEXT("Reaccess preserves random position"),Restored->GetSession().Random.GetCurrentSeed(),Saved.Random.GetCurrentSeed());
	TestEqual(TEXT("Reaccess preserves remaining tokens"),Restored->GetSession().RerollsRemaining,1);
	TestEqual(TEXT("Closing/capture/restore paid nothing"),P->GetAcquisitionComponent()->GetMoney(),0.0);
	const auto Chosen=Saved.Cards[0];
	TestTrue(TEXT("Actual stat and gold choice"),Restored->Choose(Saved.SessionId,Chosen.CardId,Chosen.Revision).IsSuccess());
	TestEqual(TEXT("Stat reward applied once"),P->GetStatsComponent()->GetBaseStat(EARStatType::AttackPower),7.f);
	TestEqual(TEXT("Only chosen card gold"),P->GetAcquisitionComponent()->GetMoney(),double(Chosen.Gold));
	TestFalse(TEXT("Completed session rejects repeated choice"),Restored->Choose(Saved.SessionId,Chosen.CardId,Chosen.Revision).IsSuccess());
	TestFalse(TEXT("Cannot also skip after choice"),Restored->Skip(Saved.SessionId).IsSuccess());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRewardSkipTest, "AR.Acquisition.Chest.SkipAndInvalidSettings",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRewardSkipTest::RunTest(const FString& Parameters)
{
	using namespace ARAcquisitionTests;
	FScope S; auto* P=S.Player; auto* C=NewObject<UARRewardSessionComponent>(P);
	FText Error; TestFalse(TEXT("Empty settings rejected"),C->Open(P,1,Error));
	TestFalse(TEXT("Failed open creates no session"),C->GetSession().SessionId.IsValid());
	FARRewardGroupDefinition G; G.Kind=EARRewardKind::Gold; G.Selection.Id=TEXT("Gold"); G.Gold.Minimum=G.Gold.Maximum=10;
	C->Settings.Groups.Add(G); C->Settings.SkipGold.Minimum=C->Settings.SkipGold.Maximum=5;
	TestTrue(TEXT("Valid retry"),C->Open(P,1,Error));
	const auto Session=C->GetSession();
	TestTrue(TEXT("Skip pays configured amount"),C->Skip(Session.SessionId).IsSuccess());
	TestEqual(TEXT("Only skip gold paid"),P->GetAcquisitionComponent()->GetMoney(),5.0);
	TestFalse(TEXT("Cannot duplicate skip"),C->Skip(Session.SessionId).IsSuccess());
	TestEqual(TEXT("Repeated skip pays nothing"),P->GetAcquisitionComponent()->GetMoney(),5.0);
	return true;
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRunUIOrderTest, "AR.Acquisition.UI.PassivePresentationOrder",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRunUIOrderTest::RunTest(const FString& Parameters)
{
	using namespace ARAcquisitionTests;
	FScope S; auto* P=S.Player; auto* L=P->GetLoadoutComponent(); auto* UI=P->FindComponentByClass<UARRunUIComponent>();
	TestNotNull(TEXT("Player has opt-in connection"),UI); if (!UI) return false;
	TestFalse(TEXT("Legacy player keeps old UI"),UI->bEnabled);
	P->SetMaxPassiveRelicCount(20);
	for (int32 I=0;I<20;++I)
	{
		auto* D=Definition(I+1); FARStatModifierSpec M; M.Value=1; D->DefaultStatModifiers.Add(M);
		TestNotNull(TEXT("Twenty passive fixtures"),Acquire(P,D));
	}
	const auto Before=L->GetLoadoutInventory(); const auto Order=UI->GetPassiveOrder();
	TestEqual(TEXT("Presentation includes every owned passive"),Order.Num(),20);
	TestTrue(TEXT("Last moves before first"),UI->ReorderPassive(Order[19],Order[0]));
	TestEqual(TEXT("Presentation order changed"),UI->GetPassiveOrder()[0],Order[19]);
	TestEqual(TEXT("Inventory registration order is untouched"),L->GetLoadoutInventory()[0].InstanceId,Before[0].InstanceId);
	TestEqual(TEXT("No effect was removed or duplicated"),P->GetStatsComponent()->GetFinalStat(EARStatType::AttackPower),20.f);
	TestFalse(TEXT("Unknown drag target rejected"),UI->ReorderPassive(Order[0],FGuid::NewGuid()));
	FARRequestStatus Status; L->DestroyOwnedRelic(Order[19],EARLoadoutItemKind::PassiveRelic,Status);
	TestEqual(TEXT("Removed relic disappears from presentation"),UI->GetPassiveOrder().Num(),19);
	TestEqual(TEXT("Remaining effect total"),P->GetStatsComponent()->GetFinalStat(EARStatType::AttackPower),19.f);
	return true;
}
#endif
