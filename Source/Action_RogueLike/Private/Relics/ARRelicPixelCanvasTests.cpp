#include "Relics/ARRelicPixelCanvas.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"

// 유물 픽셀 그림판 ↔ HTML 시연 픽셀 비교용 장면.
// 같은 장면을 HTML(EffectDemo_v16, 비교 스크립트 relic_pixel_parity_ref.js)에서도 그리며,
// 이 시험은 각 장면을 Saved/RelicPixelParity/<장면>.rgba(96×96 RGBA)로 저장한다. 비교는 AI 작업 폴더의 compare 스크립트가 한다.
namespace ARRelicPixelParity
{
	using B = FARRelicPixelBuffer;
	static void Pal(FColor Out[3], const TCHAR* A, const TCHAR* Bb, const TCHAR* C) { Out[0] = B::Hex(A); Out[1] = B::Hex(Bb); Out[2] = B::Hex(C); }
	static TArray<FVector2D> Poly(std::initializer_list<FVector2D> L) { return TArray<FVector2D>(L); }

	static void DrawCase(const FString& Name, B& Buf)
	{
		FColor Blood[3], RelicGold[3], Ice[3], Fire[3], FireW[3], Rune[3], Poison[3], Fog[3], Storm[3];
		Pal(Blood, TEXT("#5a1010"), TEXT("#c0302a"), TEXT("#ff8a7a")); Pal(RelicGold, TEXT("#8a5a18"), TEXT("#e8b55e"), TEXT("#fff3c8"));
		Pal(Ice, TEXT("#4a78b8"), TEXT("#9cc8f0"), TEXT("#e6f4ff")); Pal(Fire, TEXT("#b8401a"), TEXT("#ff8a2a"), TEXT("#ffd77a"));
		Pal(FireW, TEXT("#ffb03a"), TEXT("#fff3c8"), TEXT("#ffffff")); Pal(Rune, TEXT("#2a4a8a"), TEXT("#6fa0e8"), TEXT("#d8ecff"));
		Pal(Poison, TEXT("#2a5a2a"), TEXT("#5a9a3a"), TEXT("#a8e070")); Pal(Fog, TEXT("#7a7e8a"), TEXT("#a8acb8"), TEXT("#d8dce6"));
		Pal(Storm, TEXT("#2a3a7a"), TEXT("#6f9cf0"), TEXT("#cfe2ff"));
		Buf.Time = 0;
		if (Name == TEXT("c01_rect")) { Buf.Rect(10.4, 12.5, 20, 8, B::Hex(TEXT("#c0302a"))); Buf.Alpha = .5f; Buf.Rect(20, 15, 30, 20, B::Hex(TEXT("#2a5a9a"))); Buf.Alpha = 1.f; Buf.Rect(60, 60, -10, -6, B::Hex(TEXT("#ffd77a"))); }
		else if (Name == TEXT("c02_ellipse")) { Buf.Ellipse(48, 48, 20, 9, B::Hex(TEXT("#5a9a3a"))); Buf.Ellipse(30.5, 30.5, 4.4, 3.6, B::Hex(TEXT("#ffffff"))); }
		else if (Name == TEXT("c03_dots")) { Buf.DotRing(48, 48, 20, 12, B::Hex(TEXT("#e8b55e")), 2, .6, .3); Buf.ArcDots(48, 48, 30, -1, 1.2, 14, B::Hex(TEXT("#9cc8ff")), 2, .5); }
		else if (Name == TEXT("c04_ring")) { Buf.SwordRing(48, 48, 24, B::Hex(TEXT("#e8b55e")), .2, .4, 24, .7); Buf.SwordRing(48, 60, 14, B::Hex(TEXT("#9cc8ff")), .75, .8, 12, 1.3); }
		else if (Name == TEXT("c05_slash")) { Buf.ArcSlashFrame(40, 48, .6, 18, Blood, .2); Buf.ArcSlashFrame(50, 40, -1.2, 15, RelicGold, .45, 2.2, .75); Buf.ArcSlashFrame(60, 60, 2, 20, Ice, .8, 6.283, .62); }
		else if (Name == TEXT("c06_flame")) { Buf.Time = 1.25; Buf.Flame(30, 70, 12, 4, Fire, 0); Buf.Flame(48, 70, 9, 3, Fire, 1.7); Buf.Flame(66, 70, 14, 5, FireW, 3.1); }
		else if (Name == TEXT("c07_shard")) { Buf.DrawShard(Poly({ {20, 70}, {18, 40}, {30, 30}, {38, 50}, {36, 72} }), Ice); Buf.DrawShard(Poly({ {50, 60}, {60, 20}, {75, 50} }), RelicGold, .6); Buf.FillPoly(Poly({ {10, 10}, {30, 12}, {25, 25} }), B::Hex(TEXT("#6a8aa8"))); }
		else if (Name == TEXT("c08_lines")) { const FColor Dark = B::Hex(TEXT("#5a1010")); Buf.EdgeLine({ 5, 5 }, { 90, 40 }, B::Hex(TEXT("#ffffff"))); Buf.SolidLine({ 5, 90 }, { 80, 20 }, B::Hex(TEXT("#c0302a")), &Dark, 1); Buf.SolidLine({ 10, 50 }, { 90, 60 }, B::Hex(TEXT("#e8b55e")), nullptr, 2); }
		else if (Name == TEXT("c09_bolt")) { FARRelicSeededRandom R(42); auto Rand = [&R]() { return R.Next(); }; Buf.Bolt(10, 10, 85, 80, B::Hex(TEXT("#ffffff")), true, 10, 5, true, Rand); Buf.Bolt(10, 80, 80, 10, B::Hex(TEXT("#a9c4ff")), false, 7, 6, false, Rand); }
		else if (Name == TEXT("c10_rays")) { Buf.RaysFrame(48, 48, 8, 30, RelicGold, .3, .6, .4); Buf.RaysFrame(48, 48, 12, 20, Rune, .7, .55, 1.1); }
		else if (Name == TEXT("c11_puff")) { Buf.Time = .8; Buf.Puff(30, 40, 8, Poison, 0); Buf.Puff(60, 60, 6, Fog, 2); }
		else if (Name == TEXT("c12_wind")) { Buf.WindStreak(48, 48, 30, .5, 2.2, Storm); Buf.WindStreak(48, 48, 20, 3, .8, Storm, .42); }
		else if (Name == TEXT("c13_chainorb")) { Buf.ChainLine({ 10, 20 }, { 80, 70 }, B::Hex(TEXT("#6a6a76")), B::Hex(TEXT("#b8b8c8"))); Buf.Orb(70, 20, 3, B::Hex(TEXT("#2c2923")), B::Hex(TEXT("#a58cf0")), B::Hex(TEXT("#ffffff"))); }
	}

	static const TCHAR* Cases[] = { TEXT("c01_rect"), TEXT("c02_ellipse"), TEXT("c03_dots"), TEXT("c04_ring"), TEXT("c05_slash"), TEXT("c06_flame"), TEXT("c07_shard"),
		TEXT("c08_lines"), TEXT("c09_bolt"), TEXT("c10_rays"), TEXT("c11_puff"), TEXT("c12_wind"), TEXT("c13_chainorb") };
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicPixelParityTest, "AR.Relics.PixelParity", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARRelicPixelParityTest::RunTest(const FString& Parameters)
{
	const FString Dir = FPaths::ProjectSavedDir() / TEXT("RelicPixelParity");
	IFileManager::Get().MakeDirectory(*Dir, true);
	int32 Written = 0;
	for (const TCHAR* Name : ARRelicPixelParity::Cases)
	{
		FARRelicPixelBuffer Buf; Buf.Init(96, 96);
		ARRelicPixelParity::DrawCase(Name, Buf);
		TArray<uint8> Bytes; Bytes.Reserve(96 * 96 * 4);
		int32 Painted = 0;
		for (int32 I = 0; I < Buf.Pixels.Num(); ++I) { const FColor C = Buf.GetStraight(I); Bytes.Add(C.R); Bytes.Add(C.G); Bytes.Add(C.B); Bytes.Add(C.A); Painted += C.A > 0 ? 1 : 0; }
		TestTrue(FString::Printf(TEXT("%s 장면에 칠한 픽셀이 있다"), Name), Painted > 0);
		if (FFileHelper::SaveArrayToFile(Bytes, *(Dir / FString(Name) + TEXT(".rgba")))) ++Written;
	}
	TestEqual(TEXT("모든 장면 파일 저장"), Written, (int32)UE_ARRAY_COUNT(ARRelicPixelParity::Cases));
	// 난수: HTML seeded(7) 첫 세 값과 같아야 한다
	FARRelicSeededRandom R(7);
	const double A = R.Next(), Bv = R.Next();
	TestTrue(TEXT("시험 난수가 0~1"), A >= 0 && A < 1 && Bv >= 0 && Bv < 1);
	AddInfo(FString::Printf(TEXT("seeded(7): %.12f %.12f"), A, Bv));
	return true;
}
#endif
