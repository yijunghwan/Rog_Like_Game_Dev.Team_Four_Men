#include "Presentation/ARImpactCameraModifier.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"

void UARImpactCameraModifier::Pulse(float Seconds,float Centimeters)
{
    Started=GetWorld()?GetWorld()->GetRealTimeSeconds():0;
    Duration=FMath::Clamp(Seconds,0.f,.6f);Strength=FMath::Clamp(Centimeters,0.f,30.f);
    LastOffset=FVector::ZeroVector;EnableModifier();
}
bool UARImpactCameraModifier::ModifyCamera(float DeltaTime,FMinimalViewInfo& View)
{
    LastOffset=FVector::ZeroVector;
    const double Age=GetWorld()?GetWorld()->GetRealTimeSeconds()-Started:Duration;
    if (Duration<=0 || Age>=Duration) { DisableModifier(true);return false; }
    const float Fade=FMath::Square(1-float(Age)/Duration);
    const FQuat Facing=View.Rotation.Quaternion();
    LastOffset=(Facing.GetRightVector()*FMath::Sin(float(Age)*119.f)+Facing.GetUpVector()*FMath::Sin(float(Age)*153.f+1.1f)*.65f)*Strength*Fade;
    View.Location+=LastOffset;
    return false;
}
