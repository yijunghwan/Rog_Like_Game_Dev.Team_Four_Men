#include "Camera/ARCameraBoundsMath.h"

bool ARCameraBounds::ConstrainOrthoView(const FTransform& Transform, const FVector& Extent,
	const FVector& CameraOffset, const FRotator& CameraRotation,
	float ViewWidth, float AspectRatio, const FVector& DesiredAnchor, FVector& Result, bool& bViewFits)
{
	Result = DesiredAnchor; bViewFits = false;
	const FVector Scale = Transform.GetScale3D();
	if (DesiredAnchor.ContainsNaN() || CameraOffset.ContainsNaN() || CameraRotation.ContainsNaN() ||
		!FMath::IsFinite(ViewWidth) || !FMath::IsFinite(AspectRatio) || ViewWidth <= 0 || AspectRatio <= 0 ||
		Extent.X <= 0 || Extent.Y <= 0 || Scale.GetAbsMin() <= UE_SMALL_NUMBER ||
		FMath::Abs(Transform.GetUnitAxis(EAxis::Z).Z) < .9999)
		return false;

	const FVector Forward = CameraRotation.Vector();
	const FVector LocalDirection = Transform.InverseTransformVector(Forward);
	if (FMath::Abs(LocalDirection.Z) < UE_SMALL_NUMBER) return false;
	const FVector Right = FRotationMatrix(CameraRotation).GetUnitAxis(EAxis::Y);
	const FVector Up = FRotationMatrix(CameraRotation).GetUnitAxis(EAxis::Z);
	const FVector LocalAnchor = Transform.InverseTransformPosition(DesiredAnchor);
	FVector2D Minimum(TNumericLimits<double>::Max(), TNumericLimits<double>::Max());
	FVector2D Maximum(-TNumericLimits<double>::Max(), -TNumericLimits<double>::Max());
	for (int32 X : {-1, 1}) for (int32 Y : {-1, 1})
	{
		const FVector Corner = DesiredAnchor + CameraOffset + Right * (X * ViewWidth * .5) + Up * (Y * ViewWidth / AspectRatio * .5);
		const FVector LocalOrigin = Transform.InverseTransformPosition(Corner);
		const double Distance = -LocalOrigin.Z / LocalDirection.Z;
		if (!FMath::IsFinite(Distance) || Distance < 0) return false;
		const FVector Offset = LocalOrigin + LocalDirection * Distance - LocalAnchor;
		Minimum.X = FMath::Min(Minimum.X, Offset.X); Minimum.Y = FMath::Min(Minimum.Y, Offset.Y);
		Maximum.X = FMath::Max(Maximum.X, Offset.X); Maximum.Y = FMath::Max(Maximum.Y, Offset.Y);
	}
	const FVector2D Low(-Extent.X - Minimum.X, -Extent.Y - Minimum.Y);
	const FVector2D High(Extent.X - Maximum.X, Extent.Y - Maximum.Y);
	bViewFits = Low.X <= High.X && Low.Y <= High.Y;
	FVector Clamped = LocalAnchor;
	Clamped.X = Low.X <= High.X ? FMath::Clamp(LocalAnchor.X, Low.X, High.X) : (Low.X + High.X) * .5;
	Clamped.Y = Low.Y <= High.Y ? FMath::Clamp(LocalAnchor.Y, Low.Y, High.Y) : (Low.Y + High.Y) * .5;
	Result = Transform.TransformPosition(Clamped);
	return !Result.ContainsNaN();
}
