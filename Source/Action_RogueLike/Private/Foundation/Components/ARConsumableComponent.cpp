#include "Foundation/Components/ARConsumableComponent.h"

#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARStatsComponent.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Core/ARLogChannels.h"
#include "Foundation/Interaction/ARItemPickupActors.h"
#include "Foundation/Interaction/ARWorldItemDropSubsystem.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARConsumableInstance.h"
#include "UObject/StrongObjectPtr.h"

UARConsumableComponent::FScopedSlotMutation::FScopedSlotMutation(UARConsumableComponent& InOwner)
	: Owner(InOwner), OwnerPin(&InOwner)
{
	check(!Owner.bMutatingSlots);
	Owner.bMutatingSlots = true;
}

UARConsumableComponent::FScopedSlotMutation::~FScopedSlotMutation()
{
	Owner.bMutatingSlots = false;
	if (Owner.bSlotSynchronizationPending && !Owner.bEndingPlay)
	{
		Owner.bSlotSynchronizationPending = false;
		Owner.SynchronizeSlotCount();
	}
}

UARConsumableComponent::UARConsumableComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
	DroppedConsumablePickupClass = AARConsumablePickup::StaticClass();
}

void UARConsumableComponent::BeginPlay()
{
	Super::BeginPlay();
	PlayerOwner = Cast<AARPlayerCharacter>(GetOwner());
	if (!PlayerOwner)
	{
		UE_LOG(LogARItems, Error, TEXT("ConsumableComponent requires AARPlayerCharacter owner."));
		return;
	}
	StatsComponent = PlayerOwner->GetStatsComponent();
	if (StatsComponent)
	{
		StatsComponent->OnFinalStatChanged.AddDynamic(this, &UARConsumableComponent::HandleFinalStatChanged);
	}
	SynchronizeSlotCount();
}

void UARConsumableComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	bEndingPlay = true;
	bSlotSynchronizationPending = false;
	if (StatsComponent) StatsComponent->OnFinalStatChanged.RemoveDynamic(this, &UARConsumableComponent::HandleFinalStatChanged);
	// Detach all slots before callbacks, and pin remaining instances across explicit GC.
	TArray<TStrongObjectPtr<UARConsumableInstance>> PendingRemoval;
	for (UARConsumableInstance* Instance : Slots)
	{
		if (IsValid(Instance) && !Instance->IsUnreachable()) PendingRemoval.Emplace(Instance);
	}
	Slots.Reset();
	DesiredSlotCount = 0;
	for (const TStrongObjectPtr<UARConsumableInstance>& Instance : PendingRemoval)
		Instance->UnregisterFromSlot(EARConsumableRemovalReason::OwnerDestroyed);
	Super::EndPlay(EndPlayReason);
}

FARConsumableAcquisitionResult UARConsumableComponent::TryAcquireConsumable(UARItemDefinition* Definition)
{
	FARConsumableAcquisitionResult Result;
	if (bMutatingSlots)
	{
		Result.Status.Result = EARRequestResult::Blocked;
		return Result;
	}
	if (!ValidateDefinition(Definition, Result.Status)) return Result;
	FScopedSlotMutation Mutation(*this);
	int32 SlotIndex = INDEX_NONE;
	for (int32 Index = 0; Index < FMath::Min(DesiredSlotCount, Slots.Num()); ++Index)
	{
		if (!Slots[Index]) { SlotIndex = Index; break; }
	}
	if (SlotIndex == INDEX_NONE)
	{
		Result.Status.Result = EARRequestResult::SlotFull;
		return Result;
	}
	TStrongObjectPtr<UARConsumableInstance> Instance(NewObject<UARConsumableInstance>(this, Definition->RuntimeBehaviorClass.Get()));
	if (!Instance.IsValid())
	{
		Result.Status.Result = EARRequestResult::Rejected;
		return Result;
	}
	Instance->InitializeInstance(PlayerOwner, Definition);
	Slots[SlotIndex] = Instance.Get(); // Reserve before registration callbacks; EndPlay can now find it.
	Instance->RegisterInSlot(SlotIndex);
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed()
		|| !Slots.IsValidIndex(SlotIndex) || Slots[SlotIndex] != Instance.Get() || !Instance->IsRegistered())
	{
		if (Slots.IsValidIndex(SlotIndex) && Slots[SlotIndex] == Instance.Get())
			RemoveSlotInstance(SlotIndex, EARConsumableRemovalReason::Manual);
		Result.Status.Result = EARRequestResult::Rejected;
		return Result;
	}
	Result.SlotIndex = SlotIndex;
	Result.InstanceId = Instance->GetInstanceId();
	Result.Status.Result = EARRequestResult::Success;
	BroadcastSlotsChanged();
	return Result;
}

FARRequestStatus UARConsumableComponent::TryUseConsumableSlot(int32 SlotIndex, UARItemDefinition*& UsedDefinition)
{
	FARRequestStatus Status;
	UsedDefinition = nullptr;
	if (bMutatingSlots) { Status.Result = EARRequestResult::Blocked; return Status; }
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed())
	{
		Status.Result = EARRequestResult::InvalidOwner;
		return Status;
	}
	if (PlayerOwner->GetHealthComponent()->IsDead()) { Status.Result = EARRequestResult::Dead; return Status; }
	const UARUIManagerComponent* UI = PlayerOwner->GetUIManagerComponent();
	if (PlayerOwner->IsGameplayInputManuallyBlocked()
		|| (UI && UI->IsScreenOpen() && UI->GetCurrentScreen() != EARUIScreen::Inventory))
	{
		Status.Result = EARRequestResult::Blocked;
		return Status;
	}
	if (!Slots.IsValidIndex(SlotIndex) || SlotIndex >= DesiredSlotCount || !IsValid(Slots[SlotIndex]))
	{
		Status.Result = EARRequestResult::InvalidHandle;
		return Status;
	}
	FScopedSlotMutation Mutation(*this);
	TStrongObjectPtr<UARConsumableInstance> Instance(Slots[SlotIndex].Get());
	FGameplayTag FailureTag;
	if (!Instance->CanUseConsumable(FailureTag)) { Status.Result = EARRequestResult::Rejected; return Status; }
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed()
		|| !Instance->IsRegistered() || !Slots.IsValidIndex(SlotIndex) || Slots[SlotIndex] != Instance.Get())
	{
		Status.Result = EARRequestResult::Rejected;
		return Status;
	}
	UsedDefinition = Instance->GetConsumableDefinition();
	Slots[SlotIndex] = nullptr; // Consume exactly this instance before executing its effect.
	Instance->ExecuteConsumableUse();
	Instance->UnregisterFromSlot(bEndingPlay ? EARConsumableRemovalReason::OwnerDestroyed : EARConsumableRemovalReason::Used);
	Status.Result = EARRequestResult::Success;
	BroadcastSlotsChanged();
	return Status;
}

FARRequestStatus UARConsumableComponent::DropConsumableSlot(int32 SlotIndex, FARConsumableDropRequest& DropRequest)
{
	FARRequestStatus Status;
	DropRequest = FARConsumableDropRequest();
	if (bMutatingSlots) { Status.Result = EARRequestResult::Blocked; return Status; }
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed())
	{
		Status.Result = EARRequestResult::InvalidOwner; return Status;
	}
	if (!Slots.IsValidIndex(SlotIndex) || !IsValid(Slots[SlotIndex]))
	{
		Status.Result = EARRequestResult::InvalidHandle; return Status;
	}
	FScopedSlotMutation Mutation(*this);
	if (!TrySpawnDropForSlot(SlotIndex, false, DropRequest))
	{
		Status.Result = EARRequestResult::Rejected; return Status;
	}
	RemoveSlotInstance(SlotIndex, EARConsumableRemovalReason::Dropped);
	Status.Result = EARRequestResult::Success;
	BroadcastSlotsChanged();
	return Status;
}

void UARConsumableComponent::SetBaseMaxConsumableSlots(int32 NewSlotCount)
{
	if (StatsComponent)
	{
		StatsComponent->SetBaseStat(EARStatType::MaxConsumableSlots, FMath::Max(0, NewSlotCount));
	}
}

void UARConsumableComponent::RetryPendingOverflowDrops()
{
	SynchronizeSlotCount();
}

TArray<FARConsumableSlotSnapshot> UARConsumableComponent::GetConsumableSlots() const
{
	TArray<FARConsumableSlotSnapshot> Result;
	Result.Reserve(Slots.Num());
	for (int32 Index = 0; Index < Slots.Num(); ++Index)
	{
		FARConsumableSlotSnapshot& Snapshot = Result.AddDefaulted_GetRef();
		Snapshot.SlotIndex = Index;
		Snapshot.bOccupied = Slots[Index] != nullptr;
		Snapshot.bOverflowSlot = Index >= DesiredSlotCount;
		if (Slots[Index])
		{
			Snapshot.InstanceId = Slots[Index]->GetInstanceId();
			Snapshot.Definition = Slots[Index]->GetConsumableDefinition();
		}
	}
	return Result;
}

bool UARConsumableComponent::GetConsumableSlotDisplayData(int32 SlotIndex, FARConsumableDisplayData& DisplayData) const
{
	DisplayData = FARConsumableDisplayData();
	if (!Slots.IsValidIndex(SlotIndex) || !Slots[SlotIndex]
		|| !GetConsumableDefinitionDisplayData(Slots[SlotIndex]->GetConsumableDefinition(), DisplayData))
	{
		return false;
	}
	DisplayData.SlotIndex = SlotIndex;
	DisplayData.InstanceId = Slots[SlotIndex]->GetInstanceId();
	return true;
}

bool UARConsumableComponent::GetConsumableDefinitionDisplayData(const UARItemDefinition* Definition, FARConsumableDisplayData& DisplayData) const
{
	DisplayData = FARConsumableDisplayData();
	if (!Definition)
	{
		return false;
	}
	DisplayData.Definition = Definition;
	DisplayData.ItemId = Definition->ItemId;
	DisplayData.ItemTypeTag = Definition->ItemTypeTag;
	DisplayData.AdditionalTags = Definition->AdditionalTags;
	DisplayData.DisplayName = Definition->DisplayName;
	DisplayData.ShortDescription = Definition->ShortDescription;
	DisplayData.DetailedDescription = Definition->DetailedDescription;
	DisplayData.Icon = Definition->Icon;
	return true;
}

bool UARConsumableComponent::ValidateDefinition(const UARItemDefinition* Definition, FARRequestStatus& Status) const
{
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed())
	{
		Status.Result = EARRequestResult::InvalidOwner;
		return false;
	}
	if (!Definition || Definition->ItemId <= 0 || !Definition->RuntimeBehaviorClass
		|| Definition->ItemTypeTag != ARGameplayTags::Item_Type_Consumable
		|| Definition->RuntimeBehaviorClass->HasAnyClassFlags(CLASS_Abstract)
		|| !Definition->RuntimeBehaviorClass->IsChildOf(UARConsumableInstance::StaticClass()))
	{
		Status.Result = EARRequestResult::InvalidDefinition;
		return false;
	}
	Status.Result = EARRequestResult::Success;
	return true;
}

void UARConsumableComponent::SynchronizeSlotCount()
{
	if (bEndingPlay || !IsValid(PlayerOwner) || PlayerOwner->IsActorBeingDestroyed()) return;
	if (bMutatingSlots) { bSlotSynchronizationPending = true; return; }
	FScopedSlotMutation Mutation(*this);
	DesiredSlotCount = StatsComponent
		? FMath::Max(0, FMath::FloorToInt(StatsComponent->GetFinalStat(EARStatType::MaxConsumableSlots)))
		: 0;
	if (DesiredSlotCount == Slots.Num())
	{
		return;
	}
	if (DesiredSlotCount < Slots.Num())
	{
		int32 RequiredStorageCount = DesiredSlotCount;
		for (int32 Index = Slots.Num() - 1; Index >= DesiredSlotCount; --Index)
		{
			if (bEndingPlay || !Slots.IsValidIndex(Index)) return;
			if (Slots[Index])
			{
				FARConsumableDropRequest DropRequest;
				if (TrySpawnDropForSlot(Index, true, DropRequest))
				{
					RemoveSlotInstance(Index, EARConsumableRemovalReason::SlotReduced);
					if (bEndingPlay) return;
					OnConsumableDropRequested.Broadcast(DropRequest);
				}
				else
				{
					if (bEndingPlay) return;
					RequiredStorageCount = FMath::Max(RequiredStorageCount, Index + 1);
					UE_LOG(LogARItems, Error, TEXT("Consumable overflow drop failed at slot %d. Item retained for retry."), Index);
				}
			}
		}
		if (bEndingPlay) return;
		Slots.SetNum(RequiredStorageCount);
	}
	else
	{
		Slots.SetNum(DesiredSlotCount);
	}
	BroadcastSlotsChanged();
}

void UARConsumableComponent::BroadcastSlotsChanged()
{
	if (!bEndingPlay) OnConsumableSlotsChanged.Broadcast(GetConsumableSlots());
}

void UARConsumableComponent::RemoveSlotInstance(int32 SlotIndex, EARConsumableRemovalReason Reason)
{
	if (!Slots.IsValidIndex(SlotIndex) || !IsValid(Slots[SlotIndex])) return;
	TStrongObjectPtr<UARConsumableInstance> Instance(Slots[SlotIndex].Get());
	Slots[SlotIndex] = nullptr;
	Instance->UnregisterFromSlot(Reason);
}

bool UARConsumableComponent::TrySpawnDropForSlot(int32 SlotIndex, bool bCausedBySlotReduction, FARConsumableDropRequest& DropRequest)
{
	DropRequest = FARConsumableDropRequest();
	if (bEndingPlay || !Slots.IsValidIndex(SlotIndex) || !IsValid(Slots[SlotIndex]) || !IsValid(GetOwner()) || GetOwner()->IsActorBeingDestroyed())
	{
		return false;
	}
	TStrongObjectPtr<UARConsumableInstance> Instance(Slots[SlotIndex].Get());
	DropRequest.Definition = Instance->GetConsumableDefinition();
	DropRequest.SuggestedLocation = GetOwner()->GetActorLocation() + GetOwner()->GetActorForwardVector() * DropForwardDistance;
	DropRequest.PreviousSlotIndex = SlotIndex;
	DropRequest.bCausedBySlotReduction = bCausedBySlotReduction;
	UARWorldItemDropSubsystem* DropSubsystem = GetWorld() ? GetWorld()->GetSubsystem<UARWorldItemDropSubsystem>() : nullptr;
	AARConsumablePickup* SpawnedPickup = nullptr;
	if (!DropSubsystem || !DropSubsystem->TrySpawnConsumablePickup(
		DropRequest.Definition, DropRequest.SuggestedLocation, DroppedConsumablePickupClass, GetOwner(), SpawnedPickup))
	{
		return false;
	}
	if (bEndingPlay || !IsValid(GetOwner()) || GetOwner()->IsActorBeingDestroyed()
		|| !Slots.IsValidIndex(SlotIndex) || Slots[SlotIndex] != Instance.Get())
	{
		if (IsValid(SpawnedPickup)) SpawnedPickup->Destroy();
		DropRequest = FARConsumableDropRequest();
		return false;
	}
	DropRequest.SpawnedPickup = SpawnedPickup;
	DropRequest.SuggestedLocation = SpawnedPickup->GetActorLocation();
	return true;
}

void UARConsumableComponent::HandleFinalStatChanged(AActor* Target, EARStatType StatType, float OldValue, float NewValue)
{
	if (Target == GetOwner() && StatType == EARStatType::MaxConsumableSlots)
	{
		SynchronizeSlotCount();
	}
}
