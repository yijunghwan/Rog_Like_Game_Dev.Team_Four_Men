#include "Foundation/Components/ARCameraFollowComponent.h"

#include "Components/SceneComponent.h"
#include "Camera/CameraComponent.h"
#include "Camera/ARCameraBoundsComponent.h"
#include "Camera/ARCameraBoundsMath.h"
#include "Engine/World.h"
#include "Foundation/Components/ARUIManagerComponent.h"
#include "Foundation/Core/ARBodyCenter.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

UARCameraFollowComponent::UARCameraFollowComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostPhysics;
}

void UARCameraFollowComponent::BeginPlay()
{
	Super::BeginPlay();
	UpdateZoom(0.f);
	SnapToTarget();
}

void UARCameraFollowComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!CameraAnchor || !GetOwner())
	{
		return;
	}
	UpdateZoom(DeltaTime);
	const FVector DesiredTarget = ARBody::Center(GetOwner()) + FollowTargetOffset + FVector(0.0f, 0.0f, CameraHeight);
	const FVector CenterTarget = ConstrainLocation(DesiredTarget);
	const FVector Current = CameraAnchor->GetComponentLocation();
	if (SnapDistance > 0.0f && FVector::Dist2D(Current, CenterTarget) >= SnapDistance)
	{
		CameraAnchor->SetWorldLocation(CenterTarget);
		return;
	}
	const float Radius = FMath::IsFinite(DeadZoneRadius) ? FMath::Max(0.0f, DeadZoneRadius) : 0.0f;
	const double PlayerDistance = FVector::Dist2D(Current, DesiredTarget);
	// Move only far enough to put the player on the circle; preserve vertical follow.
	const FVector HorizontalDirection = (DesiredTarget - Current).GetSafeNormal2D();
	const FVector Target = ConstrainLocation(DesiredTarget - HorizontalDirection * FMath::Min(double(Radius), PlayerDistance));
	const float Distance2D = FVector::Dist2D(Current, Target);
	const float ExtraDistance = FMath::Max(0.0f, Distance2D - AccelerationStartDistance);
	const float FollowSpeed = FMath::Clamp(BaseFollowSpeed + ExtraDistance * DistanceSpeedMultiplier, BaseFollowSpeed, MaximumFollowSpeed);
	// Zooming out or moving/resizing the box can invalidate the previous camera position.
	CameraAnchor->SetWorldLocation(ConstrainLocation(FMath::VInterpTo(Current, Target, DeltaTime, FollowSpeed)));
}

void UARCameraFollowComponent::SetCameraAnchor(USceneComponent* InCameraAnchor)
{
	CameraAnchor = InCameraAnchor;
}

void UARCameraFollowComponent::SnapToTarget()
{
	if (CameraAnchor && GetOwner())
	{
		UpdateZoom(0.f);
		CameraAnchor->SetWorldLocation(ConstrainLocation(ARBody::Center(GetOwner()) + FollowTargetOffset + FVector(0.0f, 0.0f, CameraHeight)));
	}
}

UCameraComponent* UARCameraFollowComponent::FindCamera() const
{
	return GetOwner() ? GetOwner()->FindComponentByClass<UCameraComponent>() : nullptr;
}

UARCameraBoundsComponent* UARCameraFollowComponent::GetCameraBounds() const
{
	auto* Bounds = CameraBounds.Get();
	return IsValid(Bounds) && IsValid(Bounds->GetOwner()) ? Bounds : nullptr;
}

void UARCameraFollowComponent::SetCameraBounds(UARCameraBoundsComponent* Bounds, bool bSnap)
{
	// A room supplies geometry only; switching it must not reset or finish zoom.
	CameraBounds = Bounds;
	if (bSnap) SnapToTarget();
}

float UARCameraFollowComponent::ClampViewWidth(float Width) const
{
	const float Minimum = FMath::IsFinite(MinimumViewWidth) ? FMath::Max(1.f, MinimumViewWidth) : 1.f;
	const float Maximum = FMath::IsFinite(MaximumViewWidth) ? FMath::Max(Minimum, MaximumViewWidth) : Minimum;
	return FMath::Clamp(FMath::IsFinite(Width) ? Width : Minimum, Minimum, Maximum);
}

void UARCameraFollowComponent::UpdateZoom(float DeltaTime)
{
	auto* Camera = FindCamera();
	if (!Camera) return;
	if (Camera->ProjectionMode == ECameraProjectionMode::Orthographic)
	{
		if (!bZoomInitialized)
		{
			// Preserve the existing BP's camera width unless explicitly overridden here.
			TargetViewWidth = ClampViewWidth(FMath::IsFinite(DefaultViewWidth) && DefaultViewWidth > 0.f ? DefaultViewWidth : Camera->OrthoWidth);
			Camera->SetOrthoWidth(TargetViewWidth);
			bZoomInitialized = true;
		}
		if (!bUsingOrthoZoom)
		{
			bOriginalOverrideAspectAxis = Camera->bOverrideAspectRatioAxisConstraint;
			OriginalAspectAxis = uint8(Camera->AspectRatioAxisConstraint);
			bUsingOrthoZoom = true;
		}
		TargetViewWidth = ClampViewWidth(TargetViewWidth);
		// A horizontal width has the same meaning with or without a room box.
		Camera->bOverrideAspectRatioAxisConstraint = true;
		Camera->AspectRatioAxisConstraint = AspectRatio_MaintainXFOV;
		const float Speed = FMath::IsFinite(ZoomInterpolationSpeed) ? FMath::Max(0.f, ZoomInterpolationSpeed) : 0.f;
		Camera->SetOrthoWidth(ClampViewWidth(Speed <= 0.f ? TargetViewWidth : FMath::FInterpTo(Camera->OrthoWidth, TargetViewWidth, DeltaTime, Speed)));
	}
	else if (bUsingOrthoZoom)
	{
		Camera->bOverrideAspectRatioAxisConstraint = bOriginalOverrideAspectAxis;
		Camera->AspectRatioAxisConstraint = EAspectRatioAxisConstraint(OriginalAspectAxis);
		bUsingOrthoZoom = false;
	}
}

bool UARCameraFollowComponent::CorrectBoundedView(FMinimalViewInfo& View) const
{
	const auto* Bounds = GetCameraBounds();
	if (!GetOwner() || View.ProjectionMode != ECameraProjectionMode::Orthographic) return false;
	float AspectRatio = View.AspectRatio;
	if (!View.bConstrainAspectRatio)
		if (const auto* Pawn = Cast<APawn>(GetOwner()))
			if (const auto* PC = Cast<APlayerController>(Pawn->GetController()))
			{
				int32 Width = 0, Height = 0; PC->GetViewportSize(Width,Height);
				if (Width > 0 && Height > 0) AspectRatio = float(Width)/Height;
			}
	// Modifiers such as camera shake also pass through the final screen constraint.
	FVector Location; bool bFits = false;
	if (Bounds && ARCameraBounds::ConstrainOrthoView(Bounds->GetComponentTransform(), Bounds->GetUnscaledBoxExtent(), FVector::ZeroVector,View.Rotation,View.OrthoWidth,AspectRatio,View.Location,Location,bFits)) View.Location = Location;
	// UE's automatic ortho planes otherwise move the entire view origin to the pawn,
	// undoing a detached camera anchor's dead zone even without a room box.
	// Keep automatic depth
	// calculation, but let it move only along the viewing ray (no lateral recenter).
	const FVector Forward = View.Rotation.Vector();
	const double Depth = FVector::DotProduct(GetOwner()->GetActorLocation() - View.Location, Forward);
	View.SetCameraToViewTarget(View.Location + Forward * Depth);
	return true;
}

FVector UARCameraFollowComponent::ConstrainLocation(const FVector& DesiredLocation)
{
	bViewFitsBounds = true;
	auto* Bounds = GetCameraBounds();
	auto* Camera = FindCamera();
	if (!Bounds || !Camera || !CameraAnchor) return DesiredLocation;
	if (Camera->ProjectionMode != ECameraProjectionMode::Orthographic) { bViewFitsBounds = false; return DesiredLocation; }
	float AspectRatio = Camera->AspectRatio;
	if (!Camera->bConstrainAspectRatio)
		if (const auto* Pawn = Cast<APawn>(GetOwner()))
			if (const auto* PC = Cast<APlayerController>(Pawn->GetController()))
			{
				int32 Width = 0, Height = 0; PC->GetViewportSize(Width, Height);
				if (Width > 0 && Height > 0) AspectRatio = float(Width) / Height;
			}
	FVector Result;
	if (!ARCameraBounds::ConstrainOrthoView(Bounds->GetComponentTransform(), Bounds->GetUnscaledBoxExtent(), Camera->GetComponentLocation() - CameraAnchor->GetComponentLocation(), Camera->GetComponentRotation(),
		Camera->OrthoWidth, AspectRatio, DesiredLocation, Result, bViewFitsBounds)) return DesiredLocation;
	return Result;
}

bool UARCameraFollowComponent::AddZoomInput(float WheelDelta)
{
	auto* Camera = FindCamera();
	const auto* Pawn = Cast<APawn>(GetOwner());
	const auto* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
	if (!bAllowMouseWheelZoom || !Camera || Camera->ProjectionMode != ECameraProjectionMode::Orthographic ||
		!PC || !PC->IsLocalController() || PC->GetViewTarget() != Pawn || !GetWorld() || UGameplayStatics::IsGamePaused(this) ||
		!FMath::IsFinite(WheelDelta) || FMath::IsNearlyZero(WheelDelta)) return false;
	if (const auto* UI = GetOwner()->FindComponentByClass<UARUIManagerComponent>(); UI && UI->IsScreenOpen()) return false;
	UpdateZoom(0.f);
	const float Step = FMath::IsFinite(WheelStep) ? FMath::Max(0.f, WheelStep) : 0.f;
	TargetViewWidth = ClampViewWidth(TargetViewWidth - WheelDelta * Step);
	return Step > 0.f;
}

