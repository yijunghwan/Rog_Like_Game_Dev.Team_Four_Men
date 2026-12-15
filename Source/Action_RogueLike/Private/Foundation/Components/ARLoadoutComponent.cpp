#include "Foundation/Components/ARLoadoutComponent.h"

#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARActionComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARStaminaComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Blueprint/ARStatsBlueprintLibrary.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Core/ARLogChannels.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Interaction/ARItemPickupActors.h"
#include "Foundation/Interaction/ARWorldItemDropSubsystem.h"
#include "UObject/StrongObjectPtr.h"

#define LOCTEXT_NAMESPACE "ARLoadoutDisplay"

namespace
{
	FARProvidedStatDisplayData MakeProvidedStatDisplayData(const FARStatModifierSpec& Spec)
	{
		FARProvidedStatDisplayData Entry;
		Entry.StatType = Spec.StatType;
		Entry.Operation = Spec.Operation;
		Entry.Value = Spec.Value;
		if (const UEnum* StatEnum = StaticEnum<EARStatType>())
		{
			Entry.StatName = StatEnum->GetDisplayNameTextByValue(static_cast<int64>(Spec.StatType));
		}
		const FText Number = FText::AsNumber(Spec.Value);
		switch (Spec.Operation)
		{
		case EARStatModifierOperation::Flat:
			Entry.DisplayText = FText::Format(LOCTEXT("FlatStat", "{0}: {1}"), Entry.StatName, Number);
			break;
		case EARStatModifierOperation::AdditivePercent:
			Entry.DisplayText = FText::Format(LOCTEXT("AdditiveStat", "{0}: {1}% (비율 보정)"), Entry.StatName, Number);
			break;
		case EARStatModifierOperation::Multiplicative:
			Entry.DisplayText = FText::Format(LOCTEXT("MultiplicativeStat", "{0}: x{1}"), Entry.StatName, Number);
			break;
		case EARStatModifierOperation::IndependentDamageReduction:
			Entry.DisplayText = FText::Format(LOCTEXT("IndependentReductionStat", "{0}: {1}% (곱누적)"), Entry.StatName, Number);
			break;
		default:
			Entry.DisplayText = FText::Format(LOCTEXT("UnknownStat", "{0}: {1}"), Entry.StatName, Number);
			break;
		}
		return Entry;
	}
}

FARProvidedStatDisplayData UARLoadoutComponent::MakeProvidedStatDisplay(const FARStatModifierSpec& Spec) { return MakeProvidedStatDisplayData(Spec); }

UARLoadoutComponent::UARLoadoutComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
	DroppedItemPickupClass = AARLoadoutItemPickup::StaticClass();
}

void UARLoadoutComponent::BeginPlay()
{
	Super::BeginPlay();
	PlayerOwner = Cast<AARPlayerCharacter>(GetOwner());
	if (!PlayerOwner)
	{
		UE_LOG(LogARItems, Error, TEXT("LoadoutComponent requires AARPlayerCharacter owner."));
		return;
	}
	StatsComponent = PlayerOwner->GetStatsComponent();
	ActionComponent = PlayerOwner->GetActionComponent();
	ManaComponent = PlayerOwner->GetManaComponent();
	StaminaComponent = PlayerOwner->GetStaminaComponent();
	if (ActionComponent)
	{
		ActionComponent->OnActionEnded.AddDynamic(this, &UARLoadoutComponent::HandleActionEnded);
		ActionComponent->OnActionCancelled.AddDynamic(this, &UARLoadoutComponent::HandleActionCancelled);
	}
}

void UARLoadoutComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	bEndingPlay = true;
	const UARStatsComponent::FScopedNotifications Notifications(StatsComponent);
	TArray<UARLoadoutItemInstance*> Instances;
	if (EquippedWeapon) Instances.Add(EquippedWeapon);
	for (UARLoadoutItemInstance* Instance : ActiveRelics) Instances.Add(Instance);
	for (UARLoadoutItemInstance* Instance : PassiveRelics) Instances.Add(Instance);
	for (UARLoadoutItemInstance* Instance : Instances)
	{
		UnregisterAndReleaseInstance(Instance, EARItemRemovalReason::OwnerDestroyed);
	}
	// Keep the cancellation route alive until owned actions have been cancelled.
	if (ActionComponent)
	{
		ActionComponent->OnActionEnded.RemoveDynamic(this, &UARLoadoutComponent::HandleActionEnded);
		ActionComponent->OnActionCancelled.RemoveDynamic(this, &UARLoadoutComponent::HandleActionCancelled);
	}
	ActiveItemSkillExecutions.Reset();
	ActiveSkillGroups.Reset();
	EquippedWeapon = nullptr;
	ActiveRelics.Reset();
	PassiveRelics.Reset();
	PendingAcquisitions.Reset();
	PendingEvolutions.Reset();
	AcquiredDefinitions.Reset();
	RememberedCooldowns.Reset();
	Super::EndPlay(EndPlayReason);
}

FARLoadoutAcquisitionResult UARLoadoutComponent::BeginLoadoutAcquisition(const UARItemDefinition* Definition)
{
	FARLoadoutAcquisitionResult Result;
	if (!ValidateDefinition(Definition, Result.Status))
	{
		return Result;
	}
	if (!CheckRelicCapacity(Definition, Result.Status))
	{
		return Result;
	}
	Result.Token.Id = FGuid::NewGuid();
	FARPendingAcquisition Pending;
	Pending.Definition = Definition;
	Pending.Revision = LoadoutRevision;
	PendingAcquisitions.Add(Result.Token.Id, MoveTemp(Pending));
	Result.bWillReplaceWeapon = Definition->GetItemKind() == EARLoadoutItemKind::Weapon && EquippedWeapon != nullptr;
	Result.Status.Result = EARRequestResult::Success;
	return Result;
}

UARLoadoutItemInstance* UARLoadoutComponent::CommitLoadoutAcquisition(FARAcquisitionToken Token, FARRequestStatus& Status)
{
	const UARStatsComponent::FScopedNotifications Notifications(StatsComponent);
	float Recovery = 0.0f;
	auto* Instance = CommitLoadoutAcquisitionDeferred(Token, Status, Recovery);
	CompleteItemAcquisitionRecovery(Instance, Recovery);
	return Instance;
}

UARLoadoutItemInstance* UARLoadoutComponent::CommitLoadoutAcquisitionDeferred(FARAcquisitionToken Token,
	FARRequestStatus& Status, float& OutMaxHealthRecovery)
{
	// Stat observers must see the completed inventory/skill ownership transaction.
	const UARStatsComponent::FScopedNotifications Notifications(StatsComponent);
	OutMaxHealthRecovery = 0.0f;
	Status.Result = EARRequestResult::InvalidHandle;
	FARPendingAcquisition Pending;
	if (!PendingAcquisitions.RemoveAndCopyValue(Token.Id, Pending))
	{
		return nullptr;
	}
	const UARItemDefinition* Definition = Pending.Definition.Get();
	if (Pending.Revision != LoadoutRevision)
	{
		Status.Result = EARRequestResult::StaleRequest;
		return nullptr;
	}
	if (!ValidateDefinition(Definition, Status))
	{
		return nullptr;
	}
	if (!CheckRelicCapacity(Definition, Status))
	{
		return nullptr;
	}

	const float PreviousMaximum = StatsComponent->GetFinalStat(EARStatType::MaxHealth);
	TArray<FARStatModifierHandle> RecoveryModifiers;
	UARLoadoutItemInstance* NewInstance = CreateAndRegisterInstance(Definition, Status, RecoveryModifiers);
	if (!NewInstance)
	{
		return nullptr;
	}
	// Registration BP can change the player limit. Recheck before inventory ownership commits.
	if (!CheckRelicCapacity(Definition, Status))
	{
		TStrongObjectPtr<UARLoadoutItemInstance> RejectedInstance(NewInstance);
		UnregisterAndReleaseInstance(NewInstance, EARItemRemovalReason::Manual);  // 0.10.0.7: 획득 취소는 "버리기"가 아니다
		return nullptr;
	}
	if (Definition->GetItemKind() == EARLoadoutItemKind::Weapon)
	{
		if (EquippedWeapon)
		{
			UnregisterAndReleaseInstance(EquippedWeapon, EARItemRemovalReason::Replaced);
		}
		EquippedWeapon = NewInstance;
	}
	else if (Definition->GetItemKind() == EARLoadoutItemKind::ActiveRelic)
	{
		// 1.0.1.1.5: 하나뿐인 유물을 R 칸으로 옮겨 두었으면 새 유물은 비어 있는 E 칸으로 들어간다
		if (ActiveRelics.Num() == 1 && ActiveRelics[0] && LoneActiveRelicInSecondSlot.Get() == ActiveRelics[0]) ActiveRelics.Insert(NewInstance, 0);
		else ActiveRelics.Add(NewInstance);
		LoneActiveRelicInSecondSlot = nullptr;
	}
	else
	{
		PassiveRelics.Add(NewInstance);
	}
	OutMaxHealthRecovery = StatsComponent->GetItemAcquisitionHealthRecovery(PreviousMaximum, RecoveryModifiers);
	OnItemRegisteredNative.Broadcast(NewInstance);  // 0.10.0.7 1-C
	NotifyLoadoutChanged();
	Status.Result = EARRequestResult::Success;
	return NewInstance;
}

void UARLoadoutComponent::CompleteItemAcquisitionRecovery(const UARLoadoutItemInstance* Instance, float Amount)
{
	if (Amount > 0.0f && StatsComponent && IsValid(Instance) && FindItemInstance(Instance->GetInstanceId()) == Instance)
	{
		StatsComponent->QueueMaxHealthRecovery(Amount, Instance->MakeOwnedSource(FARSourceInfo()));
	}
}

bool UARLoadoutComponent::CancelLoadoutAcquisition(FARAcquisitionToken Token)
{
	return PendingAcquisitions.Remove(Token.Id) > 0;
}

bool UARLoadoutComponent::CancelWeaponEvolution(FAREvolutionToken Token)
{
	return PendingEvolutions.Remove(Token.Id) > 0;
}

void UARLoadoutComponent::CancelAllPendingRequests()
{
	PendingAcquisitions.Reset();
	PendingEvolutions.Reset();
}

bool UARLoadoutComponent::DiscardLoadoutItem(FGuid InstanceId, FARLoadoutDropRequest& DropRequest, FARRequestStatus& Status)
{
	const UARStatsComponent::FScopedNotifications Notifications(StatsComponent);
	Status.Result = EARRequestResult::InvalidHandle;
	DropRequest = FARLoadoutDropRequest();
	if (bRemovingOwnedRelic) { Status.Result = EARRequestResult::Blocked; return false; }
	if (EquippedWeapon && EquippedWeapon->GetInstanceId() == InstanceId)
	{
		Status.Result = EARRequestResult::Rejected;
		return false;
	}
	TArray<TObjectPtr<UARLoadoutItemInstance>>* SourceArray = nullptr;
	int32 ItemIndex = ActiveRelics.IndexOfByPredicate([InstanceId](const UARLoadoutItemInstance* Instance)
	{
		return Instance && Instance->GetInstanceId() == InstanceId;
	});
	if (ItemIndex != INDEX_NONE)
	{
		SourceArray = &ActiveRelics;
	}
	else
	{
		ItemIndex = PassiveRelics.IndexOfByPredicate([InstanceId](const UARLoadoutItemInstance* Instance)
		{
			return Instance && Instance->GetInstanceId() == InstanceId;
		});
		if (ItemIndex != INDEX_NONE) SourceArray = &PassiveRelics;
	}
	if (!SourceArray)
	{
		return false;
	}
	UARLoadoutItemInstance* Instance = (*SourceArray)[ItemIndex];
	DropRequest.Definition = Instance->GetItemDefinition();
	DropRequest.SuggestedLocation = GetOwner()->GetActorLocation() + GetOwner()->GetActorForwardVector() * DropForwardDistance;
	UARWorldItemDropSubsystem* DropSubsystem = GetWorld() ? GetWorld()->GetSubsystem<UARWorldItemDropSubsystem>() : nullptr;
	AARLoadoutItemPickup* SpawnedPickup = nullptr;
	if (!DropSubsystem || !DropSubsystem->TrySpawnLoadoutPickup(
		DropRequest.Definition, DropRequest.SuggestedLocation, DroppedItemPickupClass, GetOwner(), SpawnedPickup))
	{
		Status.Result = EARRequestResult::Rejected;
		return false;
	}
	DropRequest.SpawnedPickup = SpawnedPickup;
	DropRequest.SuggestedLocation = SpawnedPickup->GetActorLocation();
	SourceArray->RemoveAt(ItemIndex);
	UnregisterAndReleaseInstance(Instance, EARItemRemovalReason::Discarded);
	NotifyLoadoutChanged();
	Status.Result = EARRequestResult::Success;
	return true;
}

bool UARLoadoutComponent::DestroyOwnedRelic(FGuid InstanceId, EARLoadoutItemKind ExpectedKind, FARRequestStatus& Status)
{
	return DestroyOwnedRelicWithReason(InstanceId, ExpectedKind, EARItemRemovalReason::Discarded, Status);
}

UARLoadoutItemInstance* UARLoadoutComponent::GrantRelicIgnoringCapacity(const UARItemDefinition* Definition, FARRequestStatus& Status)
{
	Status.Result = EARRequestResult::InvalidDefinition;
	if (!Definition || (Definition->GetItemKind() != EARLoadoutItemKind::PassiveRelic && Definition->GetItemKind() != EARLoadoutItemKind::ActiveRelic)) return nullptr;
	TGuardValue<bool> CapacityGuard(bIgnorePassiveCapacity, true);
	const FARLoadoutAcquisitionResult Begin = BeginLoadoutAcquisition(Definition);
	if (!Begin.Status.IsSuccess()) { Status = Begin.Status; return nullptr; }
	return CommitLoadoutAcquisition(Begin.Token, Status);
}

bool UARLoadoutComponent::DestroyOwnedRelicWithReason(FGuid InstanceId, EARLoadoutItemKind ExpectedKind, EARItemRemovalReason Reason, FARRequestStatus& Status)
{
	Status.Result = EARRequestResult::InvalidHandle;
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed())
	{
		Status.Result = EARRequestResult::InvalidOwner;
		return false;
	}
	if (bRegisteringItem || bRemovingOwnedRelic)
	{
		Status.Result = EARRequestResult::Blocked;
		return false;
	}
	if (ExpectedKind != EARLoadoutItemKind::ActiveRelic && ExpectedKind != EARLoadoutItemKind::PassiveRelic)
	{
		Status.Result = EARRequestResult::Rejected;
		return false;
	}
	auto& Items = ExpectedKind == EARLoadoutItemKind::PassiveRelic ? PassiveRelics : ActiveRelics;
	const int32 Index = Items.IndexOfByPredicate([InstanceId](const UARLoadoutItemInstance* Item)
	{
		return IsValid(Item) && Item->GetInstanceId() == InstanceId;
	});
	if (Index == INDEX_NONE) return false;
	TGuardValue<bool> RemovalGuard(bRemovingOwnedRelic, true);
	const UARStatsComponent::FScopedNotifications Notifications(StatsComponent);
	TStrongObjectPtr<UARLoadoutItemInstance> Instance(Items[Index].Get());
	Items.RemoveAt(Index);
	UnregisterAndReleaseInstance(Instance.Get(), Reason);
	if (IsValid(PlayerOwner) && !PlayerOwner->IsActorBeingDestroyed()) NotifyLoadoutChanged();
	Status.Result = EARRequestResult::Success;
	return true;
}

FARRequestStatus UARLoadoutComponent::HandleSkillInput(FGameplayTag InputTag, FARSkillGroupHandle& GroupHandle)
{
	FARRequestStatus Status;
	GroupHandle = FARSkillGroupHandle();
	if (!InputTag.IsValid())
	{
		Status.Result = EARRequestResult::Blocked;
		return Status;
	}
	TArray<FARRegisteredSkillRecord*> Candidates;
	for (FARRegisteredSkillRecord& Skill : RegisteredSkills)
	{
		if (Skill.Definition.InputMode == EARSkillInputMode::DirectTag
			&& Skill.Definition.InputTag == InputTag && Skill.Instance && Skill.Instance->IsRegistered())
		{
			Candidates.Add(&Skill);
		}
	}
	return ExecuteSkillCandidates(Candidates, GroupHandle);
}

FARRequestStatus UARLoadoutComponent::HandleActiveRelicSlotInput(int32 ActiveRelicSlot, int32 SkillIndex, FARSkillGroupHandle& GroupHandle)
{
	FARRequestStatus Status;
	GroupHandle = FARSkillGroupHandle();
	// 1.0.1.1.5: 칸 번호는 배열 위치가 아니라 GetActiveRelicInSlot으로 찾는다(자리 바꾸기)
	UARLoadoutItemInstance* EquippedRelic = SkillIndex > 0 ? GetActiveRelicInSlot(ActiveRelicSlot) : nullptr;
	if (!EquippedRelic)
	{
		Status.Result = EARRequestResult::InvalidHandle;
		return Status;
	}
	TArray<FARRegisteredSkillRecord*> Candidates;
	for (FARRegisteredSkillRecord& Skill : RegisteredSkills)
	{
		if (Skill.Instance == EquippedRelic && Skill.Instance && Skill.Instance->IsRegistered()
			&& Skill.Definition.InputMode == EARSkillInputMode::ActiveRelicSlot
			&& Skill.Definition.SlotSkillIndex == SkillIndex)
		{
			Candidates.Add(&Skill);
		}
	}
	return ExecuteSkillCandidates(Candidates, GroupHandle);
}

int32 UARLoadoutComponent::ReleaseSkillInput(FARSkillGroupHandle GroupHandle)
{
	return NotifySkillInputEnded(GroupHandle, PlayerOwner && PlayerOwner->IsGameplayInputBlocked());
}

int32 UARLoadoutComponent::CancelSkillInput(FARSkillGroupHandle GroupHandle)
{
	return NotifySkillInputEnded(GroupHandle, true);
}

int32 UARLoadoutComponent::NotifySkillInputEnded(FARSkillGroupHandle GroupHandle, bool bCancelled)
{
	if (bEndingPlay || bDispatchingSkillExecution || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed()
		|| !ActionComponent || !GroupHandle.IsValid()) return 0;
	FARActiveSkillGroupRecord* Group = ActiveSkillGroups.Find(GroupHandle.Id);
	if (!Group || Group->bInputEnded) return 0;
	Group->bInputEnded = true; // Consume before BP callbacks; recursive/duplicate input signals cannot dispatch twice.
	const TArray<FARActionHandle> Handles = Group->ActionHandles;
	TGuardValue<bool> DispatchGuard(bDispatchingSkillExecution, true);
	int32 NotifiedCount = 0;
	for (const FARActionHandle& Handle : Handles)
	{
		const FARActiveItemSkillExecution* Found = ActiveItemSkillExecutions.Find(Handle);
		if (!Found) continue;
		const FARActiveItemSkillExecution Execution = *Found;
		UARLoadoutItemInstance* Instance = Execution.Instance.Get();
		if (!IsValid(Instance) || !Instance->IsRegistered() || !ActionComponent->IsActionActive(Handle)) continue;
		++NotifiedCount;
		if (bCancelled)
		{
			Instance->NativeItemSkillInputCancelled(Execution.SkillId, Handle);
			Instance->ReceiveItemSkillInputCancelled(Execution.SkillId, Handle);
			// Content may already have ended/cancelled this execution or removed its item.
			if (ActionComponent->IsActionActive(Handle)) ActionComponent->CancelAction(Handle, EARActionCancelReason::Manual);
		}
		else
		{
			Instance->NativeItemSkillInputReleased(Execution.SkillId, Handle);
			Instance->ReceiveItemSkillInputReleased(Execution.SkillId, Handle);
		}
	}
	return NotifiedCount;
}

FARRequestStatus UARLoadoutComponent::ExecuteSkillCandidates(TArray<FARRegisteredSkillRecord*>& Candidates, FARSkillGroupHandle& GroupHandle)
{
	FARRequestStatus Status;
	GroupHandle = FARSkillGroupHandle();
	if (bEndingPlay || bDispatchingSkillExecution || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed() || PlayerOwner->IsGameplayInputBlocked()
		|| !ActionComponent || ActionComponent->IsOtherSkillActionBlocked())
	{
		Status.Result = EARRequestResult::Blocked;
		return Status;
	}
	TGuardValue<bool> DispatchGuard(bDispatchingSkillExecution, true);
	const TStrongObjectPtr<UARLoadoutComponent> TransactionOwner(this);
	// Copy records and pin instances before any reflected callback can remove skills or collect objects.
	TArray<FARRegisteredSkillRecord> StableCandidates;
	TArray<TStrongObjectPtr<UARLoadoutItemInstance>> PinnedInstances;
	for (const FARRegisteredSkillRecord* Candidate : Candidates)
	{
		StableCandidates.Add(*Candidate);
		PinnedInstances.Emplace(Candidate->Instance.Get());
	}
	StableCandidates.Sort([](const FARRegisteredSkillRecord& A, const FARRegisteredSkillRecord& B)
	{
		return A.Definition.InputPriority < B.Definition.InputPriority;
	});
	if (StableCandidates.IsEmpty())
	{
		Status.Result = EARRequestResult::InvalidDefinition;
		return Status;
	}

	FARSkillGroupHandle PendingGroup;
	PendingGroup.Id = FGuid::NewGuid();
	float ReservedMana = 0.0f;
	float ReservedStamina = 0.0f;
	TArray<FARRegisteredSkillRecord> Accepted;
	TMap<FGuid, float> CalculatedCooldowns;
	int32 Start = 0;
	while (Start < StableCandidates.Num())
	{
		const int32 Priority = StableCandidates[Start].Definition.InputPriority;
		int32 End = Start;
		while (End < StableCandidates.Num() && StableCandidates[End].Definition.InputPriority == Priority) ++End;
		bool bGroupValid = true;
		float GroupMana = 0.0f;
		float GroupStamina = 0.0f;
		for (int32 Index = Start; Index < End; ++Index)
		{
			const FARRegisteredSkillRecord* Skill = &StableCandidates[Index];
			if (GetNow(Skill->Definition.CooldownTimeGroup) < Skill->CooldownEndsAt)
			{
				Status.Result = EARRequestResult::Cooldown;
				bGroupValid = false;
				break;
			}
			FGameplayTag FailureTag;
			bool bRuleBlock = false;  // 0.10.0.7 S04: 충전·사용 횟수
			if (IsValid(Skill->Instance) && Skill->Instance->IsRegistered()) OnCanExecuteSkillNative.Broadcast(Skill->Instance.Get(), Skill->Definition, bRuleBlock);
			if (bRuleBlock)
			{
				Status.Result = EARRequestResult::Cooldown;
				bGroupValid = false;
				break;
			}
			if (!IsValid(Skill->Instance) || !Skill->Instance->IsRegistered() || !Skill->Instance->CanExecuteItemSkill(Skill->Definition.SkillId, FailureTag))
			{
				Status.Result = EARRequestResult::Rejected;
				bGroupValid = false;
				break;
			}
			FARActionRequest ActionRequest = Skill->Definition.ActionRequest;
			ActionRequest.SkillGroupHandle = PendingGroup;
			if (!ActionComponent->CanStartAction(ActionRequest).IsSuccess())
			{
				Status.Result = EARRequestResult::Blocked;
				bGroupValid = false;
				break;
			}
			// 유물 재설계 v6 훅(2026-11-29, 사용자 허락): 훅이 없으면 DA 비용 그대로
			FARResourceCost Cost = Skill->Definition.ResourceCost;
			OnModifySkillCost.Broadcast(Skill->Instance.Get(), Skill->Definition.SkillId, Cost);
			GroupMana += FMath::Max(0.0f, Cost.Mana);
			bool bCooldownValid = false;
			const float Cooldown = UARStatsBlueprintLibrary::CalculateSkillCooldown(PlayerOwner,
				Skill->Definition.BaseCooldown, Skill->Definition.MinimumCooldown, bCooldownValid,
				Skill->Definition.bScaleWithAttackSpeed, Skill->Definition.bApplyCooldownReduction);
			if (!bCooldownValid)
			{
				Status.Result = EARRequestResult::InvalidDefinition;
				bGroupValid = false;
				break;
			}
			CalculatedCooldowns.Add(Skill->Handle.Id, Cooldown);
			GroupStamina += FMath::Max(0.0f, Cost.Stamina);
		}
		if (bGroupValid && (!ManaComponent || ManaComponent->GetCurrent() + KINDA_SMALL_NUMBER < ReservedMana + GroupMana))
		{
			Status.Result = EARRequestResult::NotEnoughResource;
			bGroupValid = false;
		}
		if (bGroupValid && (!StaminaComponent || StaminaComponent->GetCurrent() + KINDA_SMALL_NUMBER < ReservedStamina + GroupStamina))
		{
			Status.Result = EARRequestResult::NotEnoughResource;
			bGroupValid = false;
		}
		if (!bGroupValid)
		{
			break;
		}
		ReservedMana += GroupMana;
		ReservedStamina += GroupStamina;
		for (int32 Index = Start; Index < End; ++Index) Accepted.Add(StableCandidates[Index]);
		Start = End;
	}
	if (Accepted.IsEmpty())
	{
		if (Status.Result == EARRequestResult::Rejected) Status.Result = EARRequestResult::Blocked;
		return Status;
	}

	FARSourceInfo CostSource;
	CostSource.Category = EARModifierSourceCategory::Other;
	CostSource.SourceId = TEXT("SkillGroup");
	bool bManaPaid = false;
	bool bStaminaPaid = false;
	TArray<FARActionHandle> StartedHandles;
	StartedHandles.Reserve(Accepted.Num());
	const auto CandidatesStillRegistered = [&]()
	{
		if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed()
			|| PlayerOwner->IsGameplayInputBlocked() || !IsValid(ActionComponent)) return false;
		for (const FARRegisteredSkillRecord& Candidate : Accepted)
		{
			const FARRegisteredSkillRecord* Current = FindSkill(Candidate.Handle);
			if (!Current || Current->Instance != Candidate.Instance || !IsValid(Candidate.Instance)
				|| !Candidate.Instance->IsRegistered()) return false;
		}
		for (const FARActionHandle& Handle : StartedHandles)
		{
			if (!ActionComponent->IsActionActive(Handle)) return false;
		}
		return true;
	};
	const auto Rollback = [&]()
	{
		if (IsValid(ActionComponent))
		{
			for (const FARActionHandle& Handle : StartedHandles)
				ActionComponent->CancelAction(Handle, EARActionCancelReason::Manual);
		}
		// Never dispatch restore callbacks into a destroyed/ending player.
		if (!bEndingPlay && IsValid(PlayerOwner) && !PlayerOwner->IsActorBeingDestroyed())
		{
			if (bManaPaid && IsValid(ManaComponent)) ManaComponent->Restore(ReservedMana, CostSource);
			if (!bEndingPlay && IsValid(PlayerOwner) && !PlayerOwner->IsActorBeingDestroyed()
				&& bStaminaPaid && IsValid(StaminaComponent)) StaminaComponent->Restore(ReservedStamina, CostSource);
		}
		GroupHandle = FARSkillGroupHandle();
	};
	if (!CandidatesStillRegistered())
	{
		Status.Result = EARRequestResult::Rejected;
		return Status;
	}
	float NewValue = 0.0f;
	if (ReservedMana > 0.0f)
	{
		bManaPaid = ManaComponent->TryConsume(ReservedMana, CostSource, NewValue);
		if (!bManaPaid)
		{
			Status.Result = EARRequestResult::NotEnoughResource;
			return Status;
		}
	}
	if (!CandidatesStillRegistered())
	{
		Rollback(); Status.Result = EARRequestResult::Rejected; return Status;
	}
	if (ReservedStamina > 0.0f)
	{
		bStaminaPaid = StaminaComponent->TryConsume(ReservedStamina, CostSource, NewValue);
		if (!bStaminaPaid)
		{
			Rollback(); Status.Result = EARRequestResult::NotEnoughResource; return Status;
		}
	}
	if (!CandidatesStillRegistered())
	{
		Rollback(); Status.Result = EARRequestResult::Rejected; return Status;
	}
	GroupHandle = PendingGroup;
	for (const FARRegisteredSkillRecord& Skill : Accepted)
	{
		FARActionRequest ActionRequest = Skill.Definition.ActionRequest;
		ActionRequest.SkillGroupHandle = GroupHandle;
		ActionRequest.OwningItemInstanceId = Skill.Instance->GetInstanceId();
		FARRequestStatus ActionStatus;
		const FARActionHandle ActionHandle = ActionComponent->TryStartAction(ActionRequest, ActionStatus);
		if (ActionHandle.IsValid()) StartedHandles.Add(ActionHandle);
		if (!ActionHandle.IsValid() || !CandidatesStillRegistered())
		{
			Rollback(); Status.Result = EARRequestResult::Rejected; return Status;
		}
	}

	FARActiveSkillGroupRecord& Group = ActiveSkillGroups.Add(GroupHandle.Id);
	Group.ActionHandles = StartedHandles;
	TArray<FARActiveItemSkillExecution> ExecutionsToDispatch;
	ExecutionsToDispatch.Reserve(Accepted.Num());
	for (int32 Index = 0; Index < Accepted.Num(); ++Index)
	{
		FARRegisteredSkillRecord* Skill = FindSkill(Accepted[Index].Handle);
		check(Skill); // All callbacks completed and registration was revalidated before commit.
		Skill->CooldownTotal = CalculatedCooldowns.FindChecked(Skill->Handle.Id);
		Skill->CooldownEndsAt = GetNow(Skill->Definition.CooldownTimeGroup) + Skill->CooldownTotal;
		RememberAndShareCooldown(*Skill);
		FARActiveItemSkillExecution& Execution = ExecutionsToDispatch.AddDefaulted_GetRef();
		Execution.Instance = Skill->Instance;
		Execution.SkillId = Skill->Definition.SkillId;
	}
	// 0.10.0.7 S04: 비용·쿨타임이 확정된 사용(충전 차감·사용 횟수)
	for (const FARRegisteredSkillRecord& Skill : Accepted)
		if (IsValid(Skill.Instance)) OnSkillCommittedNative.Broadcast(Skill.Instance.Get(), Skill.Definition);
	// Commit is complete: rejected requests never cancel the previous execution.
	// Capture/update all skill records first; cancellation can remove items/skills.
	ActionComponent->CancelActionsOnOtherSkillStart(GroupHandle);
	// Blueprint callbacks may remove items/skills or cancel other actions. Do not retain array pointers across them.
	for (int32 Index = 0; Index < ExecutionsToDispatch.Num(); ++Index)
	{
		const FARActiveItemSkillExecution Execution = ExecutionsToDispatch[Index];
		UARLoadoutItemInstance* Instance = Execution.Instance.Get();
		const FARActionHandle Handle = StartedHandles[Index];
		if (Instance && Instance->IsRegistered() && ActionComponent->IsActionActive(Handle))
		{
			// Register before dispatch so cancellation inside ExecuteItemSkill is delivered too.
			ActiveItemSkillExecutions.Add(Handle, Execution);
			Instance->NativeExecuteItemSkill(Execution.SkillId, Handle);
			Instance->ExecuteItemSkill(Execution.SkillId, Handle);
		}
	}
	OnRegisteredSkillsChanged.Broadcast();
	Status.Result = EARRequestResult::Success;
	return Status;
}

TArray<FARRegisteredSkillUIData> UARLoadoutComponent::GetRegisteredSkillUIData() const
{
	PruneRememberedCooldowns();
	TArray<FARRegisteredSkillUIData> Result;
	for (const FARRegisteredSkillRecord& Skill : RegisteredSkills)
	{
		if (!Skill.Definition.bShowOnHUD || !Skill.Instance) continue;
		FARRegisteredSkillUIData& UI = Result.AddDefaulted_GetRef();
		UI.RegisteredHandle = Skill.Handle;
		UI.ItemInstanceId = Skill.Instance->GetInstanceId();
		UI.SkillId = Skill.Definition.SkillId;
		UI.InputMode = Skill.Definition.InputMode;
		UI.InputTag = Skill.Definition.InputMode == EARSkillInputMode::DirectTag ? Skill.Definition.InputTag : FGameplayTag();
		if (Skill.Definition.InputMode == EARSkillInputMode::ActiveRelicSlot)
		{
			UI.ActiveRelicSlot = GetActiveRelicSlotOf(Skill.Instance);  // 1.0.1.1.5: 자리 바꾸기를 따라간다
			UI.SlotSkillIndex = Skill.Definition.SlotSkillIndex;
		}
		UI.DisplayName = Skill.Definition.SkillDisplayName;
		UI.Description = Skill.Definition.SkillDescription;
		UI.Icon = Skill.Definition.SkillIcon;
		UI.SourceDefinition = Skill.Instance->GetItemDefinition();
		UI.HUDSortOrder = Skill.Definition.HUDSortOrder;
		UI.ResourceCost = Skill.Definition.ResourceCost;
		UI.CooldownTotal = Skill.CooldownTotal;
		UI.CooldownRemaining = FMath::Max(0.0f, static_cast<float>(Skill.CooldownEndsAt - GetNow(Skill.Definition.CooldownTimeGroup)));
		UI.bReady = UI.CooldownRemaining <= 0.0f;
	}
	Result.Sort([](const FARRegisteredSkillUIData& A, const FARRegisteredSkillUIData& B)
	{
		if (A.HUDSortOrder != B.HUDSortOrder)
		{
			return A.HUDSortOrder < B.HUDSortOrder;
		}
		return A.SkillId.LexicalLess(B.SkillId);
	});
	return Result;
}

bool UARLoadoutComponent::GetSkillCooldownState(FARRegisteredSkillHandle Handle, bool& bReady, float& Remaining, float& Total, float& Ratio) const
{
	PruneRememberedCooldowns();
	const FARRegisteredSkillRecord* Skill = FindSkill(Handle);
	if (!Skill)
	{
		bReady = false; Remaining = 0.0f; Total = 0.0f; Ratio = 0.0f;
		return false;
	}
	Total = Skill->CooldownTotal;
	Remaining = FMath::Max(0.0f, static_cast<float>(Skill->CooldownEndsAt - GetNow(Skill->Definition.CooldownTimeGroup)));
	bReady = Remaining <= 0.0f;
	Ratio = Total > 0.0f ? Remaining / Total : 0.0f;
	return true;
}

bool UARLoadoutComponent::ResetSkillCooldown(FARRegisteredSkillHandle Handle)
{
	if (FARRegisteredSkillRecord* Skill = FindSkill(Handle))
	{
		Skill->CooldownEndsAt = 0.0;
		Skill->CooldownTotal = 0.0f;
		RememberAndShareCooldown(*Skill);
		OnRegisteredSkillsChanged.Broadcast();
		return true;
	}
	return false;
}

bool UARLoadoutComponent::ModifySkillCooldown(FARRegisteredSkillHandle Handle, float DeltaSeconds, float& NewRemaining)
{
	NewRemaining = 0.0f;
	FARRegisteredSkillRecord* Skill = FindSkill(Handle);
	if (!Skill || !FMath::IsFinite(DeltaSeconds)) return false;
	const double Now = GetNow(Skill->Definition.CooldownTimeGroup);
	Skill->CooldownEndsAt = FMath::Max(Now, Skill->CooldownEndsAt + DeltaSeconds);
	NewRemaining = static_cast<float>(Skill->CooldownEndsAt - Now);
	RememberAndShareCooldown(*Skill);
	OnRegisteredSkillsChanged.Broadcast();
	return true;
}

bool UARLoadoutComponent::SetItemSkillCooldown(const UARLoadoutItemInstance* Instance, FName SkillId, float CooldownSeconds)
{
	if (bEndingPlay || !IsValid(Instance) || !Instance->IsRegistered() || !IsValid(PlayerOwner)
		|| PlayerOwner->IsActorBeingDestroyed() || Instance->GetItemOwner() != PlayerOwner || SkillId.IsNone()
		|| !FMath::IsFinite(CooldownSeconds) || CooldownSeconds < 0.0f) return false;
	FARRegisteredSkillRecord* Skill = RegisteredSkills.FindByPredicate([Instance, SkillId](const FARRegisteredSkillRecord& Candidate)
	{
		return Candidate.Instance == Instance && Candidate.Definition.SkillId == SkillId;
	});
	if (!Skill) return false;
	const double EndsAt = GetNow(Skill->Definition.CooldownTimeGroup) + CooldownSeconds;
	if (!FMath::IsFinite(EndsAt)) return false;
	Skill->CooldownTotal = CooldownSeconds;
	Skill->CooldownEndsAt = EndsAt;
	RememberAndShareCooldown(*Skill);
	OnRegisteredSkillsChanged.Broadcast();
	return true;
}

bool UARLoadoutComponent::ModifyItemSkillCooldown(const UARLoadoutItemInstance* Instance, FName SkillId, float DeltaSeconds, float& NewRemaining)
{
	NewRemaining = 0.0f;
	if (bEndingPlay || !IsValid(Instance) || !Instance->IsRegistered() || !IsValid(PlayerOwner)
		|| PlayerOwner->IsActorBeingDestroyed() || Instance->GetItemOwner() != PlayerOwner || SkillId.IsNone()
		|| !FMath::IsFinite(DeltaSeconds)) return false;
	FARRegisteredSkillRecord* Skill = RegisteredSkills.FindByPredicate([Instance, SkillId](const FARRegisteredSkillRecord& Candidate)
	{
		return Candidate.Instance == Instance && Candidate.Definition.SkillId == SkillId;
	});
	if (!Skill) return false;
	const double Now = GetNow(Skill->Definition.CooldownTimeGroup);
	if (Skill->CooldownEndsAt <= Now) return true;
	Skill->CooldownEndsAt = FMath::Max(Now, Skill->CooldownEndsAt + DeltaSeconds);
	NewRemaining = static_cast<float>(Skill->CooldownEndsAt - Now);
	RememberAndShareCooldown(*Skill);
	OnRegisteredSkillsChanged.Broadcast();
	return true;
}

bool UARLoadoutComponent::HasAcquiredItemDefinition(const UARItemDefinition* Definition) const
{
	return !bEndingPlay && IsValid(Definition) && AcquiredDefinitions.Contains(FSoftObjectPath(Definition));
}

bool UARLoadoutComponent::RecordFirstItemAcquisition(const UARItemDefinition* Definition)
{
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed() || !IsValid(Definition)) return false;
	const FSoftObjectPath Key(Definition);
	if (AcquiredDefinitions.Contains(Key)) return false;
	AcquiredDefinitions.Add(Key);
	return true;
}

void UARLoadoutComponent::PruneRememberedCooldowns() const
{
	if (bEndingPlay) return;
	for (auto It = RememberedCooldowns.CreateIterator(); It; ++It)
		if (It.Value().EndsAt <= GetNow(It.Value().TimeGroup)) It.RemoveCurrent();
}

void UARLoadoutComponent::RememberAndShareCooldown(const FARRegisteredSkillRecord& Skill)
{
	if (bEndingPlay || !IsValid(Skill.Instance) || !IsValid(Skill.Instance->GetItemDefinition())) return;
	PruneRememberedCooldowns();
	const FARRememberedSkillKey Key{ FSoftObjectPath(Skill.Instance->GetItemDefinition()), Skill.Definition.SkillId };
	const FARRememberedSkillCooldown Value{ Skill.CooldownEndsAt, Skill.CooldownTotal, Skill.Definition.CooldownTimeGroup };
	if (Value.EndsAt > GetNow(Value.TimeGroup)) RememberedCooldowns.Add(Key, Value);
	else RememberedCooldowns.Remove(Key);
	for (FARRegisteredSkillRecord& Other : RegisteredSkills)
	{
		if (Other.Instance && FSoftObjectPath(Other.Instance->GetItemDefinition()) == Key.Definition && Other.Definition.SkillId == Key.SkillId)
		{
			Other.CooldownTotal = Value.Total;
			Other.CooldownEndsAt = GetNow(Other.Definition.CooldownTimeGroup) + FMath::Max(0.0, Value.EndsAt - GetNow(Value.TimeGroup));
		}
	}
}

bool UARLoadoutComponent::GetRememberedItemSkillCooldown(const UARItemDefinition* Definition, FName SkillId,
	bool& bReady, float& Remaining, float& Total) const
{
	bReady = false; Remaining = 0.0f; Total = 0.0f;
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed() || !IsValid(Definition)
		|| SkillId.IsNone() || !Definition->SkillDefinitions.ContainsByPredicate(
			[SkillId](const FARSkillDefinition& Skill) { return Skill.SkillId == SkillId; })) return false;
	PruneRememberedCooldowns();
	const FARRememberedSkillKey Key{ FSoftObjectPath(Definition), SkillId };
	if (const FARRememberedSkillCooldown* Saved = RememberedCooldowns.Find(Key))
	{
		Remaining = FMath::Max(0.0f, static_cast<float>(Saved->EndsAt - GetNow(Saved->TimeGroup)));
		Total = Saved->Total;
	}
	bReady = Remaining <= 0.0f;
	return true;
}

bool UARLoadoutComponent::ClearItemAcquisitionAndCooldownRecords(int32& ClearedDefinitions, int32& ClearedCooldowns)
{
	ClearedDefinitions = 0; ClearedCooldowns = 0;
	if (bEndingPlay || bRegisteringItem || bDispatchingSkillExecution || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed()) return false;
	PruneRememberedCooldowns();
	ClearedDefinitions = AcquiredDefinitions.Num();
	ClearedCooldowns = RememberedCooldowns.Num();
	AcquiredDefinitions.Reset();
	RememberedCooldowns.Reset();
	return true;
}

TArray<FARLoadoutItemSnapshot> UARLoadoutComponent::GetLoadoutInventory() const
{
	TArray<FARLoadoutItemSnapshot> Result;
	if (EquippedWeapon) Result.Add(MakeSnapshot(EquippedWeapon));
	for (const UARLoadoutItemInstance* Item : ActiveRelics) Result.Add(MakeSnapshot(Item));
	for (const UARLoadoutItemInstance* Item : PassiveRelics) Result.Add(MakeSnapshot(Item));
	return Result;
}

bool UARLoadoutComponent::GetLoadoutItemDisplayData(FGuid InstanceId, FARLoadoutItemDisplayData& DisplayData) const
{
	const UARLoadoutItemInstance* Instance = FindItemInstance(InstanceId);
	const UARItemDefinition* Definition = Instance ? Instance->GetItemDefinition() : nullptr;
	if (!Instance || !GetLoadoutDefinitionDisplayData(Definition, DisplayData))
	{
		DisplayData = FARLoadoutItemDisplayData();
		return false;
	}

	DisplayData.InstanceId = Instance->GetInstanceId();
	DisplayData.UIStates = Instance->GetItemUIStates();
	return true;
}

bool UARLoadoutComponent::GetLoadoutDefinitionDisplayData(const UARItemDefinition* Definition, FARLoadoutItemDisplayData& DisplayData) const
{
	DisplayData = FARLoadoutItemDisplayData();
	if (!Definition)
	{
		return false;
	}
	DisplayData.Definition = Definition;
	DisplayData.ItemId = Definition->ItemId;
	DisplayData.ItemTypeTag = Definition->ItemTypeTag;
	DisplayData.AdditionalTags = Definition->AdditionalTags;
	DisplayData.Kind = Definition->GetItemKind();
	DisplayData.DisplayName = Definition->DisplayName;
	DisplayData.ShortDescription = Definition->ShortDescription;
	DisplayData.DetailedDescription = Definition->DetailedDescription;
	DisplayData.PassiveDescription = Definition->PassiveDescription;
	DisplayData.Icon = Definition->Icon;
	DisplayData.Skills = Definition->SkillDefinitions;
	DisplayData.ProvidedStats.Reserve(Definition->DefaultStatModifiers.Num());
	for (const FARStatModifierSpec& Spec : Definition->DefaultStatModifiers)
	{
		DisplayData.ProvidedStats.Add(MakeProvidedStatDisplayData(Spec));
	}
	return true;
}

FARWeaponEvolutionResult UARLoadoutComponent::GetWeaponEvolutionPreview() const
{
	FARWeaponEvolutionResult Result;
	const UARItemDefinition* Weapon = EquippedWeapon ? EquippedWeapon->GetItemDefinition() : nullptr;
	if (!Weapon || Weapon->EvolutionGroupId.IsNone() || Weapon->NextEvolutionCandidates.IsEmpty())
	{
		Result.Status.Result = EARRequestResult::InvalidDefinition;
		return Result;
	}

	TSet<FSoftObjectPath> UniquePaths;
	for (const TSoftObjectPtr<UARItemDefinition>& CandidateReference : Weapon->NextEvolutionCandidates)
	{
		UARItemDefinition* Candidate = CandidateReference.LoadSynchronous();
		FARRequestStatus CandidateStatus;
		if (!ValidateEvolutionCandidate(Weapon, Candidate, CandidateStatus))
		{
			UE_LOG(LogARItems, Warning,
				TEXT("Ignoring invalid evolution candidate '%s' for weapon '%s'. Candidates must use the same group and the next stage."),
				*GetNameSafe(Candidate), *GetNameSafe(Weapon));
			continue;
		}
		const FSoftObjectPath CandidatePath(Candidate);
		if (!UniquePaths.Contains(CandidatePath))
		{
			UniquePaths.Add(CandidatePath);
			Result.Candidates.Add(Candidate);
		}
	}
	if (Result.Candidates.IsEmpty())
	{
		Result.Status.Result = EARRequestResult::InvalidDefinition;
		return Result;
	}
	Result.bRequiresSelection = Result.Candidates.Num() > 1;
	Result.Status.Result = EARRequestResult::Success;
	return Result;
}

FARWeaponEvolutionResult UARLoadoutComponent::RequestWeaponEvolution()
{
	FARWeaponEvolutionResult Result = GetWeaponEvolutionPreview();
	if (!Result.Status.IsSuccess()) return Result;
	Result.Token.Id = FGuid::NewGuid();
	FARPendingEvolution Pending;
	Pending.Revision = LoadoutRevision;
	Pending.WeaponInstanceId = EquippedWeapon->GetInstanceId();
	for (const TSoftObjectPtr<UARItemDefinition>& Candidate : Result.Candidates)
	{
		Pending.CandidatePaths.Add(Candidate.ToSoftObjectPath());
	}
	PendingEvolutions.Add(Result.Token.Id, MoveTemp(Pending));

	if (Result.Candidates.Num() == 1)
	{
		FARRequestStatus CommitStatus;
		UARItemDefinition* Candidate = Result.Candidates[0].LoadSynchronous();
		Result.EvolvedInstance = CommitWeaponEvolution(Result.Token, Candidate, CommitStatus);
		Result.Token = FAREvolutionToken();
		Result.Status = CommitStatus;
		return Result;
	}

	Result.bRequiresSelection = true;
	Result.Status.Result = EARRequestResult::Success;
	return Result;
}

UARLoadoutItemInstance* UARLoadoutComponent::CommitWeaponEvolution(FAREvolutionToken Token, const UARItemDefinition* Candidate, FARRequestStatus& Status)
{
	const UARStatsComponent::FScopedNotifications Notifications(StatsComponent);
	Status.Result = EARRequestResult::InvalidHandle;
	FARPendingEvolution Pending;
	if (!PendingEvolutions.RemoveAndCopyValue(Token.Id, Pending)) return nullptr;
	if (Pending.Revision != LoadoutRevision || !EquippedWeapon || EquippedWeapon->GetInstanceId() != Pending.WeaponInstanceId)
	{
		Status.Result = EARRequestResult::StaleRequest;
		return nullptr;
	}
	if (!Candidate || !Pending.CandidatePaths.Contains(FSoftObjectPath(Candidate)))
	{
		Status.Result = EARRequestResult::InvalidDefinition;
		return nullptr;
	}
	const UARItemDefinition* Current = EquippedWeapon->GetItemDefinition();
	if (!ValidateEvolutionCandidate(Current, Candidate, Status))
	{
		return nullptr;
	}
	const float PreviousMaximum = StatsComponent->GetFinalStat(EARStatType::MaxHealth);
	TArray<FARStatModifierHandle> RecoveryModifiers;
	UARLoadoutItemInstance* NewInstance = CreateAndRegisterInstance(Candidate, Status, RecoveryModifiers);
	if (!NewInstance) return nullptr;
	UnregisterAndReleaseInstance(EquippedWeapon, EARItemRemovalReason::Evolved);
	EquippedWeapon = NewInstance;
	const float Recovery = StatsComponent->GetItemAcquisitionHealthRecovery(PreviousMaximum, RecoveryModifiers);
	NotifyLoadoutChanged();
	CompleteItemAcquisitionRecovery(NewInstance, Recovery);
	Status.Result = EARRequestResult::Success;
	return NewInstance;
}

bool UARLoadoutComponent::ValidateDefinition(const UARItemDefinition* Definition, FARRequestStatus& Status) const
{
	if (bRegisteringItem || bRemovingOwnedRelic)
	{
		Status.Result = EARRequestResult::Blocked;
		return false;
	}
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed())
	{
		Status.Result = EARRequestResult::InvalidOwner;
		return false;
	}
	if (!Definition || Definition->ItemId <= 0 || !Definition->RuntimeBehaviorClass)
	{
		Status.Result = !PlayerOwner ? EARRequestResult::InvalidOwner : EARRequestResult::InvalidDefinition;
		return false;
	}
	if (Definition->RuntimeBehaviorClass->HasAnyClassFlags(CLASS_Abstract)
		|| !Definition->RuntimeBehaviorClass->IsChildOf(UARLoadoutItemInstance::StaticClass()))
	{
		Status.Result = EARRequestResult::InvalidDefinition;
		return false;
	}
	if (Definition->ItemTypeTag != ARGameplayTags::Item_Type_Weapon
		&& Definition->ItemTypeTag != ARGameplayTags::Item_Type_ActiveRelic
		&& Definition->ItemTypeTag != ARGameplayTags::Item_Type_PassiveRelic)
	{
		Status.Result = EARRequestResult::InvalidDefinition;
		return false;
	}
	TSet<FName> SkillIds;
	for (const FARSkillDefinition& Skill : Definition->SkillDefinitions)
	{
		const bool bValidInput = Skill.InputMode == EARSkillInputMode::DirectTag
			? Skill.InputTag.IsValid()
			: Skill.InputMode == EARSkillInputMode::ActiveRelicSlot
				&& Definition->ItemTypeTag == ARGameplayTags::Item_Type_ActiveRelic
				&& Skill.SlotSkillIndex > 0;
		if (Skill.SkillId.IsNone() || !bValidInput
			|| !FMath::IsFinite(Skill.BaseCooldown) || !FMath::IsFinite(Skill.MinimumCooldown)
			|| !FMath::IsFinite(Skill.ResourceCost.Mana) || !FMath::IsFinite(Skill.ResourceCost.Stamina)
			|| Skill.BaseCooldown < 0.0f || Skill.MinimumCooldown < 0.0f || Skill.ResourceCost.Mana < 0.0f || Skill.ResourceCost.Stamina < 0.0f
			|| (Skill.CooldownTimeGroup != EARTimeGroup::World && Skill.CooldownTimeGroup != EARTimeGroup::Player)
			|| (Skill.ActionRequest.TimeGroup != EARTimeGroup::World && Skill.ActionRequest.TimeGroup != EARTimeGroup::Player)
			|| SkillIds.Contains(Skill.SkillId))
		{
			Status.Result = EARRequestResult::InvalidDefinition;
			return false;
		}
		SkillIds.Add(Skill.SkillId);
	}
	Status.Result = EARRequestResult::Success;
	return true;
}

bool UARLoadoutComponent::CheckRelicCapacity(const UARItemDefinition* Definition, FARRequestStatus& Status) const
{
	const EARLoadoutItemKind Kind = Definition->GetItemKind();
	const int32 PassiveMaximum = PlayerOwner ? PlayerOwner->GetMaxPassiveRelicCount() : -1;
	if (Kind == EARLoadoutItemKind::PassiveRelic && PassiveMaximum < -1)
	{
		Status.Result = EARRequestResult::InvalidDefinition;
		return false;
	}
	if ((Kind == EARLoadoutItemKind::ActiveRelic && ActiveRelics.Num() >= MaxActiveRelics)
		|| (Kind == EARLoadoutItemKind::PassiveRelic && !bIgnorePassiveCapacity && PassiveMaximum >= 0 && PassiveRelics.Num() >= PassiveMaximum))
	{
		Status.Result = EARRequestResult::SlotFull;
		return false;
	}
	return true;
}

bool UARLoadoutComponent::ValidateEvolutionCandidate(
	const UARItemDefinition* Current,
	const UARItemDefinition* Candidate,
	FARRequestStatus& Status) const
{
	if (!Current || !Candidate || Current == Candidate
		|| Current->ItemTypeTag != ARGameplayTags::Item_Type_Weapon
		|| Candidate->ItemTypeTag != ARGameplayTags::Item_Type_Weapon || Current->EvolutionGroupId.IsNone()
		|| Candidate->EvolutionGroupId != Current->EvolutionGroupId
		|| Candidate->EvolutionStage != Current->EvolutionStage + 1)
	{
		Status.Result = EARRequestResult::InvalidDefinition;
		return false;
	}
	return ValidateDefinition(Candidate, Status);
}

UARLoadoutItemInstance* UARLoadoutComponent::CreateAndRegisterInstance(const UARItemDefinition* Definition,
	FARRequestStatus& Status, TArray<FARStatModifierHandle>& OutRecoveryModifiers)
{
	TGuardValue<bool> RegistrationGuard(bRegisteringItem, true);
	UARLoadoutItemInstance* Instance = NewObject<UARLoadoutItemInstance>(this, Definition->RuntimeBehaviorClass.Get());
	// Acquisition callbacks run before inventory/skill references own this instance.
	// Keep it alive even if Blueprint explicitly requests garbage collection.
	TStrongObjectPtr<UARLoadoutItemInstance> PendingInstance(Instance);
	if (!Instance)
	{
		Status.Result = EARRequestResult::Rejected;
		return nullptr;
	}
	Instance->InitializeInstance(PlayerOwner, Definition);
	Instance->OnItemUIStateChanged.AddDynamic(this, &UARLoadoutComponent::HandleItemUIStateChanged);
	if (!Instance->RegisterItem(&OutRecoveryModifiers))
	{
		Instance->OnItemUIStateChanged.RemoveDynamic(this, &UARLoadoutComponent::HandleItemUIStateChanged);
		Status.Result = EARRequestResult::Rejected;
		return nullptr;
	}
	RegisterSkills(Instance);
	Status.Result = EARRequestResult::Success;
	return Instance;
}

void UARLoadoutComponent::UnregisterAndReleaseInstance(UARLoadoutItemInstance* Instance, EARItemRemovalReason Reason)
{
	// Normal EndPlay still performs full cleanup. A GC-reclaimed instance must
	// not enter cancellation/UI callbacks; its world/owned state is being reclaimed too.
	if (!IsValid(Instance) || Instance->IsUnreachable() || Instance->HasAnyFlags(RF_BeginDestroyed | RF_FinishDestroyed)) return;
	// Cancellation cleanup must not start another skill on the item being removed.
	TGuardValue<bool> DispatchGuard(bDispatchingSkillExecution, true);
	if (ActionComponent) ActionComponent->CancelActionsByItemInstance(Instance->GetInstanceId(), EARActionCancelReason::ItemRemoved);
	UnregisterSkills(Instance);
	OnItemUnregisteredNative.Broadcast(Instance, Reason);  // 0.10.0.7 S01: 정의가 아직 유효할 때
	Instance->UnregisterItem(Reason);
	Instance->OnItemUIStateChanged.RemoveDynamic(this, &UARLoadoutComponent::HandleItemUIStateChanged);
}

void UARLoadoutComponent::RegisterSkills(UARLoadoutItemInstance* Instance)
{
	if (!Instance || !Instance->GetItemDefinition()) return;
	PruneRememberedCooldowns();
	for (const FARSkillDefinition& Definition : Instance->GetItemDefinition()->SkillDefinitions)
	{
		FARRegisteredSkillRecord& Skill = RegisteredSkills.AddDefaulted_GetRef();
		Skill.Handle.Id = FGuid::NewGuid();
		Skill.Instance = Instance;
		Skill.Definition = Definition;
		const FARRememberedSkillKey Key{ FSoftObjectPath(Instance->GetItemDefinition()), Definition.SkillId };
		if (const FARRememberedSkillCooldown* Saved = RememberedCooldowns.Find(Key))
		{
			Skill.CooldownTotal = Saved->Total;
			// Normally the DA group is unchanged; preserve remaining seconds if a DA was edited.
			Skill.CooldownEndsAt = GetNow(Definition.CooldownTimeGroup)
				+ FMath::Max(0.0, Saved->EndsAt - GetNow(Saved->TimeGroup));
		}
	}
	OnRegisteredSkillsChanged.Broadcast();
}

void UARLoadoutComponent::UnregisterSkills(UARLoadoutItemInstance* Instance)
{
	// Mutations already write the cache. Do not re-save here: an explicit memory
	// clear must not be undone simply by dropping an unchanged active item.
	PruneRememberedCooldowns();
	RegisteredSkills.RemoveAll([Instance](const FARRegisteredSkillRecord& Skill) { return Skill.Instance == Instance; });
	OnRegisteredSkillsChanged.Broadcast();
}

FARRegisteredSkillRecord* UARLoadoutComponent::FindSkill(FARRegisteredSkillHandle Handle)
{
	return RegisteredSkills.FindByPredicate([&Handle](const FARRegisteredSkillRecord& Skill) { return Skill.Handle == Handle; });
}

const FARRegisteredSkillRecord* UARLoadoutComponent::FindSkill(FARRegisteredSkillHandle Handle) const
{
	return RegisteredSkills.FindByPredicate([&Handle](const FARRegisteredSkillRecord& Skill) { return Skill.Handle == Handle; });
}

const UARLoadoutItemInstance* UARLoadoutComponent::FindItemInstance(FGuid InstanceId) const
{
	if (EquippedWeapon && EquippedWeapon->GetInstanceId() == InstanceId)
	{
		return EquippedWeapon;
	}
	if (const TObjectPtr<UARLoadoutItemInstance>* Found = ActiveRelics.FindByPredicate([InstanceId](const UARLoadoutItemInstance* Instance)
	{
		return Instance && Instance->GetInstanceId() == InstanceId;
	}))
	{
		return Found->Get();
	}
	if (const TObjectPtr<UARLoadoutItemInstance>* Found = PassiveRelics.FindByPredicate([InstanceId](const UARLoadoutItemInstance* Instance)
	{
		return Instance && Instance->GetInstanceId() == InstanceId;
	}))
	{
		return Found->Get();
	}
	return nullptr;
}

FARLoadoutItemSnapshot UARLoadoutComponent::MakeSnapshot(const UARLoadoutItemInstance* Instance) const
{
	FARLoadoutItemSnapshot Snapshot;
	if (Instance)
	{
		Snapshot.InstanceId = Instance->GetInstanceId();
		Snapshot.Definition = Instance->GetItemDefinition();
		Snapshot.Kind = Snapshot.Definition ? Snapshot.Definition->GetItemKind() : EARLoadoutItemKind::PassiveRelic;
		Snapshot.UIStates = Instance->GetItemUIStates();
	}
	return Snapshot;
}

UARLoadoutItemInstance* UARLoadoutComponent::GetActiveRelicInSlot(int32 Slot) const
{
	if (Slot <= 0) return nullptr;
	if (ActiveRelics.Num() == 1 && ActiveRelics[0] && LoneActiveRelicInSecondSlot.Get() == ActiveRelics[0])
		return Slot == 2 ? ActiveRelics[0].Get() : nullptr;
	return ActiveRelics.IsValidIndex(Slot - 1) ? ActiveRelics[Slot - 1].Get() : nullptr;
}

int32 UARLoadoutComponent::GetActiveRelicSlotOf(const UARLoadoutItemInstance* Instance) const
{
	if (!Instance) return 0;
	const int32 Index = ActiveRelics.IndexOfByKey(Instance);
	if (Index == INDEX_NONE) return 0;
	return ActiveRelics.Num() == 1 && LoneActiveRelicInSecondSlot.Get() == Instance ? 2 : Index + 1;
}

bool UARLoadoutComponent::SwapActiveRelicSlots()
{
	// 1.0.1.1.5: 자리만 바꾼다. 인스턴스를 빼고 다시 넣지 않으므로 OnRemoved·OnRegistered·획득 효과·스택·
	// 소환물·스킬 기록(쿨타임·충전·핸들)은 그대로다. 등록·제거 도중에는 하지 않는다.
	if (bEndingPlay || bRegisteringItem || bRemovingOwnedRelic || ActiveRelics.IsEmpty()) return false;
	if (ActiveRelics.Num() == 1)
		LoneActiveRelicInSecondSlot = LoneActiveRelicInSecondSlot.Get() == ActiveRelics[0] ? nullptr : ActiveRelics[0].Get();
	else
	{
		ActiveRelics.Swap(0, 1);
		LoneActiveRelicInSecondSlot = nullptr;
	}
	// 소지 구성은 그대로라 LoadoutRevision을 올리지 않는다(진행 중인 획득·진화 토큰이 낡은 요청이 되지 않게). 화면만 다시 그린다
	OnLoadoutChanged.Broadcast(LoadoutRevision);
	return true;
}

void UARLoadoutComponent::NotifyLoadoutChanged()
{
	++LoadoutRevision;
	// Keep outstanding tokens until they are committed or explicitly cancelled.
	// Their captured revision then lets the caller distinguish StaleRequest from an invalid handle.
	OnLoadoutChanged.Broadcast(LoadoutRevision);
}

double UARLoadoutComponent::GetNow(EARTimeGroup TimeGroup) const
{
	return UARTimeSubsystem::Now(this, TimeGroup);
}

void UARLoadoutComponent::HandleItemUIStateChanged(FGuid ItemInstanceId, const FARItemUIState& State, bool bRemoved)
{
	OnItemUIStateChanged.Broadcast(ItemInstanceId, State, bRemoved);
}

void UARLoadoutComponent::HandleActionEnded(FARActionHandle Handle)
{
	ActiveItemSkillExecutions.Remove(Handle);
	RemoveActionFromSkillGroups(Handle);
}

void UARLoadoutComponent::HandleActionCancelled(FARActionHandle Handle, EARActionCancelReason Reason)
{
	FARActiveItemSkillExecution Execution;
	const bool bExecutedItemSkill = ActiveItemSkillExecutions.RemoveAndCopyValue(Handle, Execution);
	RemoveActionFromSkillGroups(Handle);
	// Remove routing before invoking content; re-entrant/duplicate broadcasts cannot notify twice.
	if (bExecutedItemSkill)
	{
		if (UARLoadoutItemInstance* Instance = Execution.Instance.Get())
		{
			Instance->NativeItemSkillCancelled(Execution.SkillId, Handle, Reason);
			Instance->ReceiveItemSkillCancelled(Execution.SkillId, Handle, Reason);
		}
	}
}

void UARLoadoutComponent::RemoveActionFromSkillGroups(FARActionHandle Handle)
{
	TArray<FGuid> EmptyGroups;
	for (TPair<FGuid, FARActiveSkillGroupRecord>& Pair : ActiveSkillGroups)
	{
		Pair.Value.ActionHandles.Remove(Handle);
		if (Pair.Value.ActionHandles.IsEmpty()) EmptyGroups.Add(Pair.Key);
	}
	for (const FGuid& GroupId : EmptyGroups) ActiveSkillGroups.Remove(GroupId);
}

#undef LOCTEXT_NAMESPACE
