#if WITH_DEV_AUTOMATION_TESTS
// 0.11.0.1 S-B: 실제 층 DA로 지도 생성 시드 검사(본편 1~3층 200개, 1자 경로 1~3층 50개). 게임 코드는 바꾸지 않는다.
#include "Misc/AutomationTest.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapLayoutGenerator.h"

namespace
{
UARMapFloorDefinition* LoadFloor(const TCHAR* Path) { return LoadObject<UARMapFloorDefinition>(nullptr, Path); }

FString GroupOf(const FARMapGenerationInput& In, const FARMapLayoutRoom& Room)
{
	return In.Groups.IsValidIndex(Room.GroupIndex) ? In.Groups[Room.GroupIndex].Id.ToString() : FString(TEXT("Start"));
}

// 본편: 13방 = 시작 1 · 전투 6(Intro·Normal·Straight·Corner·Cliff) · 정예 2 · 보물 1 · 상점 1 · 성소 1 · 보스 1
bool CheckMain(FAutomationTestBase& T, const TCHAR* Path, int32 Seeds)
{
	UARMapFloorDefinition* Floor = LoadFloor(Path);
	if (!T.TestNotNull(FString::Printf(TEXT("층 DA %s"), Path), Floor)) return false;
	int32 Ok = 0, Bad = 0, MaxAttempt = 0; TMap<FString,int32> Fail;
	for (int64 Seed = 0; Seed < Seeds; ++Seed)
	{
		FARMapGenerationInput In; TArray<UARMapRoomDefinition*> Assets; FARMapFailure F;
		if (!FARMapLayoutGenerator::MakeInput(Floor, Seed, In, Assets, F)) { T.AddError(F.Message.ToString()); return false; }
		const FARMapLayoutResult R = FARMapLayoutGenerator::Generate(In);
		if (!R.bSuccess) { ++Fail.FindOrAdd(R.Failure.Code.ToString()); continue; }
		MaxAttempt = FMath::Max(MaxAttempt, R.AttemptIndex);
		TMap<FString,int32> N;
		for (const auto& Room : R.Rooms) ++N.FindOrAdd(GroupOf(In, Room));
		const int32 Combat = N.FindRef(TEXT("Intro")) + N.FindRef(TEXT("Normal")) + N.FindRef(TEXT("Straight")) + N.FindRef(TEXT("Corner")) + N.FindRef(TEXT("Cliff"));
		const bool Good = R.Rooms.Num() == 13 && N.FindRef(TEXT("Start")) == 1 && Combat == 6 && N.FindRef(TEXT("Elite")) == 2 && N.FindRef(TEXT("Treasure")) == 1
			&& N.FindRef(TEXT("Shop")) == 1 && N.FindRef(TEXT("Shrine")) == 1 && N.FindRef(TEXT("Boss")) == 1 && FARMapLayoutGenerator::Validate(In, R, F);
		if (Good) ++Ok; else { ++Bad; if (Bad <= 3) T.AddError(FString::Printf(TEXT("%s seed %lld: 방 %d 전투 %d 정예 %d 보물 %d"), Path, Seed, R.Rooms.Num(), Combat, N.FindRef(TEXT("Elite")), N.FindRef(TEXT("Treasure")))); }
	}
	FString FailText; for (const auto& P : Fail) FailText += FString::Printf(TEXT(" %s=%d"), *P.Key, P.Value);
	T.AddInfo(FString::Printf(TEXT("SEEDCHECK main %s: 성공 %d/%d, 구성 불일치 %d, 최대 시도 %d, 생성 실패:%s"), Path, Ok, Seeds, Bad, MaxAttempt, FailText.IsEmpty() ? TEXT(" 없음") : *FailText));
	T.TestEqual(TEXT("모든 시드 생성·구성 일치"), Ok, Seeds);
	return Ok == Seeds;
}

// 1자 경로: 6방 = 시작 → 전투 → 정예 → 성소 → 상인 → 보스, 거리 0~5, 한 줄(같은 Y 또는 같은 X)
bool CheckLinear(FAutomationTestBase& T, const TCHAR* Path, int32 Seeds)
{
	static const TCHAR* Order[] = {TEXT("Start"), TEXT("Combat"), TEXT("Elite"), TEXT("Shrine"), TEXT("Shop"), TEXT("Boss")};
	UARMapFloorDefinition* Floor = LoadFloor(Path);
	if (!T.TestNotNull(FString::Printf(TEXT("층 DA %s"), Path), Floor)) return false;
	int32 Ok = 0, Bad = 0, MaxAttempt = 0; TMap<FString,int32> Fail; TSet<FString> Variants;
	for (int64 Seed = 0; Seed < Seeds; ++Seed)
	{
		FARMapGenerationInput In; TArray<UARMapRoomDefinition*> Assets; FARMapFailure F;
		if (!FARMapLayoutGenerator::MakeInput(Floor, Seed, In, Assets, F)) { T.AddError(F.Message.ToString()); return false; }
		const FARMapLayoutResult R = FARMapLayoutGenerator::Generate(In);
		if (!R.bSuccess) { ++Fail.FindOrAdd(R.Failure.Code.ToString()); continue; }
		MaxAttempt = FMath::Max(MaxAttempt, R.AttemptIndex);
		bool Good = R.Rooms.Num() == 6 && R.Edges.Num() == 5 && FARMapLayoutGenerator::Validate(In, R, F);
		TSet<int32> Xs, Ys; FString Seq;
		for (int32 D = 0; D < 6 && Good; ++D)
		{
			const auto* Room = R.Rooms.FindByPredicate([&](const FARMapLayoutRoom& X) { return X.Distance == D; });
			Good = Room && GroupOf(In, *Room) == Order[D];
			if (Room) { Xs.Add(Room->Coord.X); Ys.Add(Room->Coord.Y); Seq += GroupOf(In, *Room) + TEXT(">");
				if (Assets.IsValidIndex(Room->VariantIndex) && Assets[Room->VariantIndex]) Variants.Add(Assets[Room->VariantIndex]->GetName()); }
		}
		Good = Good && (Xs.Num() == 1 || Ys.Num() == 1);
		if (Good) ++Ok; else { ++Bad; if (Bad <= 3) T.AddError(FString::Printf(TEXT("%s seed %lld: %s 방 %d"), Path, Seed, *Seq, R.Rooms.Num())); }
	}
	FString FailText; for (const auto& P : Fail) FailText += FString::Printf(TEXT(" %s=%d"), *P.Key, P.Value);
	T.AddInfo(FString::Printf(TEXT("SEEDCHECK linear %s: 성공 %d/%d, 순서·일직선 불일치 %d, 최대 시도 %d, 쓰인 방 변형 %d, 생성 실패:%s"), Path, Ok, Seeds, Bad, MaxAttempt, Variants.Num(), FailText.IsEmpty() ? TEXT(" 없음") : *FailText));
	T.TestEqual(TEXT("모든 시드 일직선·순서 일치"), Ok, Seeds);
	return Ok == Seeds;
}

// 진단: 실패 원인과 설정별 성공률(층 DA 사본만 바꾼다, 저장 없음)
void Diag(FAutomationTestBase& T, const FString& Label, UARMapFloorDefinition* Floor, int32 Seeds)
{
	int32 Ok = 0, MaxAttempt = 0; TMap<FString,int32> Reasons; const double T0 = FPlatformTime::Seconds();
	for (int64 Seed = 0; Seed < Seeds; ++Seed)
	{
		FARMapGenerationInput In; TArray<UARMapRoomDefinition*> Assets; FARMapFailure F;
		if (!FARMapLayoutGenerator::MakeInput(Floor, Seed, In, Assets, F)) { T.AddError(F.Message.ToString()); return; }
		const FARMapLayoutResult R = FARMapLayoutGenerator::Generate(In);
		if (R.bSuccess) { ++Ok; MaxAttempt = FMath::Max(MaxAttempt, R.AttemptIndex); continue; }
		TArray<FString> Parts; R.Failure.Message.ToString().ParseIntoArray(Parts, TEXT(". "));
		for (const FString& Part : Parts) { FString K, V; if (Part.Split(TEXT(": "), &K, &V)) Reasons.FindOrAdd(K.TrimStartAndEnd()) += FCString::Atoi(*V); }
	}
	FString Text; for (const auto& P : Reasons) Text += FString::Printf(TEXT(" %s=%d"), *P.Key, P.Value);
	T.AddInfo(FString::Printf(TEXT("SEEDDIAG %s: 성공 %d/%d, 최대 시도 %d, 시드당 %.1fms, 실패 시도 원인:%s"), *Label, Ok, Seeds, MaxAttempt, (FPlatformTime::Seconds() - T0) * 1000.0 / Seeds, *Text));
}

UARMapFloorDefinition* CopyFloor(const TCHAR* Path) { return DuplicateObject<UARMapFloorDefinition>(LoadFloor(Path), GetTransientPackage()); }
void SetGroupMax(UARMapFloorDefinition* F, FName Id, int32 Max) { for (auto& G : F->Groups) if (G.GroupId == Id) G.Maximum = Max; }
void SetReq(UARMapFloorDefinition* F, FName Id, int32 Count) { for (auto& R : F->Requirements) if (R.GroupId == Id) R.Count = Count; }
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPatch01101MainFloorSeedTest, "AR.Map.Patch01101.MainFloorSeeds", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPatch01101MainFloorSeedTest::RunTest(const FString&)
{
	CheckMain(*this, TEXT("/Game/Game/Maps/Data/Floors/DA_Floor_Example_01.DA_Floor_Example_01"), 200);
	CheckMain(*this, TEXT("/Game/Game/Maps/Data/Floors/DA_Floor_Encounter_02.DA_Floor_Encounter_02"), 200);
	CheckMain(*this, TEXT("/Game/Game/Maps/Data/Floors/DA_Floor_Encounter_03.DA_Floor_Encounter_03"), 200);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPatch01101LinearFloorSeedTest, "AR.Map.Patch01101.LinearFloorSeeds", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPatch01101LinearFloorSeedTest::RunTest(const FString&)
{
	CheckLinear(*this, TEXT("/Game/Game/Maps/Data/Floors/Linear/DA_Floor_Linear_01.DA_Floor_Linear_01"), 50);
	CheckLinear(*this, TEXT("/Game/Game/Maps/Data/Floors/Linear/DA_Floor_Linear_02.DA_Floor_Linear_02"), 50);
	CheckLinear(*this, TEXT("/Game/Game/Maps/Data/Floors/Linear/DA_Floor_Linear_03.DA_Floor_Linear_03"), 50);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARPatch01101FloorDiagTest, "AR.Map.Patch01101.Diag", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARPatch01101FloorDiagTest::RunTest(const FString&)
{
	const TCHAR* Main = TEXT("/Game/Game/Maps/Data/Floors/DA_Floor_Example_01.DA_Floor_Example_01");
	Diag(*this, TEXT("main 현재"), LoadFloor(Main), 200);
	{ auto* F = CopyFloor(Main); F->TotalRoomCount = 15; SetReq(F, TEXT("Treasure"), 2); SetReq(F, TEXT("Elite"), 1); SetGroupMax(F, TEXT("Treasure"), 2); SetGroupMax(F, TEXT("Elite"), 1); Diag(*this, TEXT("main 이전(15방 보물2 정예1)"), F, 200); }
	{ auto* F = CopyFloor(Main); F->TotalRoomCount = 15; Diag(*this, TEXT("main 15방 보물1 정예2"), F, 200); }
	{ auto* F = CopyFloor(Main); F->Generation.MaxAttempts = 300; Diag(*this, TEXT("main 현재 시도300"), F, 200); }
	{ auto* F = CopyFloor(Main); F->Generation.MaxAttempts = 1000; Diag(*this, TEXT("main 현재 시도1000"), F, 200); }
	{ auto* F = CopyFloor(Main); F->Generation.MaxAttempts = 3000; Diag(*this, TEXT("main 현재 시도3000"), F, 1000); }
	for (const TCHAR* P : {TEXT("/Game/Game/Maps/Data/Floors/DA_Floor_Encounter_02.DA_Floor_Encounter_02"), TEXT("/Game/Game/Maps/Data/Floors/DA_Floor_Encounter_03.DA_Floor_Encounter_03")})
	{ auto* F = CopyFloor(P); F->Generation.MaxAttempts = 3000; Diag(*this, FString(TEXT("시도3000 ")) + P, F, 1000); }
	const TCHAR* Lin = TEXT("/Game/Game/Maps/Data/Floors/Linear/DA_Floor_Linear_02.DA_Floor_Linear_02");
	Diag(*this, TEXT("linear02 현재"), LoadFloor(Lin), 50);
	{ auto* F = CopyFloor(Lin); F->Generation.MaxAttempts = 1000; Diag(*this, TEXT("linear02 시도1000"), F, 50); }
	for (int32 I = 1; I <= 3; ++I)
	{
		auto* F = CopyFloor(*FString::Printf(TEXT("/Game/Game/Maps/Data/Floors/Linear/DA_Floor_Linear_0%d.DA_Floor_Linear_0%d"), I, I));
		F->StartRoom = DuplicateObject<UARMapRoomDefinition>(F->StartRoom, GetTransientPackage()); F->StartRoom->AllowedEntrances = 8;
		Diag(*this, FString::Printf(TEXT("linear0%d 시작 문 8"), I), F, 500);
	}
	return true;
}
#endif
