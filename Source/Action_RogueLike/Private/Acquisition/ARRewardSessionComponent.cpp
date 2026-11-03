#include "Acquisition/ARRewardSessionComponent.h"
#include "Acquisition/ARAcquisitionLibrary.h"
#include "Acquisition/ARAcquisitionComponent.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Foundation/Core/ARGameplayTags.h"

UARRewardSessionComponent::UARRewardSessionComponent() { PrimaryComponentTick.bCanEverTick = false; }
FARAcquisitionResult UARRewardSessionComponent::Fail(FName Reason, const TCHAR* Message, EARRequestResult Code)
{
	FARAcquisitionResult R; R.Status.Result = Code; R.Reason = Reason; R.Message = FText::FromString(Message); return R;
}
bool UARRewardSessionComponent::IsPlayerUsable() const
{
	const auto* P = Interactor.Get();
	return bRequestsEnabled && IsValid(GetOwner()) && !GetOwner()->IsActorBeingDestroyed()
		&& IsValid(P) && !P->IsActorBeingDestroyed() && P->GetHealthComponent() && !P->GetHealthComponent()->IsDead();
}
bool UARRewardSessionComponent::ValidateSettings(const FARRewardChestSettings& V, double Luck, FText& Error) const
{
	if (!FMath::IsFinite(V.LuckPerReroll) || V.LuckPerReroll <= 0 || V.SkipGold.Minimum < 0 || V.SkipGold.Maximum < V.SkipGold.Minimum)
	{ Error = FText::FromString(TEXT("리롤 행운 간격과 넘기기 골드 범위를 확인하세요.")); return false; }
	TSet<FName> Ids; TArray<FARWeightedChoice> Choices;
	for (const auto& G : V.Groups)
	{
		if (G.Selection.Id.IsNone() || Ids.Contains(G.Selection.Id) || G.Gold.Minimum < 0 || G.Gold.Maximum < G.Gold.Minimum)
		{ Error = FText::FromString(TEXT("보상 그룹의 고유 식별자와 골드 범위를 확인하세요.")); return false; }
		Ids.Add(G.Selection.Id); Choices.Add(G.Selection);
		if (G.Kind == EARRewardKind::Relic)
		{
			if (!UARAcquisitionLibrary::ValidateTagFilter(G.RelicFilter, Error)) return false;
			if (G.RelicFilter.TypeFilter != ARGameplayTags::Item_Type_PassiveRelic && G.RelicFilter.TypeFilter != ARGameplayTags::Item_Type_ActiveRelic)
			{ Error = FText::FromString(TEXT("상자 유물 그룹은 패시브 또는 액티브 유물이어야 합니다.")); return false; }
		}
		else if (G.Kind == EARRewardKind::Stat)
		{
			const auto& S = G.Stat.Modifier;
			if (G.Stat.RewardId.IsNone() || !FMath::IsFinite(S.Value) || uint8(S.StatType) >= uint8(EARStatType::Count)
				|| S.bStackOnly || S.bGuaranteeInvulnerability || S.bGuaranteeEvasion || S.StackGroupHandle.IsValid()
				|| uint8(S.Operation) > uint8(EARStatModifierOperation::PermanentFlat)
				|| (S.Operation == EARStatModifierOperation::IndependentDamageReduction && S.StatType != EARStatType::OverallDamageReduction
					&& S.StatType != EARStatType::PhysicalDamageReduction && S.StatType != EARStatType::MagicDamageReduction
					&& S.StatType != EARStatType::FireDamageReduction && S.StatType != EARStatType::DirectDamageReduction
					&& S.StatType != EARStatType::DamageOverTimeReduction))
			{ Error = FText::FromString(TEXT("스탯 강화 식별자와 연산 설정을 확인하세요.")); return false; }
		}
		else if (G.Kind != EARRewardKind::Gold)
		{ Error = FText::FromString(TEXT("지원하지 않는 보상 종류입니다.")); return false; }
	}
	TArray<double> Probabilities;
	return UARAcquisitionLibrary::BuildLuckProbabilities(Choices, Luck, V.LuckPercentPerPoint, Probabilities, Error);
}
bool UARRewardSessionComponent::Draw(FARRewardSession& V, int32 ReplaceIndex, FARResolvedReward& Out, FText& Error) const
{
	TArray<FARWeightedChoice> Choices;
	for (const auto& G : FrozenSettings.Groups) Choices.Add(G.Selection);
	TArray<double> Probabilities;
	if (!UARAcquisitionLibrary::BuildLuckProbabilities(Choices,V.Luck,FrozenSettings.LuckPercentPerPoint,Probabilities,Error)) return false;
	const int32 Index = UARAcquisitionLibrary::SelectWeighted(Probabilities,V.Random);
	if (!FrozenSettings.Groups.IsValidIndex(Index)) return false;
	const auto& G = FrozenSettings.Groups[Index];
	Out = FARResolvedReward(); Out.CardId = FGuid::NewGuid(); Out.GroupId = G.Selection.Id;
	if (!UARAcquisitionLibrary::RollMoney(G.Gold,V.Random,Out.Gold)) return false;
	Out.Kind = G.Kind;
	if (G.Kind == EARRewardKind::Relic)
	{
		TArray<UARItemDefinition*> Excluded;
		for (int32 I=0; I<V.Cards.Num(); ++I) if (I != ReplaceIndex && V.Cards[I].Relic) Excluded.Add(V.Cards[I].Relic);
		const auto Candidates = UARAcquisitionLibrary::FindEligibleRelics(Interactor.Get(),G.RelicFilter,Excluded);
		if (Candidates.IsEmpty()) Out.Kind = EARRewardKind::Gold;
		else Out.Relic = Candidates[V.Random.RandRange(0,Candidates.Num()-1)];
	}
	else if (G.Kind == EARRewardKind::Stat)
	{
		bool bDuplicate = false;
		for (int32 I=0; I<V.Cards.Num(); ++I) if (I != ReplaceIndex && V.Cards[I].Kind == EARRewardKind::Stat && V.Cards[I].Stat.RewardId == G.Stat.RewardId) bDuplicate = true;
		if (bDuplicate) Out.Kind = EARRewardKind::Gold; else Out.Stat = G.Stat;
	}
	return true;
}
bool UARRewardSessionComponent::Open(AARPlayerCharacter* P, int32 Seed, FText& Error)
{
	Error = FText::GetEmpty();
	if (bProcessing || (Interactor.IsValid() && Interactor != P)) { Error = FText::FromString(TEXT("다른 요청을 처리 중입니다.")); return false; }
	Interactor = P;
	if (!IsPlayerUsable() || Session.bCompleted || Session.bOutcomeUncertain)
	{ Error = FText::FromString(TEXT("이 상자는 현재 열 수 없습니다.")); return false; }
	if (Session.SessionId.IsValid()) return true;
	TGuardValue<bool> Guard(bProcessing,true);
	const double Luck = P->GetStatsComponent()->GetFinalStat(EARStatType::Luck);
	if (!ValidateSettings(Settings,Luck,Error)) return false;
	FrozenSettings = Settings;
	FARRewardSession Pending; Pending.SessionId = FGuid::NewGuid(); Pending.Luck = Luck; Pending.Random.Initialize(Seed);
	Pending.RerollsRemaining = int32(FMath::Clamp(FMath::FloorToDouble(FMath::Max(0.0,Luck)/Settings.LuckPerReroll),0.0,double(MAX_int32)));
	if (!UARAcquisitionLibrary::RollMoney(Settings.SkipGold,Pending.Random,Pending.SkipGold)) return false;
	for (int32 I=0; I<3; ++I)
	{
		FARResolvedReward Card; if (!Draw(Pending,INDEX_NONE,Card,Error)) return false; Pending.Cards.Add(Card);
	}
	Session = MoveTemp(Pending); bProcessing=false; OnSessionChanged.Broadcast(); return true;
}
FARAcquisitionResult UARRewardSessionComponent::ValidateRequest(FGuid Id, FGuid CardId, int32 Revision) const
{
	if (bProcessing) return Fail(TEXT("Busy"),TEXT("이전 선택을 처리 중입니다."),EARRequestResult::Blocked);
	if (!IsPlayerUsable()) return Fail(TEXT("InvalidPlayer"),TEXT("현재 플레이어는 보상을 받을 수 없습니다."),EARRequestResult::InvalidOwner);
	if (!Id.IsValid() || Session.SessionId != Id || Session.bCompleted || Session.bOutcomeUncertain)
		return Fail(TEXT("StaleSession"),TEXT("이미 종료되었거나 유효하지 않은 상자입니다."),EARRequestResult::StaleRequest);
	if (Revision >= 0 && !Session.Cards.ContainsByPredicate([&](const FARResolvedReward& C) { return C.CardId == CardId && C.Revision == Revision; }))
		return Fail(TEXT("StaleCard"),TEXT("변경되기 전의 선택지입니다."),EARRequestResult::StaleRequest);
	FARAcquisitionResult R; R.Status.Result = EARRequestResult::Success; return R;
}
bool UARRewardSessionComponent::CanChoose(FGuid CardId, FText& Reason) const
{
	const auto R = ValidateRequest(Session.SessionId);
	if (!R.IsSuccess()) { Reason=R.Message; return false; }
	const auto* C = Session.Cards.FindByPredicate([&](const FARResolvedReward& V) { return V.CardId == CardId; });
	if (!C) { Reason=FText::FromString(TEXT("선택지를 찾지 못했습니다.")); return false; }
	if (C->Kind == EARRewardKind::Relic)
	{
		if (!C->Relic) { Reason=FText::FromString(TEXT("유물 정의가 없습니다.")); return false; }
		const auto Items = Interactor->GetLoadoutComponent()->GetLoadoutInventory();
		if (Items.ContainsByPredicate([&](const FARLoadoutItemSnapshot& V) { return V.Definition == C->Relic; }))
		{ Reason=FText::FromString(TEXT("이미 보유한 유물입니다.")); return false; }
		const bool bPassive = C->Relic->GetItemKind() == EARLoadoutItemKind::PassiveRelic;
		const int32 Max = bPassive ? Interactor->GetMaxPassiveRelicCount() : Interactor->GetLoadoutComponent()->MaxActiveRelics;
		int32 Count=0; for (const auto& Item : Items) Count += Item.Kind == C->Relic->GetItemKind() ? 1 : 0;
		if (Max >= 0 && Count >= Max) { Reason=FText::FromString(TEXT("유물 보유 한도가 가득 찼습니다.")); return false; }
	}
	Reason=FText::GetEmpty(); return true;
}
FARAcquisitionResult UARRewardSessionComponent::Reroll(FGuid Id, FGuid CardId, int32 Revision)
{
	const auto Valid = ValidateRequest(Id,CardId,Revision); if (!Valid.IsSuccess()) return Valid;
	if (Session.RerollsRemaining <= 0) return Fail(TEXT("NoRerolls"),TEXT("남은 리롤권이 없습니다."));
	TGuardValue<bool> Guard(bProcessing,true);
	const int32 Index = Session.Cards.IndexOfByPredicate([&](const FARResolvedReward& C) { return C.CardId == CardId; });
	FARRewardSession Pending=Session; FARResolvedReward Card; FText Error;
	if (!Draw(Pending,Index,Card,Error)) { auto R=Fail(TEXT("DrawFailed"),TEXT("보상 설정을 확인하세요.")); if (!Error.IsEmpty()) R.Message=Error; return R; }
	Card.CardId = CardId; Card.Revision = Revision+1; Pending.Cards[Index]=Card; --Pending.RerollsRemaining;
	Session=MoveTemp(Pending); bProcessing=false; OnSessionChanged.Broadcast(); return Valid;
}
FARAcquisitionResult UARRewardSessionComponent::Choose(FGuid Id, FGuid CardId, int32 Revision)
{
	const auto Valid=ValidateRequest(Id,CardId,Revision); if (!Valid.IsSuccess()) return Valid;
	FText Reason; if (!CanChoose(CardId,Reason)) { auto R=Fail(TEXT("CannotChoose"),TEXT("현재 선택할 수 없습니다.")); R.Message=Reason; return R; }
	TGuardValue<bool> Guard(bProcessing,true);
	const auto Card=*Session.Cards.FindByPredicate([&](const FARResolvedReward& C) { return C.CardId == CardId; });
	auto R=Interactor->GetAcquisitionComponent()->ExecuteReward(Card,0,FGuid::NewGuid());
	if (R.IsSuccess()) Session.bCompleted=true;
	if (!R.bOutcomeKnown) Session.bOutcomeUncertain=true;
	bProcessing=false; OnSessionChanged.Broadcast(); return R;
}
FARAcquisitionResult UARRewardSessionComponent::Skip(FGuid Id)
{
	const auto Valid=ValidateRequest(Id); if (!Valid.IsSuccess()) return Valid;
	TGuardValue<bool> Guard(bProcessing,true);
	FARResolvedReward Gold; Gold.Kind=EARRewardKind::Gold; Gold.CardId=Id; Gold.Gold=Session.SkipGold;
	auto R=Interactor->GetAcquisitionComponent()->ExecuteReward(Gold,0,FGuid::NewGuid());
	if (R.IsSuccess()) Session.bCompleted=true;
	if (!R.bOutcomeKnown) Session.bOutcomeUncertain=true;
	bProcessing=false; OnSessionChanged.Broadcast(); return R;
}
void UARRewardSessionComponent::Capture(FARRewardSession& Out, FARRewardChestSettings& OutSettings) const { Out=Session; OutSettings=FrozenSettings; }
bool UARRewardSessionComponent::Restore(const FARRewardSession& Value, const FARRewardChestSettings& ValueSettings)
{
	if (bProcessing || Value.Cards.Num() != 3 || !Value.SessionId.IsValid() || Value.RerollsRemaining < 0 || Value.SkipGold < 0) return false;
	FText Error; if (!ValidateSettings(ValueSettings,Value.Luck,Error)) return false;
	TSet<FGuid> Ids;
	for (const auto& C : Value.Cards) { if (!C.CardId.IsValid() || Ids.Contains(C.CardId) || C.Revision < 0 || C.Gold < 0) return false; Ids.Add(C.CardId); }
	Session=Value; FrozenSettings=ValueSettings; Interactor.Reset(); OnSessionChanged.Broadcast(); return true;
}
