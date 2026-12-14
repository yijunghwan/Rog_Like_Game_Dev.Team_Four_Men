#include "Acquisition/ARAcquisitionComponent.h"
#include "Relics/ARRelicRules.h"
#include "Foundation/Blueprint/ARResourceBlueprintLibrary.h"
#include "Foundation/Blueprint/ARStatsBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Components/ARManaComponent.h"
#include "Foundation/Components/ARStaminaComponent.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "UObject/StrongObjectPtr.h"

namespace
{
	float GetBaseHealing(const UARHealthComponent& Health, EARHealthRestoreMode Mode, float Amount)
	{
		switch (Mode)
		{
		case EARHealthRestoreMode::MaximumPercent: return (Amount / 100.0f) * Health.GetMaxHealth();
		case EARHealthRestoreMode::MissingPercent: return (Amount / 100.0f) * (Health.GetMaxHealth() - Health.GetCurrentHealth());
		default: return Amount;
		}
	}
}

UARAcquisitionComponent::UARAcquisitionComponent() { PrimaryComponentTick.bCanEverTick = false; }
AARPlayerCharacter* UARAcquisitionComponent::Player() const { return Cast<AARPlayerCharacter>(GetOwner()); }
double UARAcquisitionComponent::GetMoney() const
{
	const auto* P = Player(); return IsValid(P) ? P->GetStatsComponent()->GetBaseStat(EARStatType::Money) : 0;
}
FARAcquisitionResult UARAcquisitionComponent::Failure(FGuid Id, EARRequestResult Code, FName Reason, const TCHAR* Message) const
{
	FARAcquisitionResult R; R.RequestId = Id; R.Status.Result = Code; R.Reason = Reason; R.Message = FText::FromString(Message); return R;
}
bool UARAcquisitionComponent::Prepare(FGuid Id, const FString& Key, FARAcquisitionResult& R) const
{
	if (!Id.IsValid()) { R = Failure(Id, EARRequestResult::InvalidHandle, TEXT("InvalidRequest"), TEXT("요청 식별자가 없습니다.")); return false; }
	if (const auto* Receipt = Receipts.Find(Id))
	{
		R = Receipt->Key == Key ? Receipt->Result : Failure(Id, EARRequestResult::StaleRequest, TEXT("StaleRequest"), TEXT("같은 요청 식별자를 다른 거래에 사용할 수 없습니다."));
		return false;
	}
	if (bProcessing) { R = Failure(Id, EARRequestResult::Blocked, TEXT("Busy"), TEXT("이전 요청을 처리 중입니다.")); return false; }
	const auto* P = Player();
	if (!IsValid(P) || P->IsActorBeingDestroyed() || !P->GetHealthComponent() || P->GetHealthComponent()->IsDead())
	{
		R = Failure(Id, EARRequestResult::InvalidOwner, TEXT("InvalidPlayer"), TEXT("현재 플레이어는 요청을 처리할 수 없습니다.")); return false;
	}
	return true;
}
FARAcquisitionResult UARAcquisitionComponent::Finish(FGuid Id, const FString& Key, FARAcquisitionResult R)
{
	R.RequestId = Id;
	if (R.IsSuccess() && R.Message.IsEmpty()) R.Message = FText::FromString(TEXT("처리가 완료되었습니다."));
	Receipts.Add(Id, FReceipt{Key,R}); LastResult = R; OnAcquisitionFinished.Broadcast(R); return R;
}
FARAcquisitionResult UARAcquisitionComponent::ExecuteReward(const FARResolvedReward& Reward, int32 Price, FGuid RequestId)
{
	const auto& Spec = Reward.Stat.Modifier;
	const FString Key = FString::Printf(TEXT("Reward|%s|%d|%d|%s|%s|%d|%d|%d|%d|%.9g|%.9g|%d|%d|%d|%d|%s"),
		*Reward.CardId.ToString(), Reward.Revision, int32(Reward.Kind), *GetPathNameSafe(Reward.Relic),
		*Reward.Stat.RewardId.ToString(), Reward.Gold, Price, int32(Spec.StatType), int32(Spec.Operation),
		double(Spec.Value), double(Spec.Duration), int32(Spec.bStackOnly), int32(Spec.bGuaranteeInvulnerability),
		int32(Spec.bGuaranteeEvasion), int32(Spec.bRecoverMaxHealthIncrease), *Spec.StackGroupHandle.Id.ToString());
	FString FullKey = Key;
	for (const EARStatType T : Reward.Stat.AlsoStats) FullKey += FString::Printf(TEXT("|&%d"), int32(T));
	for (const auto& Extra : Reward.ExtraStats)
	{
		FullKey += FString::Printf(TEXT("|+%s|%d|%d|%.9g"), *Extra.RewardId.ToString(), int32(Extra.Modifier.StatType), int32(Extra.Modifier.Operation), double(Extra.Modifier.Value));
		for (const EARStatType T : Extra.AlsoStats) FullKey += FString::Printf(TEXT("|&%d"), int32(T));
	}
	return ExecuteRewardWithKey(Reward, Price, RequestId, FullKey);
}
FARAcquisitionResult UARAcquisitionComponent::ExecuteRewardWithKey(const FARResolvedReward& Reward, int32 Price, FGuid RequestId, const FString& Key)
{
	const auto& Spec = Reward.Stat.Modifier;
	FARAcquisitionResult R; if (!Prepare(RequestId, Key, R)) return R;
	TGuardValue<bool> Guard(bProcessing, true);
	TStrongObjectPtr<AARPlayerCharacter> OwnerGuard(Player());
	auto* P = OwnerGuard.Get(); auto* Stats = P->GetStatsComponent(); auto* L = P->GetLoadoutComponent();
	if (Price < 0 || Reward.Gold < 0 || !FMath::IsFinite(float(GetMoney()) + float(Reward.Gold)))
		return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidDefinition, TEXT("InvalidAmount"), TEXT("골드 설정이 올바르지 않습니다.")));
	if (GetMoney() < Price) return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::NotEnoughResource, TEXT("NotEnoughMoney"), TEXT("골드가 부족합니다.")));
	FARLoadoutAcquisitionResult Pending;
	if (Reward.Kind == EARRewardKind::Relic)
	{
		if (!Reward.Relic || (Reward.Relic->ItemTypeTag != ARGameplayTags::Item_Type_PassiveRelic && Reward.Relic->ItemTypeTag != ARGameplayTags::Item_Type_ActiveRelic))
			return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidDefinition, TEXT("InvalidRelic"), TEXT("유물 정의를 확인하세요.")));
		for (const auto& Owned : L->GetLoadoutInventory()) if (Owned.Definition == Reward.Relic)
			return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::Rejected, TEXT("AlreadyOwned"), TEXT("이미 보유한 유물입니다.")));
		Pending = L->BeginLoadoutAcquisition(Reward.Relic);
		if (!Pending.Status.IsSuccess())
		{
			R.Status = Pending.Status; R.Reason = Pending.Status.Result == EARRequestResult::SlotFull ? TEXT("SlotFull") : TEXT("InvalidRelic");
			R.Message = FText::FromString(TEXT("유물 보유 한도 또는 정의를 확인하세요.")); return Finish(RequestId, Key, R);
		}
	}
	else if (Reward.Kind == EARRewardKind::Stat && (Reward.Stat.RewardId.IsNone() || !FMath::IsFinite(Spec.Value)
		|| Reward.ExtraStats.ContainsByPredicate([](const FARRewardStatDefinition& E) { return E.RewardId.IsNone() || !FMath::IsFinite(E.Modifier.Value); })))
		return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidDefinition, TEXT("InvalidStat"), TEXT("강화 설정이 올바르지 않습니다.")));
	else if (Reward.Kind != EARRewardKind::Stat && Reward.Kind != EARRewardKind::Gold)
		return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidDefinition, TEXT("InvalidReward"), TEXT("지원하지 않는 보상 종류입니다.")));
	{
		const UARStatsComponent::FScopedNotifications Notifications(Stats);
		if (Price > 0 && !Stats->ApplyPermanentFlat(EARStatType::Money, -float(Price)))
		{
			if (Pending.Token.Id.IsValid()) L->CancelLoadoutAcquisition(Pending.Token);
			return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::NotEnoughResource, TEXT("NotEnoughMoney"), TEXT("비용 결제에 실패했습니다.")));
		}
		bool bApplied = Reward.Kind == EARRewardKind::Gold;
		TArray<TPair<FARStatModifierHandle, FARStatModifierSpec>> AppliedStats;
		bool bStatUndoFailed = false;
		float MaxHealthRecovery = 0.0f;
		FARSourceInfo RecoverySource;
		UARLoadoutItemInstance* Instance = nullptr;
		if (Reward.Kind == EARRewardKind::Relic)
		{
			FARRequestStatus Status;
			Instance = L->CommitLoadoutAcquisitionDeferred(Pending.Token, Status, MaxHealthRecovery);
			bApplied = Instance != nullptr && Status.IsSuccess();
		}
		else if (Reward.Kind == EARRewardKind::Stat)
		{
			// A bundle card (0.10.0.7) applies every stat or none.
			TArray<const FARRewardStatDefinition*> All = {&Reward.Stat};
			for (const auto& Extra : Reward.ExtraStats) All.Add(&Extra);
			bApplied = true;
			TArray<TPair<const FARRewardStatDefinition*, FARStatModifierSpec>> Specs;
			for (const FARRewardStatDefinition* Def : All)
			{
				Specs.Add({Def, Def->Modifier});
				for (const EARStatType T : Def->AlsoStats) { FARStatModifierSpec Also = Def->Modifier; Also.StatType = T; Specs.Add({Def, Also}); }
			}
			for (const auto& Entry : Specs)
			{
				const FARRewardStatDefinition* Def = Entry.Key;
				const auto& One = Entry.Value;
				FARStatModifierSpec Applied = One;
				Applied.Duration = -1; Applied.Source.Category = EARModifierSourceCategory::Other; Applied.Source.SourceId = Def->RewardId;
				Applied.bAffectedByTenacity = false;
				// Owned-item AddStatModifier deliberately rejects permanent base edits.
				// Rewards use the public application path, whose success is independent of a handle.
				const float OldMaximum = Stats->GetFinalStat(EARStatType::MaxHealth);
				Applied.bRecoverMaxHealthIncrease = false;
				bool bOne = false;
				const FARStatModifierHandle Handle = UARStatsBlueprintLibrary::ApplyStatModifier(P, Applied, bOne);
				if (!bOne) { bApplied = false; break; }
				AppliedStats.Add({Handle, One});
				if (One.bRecoverMaxHealthIncrease && !One.bStackOnly && One.StatType == EARStatType::MaxHealth)
				{
					MaxHealthRecovery += Stats->GetFinalStat(EARStatType::MaxHealth) - OldMaximum;
					RecoverySource = Applied.Source;
				}
			}
			if (!bApplied)
			{
				for (const auto& Done : AppliedStats)
					if (!(Done.Key.IsValid() ? Stats->RemoveStatModifier(Done.Key) : Stats->ApplyPermanentFlat(Done.Value.StatType, -Done.Value.Value))) bStatUndoFailed = true;
				AppliedStats.Reset(); MaxHealthRecovery = 0;
			}
		}
		TStrongObjectPtr<UARLoadoutItemInstance> GrantedPin(Instance);
		if (!bApplied)
		{
			R = Failure(RequestId, EARRequestResult::Rejected, TEXT("ApplyFailed"), TEXT("보상을 적용하지 못했습니다."));
			if (bStatUndoFailed || (Price > 0 && !Stats->ApplyPermanentFlat(EARStatType::Money, float(Price)))) R.bOutcomeKnown = false;
		}
		else if (P->IsActorBeingDestroyed() || P->GetHealthComponent()->IsDead()
			|| (Reward.Gold > 0 && !Stats->ApplyPermanentFlat(EARStatType::Money, float(Reward.Gold))))
		{
			R = Failure(RequestId, EARRequestResult::Rejected, TEXT("Interrupted"), TEXT("보상 확정 중 플레이어 상태가 변경되었습니다."));
			bool bUndone = true;
			if (Instance) { FARRequestStatus Status; bUndone = L->DestroyOwnedRelicWithReason(Instance->GetInstanceId(), Reward.Relic->GetItemKind(), EARItemRemovalReason::Manual, Status); }
			else if (Reward.Kind == EARRewardKind::Stat)
				for (const auto& Done : AppliedStats)
					bUndone = (Done.Key.IsValid() ? Stats->RemoveStatModifier(Done.Key) : Stats->ApplyPermanentFlat(Done.Value.StatType, -Done.Value.Value)) && bUndone;
			if (Price > 0) bUndone = Stats->ApplyPermanentFlat(EARStatType::Money, float(Price)) && bUndone;
			R.bOutcomeKnown = bUndone;
		}
		else
		{
			R.Status.Result = EARRequestResult::Success;
			R.Reason = TEXT("Success");
			if (Instance) L->CompleteItemAcquisitionRecovery(Instance, MaxHealthRecovery);
			else Stats->QueueMaxHealthRecovery(MaxHealthRecovery, RecoverySource);
		}
	}
	return Finish(RequestId, Key, R);
}

FARAcquisitionResult UARAcquisitionComponent::ExecuteRelicRemoval(FGuid InstanceId, EARLoadoutItemKind Kind, int32 Price, FGuid RequestId)
{
	const FString Key = FString::Printf(TEXT("Remove|%s|%d|%d"), *InstanceId.ToString(), int32(Kind), Price);
	FARAcquisitionResult R; if (!Prepare(RequestId, Key, R)) return R;
	TGuardValue<bool> Guard(bProcessing, true); TStrongObjectPtr<AARPlayerCharacter> OwnerGuard(Player());
	auto* P = OwnerGuard.Get(); auto* Stats = P->GetStatsComponent(); auto* L = P->GetLoadoutComponent();
	if (Price < 0 || (Kind != EARLoadoutItemKind::PassiveRelic && Kind != EARLoadoutItemKind::ActiveRelic))
		return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidDefinition, TEXT("InvalidRemoval"), TEXT("제거 종류/비용을 확인하세요.")));
	const auto Owned = L->GetLoadoutInventory();
	if (!Owned.ContainsByPredicate([&](const FARLoadoutItemSnapshot& Item) { return Item.InstanceId == InstanceId && Item.Kind == Kind; }))
		return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidHandle, TEXT("InvalidTarget"), TEXT("제거할 소유 유물이 없습니다.")));
	{
		const FARLoadoutItemSnapshot* Target = Owned.FindByPredicate([&](const FARLoadoutItemSnapshot& Item) { return Item.InstanceId == InstanceId; });
		if (Target && !UARRelicRuleSubsystem::IsRelicDiscardable(Target->Definition))  // 0.10.0.7 S01: 저주·거래
			return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::Rejected, TEXT("CannotDiscard"), TEXT("이 유물은 버릴 수 없습니다.")));
	}
	if (GetMoney() < Price) return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::NotEnoughResource, TEXT("NotEnoughMoney"), TEXT("골드가 부족합니다.")));
	{
		const UARStatsComponent::FScopedNotifications Notifications(Stats);
		if (Price > 0 && !Stats->ApplyPermanentFlat(EARStatType::Money, -float(Price)))
			return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::NotEnoughResource, TEXT("NotEnoughMoney"), TEXT("비용 결제에 실패했습니다.")));
		if (!L->DestroyOwnedRelic(InstanceId, Kind, R.Status))
		{
			R.Reason = TEXT("RemoveFailed"); R.bOutcomeKnown = Price <= 0 || Stats->ApplyPermanentFlat(EARStatType::Money, float(Price));
		}
		else R.Reason = TEXT("Success");
	}
	return Finish(RequestId, Key, R);
}

FARAcquisitionResult UARAcquisitionComponent::ExecuteEvolution(UARItemDefinition* Candidate, FGuid RequestId)
{
	const FString Key = FString::Printf(TEXT("Evolve|%s"), *GetPathNameSafe(Candidate));
	FARAcquisitionResult R; if (!Prepare(RequestId, Key, R)) return R;
	TGuardValue<bool> Guard(bProcessing, true); TStrongObjectPtr<AARPlayerCharacter> OwnerGuard(Player());
	auto* L = OwnerGuard->GetLoadoutComponent(); const auto Preview = L->GetWeaponEvolutionPreview();
	if (!Preview.Status.IsSuccess() || (Preview.Candidates.Num() > 1 && !Candidate))
		return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidDefinition, TEXT("CannotEvolve"), TEXT("진화할 다음 무기를 확인하세요.")));
	if (!Candidate && Preview.Candidates.Num() == 1) Candidate = Preview.Candidates[0].LoadSynchronous();
	if (!Preview.Candidates.ContainsByPredicate([Candidate](const TSoftObjectPtr<UARItemDefinition>& Ref) { return Ref.Get() == Candidate; }))
		return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidDefinition, TEXT("CannotEvolve"), TEXT("현재 무기의 유효한 다음 단계가 아닙니다.")));
	const auto Actual = L->RequestWeaponEvolution();
	R.Status = Actual.Status;
	const UARLoadoutItemInstance* Evolved = Actual.EvolvedInstance;
	if (Actual.Status.IsSuccess() && Actual.bRequiresSelection)
	{
		Evolved = L->CommitWeaponEvolution(Actual.Token, Candidate, R.Status);
	}
	if (R.IsSuccess() && !Evolved) R.Status.Result = EARRequestResult::Rejected;
	if (R.IsSuccess())
	{
		auto* Health = OwnerGuard->GetHealthComponent();
		if (!OwnerGuard->IsActorBeingDestroyed() && !Health->IsDead())
		{
			FARSourceInfo Source;
			Source.SourceId = TEXT("WeaponEvolution");
			Health->RestoreHealthWithCause(0.0f, Source, EARHealthRestoreCause::FullRestore);
			auto* Mana = OwnerGuard->GetManaComponent();
			Mana->Restore(Mana->GetMax(), Source);
		}
	}
	R.Reason = R.IsSuccess() ? TEXT("Success") : TEXT("CannotEvolve");
	return Finish(RequestId, Key, R);
}

float UARAcquisitionComponent::PreviewHealing(EARHealthRestoreMode Mode, float Amount) const
{
	const auto* P = Player();
	const auto* Health = IsValid(P) ? P->GetHealthComponent() : nullptr;
	return Health ? Health->PreviewHealthRestore(GetBaseHealing(*Health, Mode, Amount)) : 0.0f;
}

FARAcquisitionResult UARAcquisitionComponent::ExecuteHealing(EARHealthRestoreMode Mode, float Amount, int32 Price, FGuid RequestId)
{
	const FString Key = FString::Printf(TEXT("Heal|%d|%.9g|%d"), int32(Mode), double(Amount), Price);
	FARAcquisitionResult R; if (!Prepare(RequestId, Key, R)) return R;
	TGuardValue<bool> Guard(bProcessing, true); TStrongObjectPtr<AARPlayerCharacter> OwnerGuard(Player());
	auto* P = OwnerGuard.Get(); auto* Stats = P->GetStatsComponent();
	if (!FMath::IsFinite(Amount) || Amount < 0 || Price < 0 || uint8(Mode) > uint8(EARHealthRestoreMode::MissingPercent))
		return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidDefinition, TEXT("InvalidHealing"), TEXT("회복 설정을 확인하세요.")));
	if (GetMoney() < Price) return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::NotEnoughResource, TEXT("NotEnoughMoney"), TEXT("골드가 부족합니다.")));
	auto* Health = P->GetHealthComponent();
	auto* Mana = P->GetManaComponent();
	auto* Stamina = P->GetStaminaComponent();
	const float BaseHealing = GetBaseHealing(*Health, Mode, Amount);
	if (!FMath::IsFinite(BaseHealing)) return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::InvalidDefinition, TEXT("InvalidHealing"), TEXT("회복량이 유효하지 않습니다.")));
	if (Health->PreviewHealthRestore(BaseHealing) <= 0.0f && Mana->GetCurrent() >= Mana->GetMax()
		&& Stamina->GetCurrent() >= Stamina->GetMax())
	{
		return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::Rejected, TEXT("NoHealingNeeded"), TEXT("회복할 자원이 없습니다.")));
	}
	{
		const UARStatsComponent::FScopedNotifications Notifications(Stats);
		if (Price > 0 && !Stats->ApplyPermanentFlat(EARStatType::Money, -float(Price)))
			return Finish(RequestId, Key, Failure(RequestId, EARRequestResult::NotEnoughResource, TEXT("NotEnoughMoney"), TEXT("비용 결제에 실패했습니다.")));
		FARSourceInfo Source; Source.SourceId = TEXT("FacilityHealing");
		Health->RestoreHealth(BaseHealing, Source);
		Mana->Restore(Mana->GetMax() - Mana->GetCurrent(), Source);
		Stamina->Restore(Stamina->GetMax() - Stamina->GetCurrent(), Source);
	}
	R.Status.Result = EARRequestResult::Success; R.Reason = TEXT("Success");
	return Finish(RequestId, Key, R);
}
