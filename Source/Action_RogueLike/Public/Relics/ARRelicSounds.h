// 유물 전용 효과음 표(2026-11-30). 연출 실행기(UARRelicVfxSubsystem)가 연출 함수 안에서 계열 소리를 재생한다.
// 공용 전투 연출 DA(DA_CombatPresentation)는 건드리지 않는다.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ARRelicSounds.generated.h"

class USoundBase;

USTRUCT(BlueprintType)
struct FARRelicSound
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="음원")) TObjectPtr<USoundBase> Sound;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="음량", ClampMin="0")) float Volume = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="피치", ClampMin="0.1")) float Pitch = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="최소 재생 간격(초)", ClampMin="0")) float MinimumInterval = .06f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="피치 흔들림", ClampMin="0", ToolTip="재생할 때마다 피치를 ±이 값만큼 무작위로 바꿔 반복이 덜 거슬리게 한다")) float PitchJitter = .04f;
};

/** 유물 효과음 표. 키는 계열 ID(R01~R36, RU01~RU10, RS01) */
UCLASS(BlueprintType)
class ACTION_ROGUELIKE_API UARRelicSoundTable : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	static constexpr const TCHAR* DefaultPath = TEXT("/Game/Game/Objects/Items/Relics/Presentation/Audio/DA_RelicSounds.DA_RelicSounds");

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="효과음", meta=(DisplayName="ID별 효과음")) TMap<FName, FARRelicSound> Sounds;
	/** 유물 소리가 한꺼번에 몰릴 때 동시에 재생할 수 있는 최대 개수 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="효과음", meta=(DisplayName="동시 재생 상한", ClampMin="1")) int32 MaxConcurrent = 6;
	/** 전체 유물 소리 음량 배율 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="효과음", meta=(DisplayName="전체 음량", ClampMin="0")) float MasterVolume = 1.f;
};
