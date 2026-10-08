#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "UObject/Script.h"
#include "UObject/StrongObjectPtr.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Characters/ARBaseEnemy.h"
#include "Foundation/Components/ARActionComponent.h"
#include "Foundation/Components/ARMovementControlComponent.h"
#include "Foundation/Components/ARStaggerComponent.h"
#include "Foundation/Components/ARStatusEffectComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARStaminaComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARConsumableComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Combat/ARCombatSubsystem.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Items/ARConsumableInstance.h"

namespace ARCallbackSafetyTests
{
	struct FWorldScope
	{
		UWorld* World;
		FWorldScope()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false,
				FName(*FString::Printf(TEXT("ARCallbackSafety_%s"), *FGuid::NewGuid().ToString())), GetTransientPackage());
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
			if (!Actor->IsActorInitialized()) Actor->PostInitializeComponents();
			Actor->DispatchBeginPlay();
			return Actor;
		}
	};

	// Scoped reflected thunks use the real BP callback/delegate paths without saving test assets.
	struct FHooks;
	static FHooks* Active = nullptr;
	struct FHooks
	{
		struct FSlot { UFunction* Function; EFunctionFlags Flags; FNativeFuncPtr Native; };
		TGuardValue<bool> ScriptGuard;
		TArray<FSlot> Slots;
		TFunction<void(AActor*, bool)> OnState;
		TFunction<void(EARResourceChangeReason)> OnMana;
		TFunction<void(EARResourceChangeReason)> OnStamina;
		TFunction<void()> OnSkill;
		TFunction<void(UARConsumableInstance*)> OnRegistered;
		TFunction<void(UARConsumableInstance*)> OnUse;
		TFunction<void(UARConsumableInstance*, EARConsumableRemovalReason)> OnUnregistered;
		TFunction<void(AARBaseCharacter*, const FARCombatDamageResult&)> OnDamage;
		TFunction<void(AARBaseCharacter*, const FARCombatDamageResult&)> OnDeath;
		TFunction<void(const FARCombatDamageResult&)> OnHit;
		FHooks() : ScriptGuard(GAllowActorScriptExecutionInEditor, true)
		{
			check(!Active); Active = this;
			Hook(AARBaseCharacter::StaticClass(), TEXT("HandleStaggerStateChanged"), &State);
			Hook(UARUIManagerComponent::StaticClass(), TEXT("HandleManaChanged"), &Mana);
			Hook(UARUIManagerComponent::StaticClass(), TEXT("HandleStaminaChanged"), &Stamina);
			Hook(UARLoadoutItemInstance::StaticClass(), TEXT("ExecuteItemSkill"), &Skill);
			Hook(UARConsumableInstance::StaticClass(), TEXT("ReceiveConsumableRegistered"), &Registered);
			Hook(UARConsumableInstance::StaticClass(), TEXT("ExecuteConsumableUse"), &Use);
			Hook(UARConsumableInstance::StaticClass(), TEXT("ReceiveConsumableUnregistered"), &Unregistered);
			Hook(AARBaseCharacter::StaticClass(), TEXT("ReceiveDamageApplied"), &Damage);
			Hook(AARBaseCharacter::StaticClass(), TEXT("ReceiveCharacterDeath"), &Death);
			Hook(UARUIManagerComponent::StaticClass(), TEXT("HandleOwnerDeath"), &Hit);
		}
		~FHooks()
		{
			for (const FSlot& Slot : Slots)
			{
				Slot.Function->FunctionFlags = Slot.Flags;
				Slot.Function->SetNativeFunc(Slot.Native);
			}
			Active = nullptr;
		}
		void Hook(UClass* Class, FName Name, FNativeFuncPtr Native)
		{
			UFunction* Function = Class->FindFunctionByName(Name); check(Function);
			Slots.Add({Function, Function->FunctionFlags, Function->GetNativeFunc()});
			Function->FunctionFlags |= FUNC_Native; Function->SetNativeFunc(Native);
		}
		static void State(UObject*, FFrame& Stack, RESULT_DECL)
		{
			P_GET_OBJECT(AActor, Target); P_GET_UBOOL(bState); P_FINISH;
			if (Active->OnState) Active->OnState(Target, bState);
		}
		static void Mana(UObject*, FFrame& Stack, RESULT_DECL)
		{
			P_GET_OBJECT(AActor, Target);
			P_GET_PROPERTY(FFloatProperty, Current); P_GET_PROPERTY(FFloatProperty, Maximum); P_GET_PROPERTY(FFloatProperty, Delta);
			P_GET_ENUM(EARResourceChangeReason, Reason); P_GET_STRUCT_REF(FARSourceInfo, Source); P_FINISH;
			if (Active->OnMana) Active->OnMana(static_cast<EARResourceChangeReason>(Reason));
		}
		static void Stamina(UObject*, FFrame& Stack, RESULT_DECL)
		{
			P_GET_OBJECT(AActor, Target);
			P_GET_PROPERTY(FFloatProperty, Current); P_GET_PROPERTY(FFloatProperty, Maximum); P_GET_PROPERTY(FFloatProperty, Delta);
			P_GET_ENUM(EARResourceChangeReason, Reason); P_GET_STRUCT_REF(FARSourceInfo, Source); P_FINISH;
			if (Active->OnStamina) Active->OnStamina(static_cast<EARResourceChangeReason>(Reason));
		}
		static void Skill(UObject*, FFrame& Stack, RESULT_DECL)
		{
			P_GET_PROPERTY(FNameProperty, SkillId); P_GET_STRUCT(FARActionHandle, Handle); P_FINISH;
			if (Active->OnSkill) Active->OnSkill();
		}
		static void Registered(UObject* Context, FFrame& Stack, RESULT_DECL)
		{
			P_FINISH; if (Active->OnRegistered) Active->OnRegistered(CastChecked<UARConsumableInstance>(Context));
		}
		static void Use(UObject* Context, FFrame& Stack, RESULT_DECL)
		{
			P_FINISH; if (Active->OnUse) Active->OnUse(CastChecked<UARConsumableInstance>(Context));
		}
		static void Unregistered(UObject* Context, FFrame& Stack, RESULT_DECL)
		{
			P_GET_ENUM(EARConsumableRemovalReason, Reason); P_FINISH;
			if (Active->OnUnregistered) Active->OnUnregistered(CastChecked<UARConsumableInstance>(Context), static_cast<EARConsumableRemovalReason>(Reason));
		}
		static void Damage(UObject* Context, FFrame& Stack, RESULT_DECL)
		{
			P_GET_STRUCT_REF(FARCombatDamageResult, Result); P_FINISH;
			if (Active->OnDamage) Active->OnDamage(CastChecked<AARBaseCharacter>(Context), Result);
		}
		static void Death(UObject* Context, FFrame& Stack, RESULT_DECL)
		{
			P_GET_STRUCT_REF(FARCombatDamageResult, Result); P_FINISH;
			if (Active->OnDeath) Active->OnDeath(CastChecked<AARBaseCharacter>(Context), Result);
		}
		static void Hit(UObject*, FFrame& Stack, RESULT_DECL)
		{
			P_GET_OBJECT(AActor, Subject); P_GET_STRUCT_REF(FARCombatDamageResult, Result); P_FINISH;
			if (Active->OnHit) Active->OnHit(Result);
		}
	};

	UARItemDefinition* Definition(AARPlayerCharacter* Player, bool bConsumable)
	{
		UARItemDefinition* Item = NewObject<UARItemDefinition>(Player);
		Item->ItemId = 999;
		Item->ItemTypeTag = bConsumable ? ARGameplayTags::Item_Type_Consumable : ARGameplayTags::Item_Type_PassiveRelic;
		Item->RuntimeBehaviorClass = bConsumable ? UARConsumableInstance::StaticClass() : UARLoadoutItemInstance::StaticClass();
		return Item;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARActionMovementCallbackSafetyTest, "AR.Foundation.Safety.Actions.MovementCallbackMutation",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARActionMovementCallbackSafetyTest::RunTest(const FString&)
{
	using namespace ARCallbackSafetyTests;
	FWorldScope Scope;
	AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>();
	UARActionComponent* Actions = Player->GetActionComponent();
	UARMovementControlComponent* Movement = Player->GetMovementControlComponent();
	bool bCalled = false;
	FDelegateHandle Observer = Movement->OnMovementLockChangedNative.AddLambda([&](AActor*, bool bBasic, bool)
	{
		if (!bBasic && !bCalled) { bCalled = true; Actions->CancelAllActions(EARActionCancelReason::Manual); }
	});
	FARActionRequest Request; Request.bBlockBasicMovementWhileActive = true;
	FARRequestStatus Status;
	const FARActionHandle Cancelled = Actions->TryStartAction(Request, Status);
	TestTrue(TEXT("Callback cancelled during creation"), bCalled);
	TestFalse(TEXT("Cancelled creation returns no live handle"), Cancelled.IsValid());
	TestFalse(TEXT("Cancelled creation does not report success"), Status.IsSuccess());
	TestTrue(TEXT("Orphaned movement lock is released"), Movement->CanBasicMove());
	Movement->OnMovementLockChangedNative.Remove(Observer);
	bCalled = false;
	Observer = Movement->OnMovementLockChangedNative.AddLambda([&](AActor*, bool bBasic, bool)
	{
		if (bBasic || bCalled) return;
		bCalled = true;
		for (int32 Index = 0; Index < 128; ++Index)
		{
			FARRequestStatus NestedStatus;
			TestTrue(TEXT("Callback can grow action storage"), Actions->TryStartAction(FARActionRequest(), NestedStatus).IsValid());
		}
	});
	const FARActionHandle Created = Actions->TryStartAction(Request, Status);
	Movement->OnMovementLockChangedNative.Remove(Observer);
	TestTrue(TEXT("Creation survives array reallocation"), Created.IsValid() && Status.IsSuccess());
	TestEqual(TEXT("All nested actions retained"), Actions->GetActiveActionCount(), 129);
	Actions->EndAction(Created);
	TestTrue(TEXT("Original action owns its movement lock"), Movement->CanBasicMove());
	Actions->CancelAllActions(EARActionCancelReason::Manual);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARActionProtectionCallbackSafetyTest, "AR.Foundation.Safety.Actions.ProtectionCallbackCancellation",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARActionProtectionCallbackSafetyTest::RunTest(const FString&)
{
	using namespace ARCallbackSafetyTests;
	FWorldScope Scope; AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>(); FHooks Hooks;
	UARActionComponent* Actions = Player->GetActionComponent();
	FScriptDelegate Delegate; Delegate.BindUFunction(Player, TEXT("HandleStaggerStateChanged"));
	Player->GetStaggerComponent()->OnSuperArmorChanged.Add(Delegate);
	Player->GetStatusEffectComponent()->OnCCImmunityChanged.Add(Delegate);
	Hooks.OnState = [&](AActor*, bool bActive) { if (bActive) Actions->CancelAllActions(EARActionCancelReason::Manual); };
	FARRequestStatus Status; bool bApplied;
	FARActionHandle Handle = Actions->TryStartAction(FARActionRequest(), Status);
	TestFalse(TEXT("Cancelled armor application has no handle"), Actions->ApplyActionSuperArmor(Handle, FARSuperArmorSpec(), bApplied).IsValid());
	TestFalse(TEXT("Cancelled armor is not reported as success"), bApplied);
	TestFalse(TEXT("No armor remains outside action ownership"), Player->GetStaggerComponent()->IsSuperArmorActive());
	Handle = Actions->TryStartAction(FARActionRequest(), Status);
	TestFalse(TEXT("Cancelled immunity has no handle"), Actions->ApplyActionCCImmunity(Handle, FARCCImmunitySpec(), bApplied).IsValid());
	TestFalse(TEXT("No immunity remains outside action ownership"), Player->GetStatusEffectComponent()->IsCCImmunityActive());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARSkillCostMutationSafetyTest, "AR.Foundation.Safety.Skills.CostCallbackRemoval",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARSkillCostMutationSafetyTest::RunTest(const FString&)
{
	using namespace ARCallbackSafetyTests;
	for (bool bOnMana : {true, false})
	{
	FWorldScope Scope; AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>(); FHooks Hooks;
	UARLoadoutComponent* Loadout = Player->GetLoadoutComponent();
	Player->GetStatsComponent()->SetBaseStat(EARStatType::MaxMana, 100);
	Player->GetStatsComponent()->SetBaseStat(EARStatType::MaxStamina, 100);
	FARSourceInfo Source; Player->GetManaComponent()->Restore(100, Source); Player->GetStaminaComponent()->Restore(100, Source);
	UARItemDefinition* Item = Definition(Player, false);
	FARSkillDefinition Skill; Skill.SkillId = TEXT("CostMutation"); Skill.InputMode = EARSkillInputMode::DirectTag;
	Skill.InputTag = ARGameplayTags::Input_Skill_1; Skill.ResourceCost.Mana = 20; Skill.ResourceCost.Stamina = 15; Skill.BaseCooldown = 5;
	Item->SkillDefinitions.Add(Skill);
	const FARLoadoutAcquisitionResult Acquire = Loadout->BeginLoadoutAcquisition(Item);
	FARRequestStatus Status;
	UARLoadoutItemInstance* Instance = Loadout->CommitLoadoutAcquisition(Acquire.Token, Status);
	if (!TestNotNull(TEXT("Test relic registered"), Instance)) return false;
	const FGuid Id = Instance->GetInstanceId();
	int32 Executions = 0; Hooks.OnSkill = [&]() { ++Executions; };
	bool bRemoved = false;
	auto RemoveDuringPayment = [&](EARResourceChangeReason Reason)
	{
		if (Reason != EARResourceChangeReason::Consume || bRemoved) return;
		bRemoved = true; FARLoadoutDropRequest Drop; FARRequestStatus DropStatus;
		TestTrue(TEXT("Cost callback can discard the pending item"), Loadout->DiscardLoadoutItem(Id, Drop, DropStatus));
		CollectGarbage(RF_NoFlags);
	};
	if (bOnMana) Hooks.OnMana = RemoveDuringPayment; else Hooks.OnStamina = RemoveDuringPayment;
	FARSkillGroupHandle Group;
	Status = Loadout->HandleSkillInput(ARGameplayTags::Input_Skill_1, Group);
	TestTrue(TEXT("Cost observer ran"), bRemoved);
	TestFalse(TEXT("Removed candidate rejects transaction"), Status.IsSuccess());
	TestFalse(TEXT("Rejected transaction returns no group"), Group.IsValid());
	TestEqual(TEXT("No removed skill executes"), Executions, 0);
	TestEqual(TEXT("Paid mana refunded"), Player->GetManaComponent()->GetCurrent(), 100.0f);
	TestEqual(TEXT("Stamina is unchanged or refunded after removal"), Player->GetStaminaComponent()->GetCurrent(), 100.0f);
	TestEqual(TEXT("No pending actions retained"), Player->GetActionComponent()->GetActiveActionCount(), 0);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARConsumableCallbackSafetyTest, "AR.Foundation.Safety.Consumables.ReentryAndGarbageCollection",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARConsumableCallbackSafetyTest::RunTest(const FString&)
{
	using namespace ARCallbackSafetyTests;
	FWorldScope Scope; AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>(); FHooks Hooks;
	UARConsumableComponent* Consumables = Player->GetConsumableComponent();
	Consumables->SetBaseMaxConsumableSlots(2);
	UARItemDefinition* Item = Definition(Player, true);
	TWeakObjectPtr<UARConsumableInstance> Registered;
	Hooks.OnRegistered = [&](UARConsumableInstance* Instance)
	{
		Registered = Instance;
		TestEqual(TEXT("Nested acquisition blocked during registration"), Consumables->TryAcquireConsumable(Item).Status.Result, EARRequestResult::Blocked);
		CollectGarbage(RF_NoFlags);
		TestTrue(TEXT("New instance survives registration GC"), IsValid(Instance));
	};
	const FARConsumableAcquisitionResult Acquire = Consumables->TryAcquireConsumable(Item);
	TestTrue(TEXT("Outer acquisition succeeds"), Acquire.Status.IsSuccess());
	TestEqual(TEXT("Only one slot occupied"), Consumables->GetConsumableSlots().FilterByPredicate([](const FARConsumableSlotSnapshot& S) { return S.bOccupied; }).Num(), 1);
	int32 Uses = 0, Removals = 0;
	Hooks.OnUse = [&](UARConsumableInstance* Instance)
	{
		++Uses; UARItemDefinition* NestedUsed; FARConsumableDropRequest Drop;
		TestEqual(TEXT("Same slot cannot execute twice"), Consumables->TryUseConsumableSlot(Acquire.SlotIndex, NestedUsed).Result, EARRequestResult::Blocked);
		TestEqual(TEXT("Nested replacement acquisition is blocked"), Consumables->TryAcquireConsumable(Item).Status.Result, EARRequestResult::Blocked);
		TestEqual(TEXT("Use callback cannot drop the in-flight slot"), Consumables->DropConsumableSlot(Acquire.SlotIndex, Drop).Result, EARRequestResult::Blocked);
		Consumables->SetBaseMaxConsumableSlots(0);
		CollectGarbage(RF_NoFlags);
		TestTrue(TEXT("Detached instance survives use GC"), IsValid(Instance));
	};
	Hooks.OnUnregistered = [&](UARConsumableInstance* Instance, EARConsumableRemovalReason Reason)
	{
		++Removals;
		TestFalse(TEXT("Cleanup observes already unregistered state"), Instance->IsRegistered());
		Instance->UnregisterFromSlot(Reason);
	};
	UARItemDefinition* Used;
	TestTrue(TEXT("Outer use succeeds"), Consumables->TryUseConsumableSlot(Acquire.SlotIndex, Used).IsSuccess());
	TestTrue(TEXT("Correct definition returned"), Used == Item);
	TestEqual(TEXT("Effect executes once"), Uses, 1);
	TestEqual(TEXT("Removal executes once"), Removals, 1);
	TestEqual(TEXT("Deferred resize applied after use"), Consumables->GetConsumableSlots().Num(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARConsumableOwnerEndPlaySafetyTest, "AR.Foundation.Safety.Consumables.OwnerDestroyedDuringRegistration",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARConsumableOwnerEndPlaySafetyTest::RunTest(const FString&)
{
	using namespace ARCallbackSafetyTests;
	FWorldScope Scope; AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>(); FHooks Hooks;
	UARConsumableComponent* Consumables = Player->GetConsumableComponent(); Consumables->SetBaseMaxConsumableSlots(1);
	UARItemDefinition* Item = Definition(Player, true);
	int32 Removed = 0;
	Hooks.OnRegistered = [&](UARConsumableInstance*) { Player->Destroy(); };
	Hooks.OnUnregistered = [&](UARConsumableInstance*, EARConsumableRemovalReason Reason)
	{
		++Removed; TestEqual(TEXT("Owner destruction reason retained"), Reason, EARConsumableRemovalReason::OwnerDestroyed);
		TestFalse(TEXT("Ending owner cannot accept a nested acquisition"), Consumables->TryAcquireConsumable(Item).Status.IsSuccess());
	};
	TestFalse(TEXT("Registration interrupted by owner EndPlay fails safely"), Consumables->TryAcquireConsumable(Item).Status.IsSuccess());
	TestEqual(TEXT("Reserved instance is cleaned once"), Removed, 1);
	TestEqual(TEXT("No stale slot survives owner EndPlay"), Consumables->GetConsumableSlots().Num(), 0);
	// Overflow cleanup can itself destroy the owner after EndPlay cleared the storage.
	Player = Scope.Spawn<AARPlayerCharacter>();
	Consumables = Player->GetConsumableComponent();
	Consumables->SetBaseMaxConsumableSlots(2);
	Item = Definition(Player, true);
	Hooks.OnRegistered = nullptr;
	Hooks.OnUnregistered = nullptr;
	TestTrue(TEXT("First overflow fixture acquired"), Consumables->TryAcquireConsumable(Item).Status.IsSuccess());
	TestTrue(TEXT("Second overflow fixture acquired"), Consumables->TryAcquireConsumable(Item).Status.IsSuccess());
	Removed = 0;
	Hooks.OnUnregistered = [&](UARConsumableInstance*, EARConsumableRemovalReason Reason)
	{
		++Removed;
		if (Reason == EARConsumableRemovalReason::SlotReduced) Player->Destroy();
	};
	Consumables->SetBaseMaxConsumableSlots(1);
	TestTrue(TEXT("Overflow callback destroyed owner"), Player->IsActorBeingDestroyed());
	TestEqual(TEXT("Both instances cleaned exactly once"), Removed, 2);
	TestEqual(TEXT("Resize never recreates storage after EndPlay"), Consumables->GetConsumableSlots().Num(), 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARDamageDeathSnapshotSafetyTest, "AR.Foundation.Safety.Combat.DamageAndDeathSnapshots",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARDamageDeathSnapshotSafetyTest::RunTest(const FString&)
{
	using namespace ARCallbackSafetyTests;
	FWorldScope Scope; AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>(); AARBaseEnemy* Target = Scope.Spawn<AARBaseEnemy>(); FHooks Hooks;
	UARCombatSubsystem* Combat = Scope.World->GetSubsystem<UARCombatSubsystem>();
	Player->SetActorLocation(FVector(30,40,50)); Target->SetActorLocation(FVector(100,200,300)); Target->SetActorRotation(FRotator(0,45,0));
	Target->GetCharacterMovement()->Velocity = FVector(10,20,0);
	const FVector Position = Target->GetActorLocation(), AttackerPosition = Player->GetActorLocation(), Velocity = Target->GetVelocity();
	const FRotator Rotation = Target->GetActorRotation();
	FARCombatDamageResult DeathResult, HitResult;
	int32 Deaths = 0, Hits = 0, DamageEvents = 0;
	Hooks.OnDamage = [&](AARBaseCharacter* Victim, const FARCombatDamageResult& Result)
	{
		if (Victim != Target) return;
		++DamageEvents;
		TestTrue(TEXT("Damage callback has pre-callback position"), Result.HitContext.TargetLocationSnapshot.Equals(Position));
		Victim->SetActorLocation(FVector(900,900,900));
	};
	Hooks.OnDeath = [&](AARBaseCharacter* Victim, const FARCombatDamageResult& Result)
	{
		++Deaths; DeathResult = Result; Victim->Destroy();
	};
	FScriptDelegate Delegate; Delegate.BindUFunction(Player->GetUIManagerComponent(), TEXT("HandleOwnerDeath")); Combat->OnDamageHit.Add(Delegate);
	Hooks.OnHit = [&](const FARCombatDamageResult& Result) { ++Hits; HitResult = Result; };
	FARCombatDamageRequest Request; Request.Attacker = Player; Request.Target = Target;
	Request.BaseDamage = 100000; Request.bApplyEvasion = false; Request.bCanCrit = false; Request.bIgnoreDefense = true;
	Request.Source.SourceId = TEXT("SnapshotRegression"); Request.DamageName = TEXT("SnapshotHit"); Request.AttackTag = ARGameplayTags::Input_Skill_1;
	const FARCombatDamageResult Result = Combat->ApplyCombatDamage(Request);
	TestTrue(TEXT("Lethal damage applied"), Result.WasApplied() && Result.bKilledTarget);
	TestEqual(TEXT("Damage hook really ran before death"), DamageEvents, 1);
	TestEqual(TEXT("Existing death event fires once"), Deaths, 1); TestEqual(TEXT("Existing on-hit fires once after destruction"), Hits, 1);
	TestFalse(TEXT("Victim reference no longer valid"), IsValid(Target));
	const FARCombatDamageResult* Snapshots[] = {&Result, &DeathResult, &HitResult};
	for (const FARCombatDamageResult* Snapshot : Snapshots)
	{
		TestTrue(TEXT("Position availability remains true"), Snapshot->HitContext.bHasTargetSpatialSnapshot);
		TestTrue(TEXT("Original target position survives movement/destruction"), Snapshot->HitContext.TargetLocationSnapshot.Equals(Position));
		TestTrue(TEXT("Original target rotation retained"), Snapshot->HitContext.TargetRotationSnapshot.Equals(Rotation));
		TestTrue(TEXT("Original target velocity retained"), Snapshot->HitContext.TargetVelocitySnapshot.Equals(Velocity));
		TestTrue(TEXT("Attacker origin retained"), Snapshot->HitContext.bHasAttackerSpatialSnapshot && Snapshot->HitContext.AttackerLocationSnapshot.Equals(AttackerPosition));
		TestEqual(TEXT("Source metadata retained"), Snapshot->HitContext.SourceSnapshot.SourceId, Request.Source.SourceId);
		TestEqual(TEXT("Damage name retained"), Snapshot->HitContext.DamageNameSnapshot, Request.DamageName);
		TestTrue(TEXT("Attack tag retained"), Snapshot->HitContext.AttackTagSnapshot == Request.AttackTag);
	}
	return true;
}


IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARItemProtectionCallbackSafetyTest, "AR.Foundation.Safety.Items.ProtectionCallbackUnregistration",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARItemProtectionCallbackSafetyTest::RunTest(const FString&)
{
	using namespace ARCallbackSafetyTests;
	FWorldScope Scope; AARPlayerCharacter* Player = Scope.Spawn<AARPlayerCharacter>(); FHooks Hooks;
	UARLoadoutComponent* Loadout = Player->GetLoadoutComponent();
	FScriptDelegate Delegate; Delegate.BindUFunction(Player, TEXT("HandleStaggerStateChanged"));
	Player->GetStaggerComponent()->OnSuperArmorChanged.Add(Delegate);
	Player->GetStatusEffectComponent()->OnCCImmunityChanged.Add(Delegate);
	for (bool bArmor : {true, false})
	{
		UARItemDefinition* Item = Definition(Player, false);
		const FARLoadoutAcquisitionResult Acquire = Loadout->BeginLoadoutAcquisition(Item);
		FARRequestStatus Status;
		UARLoadoutItemInstance* Instance = Loadout->CommitLoadoutAcquisition(Acquire.Token, Status);
		if (!TestNotNull(TEXT("Item protection fixture registered"), Instance)) return false;
		Hooks.OnState = [&](AActor*, bool bActive)
		{
			if (bActive) { Instance->UnregisterItem(EARItemRemovalReason::Discarded); CollectGarbage(RF_NoFlags); }
		};
		bool bApplied = false;
		if (bArmor)
		{
			TestFalse(TEXT("Unregistered item returns no armor handle"), Instance->ApplyItemSuperArmor(FARSuperArmorSpec(), bApplied).IsValid());
			TestFalse(TEXT("No item armor leaks after unregistration"), Player->GetStaggerComponent()->IsSuperArmorActive());
		}
		else
		{
			TestFalse(TEXT("Unregistered item returns no immunity handle"), Instance->ApplyItemCCImmunity(FARCCImmunitySpec(), bApplied).IsValid());
			TestFalse(TEXT("No item immunity leaks after unregistration"), Player->GetStatusEffectComponent()->IsCCImmunityActive());
		}
		TestFalse(TEXT("Interrupted item effect reports failure"), bApplied);
		Hooks.OnState = nullptr;
	}
	return true;
}

#endif
