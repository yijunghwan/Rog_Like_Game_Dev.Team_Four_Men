#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "ARBodyCenterBlueprintLibrary.generated.h"

/**
 * 몸 중심 위치 노드(0.10.0.1). 새 무기·유물은 플레이어 위치를 'Get Actor Location' 대신 이 노드로 읽는다.
 * 액터 위치(발)는 벽 충돌·피격·적 추적·바닥 배치·플레이어 자신 이동에만 쓴다.
 */
UCLASS()
class ACTION_ROGUELIKE_API UARBodyCenterBlueprintLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintPure, Category="AR|위치", meta=(DisplayName="몸 중심 위치",
		ToolTip="몸 중심 부품이 있으면 보이는 몸 가운데(높이는 액터 Z), 없으면 액터 위치를 돌려줍니다. 연출 위치·발사 원점·주변 범위에 씁니다."))
	static FVector GetBodyCenterLocation(AActor* Actor);

	UFUNCTION(BlueprintPure, Category="AR|위치", meta=(DisplayName="몸 중심 오프셋",
		ToolTip="몸 중심 − 액터 위치(평면). 부품이 없으면 0입니다. 몸 기준 점을 액터 이동 목표로 바꿀 때 뺍니다."))
	static FVector GetBodyCenterOffset(AActor* Actor);

	UFUNCTION(BlueprintPure, Category="AR|위치", meta=(DisplayName="몸 중심 위치(벽 안쪽 보정)",
		ToolTip="발에서 몸 중심까지 판정 반지름 크기로 쓸어 벽(정적·동적 물체)에 막히면 막힌 자리를 돌려줍니다. 위쪽 벽에 붙었을 때 발사 원점·추적 시작점이 벽 속에 들어가지 않게 합니다. 벽이 없으면 몸 중심 위치와 같습니다."))
	static FVector GetBodyCenterLocationWallSafe(AActor* Actor);
};
