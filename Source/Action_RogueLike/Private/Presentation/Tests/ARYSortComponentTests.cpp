#include "Misc/AutomationTest.h"
#include "Presentation/ARYSortComponent.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARYSortDepthOffsetTest, "AR.Presentation.YSort.DepthOffset",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FARYSortDepthOffsetTest::RunTest(const FString& Parameters)
{
	// 기준값(X − 반지름)이 플레이어보다 작으면(화면 아래) 양수 = 앞.
	TestEqual(TEXT("Same key keeps player depth"), UARYSortComponent::ComputeDepthOffset(100.0, 100.0, 0.05f, 50.f), 0.f);
	TestEqual(TEXT("Lower on screen is in front"), UARYSortComponent::ComputeDepthOffset(0.0, 100.0, 0.05f, 50.f), 5.f);
	TestEqual(TEXT("Higher on screen is behind"), UARYSortComponent::ComputeDepthOffset(200.0, 100.0, 0.05f, 50.f), -5.f);
	TestEqual(TEXT("Clamped to max depth"), UARYSortComponent::ComputeDepthOffset(-5000.0, 0.0, 0.05f, 50.f), 50.f);
	TestEqual(TEXT("Clamped to negative max depth"), UARYSortComponent::ComputeDepthOffset(5000.0, 0.0, 0.05f, 50.f), -50.f);
	TestEqual(TEXT("Min depth pushes front past attached sword"), UARYSortComponent::ComputeDepthOffset(90.0, 100.0, 0.05f, 50.f, 3.f), 3.5f);
	TestEqual(TEXT("Min depth pushes behind"), UARYSortComponent::ComputeDepthOffset(110.0, 100.0, 0.05f, 50.f, 3.f), -3.5f);
	TestEqual(TEXT("Min depth keeps tie at zero"), UARYSortComponent::ComputeDepthOffset(100.0, 100.0, 0.05f, 50.f, 3.f), 0.f);
	return true;
}

#endif
