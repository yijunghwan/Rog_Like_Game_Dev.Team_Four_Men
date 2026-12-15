#include "Acquisition/ARAcquisitionLibrary.h"
#include "Acquisition/ARRewardAssetCache.h"
#include "Engine/World.h"
#include "Foundation/Blueprint/ARItemCatalogBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARLoadoutComponent.h"
#include "Foundation/Items/ARItemDefinition.h"

namespace ARAcquisitionMath
{
	TArray<FString> UniqueTags(const FARItemTagFilter& Filter)
	{
		TArray<FString> Tags;
		for (const FString& Tag : Filter.Tags)
		{
			const FString Key = Tag.TrimStartAndEnd().ToLower();
			if (!Key.IsEmpty()) Tags.AddUnique(Key);
		}
		return Tags;
	}
}

bool UARAcquisitionLibrary::BuildLuckProbabilities(const TArray<FARWeightedChoice>& Choices, double Luck,
	double Rate, TArray<double>& Probabilities, FText& Error)
{
	Probabilities.Reset(); Error = FText::GetEmpty();
	const auto Fail = [&Error, &Probabilities](const TCHAR* Message)
	{
		Probabilities.Reset(); Error = FText::FromString(Message); return false;
	};
	if (Choices.IsEmpty() || !FMath::IsFinite(Luck) || !FMath::IsFinite(Rate) || Rate < 0)
		return Fail(TEXT("후보 목록과 행운/증가량 설정을 확인하세요."));
	double Total = 0;
	for (const auto& C : Choices)
	{
		if (!FMath::IsFinite(C.Weight) || C.Weight < 0 || !FMath::IsFinite(C.MinimumPercent)
			|| C.MinimumPercent < 0 || C.MinimumPercent > 100)
			return Fail(TEXT("가중치와 최소 등장 확률은 유효한 양의 범위여야 합니다."));
		Total += C.Weight;
	}
	if (!FMath::IsFinite(Total) || Total <= 0) return Fail(TEXT("기본 가중치 합계가 0보다 커야 합니다."));
	TArray<double> Base;
	int32 EnhancedCount = 0;
	for (const auto& C : Choices)
	{
		const double P = 100 * (C.Weight / Total);
		if (P + 1e-9 < C.MinimumPercent) return Fail(TEXT("최소 등장 확률이 기본 확률보다 높습니다."));
		Base.Add(P); EnhancedCount += C.bLuckEnhanced ? 1 : 0;
	}
	Probabilities = Base;
	if (EnhancedCount == 0 || Luck == 0 || Rate == 0) return true;
	// 0.10.0.7: luck adds Luck x Rate to the *weight* of each enhanced candidate (70/30/10, silver+gold, luck 1 -> 70/31/11).
	// A candidate whose base weight is 0 stays disabled. Negative luck subtracts, never below 0.
	const double Delta = Luck * Rate;
	if (!FMath::IsFinite(Delta)) return Fail(TEXT("행운 보정 결과가 유효한 수치 범위를 벗어났습니다."));
	TArray<double> Weights; double Adjusted = 0;
	for (const auto& C : Choices)
	{
		const double W = C.bLuckEnhanced && C.Weight > 0 ? FMath::Max(0.0, C.Weight + Delta) : C.Weight;
		Weights.Add(W); Adjusted += W;
	}
	if (!FMath::IsFinite(Adjusted)) return Fail(TEXT("행운 보정 결과가 유효한 수치 범위를 벗어났습니다."));
	if (Adjusted <= 0) return true;
	// Minimum percent floors: candidates below their floor are pinned there, the rest share what remains by weight.
	TArray<bool> Pinned; Pinned.Init(false, Choices.Num());
	for (int32 Pass = 0; Pass <= Choices.Num(); ++Pass)
	{
		double PinnedPercent = 0, FreeWeight = 0;
		for (int32 I = 0; I < Choices.Num(); ++I)
			if (Pinned[I]) PinnedPercent += Choices[I].MinimumPercent; else FreeWeight += Weights[I];
		bool bChanged = false;
		for (int32 I = 0; I < Choices.Num(); ++I)
		{
			if (Pinned[I]) { Probabilities[I] = Choices[I].MinimumPercent; continue; }
			Probabilities[I] = FreeWeight > 0 ? FMath::Max(0.0, 100 - PinnedPercent) * (Weights[I] / FreeWeight) : 0;
		}
		for (int32 I = 0; I < Choices.Num(); ++I)
			if (!Pinned[I] && Probabilities[I] + 1e-9 < Choices[I].MinimumPercent) { Pinned[I] = true; bChanged = true; }
		if (!bChanged) break;
	}
	return true;
}

int32 UARAcquisitionLibrary::SelectWeighted(const TArray<double>& Probabilities, FRandomStream& Random)
{
	double Sum = 0;
	for (double P : Probabilities)
	{
		if (!FMath::IsFinite(P) || P < 0) return INDEX_NONE;
		Sum += P;
	}
	if (!FMath::IsFinite(Sum) || Sum <= 0) return INDEX_NONE;
	const double Draw = (double(Random.GetUnsignedInt()) / 4294967296.0) * Sum;
	double Accumulated = 0; int32 LastPositive = INDEX_NONE;
	for (int32 I = 0; I < Probabilities.Num(); ++I)
	{
		if (Probabilities[I] <= 0) continue;
		LastPositive = I; Accumulated += Probabilities[I];
		if (Draw < Accumulated) return I;
	}
	return LastPositive;
}

bool UARAcquisitionLibrary::ValidateTagFilter(const FARItemTagFilter& Filter, FText& Error)
{
	const auto Tags = ARAcquisitionMath::UniqueTags(Filter);
	if (!Filter.TypeFilter.IsValid() || Tags.IsEmpty() || Filter.MinimumMatches < 1 || Filter.MinimumMatches > Tags.Num())
	{
		Error = FText::FromString(TEXT("아이템 종류와 중복을 제외한 검색 태그 수/최소 일치 수를 확인하세요."));
		return false;
	}
	Error = FText::GetEmpty(); return true;
}

bool UARAcquisitionLibrary::MatchesItemFilter(const UARItemDefinition* Definition, const FARItemTagFilter& Filter)
{
	FText Error;
	if (!Definition || !ValidateTagFilter(Filter, Error) || Definition->ItemTypeTag != Filter.TypeFilter) return false;
	// 0.10.0.7 1-C: "Excluded" 태그 DA는 어떤 보상 풀에도 나오지 않는다(에셋 · 구현은 보존).
	if (Definition->HasAdditionalTag(TEXT("Excluded"))) return false;
	// 0.10.0.7 5부 N134: "Pool.<이름>" 태그가 있는 DA는 그 태그를 검색 태그에 적은 보상 그룹에서만 나온다
	const TArray<FString> FilterTags = ARAcquisitionMath::UniqueTags(Filter);
	for (const FString& Tag : Definition->AdditionalTags)
		if (Tag.StartsWith(TEXT("Pool.")) && !FilterTags.Contains(Tag)) return false;
	int32 Matches = 0;
	for (const auto& Tag : ARAcquisitionMath::UniqueTags(Filter)) Matches += Definition->HasAdditionalTag(Tag) ? 1 : 0;
	return Matches >= Filter.MinimumMatches;
}

TArray<UARItemDefinition*> UARAcquisitionLibrary::FindEligibleRelics(const AARPlayerCharacter* Player,
	const FARItemTagFilter& Filter, const TArray<UARItemDefinition*>& Excluded)
{
	TArray<UARItemDefinition*> Result;
	FText Error;
	if (!IsValid(Player) || !ValidateTagFilter(Filter, Error)) return Result;
	TSet<const UARItemDefinition*> Rejected;
	for (const auto* D : Excluded) Rejected.Add(D);
	for (const auto& Item : Player->GetLoadoutComponent()->GetLoadoutInventory()) Rejected.Add(Item.Definition);
	TSet<UARItemDefinition*> Visited;
	const auto* Cache=Player->GetWorld()?Player->GetWorld()->GetSubsystem<UARRewardAssetCache>():nullptr;
	if (Cache && Cache->HasCatalog())
	{
		for (const auto& Entry:Cache->GetDefinitions())
			if (auto* D=Entry.Get(); D && !Rejected.Contains(D) && MatchesItemFilter(D,Filter)) Result.Add(D);
	}
	else for (const FString& Tag : ARAcquisitionMath::UniqueTags(Filter))
	{
		for (auto* D : UARItemCatalogBlueprintLibrary::FindItemsByAdditionalTag(Tag, Filter.TypeFilter))
		{
			if (!Visited.Contains(D) && !Rejected.Contains(D) && MatchesItemFilter(D, Filter)) Result.Add(D);
			Visited.Add(D);
		}
	}
	Result.Sort([](const UARItemDefinition& A, const UARItemDefinition& B) { return A.GetPathName() < B.GetPathName(); });
	return Result;
}

bool UARAcquisitionLibrary::RollMoney(const FARMoneyRange& Range, FRandomStream& Random, int32& Gold)
{
	Gold = 0;
	if (Range.Minimum < 0 || Range.Maximum < Range.Minimum) return false;
	const uint64 Count = uint64(Range.Maximum) - uint64(Range.Minimum) + 1;
	const uint64 Limit = (uint64(1) << 32) / Count * Count;
	uint64 Value;
	do { Value = Random.GetUnsignedInt(); } while (Value >= Limit);
	Gold = int32(int64(Range.Minimum) + int64(Value % Count));
	return true;
}

FText UARAcquisitionLibrary::GetRewardStatName(const FARResolvedReward& Card)
{
	if (Card.ExtraStats.IsEmpty()) return Card.Stat.Name;
	FString Out=Card.Stat.Name.ToString();
	for (const auto& Extra:Card.ExtraStats) Out+=TEXT(" · ")+Extra.Name.ToString();
	return FText::FromString(Out);
}
FText UARAcquisitionLibrary::GetRewardStatDescription(const FARResolvedReward& Card)
{
	if (Card.ExtraStats.IsEmpty()) return Card.Stat.Description;
	FString Out=Card.Stat.Description.ToString();
	for (const auto& Extra:Card.ExtraStats)
		if (!Extra.Description.IsEmpty()) Out+=(Out.IsEmpty()?TEXT(""):TEXT("\n"))+Extra.Description.ToString();
	return FText::FromString(Out);
}
