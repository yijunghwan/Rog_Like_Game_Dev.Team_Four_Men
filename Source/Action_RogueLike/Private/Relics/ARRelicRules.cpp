#include "Relics/ARRelicRules.h"
#include "Relics/ARRelicFx.h"
#include "Relics/ARRelicVfx.h"
#include "Relics/ARRelicSupport.h"

#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Blueprint/WidgetTree.h"
#include "Engine/Font.h"
#include "Acquisition/ARRunUIComponent.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Acquisition/ARRunRichText.h"
#include "Acquisition/ARRunTooltip.h"
#include "Acquisition/ARRunDescription.h"
#include "../Acquisition/ARRunUIPrimitives.h"
#include "Components/CanvasPanel.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Combat/ARCombatSubsystem.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Map/ARMapActorContract.h"
#include "Map/ARMapRoomHostComponent.h"
#include "GameFramework/PlayerController.h"
#include "Foundation/Player/ARPlayerController.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Relics/ARRelicCombatHub.h"
#include "Relics/ARRelicPresentation.h"

namespace ARRelicRules
{
	constexpr float UnitsPerCm = 1.f;  // 월드 1 uu = 1 cm
	FARSourceInfo Source(FName Id)
	{
		FARSourceInfo S; S.Category = EARModifierSourceCategory::Relic; S.SourceId = Id; return S;
	}
	const TCHAR* ChestPath(int32 Tier)
	{
		switch (FMath::Clamp(Tier, 1, 4))
		{
		case 1: return TEXT("/Game/Game/Maps/Rewards/BP_RewardChest_Wood.BP_RewardChest_Wood_C");
		case 2: return TEXT("/Game/Game/Maps/Rewards/BP_RewardChest_Silver.BP_RewardChest_Silver_C");
		case 3: return TEXT("/Game/Game/Maps/Rewards/BP_RewardChest_Gold.BP_RewardChest_Gold_C");
		default: return TEXT("/Game/Game/Maps/Rewards/BP_RewardChest_Prism_Placeholder.BP_RewardChest_Prism_Placeholder_C");
		}
	}
	bool HasTag(const UARItemDefinition* D, const TCHAR* Tag)
	{
		if (!D) return false;
		for (const FString& T : D->AdditionalTags) if (T.TrimStartAndEnd().Equals(Tag, ESearchCase::IgnoreCase)) return true;
		return false;
	}
}

// ---------------------------------------------------------------- 수명

bool UARRelicRuleSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE);
}

void UARRelicRuleSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	BindAll();
}

void UARRelicRuleSubsystem::Deinitialize()
{
	if (UWorld* World = GetWorld())
		if (UARCombatSubsystem* Combat = World->GetSubsystem<UARCombatSubsystem>())
		{
			Combat->OnPreApplyDamage.Remove(PreApplyHandle);
			Combat->OnDamageReceived.RemoveAll(this);
		}
	if (UARLoadoutComponent* L = BoundLoadout.Get())
	{
		L->OnItemRegisteredNative.Remove(RegisteredHandle);
		L->OnItemUnregisteredNative.Remove(UnregisteredHandle);
		L->OnCanExecuteSkillNative.Remove(CanExecuteHandle);
		L->OnSkillCommittedNative.Remove(CommittedHandle);
	}
	if (UARMapRuntimeComponent* M = BoundMap.Get()) { M->OnRoomEntered.RemoveAll(this); M->OnRoomCleared.RemoveAll(this); M->OnFloorChanged.RemoveAll(this); }
	if (UARRelicCombatHub* H = BoundHub.Get()) { H->OnPlayerHit.RemoveAll(this); H->OnPlayerKill.RemoveAll(this); }
	if (RemovalScreen) { RemovalScreen->RemoveFromParent(); RemovalScreen = nullptr; }
	Super::Deinitialize();
}

TStatId UARRelicRuleSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UARRelicRuleSubsystem, STATGROUP_Tickables);
}

UARRelicRuleSubsystem* UARRelicRuleSubsystem::Get(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	return World ? World->GetSubsystem<UARRelicRuleSubsystem>() : nullptr;
}

double UARRelicRuleSubsystem::Now() const
{
	const UWorld* World = GetWorld();
	return World && World->HasBegunPlay() ? World->GetTimeSeconds() : SimTime;
}

AARPlayerCharacter* UARRelicRuleSubsystem::GetPlayer() const
{
	if (TestPlayer.IsValid()) return TestPlayer.Get();
	return Cast<AARPlayerCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
}

UARRelicCombatHub* UARRelicRuleSubsystem::GetHub() const
{
	const UWorld* World = GetWorld();
	return World ? World->GetSubsystem<UARRelicCombatHub>() : nullptr;
}

void UARRelicRuleSubsystem::BindAll()
{
	UWorld* World = GetWorld();
	if (!World) return;
	if (!PreApplyHandle.IsValid())
		if (UARCombatSubsystem* Combat = World->GetSubsystem<UARCombatSubsystem>())
		{
			PreApplyHandle = Combat->OnPreApplyDamage.AddUObject(this, &UARRelicRuleSubsystem::HandlePreApply);
			Combat->OnDamageReceived.AddUniqueDynamic(this, &UARRelicRuleSubsystem::HandleDamageReceived);
		}
	if (!BoundHub.IsValid())
		if (UARRelicCombatHub* Hub = GetHub())
		{
			Hub->OnPlayerHit.AddUniqueDynamic(this, &UARRelicRuleSubsystem::HandlePlayerHit);
			Hub->OnPlayerKill.AddUniqueDynamic(this, &UARRelicRuleSubsystem::HandlePlayerKill);
			BoundHub = Hub;
		}
	AARPlayerCharacter* Player = GetPlayer();
	UARLoadoutComponent* Loadout = Player ? Player->GetLoadoutComponent() : nullptr;
	if (Loadout != BoundLoadout.Get())
	{
		if (UARLoadoutComponent* Old = BoundLoadout.Get())
		{
			Old->OnItemRegisteredNative.Remove(RegisteredHandle);
			Old->OnItemUnregisteredNative.Remove(UnregisteredHandle);
			Old->OnCanExecuteSkillNative.Remove(CanExecuteHandle);
			Old->OnSkillCommittedNative.Remove(CommittedHandle);
		}
		BoundLoadout = Loadout;
		BoundPlayer = Player;
		if (Loadout)
		{
			RegisteredHandle = Loadout->OnItemRegisteredNative.AddUObject(this, &UARRelicRuleSubsystem::HandleItemRegistered);
			UnregisteredHandle = Loadout->OnItemUnregisteredNative.AddUObject(this, &UARRelicRuleSubsystem::HandleItemUnregistered);
			CanExecuteHandle = Loadout->OnCanExecuteSkillNative.AddUObject(this, &UARRelicRuleSubsystem::HandleCanExecuteSkill);
			CommittedHandle = Loadout->OnSkillCommittedNative.AddUObject(this, &UARRelicRuleSubsystem::HandleSkillCommitted);
		}
	}
	if (!BoundMap.IsValid() && World->HasBegunPlay())
		for (TActorIterator<AActor> It(World); It; ++It)
			if (UARMapRuntimeComponent* Map = It->FindComponentByClass<UARMapRuntimeComponent>())
			{
				Map->OnRoomEntered.AddUniqueDynamic(this, &UARRelicRuleSubsystem::HandleRoomEntered);
				Map->OnRoomCleared.AddUniqueDynamic(this, &UARRelicRuleSubsystem::HandleRoomCleared);
				Map->OnFloorChanged.AddUniqueDynamic(this, &UARRelicRuleSubsystem::HandleFloorChanged);
				BoundMap = Map;
				break;
			}
}

template<typename F>
void UARRelicRuleSubsystem::ForEachRelic(F&& Func) const
{
	const AARPlayerCharacter* Player = GetPlayer();
	const UARLoadoutComponent* Loadout = Player ? Player->GetLoadoutComponent() : nullptr;
	if (!Loadout) return;
	// 콜백이 유물을 없앨 수 있으므로 복사본을 돈다
	TArray<UARLoadoutItemInstance*> Items;
	for (UARLoadoutItemInstance* I : Loadout->GetPassiveRelics()) Items.Add(I);
	for (UARLoadoutItemInstance* I : Loadout->GetActiveRelics()) Items.Add(I);
	for (UARLoadoutItemInstance* I : Items)
		if (IsValid(I) && I->IsRegistered() && I->GetItemDefinition()) Func(I, I->GetItemDefinition()->RelicRules);
}

FString UARRelicRuleSubsystem::InstanceKey(const UARLoadoutItemInstance* Instance)
{
	return Instance ? Instance->GetInstanceId().ToString(EGuidFormats::Digits) : FString();
}

FString UARRelicRuleSubsystem::SkillKey(const UARLoadoutItemInstance* Instance, FName SkillId)
{
	return InstanceKey(Instance) + TEXT("/") + SkillId.ToString();
}

void UARRelicRuleSubsystem::Tick(float DeltaTime)
{
	SimTime += DeltaTime;
	RunTick(DeltaTime, false);
}

void UARRelicRuleSubsystem::RunTick(float DeltaTime, bool bForce)
{
	BindAll();
	ProcessPendingActions();
	CheckPassiveOverflow();
	RefreshAcc += DeltaTime;
	if (bForce || RefreshAcc >= .2f)
	{
		RefreshAcc = 0.f;
		RefreshSets();
		RefreshDynamicStats();
		const int32 Gold = GetGold();
		if (LastGold != INDEX_NONE && Gold != LastGold) OnGoldChanged.Broadcast(LastGold, Gold);
		LastGold = Gold;
	}
	// S06: 클리어 전 전투방에서 매초
	if (bInCombatRoom)
	{
		SecondAcc += DeltaTime;
		while (SecondAcc >= 1.f) { SecondAcc -= 1.f; TriggerRandomStats(EARRelicRandomStatTrigger::CombatRoomSecond); }
	}
	else SecondAcc = 0.f;
	// S04: 시간 충전
	const double T = Now();
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData&)
	{
		for (const FARSkillDefinition& Skill : I->GetItemDefinition()->SkillDefinitions)
		{
			if (Skill.ChargeMode != EARSkillChargeMode::Timed || Skill.ChargeSeconds <= 0.f) continue;
			FChargeState* C = Charges.Find(SkillKey(I, Skill.SkillId));
			if (!C) continue;
			while (C->Charges < Skill.MaxCharges && C->NextChargeAt <= T)
			{
				++C->Charges;
				C->NextChargeAt = C->Charges < Skill.MaxCharges ? C->NextChargeAt + Skill.ChargeSeconds : T;
			}
		}
	});
}

void UARRelicRuleSubsystem::ProcessPendingActions()
{
	if (Pending.IsEmpty()) return;
	TArray<FPendingAction> Work = MoveTemp(Pending);
	Pending.Reset();
	AARPlayerCharacter* Player = GetPlayer();
	UARRelicCombatHub* Hub = GetHub();
	for (const FPendingAction& A : Work)
	{
		switch (A.Kind)
		{
		case FPendingAction::EKind::Destroy:
			if (A.Instance.IsValid()) RemoveRelic(A.Instance.Get(), A.Reason);
			break;
		case FPendingAction::EKind::Grant:
			if (UARItemDefinition* D = A.Definition.LoadSynchronous(); D && GrantRelicDirect(D) && A.bTransform)
			{
				// Q49: 결과 유물의 transform 파트(있으면, 변화 → N229) + 결과 유물 아이콘
				if (const UARRelicFxDefinition* Fx = UARRelicFxLibrary::LoadRelicFxDefinition(FName(*FString::Printf(TEXT("N%03d"), D->ItemId))))
				{
					TArray<const FARRelicFxPart*> Parts; Fx->Resolve(TEXT("transform"), Parts);
					if (!Parts.IsEmpty()) UARRelicFxLibrary::PlayRelicFx(this, Fx, TEXT("transform"), Player, FVector::ZeroVector, FVector::ZeroVector);
				}
				if (UARRelicVfxSubsystem* V = GetWorld() ? GetWorld()->GetSubsystem<UARRelicVfxSubsystem>() : nullptr) V->ShowRelicIconPop(D, Player, 1.2f);
			}
			break;
		case FPendingAction::EKind::BreakEffects:
		{
			UARHealthComponent* H = Player ? Player->GetHealthComponent() : nullptr;
			if (!H || H->IsDead()) break;
			const float Max = H->GetMaxHealth();
			const float Missing = FMath::Max(0.f, Max - H->GetCurrentHealth());
			if (A.Break.ShieldMissingHealthFraction > 0.f && Hub && Max > 0.f)
			{
				const float Pct = Missing * A.Break.ShieldMissingHealthFraction / Max * 100.f;
				UARRelicSupportSubsystem* Sup = GetWorld() ? GetWorld()->GetSubsystem<UARRelicSupportSubsystem>() : nullptr;
				if (A.Break.ShieldSeconds > 0.f && Sup) Sup->GainShieldPercentTimed(Pct, A.Break.ShieldSeconds, A.Tag); // 0.10.0.7 5부: 서류 지속 시간
				else Hub->GainShieldPercent(Pct, A.Tag);
			}
			if (A.Break.HealMaxHealthFraction > 0.f && Hub) Hub->HealPlayer(Max * A.Break.HealMaxHealthFraction, A.Tag);
			if (A.Break.PassiveSlotDelta != 0) ChangePassiveSlots(A.Break.PassiveSlotDelta);
			// 0.10.0.7 5부: 부서질 때 연출 정의의 "버릴 때 재생" 파트(N138·N216 dissolve)도 재생
			if (const UARLoadoutItemInstance* Broken = A.Instance.Get())
				if (const UARItemDefinition* D = Broken->GetItemDefinition())
					if (const UARRelicFxDefinition* Fx = UARRelicFxLibrary::LoadRelicFxDefinition(FName(*FString::Printf(TEXT("N%03d"), D->ItemId))))
						if (!Fx->DiscardPart.IsNone()) UARRelicFxLibrary::PlayRelicFx(this, Fx, Fx->DiscardPart, Player, Player ? ARBody::Center(Player) : FVector::ZeroVector, FVector::ZeroVector);
			if (A.Instance.IsValid()) RemoveRelic(A.Instance.Get(), EARItemRemovalReason::Destroyed);
			break;
		}
		case FPendingAction::EKind::DeathPrevented:
		{
			UARHealthComponent* H = Player ? Player->GetHealthComponent() : nullptr;
			if (H && !H->IsDead()) H->RestoreHealth(H->GetMaxHealth(), ARRelicRules::Source(A.Tag));
			if (A.Instance.IsValid()) RemoveRelic(A.Instance.Get(), EARItemRemovalReason::Destroyed);
			OnDeathPrevented.Broadcast();
			break;
		}
		case FPendingAction::EKind::Kill:
			KillPlayer(A.Tag);
			break;
		}
	}
}

// ---------------------------------------------------------------- S12 전투방

void UARRelicRuleSubsystem::HandleRoomEntered(const FARMapContext& Context, UARMapRoomDefinition* Room)
{
	const UARMapRuntimeComponent* Map = BoundMap.Get();
	HandleRoomEnteredState(Map && Map->IsCurrentRoomUnclearedCombat());
}

void UARRelicRuleSubsystem::HandleRoomEnteredState(bool bUnclearedCombat)
{
	BindAll();
	if (bInCombatRoom && !bUnclearedCombat) HandleRoomClearedState();  // 클리어 없이 나감(되돌아가기 등)
	bInCombatRoom = bUnclearedCombat;
	if (!bUnclearedCombat) return;
	CombatRoomEnteredAt = Now();
	bTookHealthDamage = false;
	bShellNullifyUsed = false;
	RoomOnce.Reset();
	Counters.Remove(TEXT("RoomRandom"));
	for (auto It = Counters.CreateIterator(); It; ++It) if (It.Key().StartsWith(TEXT("RoomRandom/"))) It.RemoveCurrent();
	// S03 껍질: 1.0.1.1.2(Q13) 유물마다 더하지 않고 가진 껍질 유물 중 최댓값(기본 2 고정) + 세트(2·3·4개 +1/+2/+3, 세트 DA)
	int32 Shell = 0;
	ForEachRelic([&](UARLoadoutItemInstance*, const FARRelicRuleData& R) { Shell = FMath::Max(Shell, R.Shell.StacksOnCombatRoomEnter); });
	if (Shell > 0) Shell += FMath::RoundToInt(GetSetRuleTotal(EARRelicSetRuleKind::ShellStacksOnEnter));
	SetShellStacks(Shell);
	// [완벽] 2세트
	bRoomNullifyArmed = GetSetRuleTotal(EARRelicSetRuleKind::NullifyFirstHitPerCombatRoom) > 0.f;
	OnCombatRoomEntered.Broadcast();
}

void UARRelicRuleSubsystem::HandleRoomCleared(const FARMapContext& Context, UARMapRoomDefinition* Room)
{
	HandleRoomClearedState();
}

void UARRelicRuleSubsystem::HandleRoomClearedState()
{
	if (!bInCombatRoom) return;
	const bool bTook = bTookHealthDamage;
	bInCombatRoom = false;
	bRoomNullifyArmed = false;
	OnCombatRoomCleared.Broadcast(bTook);
	TriggerRandomStats(EARRelicRandomStatTrigger::CombatRoomCleared);
	if (!bTook) TriggerRandomStats(EARRelicRandomStatTrigger::PerfectClear);
	AdvanceCounter(EARRelicCounterTrigger::CombatRoomsCleared);
	ClearKeyedStatsWithPrefix(TEXT("Room/"));
	for (auto It = Accumulated.CreateIterator(); It; ++It) if (It.Key().ToString().StartsWith(TEXT("Room/"))) It.RemoveCurrent();
	for (auto& E : Earned) if (E.Value.bRoom) { E.Value.Lines.Reset(); E.Value.Triggers = 0; }  // 1.0.3.1 적립 장부도 방 범위는 비움
	SetShellStacks(0);
}

void UARRelicRuleSubsystem::HandleFloorChanged(int32 FloorNumber, UARMapFloorDefinition* Floor)
{
	// S04 층마다 충전
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData&)
	{
		for (const FARSkillDefinition& Skill : I->GetItemDefinition()->SkillDefinitions)
			if (Skill.ChargeMode == EARSkillChargeMode::PerFloor)
				if (FChargeState* C = Charges.Find(SkillKey(I, Skill.SkillId))) C->Charges = Skill.MaxCharges;
	});
}

float UARRelicRuleSubsystem::GetCombatRoomSeconds() const
{
	return bInCombatRoom ? (float)(Now() - CombatRoomEnteredAt) : 1.0e6f;
}

bool UARRelicRuleSubsystem::TryOncePerRoom(FName Key)
{
	if (!bInCombatRoom || RoomOnce.Contains(Key)) return false;
	RoomOnce.Add(Key);
	return true;
}

int32 UARRelicRuleSubsystem::GetFloorNumber() const
{
	const UARMapRuntimeComponent* Map = BoundMap.Get();
	return Map ? FMath::Max(1, Map->GetFloorNumber()) : 1;
}

// ---------------------------------------------------------------- S01 제거

bool UARRelicRuleSubsystem::IsRelicDiscardable(const UARItemDefinition* Definition)
{
	return Definition && !Definition->RelicRules.bCannotDiscard && !ARRelicRules::HasTag(Definition, TEXT("NoDiscard"));
}

TArray<UARLoadoutItemInstance*> UARRelicRuleSubsystem::GetDiscardableRelics(bool bIncludeActive) const
{
	TArray<UARLoadoutItemInstance*> Out;
	const AARPlayerCharacter* Player = GetPlayer();
	const UARLoadoutComponent* L = Player ? Player->GetLoadoutComponent() : nullptr;
	if (!L) return Out;
	for (UARLoadoutItemInstance* I : L->GetPassiveRelics()) if (IsValid(I) && I->IsRegistered() && IsRelicDiscardable(I->GetItemDefinition())) Out.Add(I);
	if (bIncludeActive) for (UARLoadoutItemInstance* I : L->GetActiveRelics()) if (IsValid(I) && I->IsRegistered() && IsRelicDiscardable(I->GetItemDefinition())) Out.Add(I);
	return Out;
}

bool UARRelicRuleSubsystem::RemoveRelic(UARLoadoutItemInstance* Instance, EARItemRemovalReason Reason)
{
	AARPlayerCharacter* Player = GetPlayer();
	UARLoadoutComponent* L = Player ? Player->GetLoadoutComponent() : nullptr;
	if (!L || !IsValid(Instance) || !Instance->GetItemDefinition()) return false;
	BindAll();
	FARRequestStatus Status;
	return L->DestroyOwnedRelicWithReason(Instance->GetInstanceId(), Instance->GetItemDefinition()->GetItemKind(), Reason, Status);
}

TArray<UARLoadoutItemInstance*> UARRelicRuleSubsystem::GetRemovalCandidates() const
{
	if (Removal.bDuplicate) return GetDuplicableRelics();
	TArray<UARLoadoutItemInstance*> Out = GetDiscardableRelics(Removal.bIncludeActive);
	if (const UARLoadoutItemInstance* Ex = Removal.Exclude.Get()) Out.Remove(const_cast<UARLoadoutItemInstance*>(Ex));
	return Out;
}

bool UARRelicRuleSubsystem::RequestRelicRemoval(int32 Count, bool bCancellable, FText Title, bool bIncludeActive, UARLoadoutItemInstance* Exclude)
{
	BindAll();
	if (Count <= 0) return false;
	Removal.Remaining += Count;
	Removal.bCancellable = bCancellable;
	Removal.bIncludeActive = bIncludeActive;
	if (Exclude) Removal.Exclude = Exclude;
	Removal.Title = Title.IsEmpty() ? FText::FromString(TEXT("없앨 유물을 고르세요")) : Title;
	if (GetRemovalCandidates().IsEmpty()) { FinishRemoval(); return false; }
	OpenRemovalScreen();
	return true;
}

TArray<UARLoadoutItemInstance*> UARRelicRuleSubsystem::GetDuplicableRelics() const
{
	TArray<UARLoadoutItemInstance*> Out;
	const AARPlayerCharacter* Player = GetPlayer();
	const UARLoadoutComponent* L = Player ? Player->GetLoadoutComponent() : nullptr;
	if (!L) return Out;
	const auto Ok = [](const UARLoadoutItemInstance* I)
	{
		const UARItemDefinition* D = IsValid(I) && I->IsRegistered() ? I->GetItemDefinition() : nullptr;
		return D && UARRelicPresentationLibrary::GetRelicTierKind(D) != EARRelicTierKind::Conditional && !D->HasAdditionalTag(TEXT("Relic.N199"));
	};
	for (UARLoadoutItemInstance* I : L->GetPassiveRelics()) if (Ok(I)) Out.Add(I);
	if (L->GetActiveRelics().Num() < L->MaxActiveRelics) for (UARLoadoutItemInstance* I : L->GetActiveRelics()) if (Ok(I)) Out.Add(I);
	return Out;
}

bool UARRelicRuleSubsystem::RequestRelicDuplicate(UARLoadoutItemInstance* Source, FText Title)
{
	BindAll();
	if (GetDuplicableRelics().IsEmpty() || Removal.Remaining > 0) return false;
	Removal = FRemovalState();
	Removal.Remaining = 1; Removal.bCancellable = false; Removal.bDuplicate = true; Removal.DuplicateSource = Source;
	Removal.Title = Title.IsEmpty() ? FText::FromString(TEXT("복제할 유물을 고르세요")) : Title;
	OpenRemovalScreen();
	return true;
}

void UARRelicRuleSubsystem::OpenRemovalScreen()
{
	if (bHeadlessRemovalForTest || RemovalScreen) { if (RemovalScreen) RemovalScreen->Setup(this, Removal.Title, Removal.Remaining, Removal.bCancellable, Removal.bIncludeActive); return; }
	AARPlayerCharacter* Player = GetPlayer();
	APlayerController* PC = Player ? Cast<APlayerController>(Player->GetController()) : nullptr;
	if (!PC) return;
	RemovalScreen = CreateWidget<UARRelicRemovalScreen>(PC, UARRelicRemovalScreen::StaticClass());
	if (!RemovalScreen) return;
	RemovalScreen->Setup(this, Removal.Title, Removal.Remaining, Removal.bCancellable, Removal.bIncludeActive);
	RemovalScreen->AddToViewport(80);
	RemovalScreen->SetKeyboardFocus();
	if (!UGameplayStatics::IsGamePaused(this)) { UGameplayStatics::SetGamePaused(this, true); bOwnsPause = true; }
	FInputModeUIOnly Mode; Mode.SetWidgetToFocus(RemovalScreen->TakeWidget());
	PC->SetInputMode(Mode); PC->SetShowMouseCursor(true);
}

void UARRelicRuleSubsystem::ConfirmRemoval(FGuid InstanceId)
{
	if (Removal.Remaining <= 0) return;
	if (Removal.bDuplicate)
	{
		// N199: 복제본은 같은 DA라 "처음 얻을 때"·얻을 때 보상이 다시 나오지 않는다(Q31). 세트는 인스턴스마다 센다.
		for (UARLoadoutItemInstance* I : GetDuplicableRelics())
			if (I->GetInstanceId() == InstanceId)
			{
				if (GrantRelicDirect(I->GetItemDefinition()))
				{
					--Removal.Remaining; ++Removal.Removed;
					if (UARLoadoutItemInstance* Src = Removal.DuplicateSource.Get()) RemoveRelic(Src, EARItemRemovalReason::Destroyed);
				}
				break;
			}
		if (Removal.Remaining <= 0 || GetDuplicableRelics().IsEmpty()) FinishRemoval();
		return;
	}
	for (UARLoadoutItemInstance* I : GetRemovalCandidates())
		if (I->GetInstanceId() == InstanceId)
		{
			if (RemoveRelic(I, EARItemRemovalReason::Discarded)) { --Removal.Remaining; ++Removal.Removed; }
			break;
		}
	if (Removal.Remaining <= 0 || GetRemovalCandidates().IsEmpty()) FinishRemoval();
	else if (RemovalScreen) RemovalScreen->Setup(this, Removal.Title, Removal.Remaining, Removal.bCancellable, Removal.bIncludeActive);
}

TArray<UARItemDefinition*> UARRelicRuleSubsystem::GetRemovalCandidateDefinitions() const
{
	TArray<UARItemDefinition*> Out;
	if (Removal.Remaining <= 0) return Out;
	for (UARLoadoutItemInstance* I : GetRemovalCandidates()) Out.Add(const_cast<UARItemDefinition*>(I->GetItemDefinition()));
	return Out;
}

bool UARRelicRuleSubsystem::PickRemovalCandidate(int32 Index)
{
	if (Removal.Remaining <= 0) return false;
	const TArray<UARLoadoutItemInstance*> Items = GetRemovalCandidates();
	if (!Items.IsValidIndex(Index)) return false;
	ConfirmRemoval(Items[Index]->GetInstanceId());
	return true;
}

bool UARRelicRuleSubsystem::SelectRemovalCandidate(int32 Index)
{
	const TArray<UARLoadoutItemInstance*> Items = GetRemovalCandidates();
	if (!RemovalScreen || !Items.IsValidIndex(Index)) return false;
	RemovalScreen->Select(Items[Index]->GetInstanceId());
	return true;
}

void UARRelicRuleSubsystem::CancelRemoval()
{
	if (Removal.bCancellable) FinishRemoval();
}

void UARRelicRuleSubsystem::FinishRemoval()
{
	const int32 Removed = Removal.Removed;
	Removal = FRemovalState();
	if (RemovalScreen)
	{
		RemovalScreen->RemoveFromParent();
		RemovalScreen = nullptr;
		AARPlayerCharacter* Player = GetPlayer();
		if (APlayerController* PC = Player ? Cast<APlayerController>(Player->GetController()) : nullptr)
		{
			// 1.0.3.1: 이 게임은 조준용 커서를 늘 켠다. 예전엔 여기서 커서를 숨겨, 유물 버리기 화면 뒤 커서가 사라졌다.
			const UARUIManagerComponent* UI = Player->GetUIManagerComponent();
			if (AARPlayerController* ARPC = Cast<AARPlayerController>(PC)) ARPC->SetGameplayUIInputMode(UI && UI->IsScreenOpen());
			else { PC->SetInputMode(FInputModeGameOnly()); PC->SetShowMouseCursor(true); }
		}
	}
	if (bOwnsPause) { UGameplayStatics::SetGamePaused(this, false); bOwnsPause = false; }
	OnRemovalScreenFinished.Broadcast(Removed);
}

void UARRelicRuleSubsystem::HandleItemRegistered(const UARLoadoutItemInstance* Instance)
{
	const UARItemDefinition* D = Instance ? Instance->GetItemDefinition() : nullptr;
	if (!D) return;
	const FARRelicRuleData& R = D->RelicRules;
	// S04: 충전·사용 횟수 초기화(인스턴스마다)
	for (const FARSkillDefinition& Skill : D->SkillDefinitions)
	{
		if (Skill.ChargeMode == EARSkillChargeMode::None && Skill.MaxUses <= 0) continue;
		FChargeState& C = Charges.FindOrAdd(SkillKey(Instance, Skill.SkillId));
		C.Charges = Skill.ChargeMode == EARSkillChargeMode::None ? 0 : Skill.MaxCharges;
		C.NextChargeAt = Now();
		C.UsesLeft = Skill.MaxUses > 0 ? Skill.MaxUses : -1;
	}
	// S14·S09: 얻을 때(같은 DA는 런에서 한 번)
	const FName OnceKey(*(TEXT("Acquire/") + D->GetPathName()));
	if (!RunOnce.Contains(OnceKey))
	{
		RunOnce.Add(OnceKey);
		const FARRelicAcquirePayout& P = R.OnAcquired;
		if (P.Gold > 0) ChangeGold(P.Gold);
		// N134: 상자에서 얻었을 때만(상자를 연 뒤 10분 안) 상자 종류별 골드
		if (UClass* From = LastChestClass.Get(); From && Now() - LastChestAt < 600.0)
			for (const FARRelicChestGold& G : P.GoldByChest)
				if (UClass* C = G.Chest.LoadSynchronous(); C && From->IsChildOf(C)) { if (G.Gold > 0) ChangeGold(G.Gold); break; }
		for (const FARRelicStatLine& Line : P.PermanentStats)
		{
			GrantPermanentStat(Line.StatType, Line.Value);
			for (EARStatType Also : Line.AlsoStats) GrantPermanentStat(Also, Line.Value);
		}
		int32 Tier = P.RewardTier;
		if (P.bRewardTierRelative) Tier = FMath::Clamp(UARRelicPresentationLibrary::GetRelicTier(D) + P.RelativeTier, 1, 4);
		if (Tier > 0 && P.RewardCount > 0) SpawnTierRewards(Tier, P.RewardCount);
	}
	RefreshAcc = 1.f;  // 다음 틱에 동적 스탯·세트 갱신
}

void UARRelicRuleSubsystem::HandleItemUnregistered(const UARLoadoutItemInstance* Instance, EARItemRemovalReason Reason)
{
	const UARItemDefinition* D = Instance ? Instance->GetItemDefinition() : nullptr;
	if (!D) return;
	const FString Key = InstanceKey(Instance);
	// 이 유물이 건 키 스탯·누적·카운터 정리
	ClearKeyedStatsWithPrefix(TEXT("Inst/") + Key);
	ClearKeyedStatsWithPrefix(TEXT("Room/Inst/") + Key);
	for (auto It = Accumulated.CreateIterator(); It; ++It) if (It.Key().ToString().Contains(Key)) It.RemoveCurrent();
	for (auto It = Counters.CreateIterator(); It; ++It) if (It.Key().Contains(Key)) It.RemoveCurrent();
	for (auto It = Charges.CreateIterator(); It; ++It) if (It.Key().StartsWith(Key)) It.RemoveCurrent();
	// S01: 버릴 때만(상점·성소·범용 제거 화면·액티브 버리기)
	if (Reason == EARItemRemovalReason::Discarded)
	{
		const FARRelicRemovalPayout& P = D->RelicRules.OnDiscarded;
		const int32 Gold = P.Gold + P.GoldPerFloor * GetFloorNumber();
		if (Gold > 0) ChangeGold(Gold);
		if (P.RewardTier > 0 && P.RewardCount > 0) SpawnTierRewards(P.RewardTier, P.RewardCount);
	}
	OnRelicRemoved.Broadcast(D, Reason);
	RefreshAcc = 1.f;
}

// ---------------------------------------------------------------- S02 유물칸

int32 UARRelicRuleSubsystem::GetEmptyPassiveSlots() const
{
	const AARPlayerCharacter* Player = GetPlayer();
	const UARLoadoutComponent* L = Player ? Player->GetLoadoutComponent() : nullptr;
	if (!L) return 0;
	const int32 Max = Player->GetMaxPassiveRelicCount();
	return Max < 0 ? 0 : FMath::Max(0, Max - L->GetPassiveRelicCount());
}

void UARRelicRuleSubsystem::ChangePassiveSlots(int32 Delta)
{
	AARPlayerCharacter* Player = GetPlayer();
	if (UARStatsComponent* S = Player ? Player->GetStatsComponent() : nullptr) if (Delta != 0) S->ApplyPermanentFlat(EARStatType::MaxPassiveRelicCount, (float)Delta);
}

int32 UARRelicRuleSubsystem::GetPassiveOverflow() const
{
	const AARPlayerCharacter* Player = GetPlayer();
	const UARLoadoutComponent* L = Player ? Player->GetLoadoutComponent() : nullptr;
	if (!L) return 0;
	const int32 Max = Player->GetMaxPassiveRelicCount();
	return Max < 0 ? 0 : FMath::Max(0, L->GetPassiveRelicCount() - Max);
}

/**
 * 0.10.0.7 S02(사용자 정정 12-13): 유물칸이 줄어 패시브 유물이 칸보다 많으면 넘친 수만큼 버리는 화면을 바로 띄운다.
 * 닫을 수 없고(취소 없음), 패시브만 고르며, 버릴 수 없는 유물은 목록에서 빠진다. 사유는 "버림"(버릴 때 보상 지급).
 * 다른 제거 화면(저주 세트 등)이 열려 있으면 그것이 끝난 뒤 다시 확인한다. 버릴 수 있는 패시브가 없으면 띄우지 않는다.
 */
void UARRelicRuleSubsystem::CheckPassiveOverflow()
{
	const AARPlayerCharacter* Player = GetPlayer();
	const UARHealthComponent* H = Player ? Player->GetHealthComponent() : nullptr;
	if (!H || H->IsDead() || bKillingPlayer) return;
	const int32 Overflow = GetPassiveOverflow();
	if (Removal.Remaining > 0)
	{
		// 이미 넘침 화면이 열려 있는데 더 넘쳤다면 남은 수를 늘린다.
		if (Removal.bOverflow && Overflow > Removal.Remaining)
		{
			Removal.Remaining = Overflow;
			if (RemovalScreen) RemovalScreen->Setup(this, Removal.Title, Removal.Remaining, Removal.bCancellable, Removal.bIncludeActive);
		}
		return;
	}
	if (Overflow <= 0 || GetDiscardableRelics(false).IsEmpty()) return;
	if (RequestRelicRemoval(Overflow, false, FText::FromString(TEXT("유물칸이 줄었습니다. 넘친 유물을 버리세요")), false)) Removal.bOverflow = true;
}

// ---------------------------------------------------------------- S03 껍질

void UARRelicRuleSubsystem::AddShellStacks(int32 Amount) { SetShellStacks(ShellStacks + Amount); }

void UARRelicRuleSubsystem::SetShellStacks(int32 Value)
{
	Value = FMath::Max(0, Value);
	if (Value == ShellStacks) return;
	ShellStacks = Value;
	RefreshDynamicStats();
	OnShellStacksChanged.Broadcast(ShellStacks);
}

// ---------------------------------------------------------------- 스탯 도우미

void UARRelicRuleSubsystem::SetKeyedStat(FName Key, const FARRelicStatLine& Line, float Value, FText DisplayName)
{
	AARPlayerCharacter* Player = GetPlayer();
	UARStatsComponent* Stats = Player ? Player->GetStatsComponent() : nullptr;
	if (!Stats) return;
	FKeyedStat* Old = KeyedStats.Find(Key);
	if (Old && FMath::IsNearlyEqual(Old->Value, Value)) return;
	if (Old) { for (const FARStatModifierHandle& H : Old->Handles) Stats->RemoveStatModifier(H); KeyedStats.Remove(Key); }
	if (FMath::IsNearlyZero(Value)) return;
	FKeyedStat& New = KeyedStats.Add(Key);
	New.Value = Value;
	TArray<EARStatType> Types = Line.AlsoStats; Types.Insert(Line.StatType, 0);
	for (EARStatType Type : Types)
	{
		FARStatModifierSpec Spec;
		Spec.StatType = Type; Spec.Operation = Line.Operation; Spec.Value = Value; Spec.Duration = -1.f;
		Spec.Source = ARRelicRules::Source(Key); Spec.Source.DisplayName = DisplayName;
		Spec.bRecoverMaxHealthIncrease = false;
		bool bOk = false;
		const FARStatModifierHandle H = Stats->AddStatModifier(Spec, bOk);
		if (bOk) New.Handles.Add(H);
	}
}

void UARRelicRuleSubsystem::ClearKeyedStatsWithPrefix(const FString& Prefix)
{
	AARPlayerCharacter* Player = GetPlayer();
	UARStatsComponent* Stats = Player ? Player->GetStatsComponent() : nullptr;
	for (auto It = KeyedStats.CreateIterator(); It; ++It)
		if (It.Key().ToString().StartsWith(Prefix))
		{
			if (Stats) for (const FARStatModifierHandle& H : It.Value().Handles) Stats->RemoveStatModifier(H);
			It.RemoveCurrent();
		}
}

void UARRelicRuleSubsystem::AddAccumulatedStat(FName Key, const FARRelicStatLine& Line, float Delta, FText DisplayName)
{
	float& V = Accumulated.FindOrAdd(Key);
	V += Delta;
	SetKeyedStat(Key, Line, V, DisplayName);
}

void UARRelicRuleSubsystem::GrantPermanentStat(EARStatType StatType, float Value)
{
	AARPlayerCharacter* Player = GetPlayer();
	if (UARStatsComponent* S = Player ? Player->GetStatsComponent() : nullptr) if (!FMath::IsNearlyZero(Value)) S->ApplyPermanentFlat(StatType, Value);
}

void UARRelicRuleSubsystem::AddRelicOwnedStat(UARLoadoutItemInstance* Instance, EARStatType StatType, EARStatModifierOperation Operation, float Value)
{
	if (!IsValid(Instance)) return;
	FARRelicStatLine Line; Line.StatType = StatType; Line.Operation = Operation;
	const FName Key(*FString::Printf(TEXT("Inst/%s/Owned/%d/%d"), *InstanceKey(Instance), (int32)StatType, (int32)Operation));
	AddAccumulatedStat(Key, Line, Value, Instance->GetItemDefinition() ? Instance->GetItemDefinition()->DisplayName : FText());
}

void UARRelicRuleSubsystem::RollRandomStats(UARLoadoutItemInstance* Instance)
{
	if (!IsValid(Instance) || !Instance->GetItemDefinition()) return;
	const FARRelicRandomStatRule& Rule = Instance->GetItemDefinition()->RelicRules.RandomStats;
	if (Rule.Pool.IsEmpty()) return;
	const FString IKey = InstanceKey(Instance);
	FEarned& Book = Earned.FindOrAdd(Instance->GetInstanceId());
	Book.bRoom = Rule.Lifetime == EARRelicStatLifetime::UntilRoomCleared; ++Book.Triggers;
	auto Note = [&Book](EARStatType Stat, EARStatModifierOperation Op, float Value)
	{
		FEarnedLine* L = Book.Lines.FindByPredicate([&](const FEarnedLine& E) { return E.StatType == Stat && E.Operation == Op; });
		if (!L) { L = &Book.Lines.AddDefaulted_GetRef(); L->StatType = Stat; L->Operation = Op; }
		L->Value += Value;
	};
	TArray<int32> Choices; for (int32 I = 0; I < Rule.Pool.Num(); ++I) Choices.Add(I);
	for (int32 N = 0; N < Rule.PickCount && Choices.Num(); ++N)
	{
		const int32 Pick = Choices[FMath::RandRange(0, Choices.Num() - 1)];
		Choices.Remove(Pick);  // 한 번에 고르는 것끼리는 겹치지 않음
		const FARRelicStatLine& Line = Rule.Pool[Pick];
		Note(Line.StatType, Line.Operation, Line.Value);
		for (EARStatType Also : Line.AlsoStats) Note(Also, Line.Operation, Line.Value);
		switch (Rule.Lifetime)
		{
		case EARRelicStatLifetime::Run:
			GrantPermanentStat(Line.StatType, Line.Value);
			for (EARStatType Also : Line.AlsoStats) GrantPermanentStat(Also, Line.Value);
			break;
		case EARRelicStatLifetime::WhileOwned:
			AddAccumulatedStat(FName(*FString::Printf(TEXT("Inst/%s/Random/%d"), *IKey, Pick)), Line, Line.Value, Instance->GetItemDefinition()->DisplayName);
			break;
		case EARRelicStatLifetime::UntilRoomCleared:
			AddAccumulatedStat(FName(*FString::Printf(TEXT("Room/Inst/%s/Random/%d"), *IKey, Pick)), Line, Line.Value, Instance->GetItemDefinition()->DisplayName);
			break;
		}
	}
}

bool UARRelicRuleSubsystem::GetEarnedStats(FGuid InstanceId, TArray<FEarnedLine>& OutLines, int32& OutTriggers) const
{
	OutLines.Reset(); OutTriggers = 0;
	const UARLoadoutItemInstance* Found = nullptr;
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData& R) { if (!Found && I->GetInstanceId() == InstanceId && !R.RandomStats.Pool.IsEmpty() && R.RandomStats.Trigger != EARRelicRandomStatTrigger::None) Found = I; });
	if (!Found) return false;
	if (const FEarned* Book = Earned.Find(InstanceId))
	{
		OutLines = Book->Lines; OutTriggers = Book->Triggers;
		OutLines.Sort([](const FEarnedLine& A, const FEarnedLine& B) { return (int32)A.StatType != (int32)B.StatType ? (int32)A.StatType < (int32)B.StatType : (int32)A.Operation < (int32)B.Operation; });
	}
	return true;
}

void UARRelicRuleSubsystem::TriggerRandomStats(EARRelicRandomStatTrigger Trigger)
{
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData& R)
	{
		if (R.RandomStats.Trigger != Trigger) return;
		if (R.RandomStats.MaxPerRoom > 0)
		{
			int32& N = Counters.FindOrAdd(TEXT("RoomRandom/") + InstanceKey(I));
			if (N >= R.RandomStats.MaxPerRoom) return;
			++N;
		}
		RollRandomStats(I);
	});
}

void UARRelicRuleSubsystem::NotifyChestOpened(AActor* Chest)
{
	if (Chest) { LastChestClass = Chest->GetClass(); LastChestAt = Now(); }
	TriggerRandomStats(EARRelicRandomStatTrigger::ChestOpened);
}

// ---------------------------------------------------------------- S15·S13·S03·S18 동적 스탯

float UARRelicRuleSubsystem::EvaluateDynamicValue(const FARRelicDynamicStat& Rule, float Src)
{
	if (Rule.Step <= 0.f)
	{
		const bool bOn = Rule.bBelowThreshold ? Src < Rule.Threshold : Src >= Rule.Threshold;
		return bOn ? Rule.ValuePerStep : 0.f;
	}
	const float Steps = FMath::FloorToFloat(FMath::Max(0.f, Src - Rule.Threshold) / Rule.Step);
	float V = Steps * Rule.ValuePerStep;
	if (Rule.MaxValue > 0.f) V = FMath::Sign(V) * FMath::Min(FMath::Abs(V), Rule.MaxValue);
	return V;
}

float UARRelicRuleSubsystem::SourceValue(EARRelicDynamicSource Source, EARStatType SourceStat) const
{
	const AARPlayerCharacter* Player = GetPlayer();
	const UARHealthComponent* H = Player ? Player->GetHealthComponent() : nullptr;
	switch (Source)
	{
	case EARRelicDynamicSource::Gold: return (float)GetGold();
	case EARRelicDynamicSource::MissingHealthPercent: return H && H->GetMaxHealth() > 0 ? (1.f - H->GetCurrentHealth() / H->GetMaxHealth()) * 100.f : 0.f;
	case EARRelicDynamicSource::HealthPercent: return H && H->GetMaxHealth() > 0 ? H->GetCurrentHealth() / H->GetMaxHealth() * 100.f : 0.f;
	case EARRelicDynamicSource::EmptyPassiveSlots: return (float)GetEmptyPassiveSlots();
	case EARRelicDynamicSource::SecondsWithoutHit: return (float)(Now() - LastHitTime);
	case EARRelicDynamicSource::ShellStacks: return (float)ShellStacks;
	case EARRelicDynamicSource::FinalStat:
		if (const UARStatsComponent* S = Player ? Player->GetStatsComponent() : nullptr)
		{
			return S->GetFinalStat(SourceStat);
		}
		return 0.f;
	case EARRelicDynamicSource::CombatRoomSeconds: return GetCombatRoomSeconds();
	default: return 0.f;
	}
}

void UARRelicRuleSubsystem::RefreshDynamicStats()
{
	const AARPlayerCharacter* Player = GetPlayer();
	const UARStatsComponent* Stats = Player ? Player->GetStatsComponent() : nullptr;
	if (!Stats) return;
	TSet<FName> Live;
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData& R)
	{
		const FString IKey = InstanceKey(I);
		const FText Name = I->GetItemDefinition()->DisplayName;
		for (int32 Index = 0; Index < R.DynamicStats.Num(); ++Index)
		{
			const FARRelicDynamicStat& Rule = R.DynamicStats[Index];
			if (Rule.Source == EARRelicDynamicSource::None) continue;
			float V = (Rule.bOnlyInCombatRoom && !bInCombatRoom) ? 0.f : EvaluateDynamicValue(Rule, SourceValue(Rule.Source, Rule.SourceStat));
			const FName Key(*FString::Printf(TEXT("Inst/%s/Dyn/%d"), *IKey, Index));
			Live.Add(Key);
			SetKeyedStat(Key, Rule.Stat, V, Name);
		}
		// S03 껍질 스택당
		for (int32 Index = 0; Index < R.Shell.PerStack.Num(); ++Index)
		{
			const FName Key(*FString::Printf(TEXT("Inst/%s/Shell/%d"), *IKey, Index));
			Live.Add(Key);
			SetKeyedStat(Key, R.Shell.PerStack[Index], R.Shell.PerStack[Index].Value * ShellStacks, Name);
		}
		// S18 전환: 출처 스탯의 기본값 + 합(전환 출처 제외)을 옮긴다. 키는 "Conversion."으로 시작해야 입력값 계산에서 빠진다
		for (int32 Index = 0; Index < R.Conversions.Num(); ++Index)
		{
			const FARRelicStatConversion& C = R.Conversions[Index];
			const float Input = Stats->GetConversionInputValue(C.From) * FMath::Clamp(C.Fraction, 0.f, 1.f);
			FARRelicStatLine Minus; Minus.StatType = C.From; Minus.Operation = EARStatModifierOperation::Flat;
			FARRelicStatLine Plus; Plus.StatType = C.To; Plus.Operation = EARStatModifierOperation::Flat;
			const FName KM(*FString::Printf(TEXT("Conversion.Inst/%s/%d/From"), *IKey, Index));
			const FName KP(*FString::Printf(TEXT("Conversion.Inst/%s/%d/To"), *IKey, Index));
			Live.Add(KM); Live.Add(KP);
			SetKeyedStat(KM, Minus, -Input, Name);
			SetKeyedStat(KP, Plus, Input, Name);
		}
	});
	// 없어진 동적 키 정리(유물 해제는 HandleItemUnregistered가 먼저 지운다)
	TArray<FName> Dead;
	for (const auto& P : KeyedStats)
	{
		const FString K = P.Key.ToString();
		if ((K.Contains(TEXT("/Dyn/")) || K.Contains(TEXT("/Shell/")) || K.StartsWith(TEXT("Conversion."))) && !Live.Contains(P.Key)) Dead.Add(P.Key);
	}
	for (const FName& K : Dead) SetKeyedStat(K, FARRelicStatLine(), 0.f, FText());
}

// ---------------------------------------------------------------- S11 세트

void UARRelicRuleSubsystem::RefreshSets()
{
	TMap<FName, int32> Counts;
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData&)
	{
		for (const FName& Id : UARRelicPresentationLibrary::GetRelicSetIds(I->GetItemDefinition())) Counts.FindOrAdd(Id)++;
	});
	const TMap<FName, int32> Old = SetCounts;
	SetCounts = Counts;
	const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings();
	if (!Settings) return;
	TSet<FName> LiveStatKeys;
	for (const FARRelicSetInfo& Set : Settings->Sets)
	{
		const int32 Now_ = Counts.FindRef(Set.SetId), Before = Old.FindRef(Set.SetId);
		for (const FARRelicSetStage& Stage : Set.Stages)
		{
			if (Stage.Rules.IsEmpty()) continue;
			if (Now_ >= Stage.Count && Before < Stage.Count) ApplySetStageReached(Set.SetId, Stage);
			if (Now_ >= Stage.Count)
				for (int32 R = 0; R < Stage.Rules.Num(); ++R)
					if (Stage.Rules[R].Kind == EARRelicSetRuleKind::Stats)
						for (int32 L = 0; L < Stage.Rules[R].Stats.Num(); ++L)
						{
							const FName Key(*FString::Printf(TEXT("Set/%s/%d/%d/%d"), *Set.SetId.ToString(), Stage.Count, R, L));
							LiveStatKeys.Add(Key);
							SetKeyedStat(Key, Stage.Rules[R].Stats[L], Stage.Rules[R].Stats[L].Value, Set.DisplayName);
						}
		}
	}
	TArray<FName> Dead;
	for (const auto& P : KeyedStats) if (P.Key.ToString().StartsWith(TEXT("Set/")) && !LiveStatKeys.Contains(P.Key)) Dead.Add(P.Key);
	for (const FName& K : Dead) SetKeyedStat(K, FARRelicStatLine(), 0.f, FText());
}

void UARRelicRuleSubsystem::ApplySetStageReached(FName SetId, const FARRelicSetStage& Stage)
{
	for (int32 R = 0; R < Stage.Rules.Num(); ++R)
	{
		const FARRelicSetStageRule& Rule = Stage.Rules[R];
		const FName Once(*FString::Printf(TEXT("Set/%s/%d/%d"), *SetId.ToString(), Stage.Count, R));
		switch (Rule.Kind)
		{
		case EARRelicSetRuleKind::GrantGoldOnce:
			if (!RunOnce.Contains(Once)) { RunOnce.Add(Once); ChangeGold(Rule.Amount); }
			break;
		case EARRelicSetRuleKind::OpenRemovalOnce:
			if (!RunOnce.Contains(Once)) { RunOnce.Add(Once); RequestRelicRemoval(FMath::Max(1, Rule.Amount), false, FText::FromString(TEXT("세트 효과: 없앨 유물을 하나 고르세요")), true); }
			break;
		case EARRelicSetRuleKind::GrantRelicOnce:
			if (!RunOnce.Contains(Once)) { RunOnce.Add(Once); FPendingAction A; A.Kind = FPendingAction::EKind::Grant; A.Definition = Rule.Relic; Pending.Add(A); }
			break;
		case EARRelicSetRuleKind::ReplaceMembersWithRelic:
		{
			ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData&)
			{
				if (UARRelicPresentationLibrary::IsRelicInSet(I->GetItemDefinition(), SetId))
				{
					FPendingAction A; A.Kind = FPendingAction::EKind::Destroy; A.Instance = I; A.Reason = EARItemRemovalReason::Transformed; Pending.Add(A);
				}
			});
			FPendingAction G; G.Kind = FPendingAction::EKind::Grant; G.Definition = Rule.Relic; G.bTransform = true; Pending.Add(G);
			break;
		}
		case EARRelicSetRuleKind::KillPlayer:
		{
			FPendingAction A; A.Kind = FPendingAction::EKind::Kill; A.Tag = FName(*(TEXT("Set.") + SetId.ToString())); Pending.Add(A);
			break;
		}
		default: break;  // 상시 규칙은 GetSetRuleTotal·RefreshSets가 본다
		}
	}
}

float UARRelicRuleSubsystem::GetSetRuleTotal(EARRelicSetRuleKind Kind) const
{
	const UARRelicPresentationSettings* Settings = UARRelicPresentationLibrary::GetSettings();
	if (!Settings) return 0.f;
	float Total = 0.f;
	for (const FARRelicSetInfo& Set : Settings->Sets)
	{
		const int32 Count = SetCounts.FindRef(Set.SetId);
		for (const FARRelicSetStage& Stage : Set.Stages)
			if (Count >= Stage.Count)
				for (const FARRelicSetStageRule& Rule : Stage.Rules)
					if (Rule.Kind == Kind) Total += Rule.Kind == EARRelicSetRuleKind::ReflectIgnoredDamage ? Rule.Value : (float)FMath::Max(1, Rule.Amount);
	}
	return Total;
}

// ---------------------------------------------------------------- S09

UARLoadoutItemInstance* UARRelicRuleSubsystem::GrantRelicDirect(const UARItemDefinition* Definition)
{
	AARPlayerCharacter* Player = GetPlayer();
	UARLoadoutComponent* L = Player ? Player->GetLoadoutComponent() : nullptr;
	if (!L || !Definition) return nullptr;
	BindAll();
	FARRequestStatus Status;
	return L->GrantRelicIgnoringCapacity(Definition, Status);
}

int32 UARRelicRuleSubsystem::RemoveRelicsByDefinition(const TArray<UARItemDefinition*>& Definitions, EARItemRemovalReason Reason)
{
	int32 N = 0;
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData&)
	{
		if (Definitions.Contains(I->GetItemDefinition()) && RemoveRelic(I, Reason)) ++N;
	});
	return N;
}

bool UARRelicRuleSubsystem::OwnsRelic(const UARItemDefinition* Definition) const
{
	bool bFound = false;
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData&) { bFound |= I->GetItemDefinition() == Definition; });
	return bFound;
}

void UARRelicRuleSubsystem::AdvanceCounter(EARRelicCounterTrigger Trigger)
{
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData& R)
	{
		if (R.Transform.Trigger != Trigger || R.Transform.Into.IsNull()) return;
		int32& N = Counters.FindOrAdd(TEXT("Transform/") + InstanceKey(I));
		if (++N < FMath::Max(1, R.Transform.Count)) return;
		N = MIN_int32 / 2;  // 한 번만
		FPendingAction D; D.Kind = FPendingAction::EKind::Destroy; D.Instance = I; D.Reason = EARItemRemovalReason::Transformed; Pending.Add(D);
		FPendingAction G; G.Kind = FPendingAction::EKind::Grant; G.Definition = R.Transform.Into; G.bTransform = true; Pending.Add(G);
	});
}

// ---------------------------------------------------------------- S10

void UARRelicRuleSubsystem::KillPlayer(FName Reason)
{
	// 전투 처리(회피·무적·피격 전처리·사망 방지)를 거치지 않고 체력에 직접 적용한다
	AARPlayerCharacter* Player = GetPlayer();
	UARHealthComponent* H = Player ? Player->GetHealthComponent() : nullptr;
	if (!H || H->IsDead()) return;
	TGuardValue<bool> Guard(bKillingPlayer, true);
	FARCombatDamageResult R;
	R.Outcome = EARDamageOutcome::Applied;
	R.FailureReason = EARRequestResult::Success;
	R.ShieldDamage = 0;
	R.HealthDamage = FMath::CeilToInt(H->GetCurrentHealth()) + 1;
	R.FinalDamage = R.HealthDamage;
	R.HitContext.Target = Player;
	R.HitContext.Attribute = EARDamageAttribute::Void;
	R.HitContext.SourceSnapshot = ARRelicRules::Source(Reason);
	H->ApplyResolvedDamage(R);
}

float UARRelicRuleSubsystem::ApplyVoidDamage(AActor* Target, float Amount, FName RelicId)
{
	AARPlayerCharacter* Player = GetPlayer();
	UARCombatSubsystem* Combat = GetWorld() ? GetWorld()->GetSubsystem<UARCombatSubsystem>() : nullptr;
	if (!Player || !Combat || !IsValid(Target) || Amount <= 0.f) return 0.f;
	FARCombatDamageRequest R;
	R.Attacker = Player; R.Target = Target;
	R.Attribute = EARDamageAttribute::Void;
	R.BaseDamage = Amount;
	R.bGuaranteedHit = true; R.bApplyEvasion = false; R.bCanCrit = false; R.bApplyAmplification = false;
	R.bIgnoreDefense = true; R.bIgnoreShield = true; R.bApplyOnHitEffects = false; R.bIgnoreDamageNameInterval = true;
	R.Source = ARRelicRules::Source(RelicId);
	return (float)Combat->ApplyCombatDamage(R).FinalDamage;
}

// ---------------------------------------------------------------- S13·S14

int32 UARRelicRuleSubsystem::GetGold() const
{
	const AARPlayerCharacter* Player = GetPlayer();
	const UARStatsComponent* S = Player ? Player->GetStatsComponent() : nullptr;
	return S ? FMath::FloorToInt(S->GetFinalStat(EARStatType::Money)) : 0;
}

void UARRelicRuleSubsystem::ChangeGold(int32 Delta)
{
	if (Delta == 0) return;
	AARPlayerCharacter* Player = GetPlayer();
	if (UARStatsComponent* S = Player ? Player->GetStatsComponent() : nullptr)
	{
		const int32 Clamped = Delta < 0 ? -FMath::Min(-Delta, GetGold()) : Delta;
		S->ApplyPermanentFlat(EARStatType::Money, (float)Clamped);
	}
}

void UARRelicRuleSubsystem::NotifyMerchantSpend(int32 Gold, const UARItemDefinition* BoughtRelic)
{
	if (Gold <= 0) return;
	float Fraction = 0.f;
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData& R)
	{
		if (I->GetItemDefinition() != BoughtRelic) Fraction += R.MerchantRefundFraction;  // 방금 산 유물은 이번 구매에 쓰지 않는다
	});
	const int32 Refund = FMath::FloorToInt(Gold * FMath::Clamp(Fraction, 0.f, 1.f));
	if (Refund > 0) ChangeGold(Refund);
}

int32 UARRelicRuleSubsystem::SpawnTierRewards(int32 Tier, int32 Count)
{
	AARPlayerCharacter* Player = GetPlayer();
	UWorld* World = GetWorld();
	if (!Player || !World || Tier <= 0 || Count <= 0) return 0;
	UClass* Class = LoadClass<AActor>(nullptr, ARRelicRules::ChestPath(Tier));
	if (!Class) return 0;
	UARMapRuntimeComponent* Map = BoundMap.Get();
	int32 Spawned = 0;
	for (int32 I = 0; I < Count; ++I)
	{
		// 플레이어 옆(오른쪽부터 번갈아 100cm 간격)
		const float Side = (I % 2 == 0 ? 1.f : -1.f) * (100.f + 100.f * (I / 2));
		const FVector At = Player->GetActorLocation() + FVector(0, Side, 0);
		FActorSpawnParameters Params; Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (Map && Map->GetCurrentHost()) Params.Owner = Map->GetCurrentHost()->GetOwner();
		AActor* Chest = World->SpawnActor<AActor>(Class, At, FRotator::ZeroRotator, Params);
		if (!IsValid(Chest)) continue;
		if (Map)
		{
			FARMapFailure Failure;
			const FName Key(*FString::Printf(TEXT("RelicReward/%s"), *FGuid::NewGuid().ToString(EGuidFormats::Digits)));
			if (!Map->RegisterRoomActor(Map->GetContext(), Chest, Key, EARMapActorRole::Environment, true, Failure)) { Chest->Destroy(); continue; }
		}
		++Spawned;
	}
	return Spawned;
}

// ---------------------------------------------------------------- S16

float UARRelicRuleSubsystem::GetDistanceWiden() const
{
	return GetSetRuleTotal(EARRelicSetRuleKind::WidenDistanceRange);
}

bool UARRelicRuleSubsystem::IsTargetInDistanceRange(AActor* Target, float MinCm, float MaxCm) const
{
	const AARPlayerCharacter* Player = GetPlayer();
	if (!Player || !IsValid(Target)) return false;
	const float Widen = GetDistanceWiden();
	// 1.0.3.1: 적은 몸 중심 부품이 없어 ARBody::Center가 발(액터 위치)이었다 → 보이는 거리(고리·적중 연출은 그림 중심)와 판정이 위·아래로 어긋남. 적은 그림 중심으로 잰다
	const float D = FVector::Dist2D(ARBody::Center(Player), UARRelicVfxSubsystem::GetVisualCenter(Target)) / ARRelicRules::UnitsPerCm;
	return D >= FMath::Max(0.f, MinCm - Widen) && D <= MaxCm + Widen;
}

void UARRelicRuleSubsystem::HandlePlayerHit(const FARRelicHitInfo& Hit)
{
	if (!Hit.RelicId.IsNone() || !IsValid(Hit.Target)) return;  // 유물 피해로는 다시 발동하지 않는다
	const AARPlayerCharacter* Player = GetPlayer();
	if (!Player) return;
	const float D = FVector::Dist2D(ARBody::Center(Player), UARRelicVfxSubsystem::GetVisualCenter(Hit.Target)) / ARRelicRules::UnitsPerCm;  // 1.0.3.1: 적 그림 중심(위 함수와 같음)
	const float Widen = GetDistanceWiden();
	UARRelicCombatHub* Hub = GetHub();
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData& R)
	{
		for (const FARRelicDistanceBonus& B : R.DistanceBonuses)
		{
			if (B.bWeaponHitsOnly && !Hit.bWeapon) continue;
			if (D < FMath::Max(0.f, B.MinCm - Widen) || D > B.MaxCm + Widen) continue;
			OnDistanceHit.Broadcast(Hit.Target, D);
			if (B.AdaptiveMultiplier > 0.f && Hub) Hub->ApplyRelicDamage(Hit.Target, B.AdaptiveMultiplier, B.Attribute, I->GetItemDefinition()->GetFName(), EARRelicDamageKind::Extra);
		}
	});
}

void UARRelicRuleSubsystem::HandlePlayerKill(const FARRelicHitInfo& Hit)
{
	AdvanceCounter(EARRelicCounterTrigger::Kills);
}

// ---------------------------------------------------------------- S17 피격 전처리 · S10 사망 방지

void UARRelicRuleSubsystem::HandlePreApply(const FARCombatDamageRequest& Request, FARCombatDamageResult& Result)
{
	AARPlayerCharacter* Player = GetPlayer();
	if (!Player || Request.Target != Player || Result.FinalDamage <= 0 || bKillingPlayer) return;
	const int32 Before = Result.FinalDamage;
	const auto Nullify = [&]()
	{
		Result.FinalDamage = 0; Result.ShieldDamage = 0; Result.HealthDamage = 0;
		OnHitNullified.Broadcast();
	};
	// 사망 방지 직후의 같은 순간 치명타는 막는다
	if (DeathGuardUntil > Now()) { Nullify(); return; }
	// 1) 무효: [완벽] 전투방 1회 → 껍질 방패(N166)
	if (bRoomNullifyArmed && bInCombatRoom) { bRoomNullifyArmed = false; PendingIgnored = (float)Before; Nullify(); return; }
	bool bShellShield = false;
	ForEachRelic([&](UARLoadoutItemInstance*, const FARRelicRuleData& R) { bShellShield |= R.Incoming.bShellNullifyFirstHitPerRoom; });
	if (bShellShield && bInCombatRoom && !bShellNullifyUsed && ShellStacks > 0)
	{
		bShellNullifyUsed = true; SetShellStacks(ShellStacks - 1); PendingIgnored = (float)Before; Nullify(); return;
	}
	// 2) 고정 감소(최소 1)
	float Flat = 0.f;
	ForEachRelic([&](UARLoadoutItemInstance*, const FARRelicRuleData& R) { Flat += R.Incoming.FlatReduction; });
	float Damage = (float)Result.FinalDamage;
	if (Flat > 0.f) Damage = FMath::Max(1.f, Damage - Flat);
	// 3) 비율 경감: 마나로 대신 받기
	if (UARManaComponent* Mana = Player->GetManaComponent())
	{
		const double T = Now();
		ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData& R)
		{
			if (R.Incoming.ManaAbsorbFraction <= 0.f || Damage <= 0.f) return;
			const FString Key = TEXT("ManaAbsorb/") + InstanceKey(I);
			if (NextAllowed.FindRef(Key) > T) return;
			if (R.Incoming.ManaPerAbsorbed > 0.f)
			{
				// 0.10.0.7 5부 N165(서류): 피해의 비율을 없애고 없앤 양 × 마나 배율을 쓴다. 마나가 모자라면 그대로 받고 간격만 돈다
				const float Removed = Damage * R.Incoming.ManaAbsorbFraction;
				const float Cost = Removed * R.Incoming.ManaPerAbsorbed;
				float NewMana = 0.f;
				if (Removed > 0.f && Mana->GetCurrent() >= Cost && Mana->TryConsume(Cost, ARRelicRules::Source(I->GetItemDefinition()->GetFName()), NewMana))
				{
					Damage -= Removed;
					if (UARRelicFxDefinition* Fx = UARRelicFxLibrary::LoadRelicFxDefinition(FName(*I->GetItemDefinition()->GetName().Replace(TEXT("DA_Relic_"), TEXT("")))))
						UARRelicFxLibrary::PlayRelicFx(this, Fx, TEXT("ward"), Player, FVector::ZeroVector, FVector::ZeroVector);
				}
				NextAllowed.Add(Key, T + R.Incoming.ManaAbsorbCooldown);
				return;
			}
			const float Want = FMath::Min(Damage * R.Incoming.ManaAbsorbFraction, Mana->GetCurrent());
			float NewMana = 0.f;
			if (Want > 0.f && Mana->TryConsume(Want, ARRelicRules::Source(I->GetItemDefinition()->GetFName()), NewMana))
			{
				Damage -= Want;
				NextAllowed.Add(Key, T + R.Incoming.ManaAbsorbCooldown);
			}
		});
	}
	Result.FinalDamage = FMath::Max(0, FMath::RoundToInt(Damage));
	// 무시된 피해 추정([갑옷] 6세트): 방어력·피해 감소로 줄어든 몫 + 이 함수가 줄인 몫(보호막 몫은 피격 뒤 더함)
	if (GetSetRuleTotal(EARRelicSetRuleKind::ReflectIgnoredDamage) > 0.f && Request.Attribute != EARDamageAttribute::Void)
	{
		float Remaining = 1.f;
		if (const UARStatsComponent* S = Player->GetStatsComponent())
		{
			const EARStatType Def = Request.Attribute == EARDamageAttribute::Fire ? EARStatType::FireDefense : Request.Attribute == EARDamageAttribute::Magic ? EARStatType::MagicDefense : EARStatType::PhysicalDefense;
			const EARStatType Red = Request.Attribute == EARDamageAttribute::Fire ? EARStatType::FireDamageReduction : Request.Attribute == EARDamageAttribute::Magic ? EARStatType::MagicDamageReduction : EARStatType::PhysicalDamageReduction;
			if (!Request.bIgnoreDefense) Remaining *= 100.f / (100.f + FMath::Max(0.f, S->GetFinalStat(Def)));
			Remaining *= S->GetDamageRemainingMultiplier(EARStatType::OverallDamageReduction) * S->GetDamageRemainingMultiplier(Red)
				* S->GetDamageRemainingMultiplier(Request.Delivery == EARDamageDelivery::Direct ? EARStatType::DirectDamageReduction : EARStatType::DamageOverTimeReduction);
		}
		const float Raw = Remaining > KINDA_SMALL_NUMBER ? Before / Remaining : (float)Before;
		PendingIgnored = FMath::Max(0.f, Raw - (float)Result.FinalDamage);
	}
	// 4) 사망 방지(N210): 이 피해로 죽으면
	if (UARHealthComponent* H = Player->GetHealthComponent())
	{
		const float Pool = H->GetCurrentHealth() + (Request.bIgnoreShield ? 0.f : H->GetCurrentShield());
		if (Result.FinalDamage >= Pool)
		{
			UARLoadoutItemInstance* Saver = nullptr;
			ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData& R) { if (!Saver && R.bPreventDeathOnce) Saver = I; });
			if (Saver)
			{
				Nullify();
				DeathGuardUntil = Now() + .1;
				FPendingAction A; A.Kind = FPendingAction::EKind::DeathPrevented; A.Instance = Saver; A.Tag = Saver->GetItemDefinition()->GetFName();
				Pending.Add(A);
				ProcessPendingActions();
			}
		}
	}
}

void UARRelicRuleSubsystem::HandleDamageReceived(AActor* Subject, const FARCombatDamageResult& Result)
{
	AARPlayerCharacter* Player = GetPlayer();
	if (!Player || Subject != Player || Result.Outcome != EARDamageOutcome::Applied || Result.FinalDamage <= 0) return;
	LastHitTime = Now();
	if (Result.HealthDamage > 0 && bInCombatRoom) bTookHealthDamage = true;
	if (ShellStacks > 0) SetShellStacks(ShellStacks - 1);
	AdvanceCounter(EARRelicCounterTrigger::HitsTaken);
	// [갑옷] 반사
	const float Reflect = GetSetRuleTotal(EARRelicSetRuleKind::ReflectIgnoredDamage);
	const float Ignored = PendingIgnored + (float)Result.ShieldDamage;
	PendingIgnored = 0.f;
	if (Ignored > 0.f)
	{
		UARRelicCombatHub* Hub = GetHub();
		AActor* Enemy = Hub ? Hub->GetDamageAttacker(Result) : nullptr;
		OnDamageIgnored.Broadcast(Enemy, Ignored);
		if (Reflect > 0.f && Hub && Enemy) Hub->ApplyRelicFlatDamage(Enemy, Ignored * Reflect, EARDamageAttribute::Physical, TEXT("SetArmorReflect"), EARRelicDamageKind::Plain);
	}
	const UARHealthComponent* H = Player->GetHealthComponent();
	const float Fraction = H && H->GetMaxHealth() > 0 ? H->GetCurrentHealth() / H->GetMaxHealth() : 1.f;
	ForEachRelic([&](UARLoadoutItemInstance* I, const FARRelicRuleData& R)
	{
		// S02: 피격 N회마다 유물칸 −1, 줄일 빈칸이 없으면 즉사(N203)
		if (R.PassiveSlotLossEveryHits > 0)
		{
			int32& N = Counters.FindOrAdd(TEXT("SlotLoss/") + InstanceKey(I));
			if (++N >= R.PassiveSlotLossEveryHits)
			{
				N = 0;
				if (GetEmptyPassiveSlots() > 0) ChangePassiveSlots(-1);
				else { FPendingAction A; A.Kind = FPendingAction::EKind::Kill; A.Tag = I->GetItemDefinition()->GetFName(); Pending.Add(A); }
			}
		}
		// S10: 체력이 낮으면 부서짐(N138 · N216)
		if (R.Break.HealthFraction > 0.f && Fraction <= R.Break.HealthFraction && H && !H->IsDead())
		{
			const FString Key = TEXT("Broken/") + InstanceKey(I);
			if (Counters.Contains(Key)) return;
			Counters.Add(Key, 1);
			FPendingAction A; A.Kind = FPendingAction::EKind::BreakEffects; A.Instance = I; A.Break = R.Break; A.Tag = I->GetItemDefinition()->GetFName();
			Pending.Add(A);
		}
	});
	RefreshAcc = 1.f;
}

// ---------------------------------------------------------------- S04 액티브

void UARRelicRuleSubsystem::HandleCanExecuteSkill(const UARLoadoutItemInstance* Instance, const FARSkillDefinition& Skill, bool& bBlock)
{
	if (Skill.ChargeMode == EARSkillChargeMode::None && Skill.MaxUses <= 0) return;
	const FChargeState* C = Charges.Find(SkillKey(Instance, Skill.SkillId));
	if (!C) return;
	if (Skill.ChargeMode != EARSkillChargeMode::None && C->Charges <= 0) bBlock = true;
	if (Skill.MaxUses > 0 && C->UsesLeft == 0) bBlock = true;
}

void UARRelicRuleSubsystem::HandleSkillCommitted(UARLoadoutItemInstance* Instance, const FARSkillDefinition& Skill)
{
	if (Skill.ChargeMode == EARSkillChargeMode::None && Skill.MaxUses <= 0) return;
	FChargeState* C = Charges.Find(SkillKey(Instance, Skill.SkillId));
	if (!C) return;
	if (Skill.ChargeMode != EARSkillChargeMode::None)
	{
		if (Skill.ChargeMode == EARSkillChargeMode::Timed && C->Charges >= Skill.MaxCharges) C->NextChargeAt = Now() + Skill.ChargeSeconds;
		C->Charges = FMath::Max(0, C->Charges - 1);
	}
	if (Skill.MaxUses > 0 && C->UsesLeft > 0 && --C->UsesLeft == 0)
	{
		// 다 씀: 다음 틱에 부서지고 바뀔 유물 지급(스킬 실행 콜백 안에서 없애지 않는다)
		FPendingAction D; D.Kind = FPendingAction::EKind::Destroy; D.Instance = Instance; D.Reason = EARItemRemovalReason::Destroyed; Pending.Add(D);
		if (!Skill.ReplaceWhenUsedUp.IsNull()) { FPendingAction G; G.Kind = FPendingAction::EKind::Grant; G.Definition = Skill.ReplaceWhenUsedUp; Pending.Add(G); }
	}
}

bool UARRelicRuleSubsystem::ApplyCurrentManaFractionCost(const UARLoadoutItemInstance* Item, FName SkillId, FARResourceCost& Cost)
{
	const UARItemDefinition* D = Item ? Item->GetItemDefinition() : nullptr;
	if (!D) return false;
	const FARSkillDefinition* Skill = D->SkillDefinitions.FindByPredicate([SkillId](const FARSkillDefinition& S) { return S.SkillId == SkillId; });
	if (!Skill || Skill->ManaCostFractionOfCurrent <= 0.f) return false;
	const AARPlayerCharacter* Player = Item->GetItemOwner();
	const UARManaComponent* Mana = Player ? Player->GetManaComponent() : nullptr;
	Cost.Mana = Mana ? Mana->GetCurrent() * Skill->ManaCostFractionOfCurrent : 0.f;
	return true;
}

int32 UARRelicRuleSubsystem::GetSkillCharges(const UARLoadoutItemInstance* Instance, FName SkillId) const
{
	const FChargeState* C = Charges.Find(SkillKey(Instance, SkillId));
	return C ? C->Charges : 0;
}

int32 UARRelicRuleSubsystem::GetSkillUsesLeft(const UARLoadoutItemInstance* Instance, FName SkillId) const
{
	const FChargeState* C = Charges.Find(SkillKey(Instance, SkillId));
	return C ? C->UsesLeft : -1;
}

// ---------------------------------------------------------------- 범용 제거 화면

void UARRelicRemovalScreen::Setup(UARRelicRuleSubsystem* InRules, const FText& InTitle, int32 InRemaining, bool bInCancellable, bool bInIncludeActive)
{
	Rules = InRules; Title = InTitle; Remaining = InRemaining; bCancellable = bInCancellable; bIncludeActive = bInIncludeActive;
	SetIsFocusable(true);  // Esc · Enter를 받으려면 화면 자체가 포커스를 가질 수 있어야 한다(PIE에서 확인)
	Selected.Invalidate();
	Rebuild();
}

UARRunUIStyle* UARRelicRemovalScreen::RunStyle() const
{
	const AARPlayerCharacter* Player = Cast<AARPlayerCharacter>(GetOwningPlayerPawn());
	const UARRunUIComponent* RunUI = Player ? Player->FindComponentByClass<UARRunUIComponent>() : nullptr;
	return RunUI ? RunUI->Style.Get() : nullptr;
}

TSharedRef<SWidget> UARRelicRemovalScreen::RebuildWidget()
{
	// 인벤토리·성소와 같은 뼈대: 어두운 막 + 640×360 캔버스(NativeTick에서 화면 배율을 맞춘다)
	if (WidgetTree && !WidgetTree->RootWidget) Body = ARRunPixelUI::Root(WidgetTree, true);
	return Super::RebuildWidget();
}

void UARRelicRemovalScreen::NativeTick(const FGeometry& Geometry, float DeltaTime)
{
	Super::NativeTick(Geometry, DeltaTime);
	ARRunPixelUI::UpdateScale(this, Geometry);
}

void UARRelicRemovalScreen::Rebuild()
{
	using namespace ARRunPixelUI;
	if (!WidgetTree) return;
	if (!Body) TakeWidget();
	if (!Body) return;
	Body->ClearChildren();
	Picks.Reset();
	UARRunUIStyle* Style = RunStyle();
	const int32 NameSize = Style ? Style->NameSize : 11, Small = Style ? Style->SmallSize : 9;
	const float SlotSize = Style ? Style->InventorySlotSize : 32.f, IconSize = Style ? Style->InventoryIconSize : 22.f;
	const bool bDuplicate = Rules.IsValid() && Rules->IsDuplicateMode();
	const auto Chrome = [&](UButton* B)
	{
		if (!Style) return;
		FButtonStyle S; S.SetNormal(Style->Brush(TEXT("button.normal"), true)); S.SetHovered(Style->Brush(TEXT("button.hover"), true));
		S.SetPressed(Style->Brush(TEXT("button.pressed"), true)); S.SetDisabled(Style->Brush(TEXT("button.disabled"), true));
		S.SetNormalPadding(FMargin(0)); S.SetPressedPadding(FMargin(0)); B->SetStyle(S);
	};
	const auto ButtonAt = [&](FVector2D At, FVector2D Size, const FText& Text, FName Name, bool bEnabled)
	{
		auto* B = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), Name);
		Chrome(B); B->SetIsEnabled(bEnabled);
		auto* T = WidgetTree->ConstructWidget<UTextBlock>();
		T->SetText(Text); T->SetJustification(ETextJustify::Center);
		if (Style) { T->SetFont(Style->TextFont(Small)); T->SetColorAndOpacity(bEnabled ? Style->TextColor : Style->DimColor); }
		B->SetContent(T);
		Place(Body, B, At, Size);
		return B;
	};

	// 큰 틀 · 제목 · 남은 수
	const FVector2D PanelAt(150, 46), PanelSize(340, 268);
	Frame(WidgetTree, Style, Body, PanelAt, PanelSize, TEXT("panel.main"), TEXT("RemovalPanel"));
	// 제목은 문장이 길어(“악마와의 거래 · 없앨 유물을 …”) 인벤토리 항목 이름 크기로 쓴다
	Label(WidgetTree, Style, Body, PanelAt + FVector2D(12, 10), FVector2D(PanelSize.X - 24, 18), Title, NameSize, ETextJustify::Center, TEXT("RemovalTitle"), true);
	const FText Sub = bDuplicate ? FText::FromString(TEXT("고른 유물을 하나 더 얻습니다"))
		: FText::Format(FText::FromString(TEXT("남은 수 {0}{1}")), FText::AsNumber(Remaining), FText::FromString(bCancellable ? TEXT(" · 그만두려면 Esc") : TEXT("")));
	Label(WidgetTree, Style, Body, PanelAt + FVector2D(12, 30), FVector2D(PanelSize.X - 24, 14), Sub, Small, ETextJustify::Center, TEXT("RemovalSub"));

	// 소지품 칸(인벤토리와 같은 32칸, 8열). 많으면 스크롤
	const TArray<UARLoadoutItemInstance*> Items = Rules.IsValid() ? Rules->GetRemovalCandidates() : TArray<UARLoadoutItemInstance*>();
	constexpr int32 Columns = 8;
	const float Step = SlotSize + 4.f;
	const int32 Rows = FMath::Max(1, FMath::DivideAndRoundUp(Items.Num(), Columns));
	auto* Scroll = WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(), TEXT("RemovalScroll"));
	ScrollStyle(Scroll, Style);
	Place(Body, Scroll, FVector2D(PanelAt.X + (PanelSize.X - Columns * Step) * .5f, PanelAt.Y + 50), FVector2D(Columns * Step + 10, Step * 3));
	auto* GridSize = WidgetTree->ConstructWidget<USizeBox>();
	GridSize->SetWidthOverride(Columns * Step); GridSize->SetHeightOverride(Rows * Step);
	Scroll->AddChild(GridSize);
	auto* Grid = Canvas(WidgetTree, TEXT("RemovalGrid"));
	GridSize->SetContent(Grid);
	const UARItemDefinition* SelectedDef = nullptr;
	for (int32 K = 0; K < Items.Num(); ++K)
	{
		UARLoadoutItemInstance* I = Items[K];
		const UARItemDefinition* D = I->GetItemDefinition();
		const bool bSel = Selected == I->GetInstanceId();
		if (bSel) SelectedDef = D;
		auto* B = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), FName(*(TEXT("RemovalPick_") + I->GetInstanceId().ToString(EGuidFormats::Digits))));
		if (Style)
		{
			FButtonStyle S; S.SetNormal(Style->Brush(bSel ? TEXT("slot.selected") : TEXT("slot.normal"), true));
			S.SetHovered(Style->Brush(TEXT("slot.selected"), true)); S.SetPressed(Style->Brush(TEXT("slot.selected"), true));
			S.SetNormalPadding(FMargin(0)); S.SetPressedPadding(FMargin(0)); B->SetStyle(S);
		}
		auto* IconCanvas = Canvas(WidgetTree);
		B->SetContent(IconCanvas);
		Picture(WidgetTree, IconCanvas, FVector2D((SlotSize - IconSize) * .5f, (SlotSize - IconSize) * .5f), FVector2D(IconSize, IconSize), D->Icon.LoadSynchronous());
		// 줄마다 그 줄의 칸 수로 가운데 정렬(마지막 줄이 덜 차도 가운데)
		const int32 Row = K / Columns, InRow = FMath::Min(Columns, Items.Num() - Row * Columns);
		const float RowLeft = (Columns - InRow) * Step * .5f;
		Place(Grid, B, FVector2D(RowLeft + (K % Columns) * Step, Row * Step), FVector2D(SlotSize, SlotSize));
		UARRunTooltip::Attach(B, Style, FText::FromString(D->DisplayName.ToString() + TEXT("\n") + ARRunDescription::WithoutTermIcons(D->ShortDescription.ToString(), Style)));
		auto* Pick = NewObject<UARRelicRemovalPick>(this);
		Pick->Screen = this; Pick->Id = I->GetInstanceId();
		B->OnClicked.AddDynamic(Pick, &UARRelicRemovalPick::Invoke);
		Picks.Add(Pick);
	}

	// 고른 유물 설명(인벤토리 설명창과 같은 tooltip 틀): 이름은 티어 색, 짧은 설명은 런 UI 문장 표기
	const FVector2D DetailAt(PanelAt.X + 14, PanelAt.Y + 54 + Step * 3), DetailSize(PanelSize.X - 28, 76);
	Frame(WidgetTree, Style, Body, DetailAt, DetailSize, TEXT("panel.tooltip"), TEXT("RemovalDetail"));
	if (SelectedDef)
	{
		auto* Name = Label(WidgetTree, Style, Body, DetailAt + FVector2D(8, 6), FVector2D(DetailSize.X - 16, 16), SelectedDef->DisplayName, NameSize, ETextJustify::Left, TEXT("RemovalName"));
		const int32 DT = UARRelicPresentationLibrary::GetRelicDisplayTier(SelectedDef);
		const UARRelicPresentationSettings* PS = UARRelicPresentationLibrary::GetSettings();
		if (PS && DT > 0) Name->SetColorAndOpacity(PS->TierColor(DT));
		auto* DetailScroll = WidgetTree->ConstructWidget<UScrollBox>();
		ScrollStyle(DetailScroll, Style);
		Place(Body, DetailScroll, DetailAt + FVector2D(8, 24), FVector2D(DetailSize.X - 12, DetailSize.Y - 28));
		auto* R = WidgetTree->ConstructWidget<UARRunRichText>();
		R->Configure(Style, SelectedDef->ShortDescription, Small, GetOwningPlayerPawn());
		R->SetAutoWrapText(true);
		DetailScroll->AddChild(R);
	}
	else Label(WidgetTree, Style, Body, DetailAt + FVector2D(8, 30), FVector2D(DetailSize.X - 16, 14),
		FText::FromString(Items.IsEmpty() ? TEXT("고를 유물이 없습니다") : TEXT("칸을 눌러 유물을 고르세요")), Small, ETextJustify::Center, TEXT("RemovalHint"));

	// 버튼(런 UI button 이미지)
	const float ButtonY = PanelAt.Y + PanelSize.Y - 30;
	const FText ConfirmText = FText::FromString(bDuplicate ? TEXT("이 유물 복제하기 · Enter") : TEXT("이 유물 없애기 · Enter"));
	if (bCancellable)
	{
		auto* Confirm = ButtonAt(FVector2D(PanelAt.X + 40, ButtonY), FVector2D(124, 20), ConfirmText, TEXT("RemovalConfirm"), Selected.IsValid());
		Confirm->OnClicked.AddDynamic(this, &UARRelicRemovalScreen::HandleConfirm);
		auto* Cancel = ButtonAt(FVector2D(PanelAt.X + PanelSize.X - 164, ButtonY), FVector2D(124, 20), FText::FromString(TEXT("그만두기 · Esc")), TEXT("RemovalCancel"), true);
		Cancel->OnClicked.AddDynamic(this, &UARRelicRemovalScreen::HandleCancel);
	}
	else
	{
		auto* Confirm = ButtonAt(FVector2D(PanelAt.X + (PanelSize.X - 140) * .5f, ButtonY), FVector2D(140, 20), ConfirmText, TEXT("RemovalConfirm"), Selected.IsValid());
		Confirm->OnClicked.AddDynamic(this, &UARRelicRemovalScreen::HandleConfirm);
	}
	// 버튼을 다시 만들면 눌렀던 버튼의 키보드 포커스가 사라진다. Esc · Enter가 계속 이 화면에 오도록 포커스를 되찾는다.
	if (IsInViewport()) SetKeyboardFocus();
}

void UARRelicRemovalScreen::HandleConfirm()
{
	if (Selected.IsValid() && Rules.IsValid()) Rules->ConfirmRemoval(Selected);
}

void UARRelicRemovalScreen::HandleCancel()
{
	if (Rules.IsValid()) Rules->CancelRemoval();
}

FReply UARRelicRemovalScreen::NativeOnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
	if (Event.GetKey() == EKeys::Escape && bCancellable) { HandleCancel(); return FReply::Handled(); }
	if ((Event.GetKey() == EKeys::Enter || Event.GetKey() == EKeys::SpaceBar) && Selected.IsValid()) { HandleConfirm(); return FReply::Handled(); }
	return FReply::Handled();
}

