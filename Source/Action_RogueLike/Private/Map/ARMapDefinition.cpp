#include "Map/ARMapDefinition.h"

bool UARMapRoomDefinition::CollectRules(TArray<FARMapSpawnRule>& Out, FARMapFailure& Failure) const
{
	Out = SpawnRules;
	TSet<const UARMapSpawnPattern*> SeenPatterns;
	for (const UARMapSpawnPattern* Pattern : SharedPatterns)
	{
		if (!Pattern) { Failure = FARMapFailure::Make(TEXT("InputInvalid"),TEXT("공유 소환 패턴 참조가 없습니다."),VariantId); return false; }
		if (!SeenPatterns.Contains(Pattern)) { Out.Append(Pattern->Rules); SeenPatterns.Add(Pattern); }
	}
	TSet<FName> Ids;
	for (const auto& Rule : Out)
	{
		if (Rule.RuleId.IsNone() || Ids.Contains(Rule.RuleId))
		{ Failure = FARMapFailure::Make(TEXT("RuleConflict"),TEXT("소환 규칙 ID가 비어 있거나 중복됐습니다."),Rule.RuleId); return false; }
		Ids.Add(Rule.RuleId);
	}
	return true;
}

bool UARMapRoomDefinition::ValidateDefinition(FARMapFailure& Failure) const
{
	Failure = {};
	auto Fail = [&](const TCHAR* Text, FName Subject = NAME_None)
	{ Failure = FARMapFailure::Make(TEXT("InputInvalid"),Text,Subject.IsNone() ? VariantId : Subject); return false; };
	auto Chance = [](double V) { return FMath::IsFinite(V) && V >= 0 && V <= 1; };
	auto LimitValid = [](const FARMapQuotaDefinition& Q)
	{ return (!Q.bUseMaxTotal || Q.MaxTotal >= 0) && (!Q.bUseMaxAlive || Q.MaxAlive >= 0); };
	auto SafetyValid = [](const FARMapPlacementSafety& S)
	{ return FMath::IsFinite(S.SearchRadiusCm) && S.SearchRadiusCm >= 0 && S.CandidateLimit > 0 && S.CandidateLimit <= 1024 && FMath::IsFinite(S.ClearanceCm) && S.ClearanceCm >= 0; };
	if (VariantId.IsNone() || uint8(RoomKind) > 8 || RoomHostClass.IsNull()) return Fail(TEXT("방 ID·유형·호스트 클래스를 확인하세요."));
	if (!Chance(ClearReward.SpawnChance) || !SafetyValid(ClearReward.Safety) || (ClearReward.SpawnChance > 0 && ClearReward.ActorClass.IsNull())) return Fail(TEXT("클리어 보상 확률·클래스·안전 배치를 확인하세요."));
	for (const auto& Extra : ExtraClearRewards)
		if (Extra.ActorClass.IsNull() || !SafetyValid(Extra.Safety) || Extra.LocationOffset.ContainsNaN()) return Fail(TEXT("추가 클리어 보상의 클래스·안전 배치·오프셋을 확인하세요."));
	TSet<FName> QuotaIds;
	for (const auto& Q : Quotas)
	{
		if (Q.QuotaId.IsNone() || QuotaIds.Contains(Q.QuotaId) || !LimitValid(Q)) return Fail(TEXT("공유 제한 ID·최대 수를 확인하세요."),Q.QuotaId);
		QuotaIds.Add(Q.QuotaId);
	}
	TArray<FARMapSpawnRule> Rules;
	if (!CollectRules(Rules,Failure)) return false;
	for (const auto& R : Rules)
	{
		if (!Chance(R.SpawnChance) || R.RequestedCount < 0 || R.RequestedCount > 4096 || R.MinimumCount < 0 || R.MinimumCount > R.RequestedCount || !LimitValid(R.Limit) || !SafetyValid(R.Safety)) return Fail(TEXT("소환 확률·요청/최소 수(요청당 안전 한도 4096)·제한·안전 배치를 확인하세요."),R.RuleId);
		if (R.DeathRewardMode == EARMapDeathRewardMode::Override && (!Chance(R.DeathReward.SpawnChance) || !SafetyValid(R.DeathReward.Safety) || (R.DeathReward.SpawnChance > 0 && R.DeathReward.ActorClass.IsNull()))) return Fail(TEXT("별도 처치 보상 확률·클래스·안전 설정을 확인하세요."),R.RuleId);
		if (R.RequestedCount > 0 && R.SpawnChance > 0)
		{
			bool Positive = false;
			for (const auto& C : R.Candidates)
			{
				if (C.EnemyClass.IsNull() || !FMath::IsFinite(C.Weight) || C.Weight < 0) return Fail(TEXT("적 후보 클래스와 가중치를 확인하세요."),R.RuleId);
				Positive |= C.Weight > 0;
			}
			if (!Positive) return Fail(TEXT("소환할 적 후보의 양수 가중치가 없습니다."),R.RuleId);
		}
		for (FName Q : R.SharedQuotaIds) if (!QuotaIds.Contains(Q)) return Fail(TEXT("공유 제한 ID의 정의가 없습니다."),Q);
		TSet<FName> MarkerIds;
		for (FName M : R.MarkerIds)
		{
			if (M.IsNone() || MarkerIds.Contains(M)) return Fail(TEXT("규칙의 소환점 ID가 비어 있거나 중복됐습니다."),R.RuleId);
			MarkerIds.Add(M);
		}
	}
	TMap<FName,int32> WaveIds;
	for (int32 I = 0; I < Waves.Num(); ++I)
	{
		const auto& W = Waves[I];
		if (W.WaveId.IsNone() || WaveIds.Contains(W.WaveId) || !FMath::IsFinite(W.DelaySeconds) || W.DelaySeconds < 0 || !FMath::IsFinite(W.StartOffsetSeconds) || W.StartOffsetSeconds < 0) return Fail(TEXT("웨이브 ID·지연 시간을 확인하세요."),W.WaveId);
		WaveIds.Add(W.WaveId,I);
		TSet<FName> Used;
		for (FName R : W.SpawnRuleIds)
		{
			if (Used.Contains(R) || !Rules.ContainsByPredicate([&](const auto& Rule) { return Rule.RuleId == R; })) return Fail(TEXT("웨이브의 소환 규칙이 중복됐거나 없습니다."),R);
			Used.Add(R);
		}
	}
	for (int32 I = 0; I < Waves.Num(); ++I)
	{
		TSet<int32> Seen; int32 Current = I;
		while (Waves[Current].StartCondition == EARMapWaveStart::PreviousWave)
		{
			if (Seen.Contains(Current)) return Fail(TEXT("선행 웨이브 참조가 순환합니다."),Waves[I].WaveId);
			Seen.Add(Current); const int32* Previous = WaveIds.Find(Waves[Current].PreviousWaveId);
			if (!Previous) return Fail(TEXT("선행 웨이브가 없습니다."),Waves[Current].WaveId);
			Current = *Previous;
		}
	}
	if (bUseCombat && Waves.IsEmpty()) return Fail(TEXT("전투 방에는 하나 이상의 웨이브가 필요합니다."));
	return true;
}
