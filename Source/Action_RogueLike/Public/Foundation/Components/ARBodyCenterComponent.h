#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "ARBodyCenterComponent.generated.h"

/**
 * 보이는 몸의 가운데(0.10.0.1).
 * 액터 원점(루트 캡슐)은 발 쪽 판정 중심이고, 이 부품은 그 위치에서 화면 위(+X)로 떨어진 몸 그림 가운데다.
 * 몸 그림(Sprite0)은 이 부품의 자식이라 상대 위치 하나로 그림·카메라·무기·유물 연출 위치가 함께 맞는다.
 * Z는 0으로 둔다(높이 계산은 액터 Z를 그대로 쓴다). 위치는 'AR 몸 중심 위치' 노드로 읽는다.
 */
UCLASS(ClassGroup=(AR), meta=(BlueprintSpawnableComponent, DisplayName="몸 중심"))
class ACTION_ROGUELIKE_API UARBodyCenterComponent : public USceneComponent
{
	GENERATED_BODY()

public:
	UARBodyCenterComponent();
};
