#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
#include "Misc/AutomationTest.h"
#include "Camera/ARCameraBoundsComponent.h"
#include "Camera/ARCameraBoundsMath.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Foundation/Components/ARCameraFollowComponent.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARCameraBoundsGeometryTest, "AR.Camera.Bounds.Geometry",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARCameraBoundsGeometryTest::RunTest(const FString& Parameters)
{
	auto* Bounds = NewObject<UARCameraBoundsComponent>();
	Bounds->SetBoxExtent(FVector(1000, 800, 100));
	TestEqual(TEXT("Camera box has no physical collision"), Bounds->GetCollisionEnabled(), ECollisionEnabled::NoCollision);
	TestFalse(TEXT("Camera box does not generate overlaps"), Bounds->GetGenerateOverlapEvents());
	for (double BoxYaw : {0., 30.}) for (double CameraYaw : {0., 45., 90.})
		for (double Pitch : {-90., -70.}) for (float Aspect : {4.f/3.f, 16.f/9.f, 9.f/16.f})
		{
			Bounds->SetWorldTransform(FTransform(FRotator(0, BoxYaw, 0), FVector(300,-500,0), FVector(1.2,1.5,1)));
			const FRotator Rotation(Pitch,CameraYaw,0);
			FVector Result; bool bFits = false;
			TestTrue(TEXT("Valid projection"), ARCameraBounds::ConstrainOrthoView(Bounds->GetComponentTransform(), Bounds->GetUnscaledBoxExtent(), FVector::ZeroVector,Rotation,600,Aspect,FVector(5000,-5000,2000),Result,bFits));
			TestTrue(TEXT("View fits this box"), bFits);
			TestTrue(TEXT("Camera height preserved"), FMath::IsNearlyEqual(Result.Z,2000.,.001));
			for (int32 X : {-1,1}) for (int32 Y : {-1,1})
			{
				const FVector Origin = Result + FRotationMatrix(Rotation).GetUnitAxis(EAxis::Y)*(X*300.) + FRotationMatrix(Rotation).GetUnitAxis(EAxis::Z)*(Y*300./Aspect);
				const FVector Forward = Rotation.Vector();
				const FVector Corner = Bounds->GetComponentTransform().InverseTransformPosition(Origin + Forward*(-Origin.Z/Forward.Z));
				TestTrue(TEXT("Every projected corner is inside authored X"), FMath::Abs(Corner.X)<=1000.001);
				TestTrue(TEXT("Every projected corner is inside authored Y"), FMath::Abs(Corner.Y)<=800.001);
			}
		}
	Bounds->SetWorldTransform(FTransform::Identity);
	FVector Result; bool bFits = true;
	TestTrue(TEXT("Oversized view still has stable position"), ARCameraBounds::ConstrainOrthoView(Bounds->GetComponentTransform(), Bounds->GetUnscaledBoxExtent(), FVector::ZeroVector,FRotator(-90,0,0),4000,1,FVector(5000,5000,2000),Result,bFits));
	TestFalse(TEXT("Oversized view explicitly reported"), bFits);
	TestTrue(TEXT("Oversized axes centered"), Result.Equals(FVector(0,0,2000),.001));
	TestFalse(TEXT("Horizontal camera safely rejected"), ARCameraBounds::ConstrainOrthoView(Bounds->GetComponentTransform(), Bounds->GetUnscaledBoxExtent(), FVector::ZeroVector,FRotator::ZeroRotator,500,1,FVector(0,0,2000),Result,bFits));
	TestFalse(TEXT("Zero aspect safely rejected"), ARCameraBounds::ConstrainOrthoView(Bounds->GetComponentTransform(), Bounds->GetUnscaledBoxExtent(), FVector::ZeroVector,FRotator(-90,0,0),500,0,FVector(0,0,2000),Result,bFits));
	auto* Settings = NewObject<UARCameraFollowComponent>();
	Settings->MinimumViewWidth = 800; Settings->MaximumViewWidth = 1600;
	TestEqual(TEXT("Near zoom limit"), Settings->ClampViewWidth(100),800.f);
	TestEqual(TEXT("Far zoom limit"), Settings->ClampViewWidth(5000),1600.f);
	Settings->MaximumViewWidth = 200;
	TestEqual(TEXT("Inverted limits do not create invalid view"), Settings->ClampViewWidth(500),800.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARCameraBoundsLifecycleTest, "AR.Camera.Bounds.Lifecycle",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARCameraBoundsLifecycleTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game,false,NAME_None,GetTransientPackage());
	World->AddToRoot(); GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	auto* Player = World->SpawnActor<AARPlayerCharacter>();
	auto* Camera = Player->GetTopDownCamera();
	auto* Follow = Player->FindComponentByClass<UARCameraFollowComponent>();
	Follow->SetCameraAnchor(Camera->GetAttachParent());
	Camera->SetOrthoWidth(1800); const float Original = Camera->OrthoWidth;
	Camera->bOverrideAspectRatioAxisConstraint = false;
	Camera->AspectRatioAxisConstraint = AspectRatio_MaintainYFOV;
	auto* Owner = World->SpawnActor<AActor>();
	auto* Bounds = NewObject<UARCameraBoundsComponent>(Owner); Owner->AddInstanceComponent(Bounds); Owner->SetRootComponent(Bounds); Bounds->RegisterComponent();
	Follow->MinimumViewWidth = 600; Follow->MaximumViewWidth = 2400;
	Follow->SetCameraBounds(Bounds);
	TestTrue(TEXT("Explicit geometry selected"), Follow->GetCameraBounds()==Bounds);
	TestEqual(TEXT("Zero default preserves BP-authored camera width"), Camera->OrthoWidth,Original);
	TestTrue(TEXT("Horizontal width semantics in all window shapes"),Camera->bOverrideAspectRatioAxisConstraint && Camera->AspectRatioAxisConstraint==AspectRatio_MaintainXFOV);
	FMinimalViewInfo FinalView; FinalView.ProjectionMode=ECameraProjectionMode::Orthographic;
	FinalView.Rotation=FRotator(-90,0,0); FinalView.Location=FVector(5000,5000,2000);
	FinalView.OrthoWidth=1200; FinalView.AspectRatio=16.f/9.f; FinalView.bConstrainAspectRatio=true;
	TestTrue(TEXT("Final render view opts into correction"),Follow->CorrectBoundedView(FinalView));
	TestTrue(TEXT("Final shake/modifier location constrained"),FMath::Abs(FinalView.Location.X)<=412.501 && FMath::Abs(FinalView.Location.Y)<=150.001);
	Follow->MaximumViewWidth = 1600;
	Follow->TickComponent(.1f,LEVELTICK_All,nullptr);
	TestEqual(TEXT("Player runtime zoom limit takes effect"), Camera->OrthoWidth,1600.f);
	Follow->SetCameraBounds(nullptr);
	TestEqual(TEXT("Removing geometry preserves current zoom"),Camera->OrthoWidth,1600.f);
	TestEqual(TEXT("Removing geometry preserves target zoom"),Follow->GetTargetViewWidth(),1600.f);
	TestNull(TEXT("Unbounded room clears box"),Follow->GetCameraBounds());
	TestFalse(TEXT("No final boundary correction in unbounded view"),Follow->CorrectBoundedView(FinalView));
	auto* OtherRoom = World->SpawnActor<AActor>();
	auto* OtherBounds = NewObject<UARCameraBoundsComponent>(OtherRoom); OtherRoom->AddInstanceComponent(OtherBounds); OtherRoom->SetRootComponent(OtherBounds); OtherBounds->RegisterComponent();
	OtherBounds->SetWorldLocation(FVector(2000,1000,0));
	Follow->SetCameraBounds(OtherBounds);
	TestEqual(TEXT("Different room geometry does not reset zoom"),Camera->OrthoWidth,1600.f);
	TestEqual(TEXT("Different room geometry does not reset zoom target"),Follow->GetTargetViewWidth(),1600.f);
	OtherBounds->DestroyComponent(); Follow->TickComponent(.1f,LEVELTICK_All,nullptr);
	TestEqual(TEXT("Destroyed geometry preserves player zoom"),Camera->OrthoWidth,1600.f);
	TestNull(TEXT("Destroyed geometry is ignored safely"),Follow->GetCameraBounds());
	Camera->ProjectionMode=ECameraProjectionMode::Perspective; Follow->TickComponent(.1f,LEVELTICK_All,nullptr);
	TestTrue(TEXT("Perspective switch restores prior aspect policy"),!Camera->bOverrideAspectRatioAxisConstraint && Camera->AspectRatioAxisConstraint==AspectRatio_MaintainYFOV);
	auto* ExplicitPlayer = World->SpawnActor<AARPlayerCharacter>();
	auto* ExplicitCamera = ExplicitPlayer->GetTopDownCamera();
	auto* ExplicitFollow = ExplicitPlayer->FindComponentByClass<UARCameraFollowComponent>();
	ExplicitCamera->SetOrthoWidth(1800); ExplicitFollow->DefaultViewWidth=1200;
	ExplicitFollow->SetCameraAnchor(ExplicitCamera->GetAttachParent()); ExplicitFollow->SnapToTarget();
	TestEqual(TEXT("Player default applies even with no room box"),ExplicitCamera->OrthoWidth,1200.f);
	ExplicitFollow->DefaultViewWidth=900; ExplicitFollow->SnapToTarget();
	TestEqual(TEXT("Default is an initial value, not reset on snap or room entry"),ExplicitCamera->OrthoWidth,1200.f);
	GEngine->DestroyWorldContext(World); World->DestroyWorld(false); World->RemoveFromRoot();
	return true;
}
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FARCameraDeadZoneTest, "AR.Camera.Follow.DeadZone",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FARCameraDeadZoneTest::RunTest(const FString& Parameters)
{
	const FName WorldName = MakeUniqueObjectName(GetTransientPackage(), UWorld::StaticClass(), TEXT("CameraDeadZoneTestWorld"));
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, WorldName, GetTransientPackage());
	World->AddToRoot();
	GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	auto* Player = World->SpawnActor<AARPlayerCharacter>();
	auto* Camera = Player->GetTopDownCamera();
	auto* Anchor = Camera->GetAttachParent();
	auto* Follow = Player->FindComponentByClass<UARCameraFollowComponent>();
	Follow->SetCameraAnchor(Anchor);
	Follow->DeadZoneRadius = 100;
	Follow->SnapToTarget();
	const FVector Initial = Anchor->GetComponentLocation();
	Player->SetActorLocation(FVector(60, 60, 0));
	Follow->TickComponent(.02f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Inside circle keeps camera still"), Anchor->GetComponentLocation().Equals(Initial, .001));
	Player->SetActorLocation(FVector(80, 60, 0));
	Follow->TickComponent(.02f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Exact circle edge stays still"), Anchor->GetComponentLocation().Equals(Initial, .001));
	Player->SetActorLocation(FVector(120, 160, 0));
	Follow->TickComponent(.02f, LEVELTICK_All, nullptr);
	const FVector Step = Anchor->GetComponentLocation() - Initial;
	TestTrue(TEXT("Outside circle follows smoothly in both axes"), Step.X > 0 && Step.Y > 0 && Step.Size2D() < 100);
	TestTrue(TEXT("Radial follow preserves direction"), FMath::IsNearlyEqual(Step.X / Step.Y, .75, .001));
	Follow->TickComponent(1.f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Follow settles on circle edge"), Anchor->GetComponentLocation().Equals(FVector(60, 80, Initial.Z), .001));
	Follow->TickComponent(.02f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Stationary player does not recenter after settling"), Anchor->GetComponentLocation().Equals(FVector(60, 80, Initial.Z), .001));
	Follow->DeadZoneRadius = 25;
	Follow->TickComponent(1.f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Runtime radius edits take effect"), FMath::IsNearlyEqual(FVector::Dist2D(Anchor->GetComponentLocation(), Player->GetActorLocation()), 25., .001));
	Follow->DeadZoneRadius = 0;
	Follow->TickComponent(1.f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Zero radius restores centered follow"), Anchor->GetComponentLocation().Equals(FVector(120, 160, Initial.Z), .001));
	Follow->DeadZoneRadius = -100;
	Player->SetActorLocation(FVector(150, 180, 0));
	Follow->TickComponent(1.f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Negative runtime radius behaves as zero"), Anchor->GetComponentLocation().Equals(FVector(150, 180, Initial.Z), .001));
	Follow->DeadZoneRadius = 100;
	Player->SetActorLocation(FVector(2000, 0, 0));
	Follow->TickComponent(.01f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Long-distance snap still centers immediately"), Anchor->GetComponentLocation().Equals(FVector(2000, 0, Initial.Z), .001));
	Player->SetActorLocation(FVector::ZeroVector);
	Follow->SnapToTarget();
	TestTrue(TEXT("Explicit snap centers inside the dead zone"), Anchor->GetComponentLocation().Equals(Initial, .001));

	Follow->MinimumViewWidth = 200;
	Follow->MaximumViewWidth = 600;
	Camera->bConstrainAspectRatio = true;
	Camera->AspectRatio = 1;
	Camera->SetOrthoWidth(600);
	Follow->SnapDistance = 0;
	auto* Owner = World->SpawnActor<AActor>();
	auto* Bounds = NewObject<UARCameraBoundsComponent>(Owner);
	Owner->AddInstanceComponent(Bounds); Owner->SetRootComponent(Bounds); Bounds->RegisterComponent();
	Bounds->SetBoxExtent(FVector(700, 700, 100));
	Follow->SetCameraBounds(Bounds);
	Follow->TickComponent(1.f, LEVELTICK_All, nullptr);
	Player->SetActorLocation(FVector(650, 0, 0));
	Follow->TickComponent(1.f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Room bounds take priority over circle"), FMath::IsNearlyEqual(Anchor->GetComponentLocation().X, 400., .01));
	Bounds->SetBoxExtent(FVector(350, 350, 100));
	Follow->TickComponent(.01f, LEVELTICK_All, nullptr);
	TestTrue(TEXT("Resized bounds immediately constrain dead-zone camera"), FMath::IsNearlyEqual(Anchor->GetComponentLocation().X, 50., .01));
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	World->RemoveFromRoot();
	return true;
}
#endif
