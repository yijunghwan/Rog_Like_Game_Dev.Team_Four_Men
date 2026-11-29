#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameUserSettings.h"
#include "ARMenuUserSettings.generated.h"

UENUM()
enum class EARMenuAspect : uint8
{
	Fit,
	Ratio16x9,
	Ratio16x10,
	Ratio4x3
};

UCLASS(Config=GameUserSettings)
class UARMenuUserSettings : public UGameUserSettings
{
	GENERATED_BODY()

public:
	UARMenuUserSettings();
	virtual void LoadSettings(bool bForceReload = false) override;
	virtual void ValidateSettings() override;
	virtual void SetToDefaults() override;

	UPROPERTY(Config) float MasterGain = 1.0f;
	UPROPERTY(Config) float MusicGain = 1.0f;
	UPROPERTY(Config) float EffectsGain = 1.0f;
	UPROPERTY(Config) EARMenuAspect Aspect = EARMenuAspect::Fit;
};
