// 0.10.0.7 5부 묶음 0 자동 테스트: 공용 연출 재생기 · 적중 카운터 · 소환물 계산.
#include "Relics/ARRelicFx.h"
#include "Relics/ARRelicSupport.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "PaperFlipbook.h"
#include "Engine/World.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicFxLayerTest, "AR.Relic.Fx.Layer", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicFxLayerTest::RunTest(const FString&)
{
	TestTrue(TEXT("뒤 층은 플레이어보다 뒤(−)"), AARRelicFxPlayer::LayerDepth(EARRelicFxLayer::Back) < -2.f);
	TestTrue(TEXT("앞 층은 플레이어 칼(+2)보다 앞"), AARRelicFxPlayer::LayerDepth(EARRelicFxLayer::Front) > 2.f);
	TestEqual(TEXT("층 없음 = 앞"), AARRelicFxPlayer::LayerDepth(EARRelicFxLayer::None), AARRelicFxPlayer::LayerDepth(EARRelicFxLayer::Front));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicFxTileTest, "AR.Relic.Fx.Tile", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicFxTileTest::RunTest(const FString&)
{
	// 한 칸 32px = 100cm
	TestEqual(TEXT("tile 없음 = 1칸"), AARRelicFxPlayer::TileCount(800.f, 0.f), 1);
	TestEqual(TEXT("100cm = 1칸"), AARRelicFxPlayer::TileCount(100.f, 32.f), 1);
	TestEqual(TEXT("101cm = 2칸"), AARRelicFxPlayer::TileCount(101.f, 32.f), 2);
	TestEqual(TEXT("800cm = 8칸"), AARRelicFxPlayer::TileCount(800.f, 32.f), 8);
	TestEqual(TEXT("길이 0 = 1칸"), AARRelicFxPlayer::TileCount(0.f, 32.f), 1);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicFxAimTest, "AR.Relic.Fx.Aim", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicFxAimTest::RunTest(const FString&)
{
	// 탑뷰: 화면 오른쪽 = 월드 +Y, 위 = +X
	const FVector Right(0, 1, 0), Up(1, 0, 0);
	FVector R, U;
	AARRelicFxPlayer::AimBasis(Right, Up, FVector(0, 1, 0), R, U);
	TestTrue(TEXT("오른쪽 조준은 그대로"), R.Equals(Right, 1e-4) && U.Equals(Up, 1e-4));
	AARRelicFxPlayer::AimBasis(Right, Up, FVector(1, 0, 0), R, U);
	TestTrue(TEXT("위쪽 조준: 그림 오른쪽이 화면 위"), R.Equals(Up, 1e-4) && U.Equals(-Right, 1e-4));
	AARRelicFxPlayer::AimBasis(Right, Up, FVector(0, -1, 0), R, U);
	TestTrue(TEXT("왼쪽 조준: 180도"), R.Equals(-Right, 1e-4) && U.Equals(-Up, 1e-4));
	AARRelicFxPlayer::AimBasis(Right, Up, FVector::ZeroVector, R, U);
	TestTrue(TEXT("방향 없음: 그대로"), R.Equals(Right) && U.Equals(Up));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicFxAnchorTest, "AR.Relic.Fx.Anchor", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicFxAnchorTest::RunTest(const FString&)
{
	TestEqual(TEXT("플레이어 발밑"), UARRelicFxLibrary::AnchorFromNote(TEXT("플레이어 발밑")), EARRelicFxAnchor::PlayerFeet);
	TestEqual(TEXT("플레이어 중심"), UARRelicFxLibrary::AnchorFromNote(TEXT("플레이어 중심")), EARRelicFxAnchor::PlayerCenter);
	TestEqual(TEXT("손앞"), UARRelicFxLibrary::AnchorFromNote(TEXT("플레이어 손앞(오른쪽 = 조준)")), EARRelicFxAnchor::PlayerHand);
	TestEqual(TEXT("적 적중점"), UARRelicFxLibrary::AnchorFromNote(TEXT("적 적중점")), EARRelicFxAnchor::TargetPoint);
	TestEqual(TEXT("적 머리 위"), UARRelicFxLibrary::AnchorFromNote(TEXT("적 머리 위")), EARRelicFxAnchor::TargetHead);
	TestEqual(TEXT("적 몸"), UARRelicFxLibrary::AnchorFromNote(TEXT("적 몸")), EARRelicFxAnchor::TargetCenter);
	TestEqual(TEXT("UI 칸"), UARRelicFxLibrary::AnchorFromNote(TEXT("UI 유물 칸 중심(20px 칸)")), EARRelicFxAnchor::UISlot);
	TestEqual(TEXT("지나간 자리 = 월드"), UARRelicFxLibrary::AnchorFromNote(TEXT("플레이어 발밑(지나간 자리)")), EARRelicFxAnchor::World);
	TestEqual(TEXT("화살 머리 = 월드"), UARRelicFxLibrary::AnchorFromNote(TEXT("화살 머리")), EARRelicFxAnchor::World);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicFxDefinitionTest, "AR.Relic.Fx.Definition", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicFxDefinitionTest::RunTest(const FString&)
{
	// 임포트한 정의를 읽는다(5부 묶음 0 임포트 뒤). 파트 키·묶음 찾기, 반복 표시, 플립북 키 수 = 프레임 수
	const UARRelicFxDefinition* Def = UARRelicFxLibrary::LoadRelicFxDefinition(TEXT("N148"));
	if (!TestNotNull(TEXT("DA_RelicFx_N148"), Def)) return false;
	TArray<const FARRelicFxPart*> Parts;
	Def->Resolve(TEXT("loop"), Parts);
	TestEqual(TEXT("loop 묶음 = 뒤+앞 2파트"), Parts.Num(), 2);
	for (const FARRelicFxPart* P : Parts)
	{
		TestTrue(TEXT("loop는 반복"), P->bLoop);
		TestTrue(TEXT("플립북 있음"), P->Flipbook != nullptr);
		if (P->Flipbook) TestEqual(TEXT("키 프레임 = 프레임 수"), P->Flipbook->GetNumKeyFrames(), P->Frames);
	}
	Def->Resolve(TEXT("on_back"), Parts);
	TestEqual(TEXT("파트 키로 하나"), Parts.Num(), 1);
	if (Parts.Num()) TestEqual(TEXT("on_back 층 = 뒤"), Parts[0]->Layer, EARRelicFxLayer::Back);
	TestTrue(TEXT("on 묶음 길이 ≈ 417ms"), FMath::IsNearlyEqual(AARRelicFxPlayer::GroupDuration(Def, TEXT("on")), .4167f, .02f));
	const UARRelicFxDefinition* Shell = LoadObject<UARRelicFxDefinition>(nullptr, UARRelicFxSubsystem::ShellDefinitionPath);
	TestNotNull(TEXT("공용 껍질 정의(N143)"), Shell);
	if (Shell) { Shell->Resolve(TEXT("orbit2"), Parts); TestEqual(TEXT("껍질 orbit2 = 2파트"), Parts.Num(), 2); }
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicFxStopTest, "AR.Relic.Fx.StopLoop", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicFxStopTest::RunTest(const FString&)
{
	// 임시 월드에서 반복 파트를 재생하고 멈추면 사라지는지
	const UARRelicFxDefinition* Def = UARRelicFxLibrary::LoadRelicFxDefinition(TEXT("N148"));
	if (!TestNotNull(TEXT("DA_RelicFx_N148"), Def)) return false;
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, MakeUniqueObjectName(GetTransientPackage(), UWorld::StaticClass(), TEXT("ARRelicFxTestWorld")), GetTransientPackage());
	World->AddToRoot(); GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	AARRelicFxPlayer* Loop = UARRelicFxLibrary::PlayRelicFx(World, Def, TEXT("loop"), nullptr, FVector::ZeroVector, FVector(0, 1, 0));
	TestNotNull(TEXT("반복 재생"), Loop);
	if (Loop)
	{
		TestEqual(TEXT("부품 2개(뒤·앞)"), Loop->GetComponentCount(), 2);
		Loop->Tick(3.f);
		TestTrue(TEXT("3초 뒤에도 반복 중"), IsValid(Loop) && Loop->HasLoopingParts());
		Loop->StopLoops();
		Loop->Tick(.1f);
		TestTrue(TEXT("멈추면 사라짐"), !IsValid(Loop) || Loop->IsActorBeingDestroyed());
	}
	AARRelicFxPlayer* Once = UARRelicFxLibrary::PlayRelicFx(World, Def, TEXT("off"), nullptr, FVector::ZeroVector, FVector(0, 1, 0));
	if (TestNotNull(TEXT("1회 재생"), Once))
	{
		Once->Tick(.1f);
		TestTrue(TEXT("0.1초엔 남음"), IsValid(Once) && !Once->IsActorBeingDestroyed());
		Once->Tick(1.f);
		TestTrue(TEXT("길이(333ms) 뒤 사라짐"), !IsValid(Once) || Once->IsActorBeingDestroyed());
	}
	AARRelicFxPlayer* Delayed = UARRelicFxLibrary::PlayRelicFx(World, Def, TEXT("loop"), nullptr, FVector::ZeroVector, FVector(0, 1, 0));
	if (TestNotNull(TEXT("지연 재생"), Delayed))
	{
		Delayed->DelayStart(.4f);
		Delayed->Tick(.2f);
		TestTrue(TEXT("0.2초엔 기다림"), Delayed->IsWaiting());
		Delayed->Tick(.3f);
		TestFalse(TEXT("0.5초엔 시작"), Delayed->IsWaiting());
	}
	GEngine->DestroyWorldContext(World); World->DestroyWorld(false); World->RemoveFromRoot();
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicHitCounterTest, "AR.Relic.HitCounter.Count", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicHitCounterTest::RunTest(const FString&)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, MakeUniqueObjectName(GetTransientPackage(), UWorld::StaticClass(), TEXT("ARRelicFxTestWorld")), GetTransientPackage());
	World->AddToRoot(); GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
	UARRelicSupportSubsystem* S = World->GetSubsystem<UARRelicSupportSubsystem>();
	if (TestNotNull(TEXT("지원 서브시스템"), S))
	{
		AActor* A = World->SpawnActor<AActor>(); AActor* B = World->SpawnActor<AActor>(); AActor* C = World->SpawnActor<AActor>();
		// 사용자 Q09: 한 공격이 적 3명을 맞히면 3회
		S->AddHitCount(TEXT("N146"), A); S->AddHitCount(TEXT("N146"), B); S->AddHitCount(TEXT("N146"), C);
		TestEqual(TEXT("3명 = 3회"), S->GetHitCount(TEXT("N146")), 3);
		TestEqual(TEXT("대상별 1"), S->GetTargetHitCount(TEXT("N146"), A), 1);
		int32 Count = 0; int32 Fires = 0;
		for (int32 I = 0; I < 17; ++I) if (S->AddHitCountEvery(TEXT("N146"), A, 10, Count)) ++Fires;
		TestEqual(TEXT("20회까지 10회마다 2번"), Fires, 2);
		TestEqual(TEXT("누적 20"), Count, 20);
		TestEqual(TEXT("연속 1"), S->AddConsecutiveHit(TEXT("N191"), A), 1);
		TestEqual(TEXT("연속 2"), S->AddConsecutiveHit(TEXT("N191"), A), 2);
		TestEqual(TEXT("다른 대상이면 1부터"), S->AddConsecutiveHit(TEXT("N191"), B), 1);
		S->ResetHitCount(TEXT("N146"));
		TestEqual(TEXT("초기화"), S->GetHitCount(TEXT("N146")), 0);
	}
	GEngine->DestroyWorldContext(World); World->DestroyWorld(false); World->RemoveFromRoot();
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicSummonFacingTest, "AR.Relic.Summon.Facing", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicSummonFacingTest::RunTest(const FString&)
{
	TestEqual(TEXT("오른쪽 = 동"), AARRelicSummon::FacingKeyFor(FVector(0, 1, 0)), FName(TEXT("body_E")));
	TestEqual(TEXT("위 = 북"), AARRelicSummon::FacingKeyFor(FVector(1, 0, 0)), FName(TEXT("body_N")));
	TestEqual(TEXT("아래 = 남"), AARRelicSummon::FacingKeyFor(FVector(-1, 0, 0)), FName(TEXT("body_S")));
	TestEqual(TEXT("왼쪽 = 서"), AARRelicSummon::FacingKeyFor(FVector(0, -1, 0)), FName(TEXT("body_W")));
	TestEqual(TEXT("오른쪽 아래 = 남동"), AARRelicSummon::FacingKeyFor(FVector(-1, 1, 0)), FName(TEXT("body_SE")));
	TestEqual(TEXT("왼쪽 위 = 북서"), AARRelicSummon::FacingKeyFor(FVector(1, -1, 0)), FName(TEXT("body_NW")));
	// 사용자 Q16 · N152: SP 50% → AP 50% 번갈아
	TestEqual(TEXT("첫 발 0번"), AARRelicSummon::ShotIndex(0, 2), 0);
	TestEqual(TEXT("둘째 발 1번"), AARRelicSummon::ShotIndex(1, 2), 1);
	TestEqual(TEXT("셋째 발 0번"), AARRelicSummon::ShotIndex(2, 2), 0);
	return true;
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicFxConeTest, "AR.Relic.Fx.Cone", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARRelicFxConeTest::RunTest(const FString&)
{
	// N180 참격: 반경 400cm, 연출 각도 277°(사용자 Q24, 5부 측정)
	const FVector O(0, 0, 0), Aim(0, 1, 0);
	TestTrue(TEXT("정면 300cm"), UARRelicFxLibrary::IsInCone(O, Aim, FVector(0, 300, 0), 400, 277));
	TestFalse(TEXT("정면 450cm"), UARRelicFxLibrary::IsInCone(O, Aim, FVector(0, 450, 0), 400, 277));
	TestTrue(TEXT("옆(90°)"), UARRelicFxLibrary::IsInCone(O, Aim, FVector(200, 0, 0), 400, 277));
	TestTrue(TEXT("뒤 쪽 130°"), UARRelicFxLibrary::IsInCone(O, Aim, FVector(FMath::Sin(FMath::DegreesToRadians(130.f)) * 200, FMath::Cos(FMath::DegreesToRadians(130.f)) * 200, 0), 400, 277));
	TestFalse(TEXT("바로 뒤(180°)"), UARRelicFxLibrary::IsInCone(O, Aim, FVector(0, -200, 0), 400, 277));
	TestFalse(TEXT("180° 부채꼴이면 옆 뒤(100°)는 밖"), UARRelicFxLibrary::IsInCone(O, Aim, FVector(FMath::Sin(FMath::DegreesToRadians(100.f)) * 200, FMath::Cos(FMath::DegreesToRadians(100.f)) * 200, 0), 400, 180));
	return true;
}
#endif
