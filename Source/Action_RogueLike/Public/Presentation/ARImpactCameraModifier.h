#pragma once
#include "CoreMinimal.h"
#include "Camera/CameraModifier.h"
#include "ARImpactCameraModifier.generated.h"

/** Camera-only pulse. Real time keeps the shake short during an impact stop. */
UCLASS()
class ACTION_ROGUELIKE_API UARImpactCameraModifier : public UCameraModifier
{
    GENERATED_BODY()
public:
    void Pulse(float Seconds,float Centimeters);
    virtual bool ModifyCamera(float DeltaTime,FMinimalViewInfo& View) override;
    FVector LastOffset=FVector::ZeroVector;
private:
    double Started=0;
    float Duration=0,Strength=0;
};
