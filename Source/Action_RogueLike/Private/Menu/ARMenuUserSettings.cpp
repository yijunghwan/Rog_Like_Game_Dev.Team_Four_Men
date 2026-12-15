#include "Menu/ARMenuUserSettings.h"

#include "Misc/ConfigCacheIni.h"

UARMenuUserSettings::UARMenuUserSettings()
{
	SetFrameRateLimit(60.0f);
}

void UARMenuUserSettings::SetToDefaults()
{
	Super::SetToDefaults();
	SetFrameRateLimit(60.0f);
	MasterGain = DefaultGain;
	MusicGain = DefaultGain;
	EffectsGain = DefaultGain;
	Aspect = EARMenuAspect::Fit;
}

void UARMenuUserSettings::ValidateSettings()
{
	Super::ValidateSettings();

	for (float* Gain : { &MasterGain, &MusicGain, &EffectsGain })
	{
		*Gain = FMath::IsFinite(*Gain) ? FMath::Clamp(*Gain, 0.0f, 1.0f) : DefaultGain;
	}
	if (Aspect > EARMenuAspect::Ratio4x3)
	{
		Aspect = EARMenuAspect::Fit;
	}
	if (GetFrameRateLimit() != 0.0f && GetFrameRateLimit() != 60.0f)
	{
		SetFrameRateLimit(60.0f);
	}
}

void UARMenuUserSettings::LoadSettings(bool bForceReload)
{
	Super::LoadSettings(bForceReload);
	int32 VersionOnDisk = 0;
	const FString NewSection = GetClass()->GetPathName();
	const TCHAR* OldSection = TEXT("/Script/Engine.GameUserSettings");
	if (GConfig->GetInt(*NewSection, TEXT("Version"), VersionOnDisk, GGameUserSettingsIni) ||
		!GConfig->GetInt(OldSection, TEXT("Version"), VersionOnDisk, GGameUserSettingsIni) || VersionOnDisk <= 0)
	{
		return;
	}

	int32 Width = 0;
	int32 Height = 0;
	if (GConfig->GetInt(OldSection, TEXT("ResolutionSizeX"), Width, GGameUserSettingsIni) &&
		GConfig->GetInt(OldSection, TEXT("ResolutionSizeY"), Height, GGameUserSettingsIni) && Width > 0 && Height > 0)
	{
		SetScreenResolution(FIntPoint(Width, Height));
	}
	int32 Mode = INDEX_NONE;
	if (GConfig->GetInt(OldSection, TEXT("FullscreenMode"), Mode, GGameUserSettingsIni) && Mode >= 0 && Mode <= 2)
	{
		SetFullscreenMode(EWindowMode::ConvertIntToWindowMode(Mode));
	}
	float FPS = 0.0f;
	if (GConfig->GetFloat(OldSection, TEXT("FrameRateLimit"), FPS, GGameUserSettingsIni) && (FPS == 0.0f || FPS == 60.0f))
	{
		SetFrameRateLimit(FPS);
	}
	bool bEnabled = false;
	if (GConfig->GetBool(OldSection, TEXT("bUseVSync"), bEnabled, GGameUserSettingsIni))
	{
		SetVSyncEnabled(bEnabled);
	}
	if (GConfig->GetBool(OldSection, TEXT("bUseDynamicResolution"), bEnabled, GGameUserSettingsIni))
	{
		SetDynamicResolutionEnabled(bEnabled);
	}
	ConfirmVideoMode();
	UpdateVersion();
}
