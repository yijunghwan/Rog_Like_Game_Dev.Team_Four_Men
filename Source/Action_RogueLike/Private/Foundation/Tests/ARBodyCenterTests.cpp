#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
#include "Misc/AutomationTest.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "PaperFlipbookComponent.h"
#include "Foundation/Blueprint/ARBodyCenterBlueprintLibrary.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARBodyCenterComponent.h"
#include "Foundation/Components/ARCameraFollowComponent.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "Presentation/ARVisualCenter.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARBodyCenterTest, "AR.Foundation.BodyCenter",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARBodyCenterTest::RunTest(const FString& Parameters)
{
	const FName WorldName = MakeUniqueObjectName(GetTransientPackage(), UWorld::StaticClass(), TEXT("BodyCenterTestWorld"));
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, WorldName, GetTransientPackage());
	World->AddToRoot();
	GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());

	auto* Player = World->SpawnActor<AARPlayerCharacter>();
	auto* Body = Player ? Player->GetBodyCenterComponent() : nullptr;
	TestNotNull(TEXT("Player has body center component"), Body);
	if (Player && Body)
	{
		TestTrue(TEXT("Body sprite is attached to body center"), Player->GetSprite() && Player->GetSprite()->GetAttachParent() == Body);
		Player->SetActorLocation(FVector(100, 200, 50));
		// Native default is zero: everything stays at the actor location.
		TestTrue(TEXT("Zero offset keeps center at actor"), ARBody::Center(Player).Equals(Player->GetActorLocation(), .001));
		TestTrue(TEXT("Zero offset VisualOffset"), ARPresentation::VisualOffset(Player).IsNearlyZero(.001));

		Body->SetRelativeLocation(FVector(31.25, 0, 0));
		const FVector Expected(131.25, 200, 50);
		TestTrue(TEXT("Center follows body component"), ARBody::Center(Player).Equals(Expected, .001));
		TestTrue(TEXT("Offset is planar body offset"), ARBody::Offset(Player).Equals(FVector(31.25, 0, 0), .001));
		TestTrue(TEXT("VisualOffset uses body center"), ARPresentation::VisualOffset(Player).Equals(FVector(31.25, 0, 0), .001));
		TestTrue(TEXT("Blueprint node matches"), UARBodyCenterBlueprintLibrary::GetBodyCenterLocation(Player).Equals(Expected, .001));
		TestTrue(TEXT("Wall-safe node without walls equals center"), UARBodyCenterBlueprintLibrary::GetBodyCenterLocationWallSafe(Player).Equals(Expected, .001));
		const FVector SpriteXY = Player->GetSprite()->GetComponentLocation();
		TestTrue(TEXT("Body sprite moves with body center"), FMath::IsNearlyEqual(SpriteXY.X, 131.25, .001) && FMath::IsNearlyEqual(SpriteXY.Y, 200., .001));

		auto* Follow = Player->FindComponentByClass<UARCameraFollowComponent>();
		auto* Anchor = Player->GetTopDownCamera()->GetAttachParent();
		Follow->SetCameraAnchor(Anchor);
		Follow->SnapToTarget();
		TestTrue(TEXT("Camera follows body center"), FMath::IsNearlyEqual(Anchor->GetComponentLocation().X, 131.25, .01)
			&& FMath::IsNearlyEqual(Anchor->GetComponentLocation().Y, 200., .01));
	}

	AActor* Other = World->SpawnActor<AActor>();
	if (Other)
	{
		USceneComponent* Root = NewObject<USceneComponent>(Other);
		Other->SetRootComponent(Root); Root->RegisterComponent();
		Other->SetActorLocation(FVector(-40, 10, 5));
		TestTrue(TEXT("Actor without body center uses actor location"), UARBodyCenterBlueprintLibrary::GetBodyCenterLocation(Other).Equals(FVector(-40, 10, 5), .001));
		TestTrue(TEXT("Actor without body center has zero offset"), UARBodyCenterBlueprintLibrary::GetBodyCenterOffset(Other).IsNearlyZero(.001));
	}
	TestTrue(TEXT("Null actor is safe"), UARBodyCenterBlueprintLibrary::GetBodyCenterLocation(nullptr).IsNearlyZero());

	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	World->RemoveFromRoot();
	return true;
}
#endif
