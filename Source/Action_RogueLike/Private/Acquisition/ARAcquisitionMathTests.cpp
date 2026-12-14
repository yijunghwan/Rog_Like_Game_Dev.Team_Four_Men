#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
#include "Misc/AutomationTest.h"
#include "Acquisition/ARAcquisitionLibrary.h"
#include "Foundation/Core/ARGameplayTags.h"
#include "Foundation/Items/ARItemDefinition.h"
#include <limits>

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARLuckProbabilityTest, "AR.Acquisition.Selection.LuckAndFloors",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARLuckProbabilityTest::RunTest(const FString& Parameters)
{
	// 0.10.0.7: luck adds to the weights of enhanced candidates.
	TArray<FARWeightedChoice> C; C.SetNum(3);
	C[0].Weight = 70; C[1].Weight = 30; C[1].bLuckEnhanced = true; C[2].Weight = 10; C[2].bLuckEnhanced = true;
	TArray<double> P; FText Error;
	TestTrue(TEXT("Valid base weights"), UARAcquisitionLibrary::BuildLuckProbabilities(C, 0, 1, P, Error));
	TestTrue(TEXT("Base ratio"), FMath::IsNearlyEqual(P[0], 7000.0 / 110) && FMath::IsNearlyEqual(P[2], 1000.0 / 110));
	TestTrue(TEXT("Luck 1"), UARAcquisitionLibrary::BuildLuckProbabilities(C, 1, 1, P, Error));
	TestTrue(TEXT("70/31/11 weights"), FMath::IsNearlyEqual(P[0], 7000.0 / 112) && FMath::IsNearlyEqual(P[1], 3100.0 / 112) && FMath::IsNearlyEqual(P[2], 1100.0 / 112));
	TestTrue(TEXT("Rate scales the added weight"), UARAcquisitionLibrary::BuildLuckProbabilities(C, 2, 5, P, Error));
	TestTrue(TEXT("70/40/20 weights"), FMath::IsNearlyEqual(P[0], 7000.0 / 130) && FMath::IsNearlyEqual(P[1], 4000.0 / 130));
	TestTrue(TEXT("Huge luck"), UARAcquisitionLibrary::BuildLuckProbabilities(C, 1000000, 1, P, Error));
	TestTrue(TEXT("Enhanced share approaches but never takes all"), P[0] > 0 && P[0] < 0.01 && FMath::IsNearlyEqual(P[1], P[2], 0.01));
	TestTrue(TEXT("Negative luck"), UARAcquisitionLibrary::BuildLuckProbabilities(C, -20, 1, P, Error));
	TestTrue(TEXT("Negative luck subtracts, floored at 0"), FMath::IsNearlyEqual(P[0], 7000.0 / 80) && FMath::IsNearlyEqual(P[2], 0.0));
	for (auto& Choice : C) Choice.bLuckEnhanced = true;
	TestTrue(TEXT("All enhanced"), UARAcquisitionLibrary::BuildLuckProbabilities(C, 10, 1, P, Error));
	TestTrue(TEXT("All enhanced still adds to every weight"), FMath::IsNearlyEqual(P[0], 8000.0 / 140) && FMath::IsNearlyEqual(P[2], 2000.0 / 140));
	C[0].Weight = 0;
	TestTrue(TEXT("Zero weight"), UARAcquisitionLibrary::BuildLuckProbabilities(C, 10, 1, P, Error));
	TestTrue(TEXT("Zero-weight candidate stays disabled"), FMath::IsNearlyEqual(P[0], 0.0) && FMath::IsNearlyEqual(P[1], 40.0 / 60 * 100));
	// Floors: a non-enhanced candidate is pinned at its minimum, the rest share by weight.
	C[0].Weight = 70; C[0].bLuckEnhanced = false; C[0].MinimumPercent = 50;
	TestTrue(TEXT("Floor"), UARAcquisitionLibrary::BuildLuckProbabilities(C, 100, 1, P, Error));
	TestTrue(TEXT("Low candidate respects floor"), FMath::IsNearlyEqual(P[0], 50.0));
	TestTrue(TEXT("Remainder shared by weight 130:110"), FMath::IsNearlyEqual(P[1], 50.0 * 130 / 240) && FMath::IsNearlyEqual(P[2], 50.0 * 110 / 240));
	C[0].MinimumPercent = 70;
	TestFalse(TEXT("Impossible floor rejected"), UARAcquisitionLibrary::BuildLuckProbabilities(C, 0, 1, P, Error));
	TestTrue(TEXT("Failed output cleared"), P.IsEmpty());
	C[0].MinimumPercent = 0; C[1].Weight = std::numeric_limits<double>::quiet_NaN();
	TestFalse(TEXT("Non-finite weight rejected"), UARAcquisitionLibrary::BuildLuckProbabilities(C, 1, 1, P, Error));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARSelectionReplayTest, "AR.Acquisition.Selection.WeightedReplayAndMoney",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARSelectionReplayTest::RunTest(const FString& Parameters)
{
	const TArray<double> P = {2, 5, 1, 0};
	FRandomStream A(127), B(127); int32 Counts[4] = {};
	for (int32 I = 0; I < 16000; ++I)
	{
		const int32 X = UARAcquisitionLibrary::SelectWeighted(P, A);
		const int32 Y = UARAcquisitionLibrary::SelectWeighted(P, B);
		if (X != Y || X < 0 || X > 2) { AddError(TEXT("Seed replay or zero-weight exclusion failed")); return false; }
		++Counts[X];
	}
	TestTrue(TEXT("2:5:1 distribution"), FMath::Abs(Counts[0] - 4000) < 400 && FMath::Abs(Counts[1] - 10000) < 500 && FMath::Abs(Counts[2] - 2000) < 300);
	TestEqual(TEXT("Zero weight never chosen"), Counts[3], 0);
	TestEqual(TEXT("Empty weights fail"), UARAcquisitionLibrary::SelectWeighted({}, A), INDEX_NONE);
	FARMoneyRange Range; Range.Minimum = 15; Range.Maximum = 21; int32 Money;
	for (int32 I = 0; I < 1000; ++I)
	{
		if (!UARAcquisitionLibrary::RollMoney(Range, A, Money) || Money < 15 || Money > 21) { AddError(TEXT("Money outside configured range")); return false; }
	}
	Range.Minimum = Range.Maximum = 27;
	TestTrue(TEXT("Fixed amount allowed"), UARAcquisitionLibrary::RollMoney(Range, A, Money) && Money == 27);
	Range.Minimum = -1;
	TestFalse(TEXT("Negative money range rejected"), UARAcquisitionLibrary::RollMoney(Range, A, Money));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARMultiTagFilterTest, "AR.Acquisition.Selection.MultipleTags",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARMultiTagFilterTest::RunTest(const FString& Parameters)
{
	auto* D = NewObject<UARItemDefinition>();
	D->ItemTypeTag = ARGameplayTags::Item_Type_PassiveRelic; D->AdditionalTags = {TEXT("Tier1"), TEXT(" Fire ")};
	FARItemTagFilter F; F.TypeFilter = D->ItemTypeTag;
	F.Tags = {TEXT(" tier1 "), TEXT("TIER1"), TEXT("fire"), TEXT("wind")};
	F.MinimumMatches = 2;
	TestTrue(TEXT("Canonical duplicates count once; two real matches"), UARAcquisitionLibrary::MatchesItemFilter(D, F));
	F.MinimumMatches = 3;
	TestFalse(TEXT("Duplicate spelling cannot inflate count"), UARAcquisitionLibrary::MatchesItemFilter(D, F));
	F.Tags = {TEXT("Tier1"), TEXT("fire")}; F.MinimumMatches = 2;
	TestTrue(TEXT("All tags AND"), UARAcquisitionLibrary::MatchesItemFilter(D, F));
	F.TypeFilter = ARGameplayTags::Item_Type_ActiveRelic;
	TestFalse(TEXT("Item type remains an exact filter"), UARAcquisitionLibrary::MatchesItemFilter(D, F));
	F.Tags.Reset(); FText Error;
	TestFalse(TEXT("Empty search rejected"), UARAcquisitionLibrary::ValidateTagFilter(F, Error));
	return true;
}
#endif
