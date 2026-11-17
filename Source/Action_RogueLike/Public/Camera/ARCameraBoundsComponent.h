#pragma once

#include "CoreMinimal.h"
#include "Components/BoxComponent.h"
#include "ARCameraBoundsComponent.generated.h"

/** Authored ground rectangle only. Camera policy and calculations belong to the player. */
UCLASS(ClassGroup=(Camera), BlueprintType, meta=(BlueprintSpawnableComponent, DisplayName="카메라 경계 박스", ToolTip="방에 표시할 지면 영역만 지정합니다. 위치·Box Extent·수평 회전으로 조절하며, 시야와 휠 설정은 플레이어의 CameraFollowComponent에서 합니다."))
class ACTION_ROGUELIKE_API UARCameraBoundsComponent : public UBoxComponent
{
	GENERATED_BODY()
public:
	UARCameraBoundsComponent();
};
