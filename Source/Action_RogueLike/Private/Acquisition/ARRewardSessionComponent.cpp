#include "Acquisition/ARRewardSessionComponent.h"
#include "Foundation/Components/ARStatsComponent.h"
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
			const auto Invalid = [](const FARRewardStatDefinition& Def)
			{
				const auto& S = Def.Modifier;
				return Def.RewardId.IsNone() || !FMath::IsFinite(S.Value) || uint8(S.StatType) >= uint8(EARStatType::Count)
					|| S.bStackOnly || S.bGuaranteeInvulnerability || S.bGuaranteeEvasion || S.StackGroupHandle.IsValid()
					|| uint8(S.Operation) > uint8(EARStatModifierOperation::PermanentFlat)
					|| (S.Operation == EARStatModifierOperation::IndependentDamageReduction && !UARStatsComponent::UsesIndependentStacking(S.StatType))
					|| !FMath::IsFinite(Def.PoolWeight) || Def.PoolWeight < 0
					|| Def.AlsoStats.ContainsByPredicate([&S](EARStatType T) { return uint8(T) >= uint8(EARStatType::Count) || T == S.StatType
						|| (S.Operation == EARStatModifierOperation::IndependentDamageReduction && !UARStatsComponent::UsesIndependentStacking(T)); });
			};
			bool bBad = G.StatsPerCard < 1 || G.StatsPerCard > 2 || (G.StatPool.IsEmpty() && (Invalid(G.Stat) || G.StatsPerCard != 1));
			TSet<FName> PoolIds; TSet<uint8> PoolTypes;
			for (const auto& Def : G.StatPool)
			{
				bBad |= Invalid(Def) || PoolIds.Contains(Def.RewardId);
				PoolIds.Add(Def.RewardId); if (Def.PoolWeight > 0) PoolTypes.Add(uint8(Def.Modifier.StatType));
			}
			if (!G.StatPool.IsEmpty() && PoolTypes.Num() < G.StatsPerCard) bBad = true;
			if (bBad) { Error = FText::FromString(TEXT("스탯 강화 식별자 · 연산 · 후보 목록 · 카드당 스탯 수를 확인하세요.")); return false; }
		}
		else if (G.Kind != EARRewardKind::Gold)
		{ Error = FText::FromString(TEXT("지원하지 않는 보상 종류입니다.")); return false; }
	}
	if (!V.GuaranteedGroupId.IsNone() && !Ids.Contains(V.GuaranteedGroupId))
	{ Error = FText::FromString(TEXT("확정 카드 그룹 식별자가 보상 그룹 목록에 없습니다.")); return false; }
	TArray<double> Probabilities;
	return UARAcquisitionLibrary::BuildLuckProbabilities(Choices, Luck, V.LuckPercentPerPoint, Probabilities, Error);
}
bool UARRewardSessionComponent::PickStats(const FARRewardGroupDefinition& G, const FARRewardSession& V, int32 ReplaceIndex,
	FRandomStream* Random, TArray<FARRewardStatDefinition>& Out)
{
	Out.Reset();
	TSet<FName> Taken;
	for (int32 I=0; I<V.Cards.Num(); ++I)
	{
		if (I == ReplaceIndex || V.Cards[I].Kind != EARRewardKind::Stat) continue;
		Taken.Add(V.Cards[I].Stat.RewardId); for (const auto& E : V.Cards[I].ExtraStats) Taken.Add(E.RewardId);
	}
	if (G.StatPool.IsEmpty())
	{
		if (Taken.Contains(G.Stat.RewardId)) return false;
		Out.Add(G.Stat); return true;
	}
	// Distinct stat types per card; at most one special stat per card (0.10.0.7 bundle cards).
	bool bSpecialUsed = false; TSet<uint8> Types;
	for (int32 N=0; N<G.StatsPerCard; ++N)
	{
		TArray<int32> Options; TArray<double> Weights;
		for (int32 I=0; I<G.StatPool.Num(); ++I)
		{
			const auto& D = G.StatPool[I];
			if (D.PoolWeight <= 0 || Taken.Contains(D.RewardId) || (D.bSpecial && bSpecialUsed)) continue;
			if (Types.Contains(uint8(D.Modifier.StatType)) || D.AlsoStats.ContainsByPredicate([&Types](EARStatType T) { return Types.Contains(uint8(T)); })) continue;
			Options.Add(I); Weights.Add(D.PoolWeight);
		}
		if (Options.IsEmpty()) { Out.Reset(); return false; }
		int32 Pick = 0;
		if (Random) { Pick = UARAcquisitionLibrary::SelectWeighted(Weights, *Random); if (!Options.IsValidIndex(Pick)) { Out.Reset(); return false; } }
		const auto& D = G.StatPool[Options[Pick]];
		Out.Add(D); Taken.Add(D.RewardId); Types.Add(uint8(D.Modifier.StatType)); bSpecialUsed |= D.bSpecial;
		for (const EARStatType T : D.AlsoStats) Types.Add(uint8(T));
	}
	return true;
}
bool UARRewardSessionComponent::Draw(FARRewardSession& V, int32 ReplaceIndex, bool bGuaranteedSlot, FARResolvedReward& Out, FText& Error) const
{
	TArray<UARItemDefinition*> Excluded;
	for (int32 I=0; I<V.Cards.Num(); ++I) if (I != ReplaceIndex && V.Cards[I].Relic) Excluded.Add(V.Cards[I].Relic);
	TMap<int32, TArray<UARItemDefinition*>> RelicCandidates;
	const auto HasContent = [&](int32 Index)
	{
		const auto& G = FrozenSettings.Groups[Index];
		if (G.Kind == EARRewardKind::Relic)
		{
			if (!RelicCandidates.Contains(Index)) RelicCandidates.Add(Index, UARAcquisitionLibrary::FindEligibleRelics(Interactor.Get(),G.RelicFilter,Excluded));
			return !RelicCandidates[Index].IsEmpty();
		}
		TArray<FARRewardStatDefinition> Unused;
		return G.Kind != EARRewardKind::Stat || PickStats(G, V, ReplaceIndex, nullptr, Unused);
	};
	int32 Index = INDEX_NONE;
	if (bGuaranteedSlot)
		Index = FrozenSettings.Groups.IndexOfByPredicate([&](const FARRewardGroupDefinition& G) { return G.Selection.Id == FrozenSettings.GuaranteedGroupId; });
	else
	{
		TArray<FARWeightedChoice> Choices;
		for (const auto& G : FrozenSettings.Groups) Choices.Add(G.Selection);
		TArray<double> Probabilities;
		if (!UARAcquisitionLibrary::BuildLuckProbabilities(Choices,V.Luck,FrozenSettings.LuckPercentPerPoint,Probabilities,Error)) return false;
		// Groups that cannot produce a card right now (no eligible relic, every stat already shown) are left out of this draw.
		// When nothing has content the original weights stand and the chosen group falls back to gold only.
		TArray<double> WithContent = Probabilities; double Sum = 0;
		for (int32 I=0; I<WithContent.Num(); ++I) { if (WithContent[I] > 0 && !HasContent(I)) WithContent[I] = 0; Sum += WithContent[I]; }
		Index = UARAcquisitionLibrary::SelectWeighted(Sum > 0 ? WithContent : Probabilities, V.Random);
	}
	if (!FrozenSettings.Groups.IsValidIndex(Index)) return false;
	const auto& G = FrozenSettings.Groups[Index];
	Out = FARResolvedReward(); Out.CardId = FGuid::NewGuid(); Out.GroupId = G.Selection.Id; Out.bGuaranteed = bGuaranteedSlot;
	if (!UARAcquisitionLibrary::RollMoney(G.Gold,V.Random,Out.Gold)) return false;
	Out.Kind = G.Kind;
	if (G.Kind == EARRewardKind::Relic)
	{
		HasContent(Index);
		const auto& Candidates = RelicCandidates[Index];
		if (Candidates.IsEmpty()) Out.Kind = EARRewardKind::Gold;
		else Out.Relic = Candidates[V.Random.RandRange(0,Candidates.Num()-1)];
	}
	else if (G.Kind == EARRewardKind::Stat)
	{
		TArray<FARRewardStatDefinition> Picked;
		if (!PickStats(G, V, ReplaceIndex, &V.Random, Picked)) Out.Kind = EARRewardKind::Gold;
		else { Out.Stat = Picked[0]; for (int32 I=1; I<Picked.Num(); ++I) Out.ExtraStats.Add(Picked[I]); }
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
		// Slot 0 is the guaranteed card (0.10.0.7: one passive relic per chest) when the settings name a group.
		FARResolvedReward Card; if (!Draw(Pending,INDEX_NONE,I == 0 && !Settings.GuaranteedGroupId.IsNone(),Card,Error)) return false; Pending.Cards.Add(Card);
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
	if (!Pending.Cards.IsValidIndex(Index)) return Fail(TEXT("StaleCard"),TEXT("변경되기 전의 선택지입니다."),EARRequestResult::StaleRequest);
	if (!Draw(Pending,Index,Pending.Cards[Index].bGuaranteed && !FrozenSettings.GuaranteedGroupId.IsNone(),Card,Error)) { auto R=Fail(TEXT("DrawFailed"),TEXT("보상 설정을 확인하세요.")); if (!Error.IsEmpty()) R.Message=Error; return R; }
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
