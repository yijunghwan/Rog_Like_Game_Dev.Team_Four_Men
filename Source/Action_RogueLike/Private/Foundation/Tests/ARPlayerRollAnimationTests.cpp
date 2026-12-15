#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR

#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "InputActionValue.h"
#include "UObject/Script.h"
#include "Foundation/Blueprint/ARCombatBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARActionComponent.h"
#include "Foundation/Components/ARStaggerComponent.h"
#include "Foundation/Components/ARStatsComponent.h"

namespace ARRollAnimationTests
{
	struct FWorldScope
	{
		UWorld* World;
		FWorldScope()
		{
			World = UWorld::CreateWorld(EWorldType::Game, false,
				FName(*FString::Printf(TEXT("ARRollEvents_%s"), *FGuid::NewGuid().ToString())), GetTransientPackage());
			World->AddToRoot();
			GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
			World->InitializeActorsForPlay(FURL());
		}
		~FWorldScope()
		{
			for (TActorIterator<AActor> It(World); It; ++It)
				if (It->HasActorBegunPlay()) It->RouteEndPlay(EEndPlayReason::EndPlayInEditor);
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
			World->RemoveFromRoot();
		}
	};

	struct FRecord
	{
		FName Event;
		FARActionHandle Handle;
		FVector Direction = FVector::ZeroVector;
		float Duration = 0, Distance = 0;
		EARActionCancelReason Reason = EARActionCancelReason::None;
		bool bActionActive = false;
	};

	struct FHooks;
	static FHooks* Active = nullptr;
	// Observe real reflected BP events without creating/saving a BP or a test UCLASS.
	struct FHooks
	{
		struct FSlot { UFunction* Function; EFunctionFlags Flags; FNativeFuncPtr Native; };
		TGuardValue<bool> ScriptGuard;
		TArray<FSlot> Slots;
		TArray<FRecord> Records;
		TFunction<void(AARPlayerCharacter*, FARActionHandle)> OnStart, OnEnd;
		TFunction<void(AARPlayerCharacter*, FARActionHandle)> OnGenericCancel;
		FHooks() : ScriptGuard(GAllowActorScriptExecutionInEditor, true)
		{
			check(!Active); Active = this;
			Hook(TEXT("ReceiveRollStarted"), &Start);
			Hook(TEXT("ReceiveRollEnded"), &End);
			Hook(TEXT("ReceiveRollCancelled"), &Cancel);
			Hook(TEXT("ReceiveActionCancelled"), &GenericCancel);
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
		void Hook(FName Name, FNativeFuncPtr Native)
		{
			UFunction* Function = AARPlayerCharacter::StaticClass()->FindFunctionByName(Name);
			check(Function && Function->HasAnyFunctionFlags(FUNC_BlueprintEvent));
			Slots.Add({Function, Function->FunctionFlags, Function->GetNativeFunc()});
			Function->FunctionFlags |= FUNC_Native;
			Function->SetNativeFunc(Native);
		}
		static void Start(UObject* Context, FFrame& Stack, RESULT_DECL)
		{
			P_GET_STRUCT(FVector, Direction);
			P_GET_PROPERTY(FFloatProperty, Duration);
			P_GET_PROPERTY(FFloatProperty, Distance);
			P_GET_STRUCT(FARActionHandle, ActionHandle);
			P_FINISH;
			AARPlayerCharacter* Player = CastChecked<AARPlayerCharacter>(Context);
			Active->Records.Add({TEXT("Start"), ActionHandle, Direction, Duration, Distance,
				EARActionCancelReason::None, Player->GetActionComponent()->IsActionActive(ActionHandle)});
			if (Active->OnStart) Active->OnStart(Player, ActionHandle);
		}
		static void End(UObject* Context, FFrame& Stack, RESULT_DECL)
		{
			P_GET_STRUCT(FARActionHandle, ActionHandle);
			P_FINISH;
			AARPlayerCharacter* Player = CastChecked<AARPlayerCharacter>(Context);
			FRecord R; R.Event = TEXT("End"); R.Handle = ActionHandle;
			R.bActionActive = Player->GetActionComponent()->IsActionActive(ActionHandle);
			Active->Records.Add(R);
			if (Active->OnEnd) Active->OnEnd(Player, ActionHandle);
		}
		static void Cancel(UObject* Context, FFrame& Stack, RESULT_DECL)
		{
			P_GET_STRUCT(FARActionHandle, ActionHandle);
			P_GET_ENUM(EARActionCancelReason, Reason);
			P_FINISH;
			FRecord R; R.Event = TEXT("Cancel"); R.Handle = ActionHandle; R.Reason = Reason;
			R.bActionActive = CastChecked<AARPlayerCharacter>(Context)->GetActionComponent()->IsActionActive(ActionHandle);
			Active->Records.Add(R);
		}
		static void GenericCancel(UObject* Context, FFrame& Stack, RESULT_DECL)
		{
			P_GET_STRUCT(FARActionHandle, ActionHandle);
			P_GET_ENUM(EARActionCancelReason, Reason);
			P_FINISH;
			if (Active->OnGenericCancel)
				Active->OnGenericCancel(CastChecked<AARPlayerCharacter>(Context), ActionHandle);
		}
	};
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPlayerRollAnimationEventsTest,
	"AR.Foundation.Player.RollAnimationEvents",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARPlayerRollAnimationEventsTest::RunTest(const FString& Parameters)
{
	using namespace ARRollAnimationTests;
	FHooks Hooks;
	FWorldScope TestWorld;
	AARPlayerCharacter* Player = TestWorld.World->SpawnActor<AARPlayerCharacter>();
	if (!TestNotNull(TEXT("Player spawned"), Player)) return false;
	Player->DispatchBeginPlay();
	Player->GetStatsComponent()->SetBaseStat(EARStatType::RollCooldown, 0.0f);
	Player->RollDuration = .35f;
	Player->GetStatsComponent()->SetBaseStat(EARStatType::RollStaminaCost, 0);
	Player->GetStatsComponent()->SetBaseStat(EARStatType::RollDistance, 420);
	Player->SetAimDirection(-FVector::ForwardVector);
	for (const FName Name : {FName(TEXT("ReceiveRollStarted")), FName(TEXT("ReceiveRollEnded")), FName(TEXT("ReceiveRollCancelled"))})
	{
		const UFunction* Function = Player->GetClass()->FindFunctionByName(Name);
		TestTrue(TEXT("Direct BP event is reflected"), Function && Function->HasAnyFunctionFlags(FUNC_BlueprintEvent));
	}

	for (const FVector2D Input : {FVector2D(0, 1), FVector2D(1, 1), FVector2D(1, 0), FVector2D(1, -1),
		FVector2D(0, -1), FVector2D(-1, -1), FVector2D(-1, 0), FVector2D(-1, 1)})
	{
		Hooks.Records.Reset();
		Player->HandleMove(FInputActionValue(Input));
		TestTrue(TEXT("WASD roll accepted"), Player->TryStartRoll());
		if (!TestEqual(TEXT("One start event"), Hooks.Records.Num(), 1)) return false;
		const FRecord Start = Hooks.Records[0];
		TestEqual(TEXT("Start kind"), Start.Event, FName(TEXT("Start")));
		TestTrue(TEXT("Actual normalized XY direction"), Start.Direction.Equals(FVector(Input.Y, Input.X, 0).GetSafeNormal()));
		TestEqual(TEXT("Duration snapshot"), Start.Duration, .35f);
		TestEqual(TEXT("Distance snapshot"), Start.Distance, 420.f);
		TestTrue(TEXT("Handle active at start"), Start.bActionActive && Start.Handle == Player->ActiveRollHandle);
		Player->SetAimDirection(FVector::RightVector);
		TestTrue(TEXT("Mouse changes do not retarget roll"), Player->RollDirection.Equals(Start.Direction));
		TestFalse(TEXT("Repeated roll rejected"), Player->TryStartRoll());
		TestEqual(TEXT("Rejected repeat emits nothing"), Hooks.Records.Num(), 1);
		Player->FinishRoll(false);
		TestEqual(TEXT("Normal finish has one terminal event"), Hooks.Records.Num(), 2);
		TestEqual(TEXT("Normal event"), Hooks.Records.Last().Event, FName(TEXT("End")));
		TestTrue(TEXT("Same finished handle"), Hooks.Records.Last().Handle == Start.Handle);
		TestFalse(TEXT("Action cleaned before end"), Hooks.Records.Last().bActionActive);
		TestEqual(TEXT("Root motion cleared before end"), Player->RollRootMotionId, uint16(0));
		Player->FinishRoll(false);
		Player->HandleRollActionEnded(Start.Handle);
		TestEqual(TEXT("No duplicate terminal event"), Hooks.Records.Num(), 2);
	}

	Player->HandleMoveReleased(FInputActionValue(FVector2D::ZeroVector));
	Player->SetAimDirection(-FVector::ForwardVector);
	TestTrue(TEXT("No WASD falls back to aim"), Player->TryStartRoll());
	TestTrue(TEXT("Fallback payload matches aim"), Hooks.Records.Last().Direction.Equals(-FVector::ForwardVector));
	Player->FinishRoll(false);
	Player->HandleMove(FInputActionValue(FVector2D(1, 1)));
	TestTrue(TEXT("Forced mouse roll accepted"), Player->TryStartRoll(true));
	TestTrue(TEXT("Forced mouse ignores WASD"), Hooks.Records.Last().Direction.Equals(-FVector::ForwardVector));
	Player->FinishRoll(false);
	Player->RollDirectionMode = EARRollDirectionMode::MouseOnly;
	TestTrue(TEXT("MouseOnly mode accepted"), Player->TryStartRoll());
	TestTrue(TEXT("MouseOnly payload"), Hooks.Records.Last().Direction.Equals(-FVector::ForwardVector));
	Player->FinishRoll(false);

	Hooks.Records.Reset();
	Player->GetStatsComponent()->SetBaseStat(EARStatType::RollStaminaCost, 10000);
	TestFalse(TEXT("Unaffordable roll rejected"), Player->TryStartRoll());
	Player->GetStatsComponent()->SetBaseStat(EARStatType::RollStaminaCost, 0);
	Player->SetGameplayInputBlocked(true);
	TestFalse(TEXT("Input-blocked roll rejected"), Player->TryStartRoll());
	Player->SetGameplayInputBlocked(false);
	TestEqual(TEXT("Failures do not emit events"), Hooks.Records.Num(), 0);
	FARRequestStatus Status;
	const FARActionHandle Other = Player->GetActionComponent()->TryStartAction(FARActionRequest(), Status);
	Player->GetActionComponent()->CancelAction(Other, EARActionCancelReason::Manual);
	TestEqual(TEXT("Non-roll cancellation does not emit roll events"), Hooks.Records.Num(), 0);

	// Exercise real standard CC and stagger paths, not only synthetic event broadcasts.
	for (const EARCrowdControlType Type : {EARCrowdControlType::Stun, EARCrowdControlType::Root})
	{
		Hooks.Records.Reset();
		TestTrue(TEXT("Roll before CC accepted"), Player->TryStartRoll());
		bool bSuccess = false; EARRequestResult Failure; float Applied = 0;
		const auto Effect = UARCombatBlueprintLibrary::ApplyCrowdControl(Player, Type, 1, false,
			bSuccess, Failure, Applied, FARSourceInfo());
		TestTrue(TEXT("CC applies"), bSuccess);
		TestEqual(TEXT("CC start and cancel only"), Hooks.Records.Num(), 2);
		TestEqual(TEXT("CC emits cancellation"), Hooks.Records.Last().Event, FName(TEXT("Cancel")));
		TestEqual(TEXT("Exact CC reason"), Hooks.Records.Last().Reason,
			Type == EARCrowdControlType::Stun ? EARActionCancelReason::Stun : EARActionCancelReason::Root);
		TestFalse(TEXT("CC action already removed"), Hooks.Records.Last().bActionActive);
		TestFalse(TEXT("CC clears movement handle"), Player->ActiveRollHandle.IsValid());
		TestEqual(TEXT("CC clears root motion"), Player->RollRootMotionId, uint16(0));
		UARCombatBlueprintLibrary::RemoveStatusEffect(Player, Effect);
	}
	Hooks.Records.Reset();
	TestTrue(TEXT("Roll before stagger accepted"), Player->TryStartRoll());
	FARStaggerRequest Stagger;
	Stagger.HitContext.HitId = FGuid::NewGuid();
	Stagger.HitContext.Target = Player;
	Stagger.HitContext.bValidHit = true;
	Stagger.Template.BaseStaggerDamage = 1000;
	TestTrue(TEXT("Real stagger applies"), Player->GetStaggerComponent()->ApplyStaggerAndGroggyDamage(Stagger).bStaggered);
	TestEqual(TEXT("Stagger cancellation reason"), Hooks.Records.Last().Reason, EARActionCancelReason::Stagger);
	TestFalse(TEXT("Stagger clears movement"), Player->ActiveRollHandle.IsValid());

	// Separate player avoids carrying the stagger state into callback-reentrancy cases.
	AARPlayerCharacter* Reentrant = TestWorld.World->SpawnActor<AARPlayerCharacter>();
	Reentrant->DispatchBeginPlay(); Reentrant->GetStatsComponent()->SetBaseStat(EARStatType::RollCooldown, 0.0f);
	Reentrant->GetStatsComponent()->SetBaseStat(EARStatType::RollStaminaCost, 0);
	Hooks.Records.Reset();
	Hooks.OnStart = [](AARPlayerCharacter* P, FARActionHandle Handle)
	{
		P->GetActionComponent()->CancelAction(Handle, EARActionCancelReason::Manual);
	};
	TestTrue(TEXT("Start callback cancellation preserves accepted result"), Reentrant->TryStartRoll());
	TestEqual(TEXT("Reentrant cancel emits exactly start/cancel"), Hooks.Records.Num(), 2);
	TestFalse(TEXT("Reentrant cancel leaves no movement"), Reentrant->ActiveRollHandle.IsValid());
	Hooks.OnStart = nullptr;
	Hooks.Records.Reset();
	TestTrue(TEXT("Roll before end-callback restart"), Reentrant->TryStartRoll());
	const FARActionHandle Old = Reentrant->ActiveRollHandle;
	Hooks.OnEnd = [](AARPlayerCharacter* P, FARActionHandle) { P->TryStartRoll(); };
	Reentrant->FinishRoll(false);
	TestEqual(TEXT("Old end followed by new start"), Hooks.Records.Num(), 3);
	const FARActionHandle New = Reentrant->ActiveRollHandle;
	TestTrue(TEXT("New roll survives old cleanup"), New.IsValid() && New != Old);
	Reentrant->HandleRollActionCancelled(Old, EARActionCancelReason::Stun);
	TestTrue(TEXT("Stale cancellation cannot clear new roll"), Reentrant->ActiveRollHandle == New);
	TestEqual(TEXT("Stale cancellation emits nothing"), Hooks.Records.Num(), 3);
	Hooks.OnEnd = nullptr;
	Reentrant->FinishRoll(false);

	// The inherited generic cancellation hook runs before the roll-specific delegate.
	Hooks.Records.Reset();
	TestTrue(TEXT("Roll before generic callback restart"), Reentrant->TryStartRoll());
	const FARActionHandle BeforeRestart = Reentrant->ActiveRollHandle;
	Hooks.OnGenericCancel = [](AARPlayerCharacter* P, FARActionHandle) { P->TryStartRoll(); };
	Reentrant->FinishRoll(true);
	TestEqual(TEXT("Generic callback restart preserves old cancel and new start"), Hooks.Records.Num(), 3);
	TestEqual(TEXT("Old cancel still delivered"), Hooks.Records.Last().Event, FName(TEXT("Cancel")));
	TestTrue(TEXT("Old cancel identifies original roll"), Hooks.Records.Last().Handle == BeforeRestart);
	TestTrue(TEXT("Generic restart leaves new roll active"), Reentrant->ActiveRollHandle.IsValid()
		&& Reentrant->ActiveRollHandle != BeforeRestart);
	Hooks.OnGenericCancel = nullptr;
	Reentrant->FinishRoll(false);

	// Natural root-motion completion must also publish End, not only manual EndAction.
	Hooks.Records.Reset();
	auto* Movement = Reentrant->GetCharacterMovement();
	Movement->bRunPhysicsWithNoController = true;
	Movement->SetMovementMode(MOVE_Flying);
	TestTrue(TEXT("Naturally finishing roll starts"), Reentrant->TryStartRoll());
	for (int32 Index = 0; Index < 30 && Reentrant->ActiveRollHandle.IsValid(); ++Index)
	{
		Movement->TickComponent(.01f, LEVELTICK_All, nullptr);
		Reentrant->UpdateRoll(.01f);
	}
	TestFalse(TEXT("Natural completion clears handle"), Reentrant->ActiveRollHandle.IsValid());
	TestEqual(TEXT("Natural completion start/end pair"), Hooks.Records.Num(), 2);
	TestEqual(TEXT("Natural completion reports End"), Hooks.Records.Last().Event, FName(TEXT("End")));

	Hooks.Records.Reset();
	TestTrue(TEXT("Roll before teardown"), Reentrant->TryStartRoll());
	Reentrant->Destroy();
	TestEqual(TEXT("Teardown does not call visual BP events"), Hooks.Records.Num(), 1);
	TestFalse(TEXT("Teardown removes action"), Reentrant->GetActionComponent()->IsActionActive(Hooks.Records[0].Handle));
	return true;
}

#endif
