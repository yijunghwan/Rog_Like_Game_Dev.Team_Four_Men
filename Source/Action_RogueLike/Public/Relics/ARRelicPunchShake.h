#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraShakeBase.h"
#include "ARRelicPunchShake.generated.h"

/**
 * 유물 타격감 흔들림(시연 engine.js render: shake > 0이면 매 프레임 화면을 ±2px 무작위로 옮김, 0.2초를 넘게 남으면 가로 1.5배).
 * 흔들림 양은 UARRelicVfxSubsystem이 매 프레임 정하고, 이 패턴은 그 값을 카메라에 더한다. 시간이 다 되면 끝난다.
 * 유물 그림판 층은 같은 양을 되돌려 세상과 함께 흔들린다.
 */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicPunchShakePattern : public UCameraShakePattern
{
	GENERATED_BODY()

public:
	UARRelicPunchShakePattern(const FObjectInitializer& ObjectInitializer);

private:
	virtual void GetShakePatternInfoImpl(FCameraShakeInfo& OutInfo) const override;
	virtual void UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& OutResult) override;
	virtual bool IsFinishedImpl() const override;
	class UARRelicVfxSubsystem* Vfx() const;
};

UCLASS()
class ACTION_ROGUELIKE_API UARRelicPunchShake : public UCameraShakeBase
{
	GENERATED_BODY()

public:
	UARRelicPunchShake(const FObjectInitializer& ObjectInitializer);
};
