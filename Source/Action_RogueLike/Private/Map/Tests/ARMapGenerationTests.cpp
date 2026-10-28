#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "Map/ARMapLayoutGenerator.h"

namespace
{
FARMapGenerationInput Example(int64 Seed = 42)
{
	FARMapGenerationInput In; In.Seed = Seed;
	FARMapVariantInput Start; Start.Id = TEXT("Start");
	FARMapVariantInput Normal; Normal.Id = TEXT("Normal");
	FARMapVariantInput Boss; Boss.Id = TEXT("Boss"); Boss.MaxCount = 1;
	In.Variants = {Start,Normal,Boss};
	FARMapGroupInput Common; Common.Id = TEXT("Common"); Common.Candidates.Add({1,1});
	FARMapGroupInput BossGroup; BossGroup.Id = TEXT("Boss"); BossGroup.Distance.Minimum = 3;
	BossGroup.Connection = EARMapConnectionRule::Leaf; BossGroup.MaxCount = 1; BossGroup.Candidates.Add({2,1});
	In.Groups = {Common,BossGroup}; In.Requirements.Add({1,2,1}); return In;
}
FString Fingerprint(const FARMapLayoutResult& R)
{
	FString Text;
	for (const auto& Room : R.Rooms) Text += FString::Printf(TEXT("%d,%d:%d/%d/%d;"),Room.Coord.X,Room.Coord.Y,Room.GroupIndex,Room.VariantIndex,Room.EntranceMask);
	for (const auto& Edge : R.Edges) Text += FString::Printf(TEXT("%d,%d-%d,%d;"),Edge.A.X,Edge.A.Y,Edge.B.X,Edge.B.Y);
	return Text;
}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARMapRandomTest,"AR.Map.Generation.RandomContract",EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARMapRandomTest::RunTest(const FString&)
{
	FARMapRandom R(0);
	TestEqual(TEXT("SplitMix64 V1 vector"),R.Next(),0xE220A8397B1DCDAFULL);
	TestEqual(TEXT("No all-zero candidate"),R.Weighted({0,0,0}),INDEX_NONE);
	int32 Counts[3] = {};
	for (int32 I = 0; I < 16000; ++I) ++Counts[R.Weighted({2,5,1})];
	TestTrue(TEXT("Relative weights need not sum to 100"),FMath::Abs(Counts[0]-4000) < 250 && FMath::Abs(Counts[1]-10000) < 300 && FMath::Abs(Counts[2]-2000) < 200);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARMapManySeedsTest,"AR.Map.Generation.RequiredTopologyAndReplay",EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARMapManySeedsTest::RunTest(const FString&)
{
	TSet<FIntPoint> BossLocations; int32 Cyclic = 0;
	for (int64 Seed = 0; Seed < 200; ++Seed)
	{
		auto In = Example(Seed); const auto R = FARMapLayoutGenerator::Generate(In); FARMapFailure F;
		if (!TestTrue(TEXT("Generation succeeds"),R.bSuccess)) { AddError(R.Failure.Message.ToString()); break; }
		TestTrue(TEXT("Independent completed-layout validator"),FARMapLayoutGenerator::Validate(In,R,F));
		TestEqual(TEXT("Same seed replays identically"),Fingerprint(R),Fingerprint(FARMapLayoutGenerator::Generate(In)));
		for (const auto& Room : R.Rooms) if (Room.VariantIndex == 2)
		{
			BossLocations.Add(Room.Coord);
			TestTrue(TEXT("Boss distance and leaf"),Room.Distance >= 3 && FMath::CountBits(uint32(Room.EntranceMask)) == 1);
		}
		Cyclic += R.Edges.Num() >= R.Rooms.Num();
	}
	TestTrue(TEXT("Required room position is not fixed"),BossLocations.Num() > 10);
	TestTrue(TEXT("Optional cycles are possible"),Cyclic > 0);
	auto Tree = Example(); Tree.Settings.MaxExtraEdges = 0;
	const auto R = FARMapLayoutGenerator::Generate(Tree);
	TestEqual(TEXT("No extra edge means a tree"),R.Edges.Num(),R.Rooms.Num()-1);
	int32 FullyConnectedMaps = 0;
	for (int64 Seed = 0; Seed < 50; ++Seed)
	{
		auto Input = Example(Seed); Input.Settings.MaxExtraEdges = 8; Input.Settings.ExtraConnectionChance = 0;
		const auto NoExtra = FARMapLayoutGenerator::Generate(Input); FARMapFailure Failure;
		if (!TestTrue(TEXT("Zero chance generates a valid tree"),NoExtra.bSuccess && FARMapLayoutGenerator::Validate(Input,NoExtra,Failure))) break;
		TestEqual(TEXT("Zero chance adds no optional edge"),NoExtra.Edges.Num(),NoExtra.Rooms.Num()-1);
		Input.Settings.ExtraConnectionChance = 1;
		const auto Full = FARMapLayoutGenerator::Generate(Input);
		if (!TestTrue(TEXT("Full chance preserves mandatory conditions"),Full.bSuccess && FARMapLayoutGenerator::Validate(Input,Full,Failure))) break;
		TestTrue(TEXT("Additional edges respect the configured cap"),Full.Edges.Num()-(Full.Rooms.Num()-1) <= Input.Settings.MaxExtraEdges);
		FullyConnectedMaps += Full.Edges.Num() >= Full.Rooms.Num();
	}
	TestTrue(TEXT("Full chance can create optional loops"),FullyConnectedMaps > 0);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARMapConstraintsTest,"AR.Map.Generation.CountsFailuresAndCancellation",EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARMapConstraintsTest::RunTest(const FString&)
{
	auto In = Example(); In.TotalRooms = 3; In.Groups[1].Distance.Minimum = 1;
	In.Requirements = {{0,INDEX_NONE,2},{0,1,2}}; In.Groups.SetNum(1);
	In.Variants[1].MinCount = 2;
	auto R = FARMapLayoutGenerator::Generate(In);
	TestTrue(TEXT("Exact demand contributes to generic demand"),R.bSuccess);
	In = Example(); In.Variants[1].MinCount = 2; In.Variants[1].MaxCount = 2;
	In.Groups[0].Candidates.Add({0,5});
	R = FARMapLayoutGenerator::Generate(In);
	TestTrue(TEXT("Conditional min/max respected across assignments"),R.bSuccess);
	int32 N = 0; for (const auto& Room : R.Rooms) N += Room.VariantIndex == 1;
	TestTrue(TEXT("Zero or exactly two"),N == 0 || N == 2);
	In = Example(); In.TotalRooms = 2; In.Settings.MaxAttempts = 3;
	R = FARMapLayoutGenerator::Generate(In);
	TestFalse(TEXT("Impossible distance does not relax conditions"),R.bSuccess);
	TestEqual(TEXT("Bounded attempts"),R.Failure.Attempts,3);
	In = Example(); In.Groups[0].Weight = -1;
	TestEqual(TEXT("Invalid weight reported before search"),FARMapLayoutGenerator::Generate(In).Failure.Code,FName("InputInvalid"));
	In = Example(); std::atomic_bool Cancel(true);
	TestEqual(TEXT("Cancellation honored"),FARMapLayoutGenerator::Generate(In,&Cancel).Failure.Code,FName("Cancelled"));
	In = Example(); In.Settings.SearchBudget = 1;
	TestFalse(TEXT("Inner exploration respects step budget"),FARMapLayoutGenerator::Generate(In).bSuccess);
	return true;
}
#endif
