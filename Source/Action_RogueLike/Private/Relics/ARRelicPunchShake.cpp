#include "Relics/ARRelicPunchShake.h"

#include "Camera/PlayerCameraManager.h"
#include "Relics/ARRelicVfx.h"

UARRelicPunchShakePattern::UARRelicPunchShakePattern(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
}

UARRelicVfxSubsystem* UARRelicPunchShakePattern::Vfx() const
{
	const UCameraShakeBase* Shake = GetShakeInstance();
	const APlayerCameraManager* Manager = Shake ? Shake->GetCameraManager() : nullptr;
	const UWorld* World = Manager ? Manager->GetWorld() : nullptr;
	return World ? World->GetSubsystem<UARRelicVfxSubsystem>() : nullptr;
}

void UARRelicPunchShakePattern::GetShakePatternInfoImpl(FCameraShakeInfo& OutInfo) const
{
	OutInfo.Duration = FCameraShakeDuration::Infinite();
}

void UARRelicPunchShakePattern::UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& OutResult)
{
	// 카메라 쪽 좌표: Y = 화면 오른쪽, Z = 화면 위. 화면을 +x로 옮기는 것 = 카메라를 -x로
	if (const UARRelicVfxSubsystem* V = Vfx())
	{
		const FVector2D Px = V->GetShakePixels();
		OutResult.Location = FVector(0, -Px.X * 3.125, Px.Y * 3.125);
	}
	OutResult.Flags = ECameraShakePatternUpdateResultFlags::SkipAutoScale;
}

bool UARRelicPunchShakePattern::IsFinishedImpl() const
{
	const UARRelicVfxSubsystem* V = Vfx();
	return !V || !V->IsShaking();
}

UARRelicPunchShake::UARRelicPunchShake(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	bSingleInstance = true;
	SetRootShakePattern(CreateDefaultSubobject<UARRelicPunchShakePattern>(TEXT("Pattern")));
}
