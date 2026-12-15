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

	static constexpr float DefaultGain = .5f;
	UPROPERTY(Config) float MasterGain = DefaultGain;
	UPROPERTY(Config) float MusicGain = DefaultGain;
	UPROPERTY(Config) float EffectsGain = DefaultGain;
	UPROPERTY(Config) EARMenuAspect Aspect = EARMenuAspect::Fit;
};
