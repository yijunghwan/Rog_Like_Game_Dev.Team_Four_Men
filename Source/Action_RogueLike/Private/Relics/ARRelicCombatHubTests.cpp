#include "Misc/AutomationTest.h"
#include "Relics/ARRelicCombatHub.h"
#include "GameFramework/Actor.h"

#if WITH_DEV_AUTOMATION_TESTS

/** 기반 상태 규칙이 시연 HTML(v16)과 같은지 확인한다(월드 없이 규칙만: 피해·기절은 PIE에서 확인) */
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicCombatHubRulesTest, "AR.Relics.CombatHubRules", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARRelicCombatHubRulesTest::RunTest(const FString& Parameters)
{
	UARRelicCombatHub* Hub = NewObject<UARRelicCombatHub>();
	AActor* Enemy = NewObject<AActor>();
	Hub->StateForTest(Enemy);

	// 불씨: 1·2는 쌓이고 3번째에 점화(불씨 0, 불탐 3초), 점화 중 불씨는 불탐 연장
	TestTrue(TEXT("불씨 1"), Hub->AddEmber(Enemy, 1, 3, 3.f) == EARRelicEmberResult::Added);
	TestTrue(TEXT("불씨 2"), Hub->AddEmber(Enemy, 1, 3, 3.f) == EARRelicEmberResult::Added);
	TestTrue(TEXT("불씨 3 → 점화"), Hub->AddEmber(Enemy, 1, 3, 3.f) == EARRelicEmberResult::Ignited);
	TestEqual(TEXT("점화 뒤 불씨 0"), Hub->GetEnemyState(Enemy).Ember, 0);
	TestTrue(TEXT("점화 중"), Hub->IsIgnited(Enemy));
	Hub->AdvanceStatesForTest(1.f);
	TestTrue(TEXT("점화 중 불씨 → 연장"), Hub->AddEmber(Enemy, 1, 3, 3.f) == EARRelicEmberResult::Refreshed);
	TestEqual(TEXT("연장 후 3초"), Hub->GetEnemyState(Enemy).IgniteLeft, 3.f);
	Hub->AdvanceStatesForTest(3.01f);
	TestFalse(TEXT("3초 뒤 꺼짐"), Hub->IsIgnited(Enemy));
	// 화로 2세트: 상한 5
	for (int32 I = 0; I < 4; ++I) Hub->AddEmber(Enemy, 1, 5, 3.f);
	TestFalse(TEXT("상한 5에서 4개는 점화 아님"), Hub->IsIgnited(Enemy));
	TestTrue(TEXT("상한 5의 5번째 점화"), Hub->AddEmber(Enemy, 1, 5, 3.f) == EARRelicEmberResult::Ignited);

	// 전하: 5초, 더 긴 쪽 유지
	Hub->AddCharge(Enemy, 5.f);
	Hub->AdvanceStatesForTest(4.9f);
	TestTrue(TEXT("전하 4.9초"), Hub->IsCharged(Enemy));
	Hub->AdvanceStatesForTest(.2f);
	TestFalse(TEXT("전하 5.1초 꺼짐"), Hub->IsCharged(Enemy));

	// 냉기: 5에서 1.2초 빙결, 빙결 중 냉기 무시, 풀린 뒤 다시 쌓임
	for (int32 I = 0; I < 4; ++I) TestFalse(TEXT("냉기 1~4"), Hub->AddChill(Enemy, 1, 5, 1.2f));
	TestTrue(TEXT("냉기 5 빙결"), Hub->AddChill(Enemy, 1, 5, 1.2f));
	TestEqual(TEXT("빙결 뒤 냉기 0"), Hub->GetEnemyState(Enemy).Chill, 0);
	TestFalse(TEXT("빙결 중 냉기 무시"), Hub->AddChill(Enemy, 5, 5, 1.2f));
	TestEqual(TEXT("빙결 중 금 1"), Hub->AddCrack(Enemy), 1);
	Hub->AdvanceStatesForTest(1.1f);
	TestTrue(TEXT("1.1초 빙결 유지"), Hub->IsFrozen(Enemy));
	Hub->AdvanceStatesForTest(.15f);
	TestFalse(TEXT("1.25초 풀림"), Hub->IsFrozen(Enemy));
	TestEqual(TEXT("풀리면 금 0"), Hub->GetEnemyState(Enemy).Cracks, 0);
	TestEqual(TEXT("풀린 적에게 금 없음"), Hub->AddCrack(Enemy), 0);

	// 독: 상한 5(독 세트 2개 8)
	TestEqual(TEXT("독 3"), Hub->AddPoison(Enemy, 3, 5), 3);
	TestEqual(TEXT("독 상한 5"), Hub->AddPoison(Enemy, 4, 5), 5);
	TestEqual(TEXT("독 상한 8"), Hub->AddPoison(Enemy, 4, 8), 8);
	Hub->ClearPoison(Enemy);
	TestEqual(TEXT("독 비움"), Hub->GetEnemyState(Enemy).Poison, 0);

	// 혼불: 상한 3, 0.6초 뒤 공전, 마지막 것부터 쓰기
	TestTrue(TEXT("혼불 1"), Hub->AddWisp(FVector(0, 300, 0), 3));
	TestTrue(TEXT("혼불 2"), Hub->AddWisp(FVector(0, 300, 0), 3));
	TestTrue(TEXT("혼불 3"), Hub->AddWisp(FVector(0, 300, 0), 3));
	TestFalse(TEXT("혼불 상한 3"), Hub->AddWisp(FVector(0, 300, 0), 3));
	for (int32 I = 0; I < 40; ++I) Hub->AdvanceStatesForTest(1.f / 60.f);
	TestTrue(TEXT("0.67초 뒤 공전"), Hub->GetWisps()[0].State == EARRelicWispState::Orbit);
	FVector Used;
	TestTrue(TEXT("혼불 쓰기"), Hub->ConsumeWisp(Used));
	TestEqual(TEXT("혼불 2개 남음"), Hub->GetWispCount(), 2);
	TestTrue(TEXT("수명 혼불"), Hub->AddWisp(FVector::ZeroVector, 6, .5f));
	Hub->AdvanceStatesForTest(.6f);
	TestEqual(TEXT("수명 지나 사라짐"), Hub->GetWispCount(), 2);

	// 음표: 상한 4, 무기 적중이 2초 끊기면 0.5초마다 하나씩 흩어짐
	TestEqual(TEXT("음표 3"), Hub->AddNotes(3, 4), 3);
	TestEqual(TEXT("음표 상한 4"), Hub->AddNotes(3, 4), 4);
	TestEqual(TEXT("음표 상한 6"), Hub->AddNotes(3, 6), 6);
	Hub->ConsumeNotes();
	TestEqual(TEXT("음표 모두 씀"), Hub->GetNoteCount(), 0);
	Hub->AddNotes(4, 4);
	// 마지막 무기 적중이 없으므로(-1000초) 곧바로 흩어지기 시작해 0.5초 간격
	Hub->AdvanceStatesForTest(.01f);
	TestEqual(TEXT("첫 음표 흩어짐"), Hub->GetNoteCount(), 3);
	Hub->AdvanceStatesForTest(.3f);
	TestEqual(TEXT("0.5초 전에는 그대로"), Hub->GetNoteCount(), 3);
	Hub->AdvanceStatesForTest(.25f);
	TestEqual(TEXT("0.5초 뒤 하나 더"), Hub->GetNoteCount(), 2);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARRelicWeaponOnHitPolicyTest, "AR.Relics.WeaponOnHitPolicy", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARRelicWeaponOnHitPolicyTest::RunTest(const FString& Parameters)
{
	UARRelicCombatHub* Hub = NewObject<UARRelicCombatHub>();
	auto WeaponScale = [](const TCHAR* Id)
	{
		FARSourceInfo Source;
		Source.Category = EARModifierSourceCategory::Weapon;
		Source.SourceId = FName(Id);
		return UARRelicCombatHub::GetWeaponRelicOnHitScale(Source);
	};
	TestEqual(TEXT("달무리 excludes relic hit effects"), WeaponScale(TEXT("MerlinStaff.MoonHalo")), 0.0f);
	TestEqual(TEXT("일반 횃불 excludes relic hit effects"), WeaponScale(TEXT("Excalibur.Torch")), 0.0f);
	TestEqual(TEXT("완충 횃불 still triggers relic hit effects"), WeaponScale(TEXT("Excalibur.Torch.Full")), 1.0f);
	TestEqual(TEXT("별 유도탄 halves relic hit damage"), WeaponScale(TEXT("MerlinStaff.StarSeeker")), 0.5f);
	TestEqual(TEXT("Staff basic retains relic hit damage"), WeaponScale(TEXT("MerlinStaff")), 1.0f);

	FARCombatDamageRequest Relic;
	Relic.Source.Category = EARModifierSourceCategory::Relic;
	Relic.ExtraDamageMultiplier = 1.6f;
	FARCombatDamageRequest Weapon;
	Weapon.Source.Category = EARModifierSourceCategory::Weapon;
	Hub->WithOnHitDamageScale(0.5f, [&]()
	{
		Hub->ApplyOnHitDamageScale(Relic);
		Hub->ApplyOnHitDamageScale(Weapon);
		TestEqual(TEXT("Relic hit damage composes with its own multiplier"), Relic.ExtraDamageMultiplier, 0.8f);
		TestEqual(TEXT("Weapon damage remains full"), Weapon.ExtraDamageMultiplier, 1.0f);
		Hub->WithOnHitDamageScale(1.0f, [&]() { Hub->ApplyOnHitDamageScale(Relic); });
		TestEqual(TEXT("Kill callbacks use full damage"), Relic.ExtraDamageMultiplier, 0.8f);
		TestEqual(TEXT("Outer hit scope restored"), Hub->GetActiveOnHitDamageScale(), 0.5f);
	});
	TestEqual(TEXT("No damage scale leaks to the next attack"), Hub->GetActiveOnHitDamageScale(), 1.0f);
	return true;
}

#endif
