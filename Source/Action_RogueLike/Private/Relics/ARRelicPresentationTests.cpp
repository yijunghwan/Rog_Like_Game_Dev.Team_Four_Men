#include "Relics/ARRelicPresentation.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicPresentationParseTest, "AR.Relics.Presentation.TierAndSetTags", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicPresentationParseTest::RunTest(const FString&)
{
	TestEqual(TEXT("T3 tag"), UARRelicPresentationLibrary::ParseTier({ TEXT("Set.S10"), TEXT("T3") }), 3);
	TestEqual(TEXT("whitespace and case"), UARRelicPresentationLibrary::ParseTier({ TEXT(" t4 ") }), 4);
	TestEqual(TEXT("old Tier1 labels are not tiers"), UARRelicPresentationLibrary::ParseTier({ TEXT("Tier1"), TEXT("Fire") }), 0);
	TestEqual(TEXT("no tags"), UARRelicPresentationLibrary::ParseTier({}), 0);
	TestEqual(TEXT("set id"), UARRelicPresentationLibrary::ParseSetId({ TEXT("T1"), TEXT("Set.S07") }), FName(TEXT("S07")));
	TestEqual(TEXT("set id case"), UARRelicPresentationLibrary::ParseSetId({ TEXT(" set.s12 ") }), FName(TEXT("S12")));
	TestTrue(TEXT("no set"), UARRelicPresentationLibrary::ParseSetId({ TEXT("T2") }).IsNone());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicPresentationStageTest, "AR.Relics.Presentation.SetStages", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicPresentationStageTest::RunTest(const FString&)
{
	FARRelicSetInfo Set;
	Set.SetId = TEXT("S10"); Set.DisplayName = FText::FromString(TEXT("혼불")); Set.MemberCount = 5;
	for (const int32 Count : { 2, 3, 5 }) { FARRelicSetStage Stage; Stage.Count = Count; Set.Stages.Add(Stage); }
	TestEqual(TEXT("1 member: none"), UARRelicPresentationLibrary::ReachedStage(Set, 1), 0);
	TestEqual(TEXT("2 members"), UARRelicPresentationLibrary::ReachedStage(Set, 2), 2);
	TestEqual(TEXT("4 members keep stage 3"), UARRelicPresentationLibrary::ReachedStage(Set, 4), 3);
	TestEqual(TEXT("5 members"), UARRelicPresentationLibrary::ReachedStage(Set, 5), 5);
	TestTrue(TEXT("5 is final"), UARRelicPresentationLibrary::IsFinalStage(Set, 5));
	TestFalse(TEXT("3 is not final"), UARRelicPresentationLibrary::IsFinalStage(Set, 3));
	bool bReach = false;
	TestEqual(TEXT("line reaching a stage"), UARRelicPresentationLibrary::MakeSetLine(Set, 1, bReach).ToString(), FString(TEXT("혼불 2/5")));
	TestTrue(TEXT("reaches 2"), bReach);
	TestEqual(TEXT("line without a stage"), UARRelicPresentationLibrary::MakeSetLine(Set, 3, bReach).ToString(), FString(TEXT("혼불 4/5")));
	TestFalse(TEXT("4 is not a stage"), bReach);
	TestEqual(TEXT("full set does not overflow"), UARRelicPresentationLibrary::MakeSetLine(Set, 5, bReach).ToString(), FString(TEXT("혼불 5/5")));
	TestFalse(TEXT("no stage beyond full"), bReach);
	return true;
}
#endif
