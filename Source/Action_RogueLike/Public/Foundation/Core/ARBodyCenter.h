#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Foundation/Components/ARBodyCenterComponent.h"

/**
 * 몸 중심 위치(0.10.0.1). C++에서 플레이어 위치를 '보이는 몸' 기준으로 읽을 때 쓴다.
 * - 몸 중심 부품이 있으면 그 평면 위치 + 액터 Z, 없으면 액터 위치(적·다른 액터는 지금과 같다).
 * - 발(액터 위치) 기준이 맞는 곳(벽 충돌·피격·적 추적·바닥 배치·플레이어 자신 이동)은 GetActorLocation을 그대로 쓴다.
 */
namespace ARBody
{
inline const UARBodyCenterComponent* Find(const AActor* Actor)
{
	return Actor ? Actor->FindComponentByClass<UARBodyCenterComponent>() : nullptr;
}

inline FVector Center(const AActor* Actor)
{
	if (!Actor) return FVector::ZeroVector;
	const FVector Location = Actor->GetActorLocation();
	if (const UARBodyCenterComponent* Body = Find(Actor))
	{
		FVector Point = Body->GetComponentLocation();
		Point.Z = Location.Z;
		return Point;
	}
	return Location;
}

/** 몸 중심 − 액터 위치(평면). 부품이 없으면 0. 몸 기준 점을 액터 목표로 바꿀 때 뺀다. */
inline FVector Offset(const AActor* Actor)
{
	if (!Actor) return FVector::ZeroVector;
	FVector Delta = Center(Actor) - Actor->GetActorLocation();
	Delta.Z = 0;
	return Delta;
}
}
