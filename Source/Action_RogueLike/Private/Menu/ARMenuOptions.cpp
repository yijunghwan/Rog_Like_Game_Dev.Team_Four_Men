#include "Menu/ARMenuFlowSubsystem.h"

#include "Algo/MinElement.h"
#include "Audio/ARMusicSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "Foundation/Characters/ARPlayerCharacter.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "Sound/AudioSettings.h"
#include "Sound/SoundClass.h"
#include "Sound/SoundMix.h"

namespace
{
	UARMenuUserSettings* UserSettings()
	{
		return Cast<UARMenuUserSettings>(UGameUserSettings::GetGameUserSettings());
	}

	bool SettingWasStored(const UARMenuUserSettings& Settings)
	{
		const FString Filename = FPaths::GetExtension(GGameUserSettingsIni).Equals(TEXT("ini"), ESearchCase::IgnoreCase)
			? GGameUserSettingsIni
			: FConfigCacheIni::GetDestIniFilename(TEXT("GameUserSettings"), nullptr, *FPaths::GeneratedConfigDir());
		GConfig->Flush(false, GGameUserSettingsIni);
		FConfigFile File;
		File.Read(Filename);
		const FString Section = Settings.GetClass()->GetPathName();
		int32 Width = 0;
		int32 Height = 0;
		int32 Mode = INDEX_NONE;
		float Limit = -1.0f;
		float Master = -1.0f;
		float Music = -1.0f;
		float Effects = -1.0f;
		FString Aspect;
		const FIntPoint Resolution = Settings.GetScreenResolution();
		return File.GetInt(*Section, TEXT("ResolutionSizeX"), Width) && Width == Resolution.X &&
			File.GetInt(*Section, TEXT("ResolutionSizeY"), Height) && Height == Resolution.Y &&
			File.GetInt(*Section, TEXT("FullscreenMode"), Mode) && Mode == Settings.GetFullscreenMode() &&
			File.GetFloat(*Section, TEXT("FrameRateLimit"), Limit) && FMath::IsNearlyEqual(Limit, Settings.GetFrameRateLimit()) &&
			File.GetFloat(*Section, TEXT("MasterGain"), Master) && FMath::IsNearlyEqual(Master, Settings.MasterGain) &&
			File.GetFloat(*Section, TEXT("MusicGain"), Music) && FMath::IsNearlyEqual(Music, Settings.MusicGain) &&
			File.GetFloat(*Section, TEXT("EffectsGain"), Effects) && FMath::IsNearlyEqual(Effects, Settings.EffectsGain) &&
			File.GetString(*Section, TEXT("Aspect"), Aspect) &&
			Aspect == StaticEnum<EARMenuAspect>()->GetNameStringByValue(static_cast<int64>(Settings.Aspect));
	}
}

bool UARMenuFlowSubsystem::FOptions::VideoDiffers(const FOptions& Other) const
{
	return Resolution != Other.Resolution || Mode != Other.Mode || Aspect != Other.Aspect;
}

UARMenuFlowSubsystem::FOptions UARMenuFlowSubsystem::ReadOptions(const UARMenuUserSettings& Settings)
{
	FOptions Result;
	Result.Master = Settings.MasterGain;
	Result.Music = Settings.MusicGain;
	Result.Effects = Settings.EffectsGain;
	Result.FrameLimit = Settings.GetFrameRateLimit();
	Result.Mode = Settings.GetFullscreenMode();
	Result.Resolution = Settings.GetScreenResolution();
	Result.Aspect = Settings.Aspect;
	return Result;
}

void UARMenuFlowSubsystem::OpenOptions()
{
	UARMenuUserSettings* Settings = UserSettings();
	if (!Settings)
	{
		ErrorText = NSLOCTEXT("ARMenu", "OptionsUnavailable", "설정을 열 수 없습니다.");
		BuildPage();
		return;
	}
	Original = ReadOptions(*Settings);
	Draft = Original;
	ParentPage = Page;
	OptionTab = EOptionTab::Sound;
	ErrorText = FText::GetEmpty();
	RefreshResolutions();
	SetPage(EPage::Options);
}

void UARMenuFlowSubsystem::ApplyMix(const FOptions& Options)
{
	UWorld* World = ActiveWorld.Get();
	if (!World)
	{
		return;
	}
	if (!UserMix)
	{
		UserMix = NewObject<USoundMix>(this);
		DefaultSoundClass = GetDefault<UAudioSettings>()->GetDefaultSoundClass();
		MusicSoundClass = Cast<USoundClass>(GetDefault<UARMusicSettings>()->MusicSoundClass.TryLoad());
		UGameplayStatics::PushSoundMixModifier(World, UserMix);
	}
	if (DefaultSoundClass && DefaultSoundClass != MusicSoundClass)
	{
		UGameplayStatics::SetSoundMixClassOverride(World, UserMix, DefaultSoundClass, Options.Master * Options.Effects, 1.0f, 0.0f, false);
	}
	if (MusicSoundClass)
	{
		UGameplayStatics::SetSoundMixClassOverride(World, UserMix, MusicSoundClass, Options.Master * Options.Music, 1.0f, 0.0f, false);
	}
}

void UARMenuFlowSubsystem::ApplyAspect(EARMenuAspect Aspect)
{
	const AARPlayerCharacter* Pawn = ActivePawn.Get();
	UCameraComponent* Camera = Pawn ? Pawn->GetTopDownCamera() : nullptr;
	if (!Camera)
	{
		return;
	}
	if (ConfiguredCamera.Get() != Camera)
	{
		ConfiguredCamera = Camera;
		CameraInitialAspect = Camera->AspectRatio;
	}
	float AspectValue = CameraInitialAspect;
	switch (Aspect)
	{
	case EARMenuAspect::Ratio16x9: AspectValue = 16.0f / 9.0f; break;
	case EARMenuAspect::Ratio16x10: AspectValue = 16.0f / 10.0f; break;
	case EARMenuAspect::Ratio4x3: AspectValue = 4.0f / 3.0f; break;
	default: break;
	}
	Camera->SetAspectRatio(AspectValue);
	Camera->SetConstraintAspectRatio(Aspect != EARMenuAspect::Fit);
}

void UARMenuFlowSubsystem::ChangeMode()
{
	Draft.Mode = Draft.Mode == EWindowMode::Windowed ? EWindowMode::Fullscreen : EWindowMode::Windowed;
	RefreshResolutions();
	if (Resolutions.Num() && !Resolutions.Contains(Draft.Resolution))
	{
		const FIntPoint Previous = Draft.Resolution;
		const FIntPoint* Nearest = Algo::MinElementBy(Resolutions, [Previous](const FIntPoint& Size)
		{
			return FMath::Abs(Size.X - Previous.X) + FMath::Abs(Size.Y - Previous.Y);
		});
		Draft.Resolution = *Nearest;
	}
}

void UARMenuFlowSubsystem::RefreshResolutions()
{
	Resolutions.Reset();
	if (Draft.Mode != EWindowMode::Windowed)
	{
		UKismetSystemLibrary::GetSupportedFullscreenResolutions(Resolutions);
	}
	else if (Draft.Mode == EWindowMode::Windowed)
	{
		UKismetSystemLibrary::GetConvenientWindowedResolutions(Resolutions);
	}
	if (Draft.Mode == Original.Mode && Original.Resolution.X > 0 && Original.Resolution.Y > 0)
	{
		Resolutions.AddUnique(Original.Resolution);
	}
	Resolutions.Sort([](const FIntPoint& A, const FIntPoint& B)
	{
		return A.X == B.X ? A.Y < B.Y : A.X < B.X;
	});
}

void UARMenuFlowSubsystem::ChangeResolution(int32 Direction)
{
	if (Resolutions.Num())
	{
		const int32 Index = Resolutions.Find(Draft.Resolution);
		Draft.Resolution = Resolutions[Index == INDEX_NONE ? 0 : (Index + Direction + Resolutions.Num()) % Resolutions.Num()];
	}
}

void UARMenuFlowSubsystem::ChangeAspect(int32 Direction)
{
	constexpr int32 Count = static_cast<int32>(EARMenuAspect::Ratio4x3) + 1;
	Draft.Aspect = static_cast<EARMenuAspect>((static_cast<int32>(Draft.Aspect) + Direction + Count) % Count);
}

void UARMenuFlowSubsystem::SetVideo(const FOptions& Options)
{
	if (UARMenuUserSettings* Settings = UserSettings())
	{
		Settings->SetFullscreenMode(Options.Mode);
		Settings->SetScreenResolution(Options.Resolution);
		if (ActiveWorld.IsValid() && ActiveWorld->WorldType != EWorldType::PIE)
		{
			Settings->ApplyResolutionSettings(false);
		}
		Settings->Aspect = Options.Aspect;
		ApplyAspect(Options.Aspect);
	}
}

void UARMenuFlowSubsystem::ApplyOptions()
{
	if (Draft.VideoDiffers(Original))
	{
		const bool bOutputChange = Draft.Mode != Original.Mode || Draft.Resolution != Original.Resolution;
		if (bOutputChange && (!ActiveWorld.IsValid() || ActiveWorld->WorldType == EWorldType::PIE || Resolutions.IsEmpty()))
		{
			ShowOptionsError(NSLOCTEXT("ARMenu", "UnsupportedVideo", "이 실행 환경에서 화면 모드나 해상도를 적용할 수 없습니다."));
			return;
		}
		if (Draft.Mode == EWindowMode::WindowedFullscreen && Draft.Resolution != Original.Resolution)
		{
			Draft.Mode = EWindowMode::Fullscreen;
		}
		SetVideo(Draft);
		VideoDeadline = FPlatformTime::Seconds() + 15.0;
		SetPage(EPage::ConfirmVideo);
		return;
	}
	KeepOptions();
}

void UARMenuFlowSubsystem::ShowOptionsError(const FText& Message)
{
	if (!ErrorText.EqualTo(Message))
	{
		ErrorText = Message;
	}
	if (Page != EPage::Options)
	{
		SetPage(EPage::Options);
	}
}

void UARMenuFlowSubsystem::KeepOptions()
{
	UARMenuUserSettings* Settings = UserSettings();
	if (!Settings)
	{
		return;
	}
	Settings->ConfirmVideoMode();
	Settings->MasterGain = Draft.Master;
	Settings->MusicGain = Draft.Music;
	Settings->EffectsGain = Draft.Effects;
	Settings->Aspect = Draft.Aspect;
	Settings->SetFrameRateLimit(Draft.FrameLimit);
	Settings->ApplyNonResolutionSettings();
	Settings->SaveSettings();
	if (!SettingWasStored(*Settings))
	{
		SetVideo(Original);
		Settings->ConfirmVideoMode();
		Settings->MasterGain = Original.Master;
		Settings->MusicGain = Original.Music;
		Settings->EffectsGain = Original.Effects;
		Settings->SetFrameRateLimit(Original.FrameLimit);
		Settings->ApplyNonResolutionSettings();
		Settings->SaveSettings();
		ApplyMix(Original);
		ShowOptionsError(NSLOCTEXT("ARMenu", "SettingsWriteFailed", "설정을 저장할 수 없습니다."));
		return;
	}
	Applied = ReadOptions(*Settings);
	ApplyMix(Applied);
	CloseOptions();
}

void UARMenuFlowSubsystem::RejectVideo()
{
	SetVideo(Original);
	Draft.Mode = Original.Mode;
	Draft.Resolution = Original.Resolution;
	Draft.Aspect = Original.Aspect;
	RefreshResolutions();
	SetPage(EPage::Options);
}

void UARMenuFlowSubsystem::CancelOptions()
{
	if (Page == EPage::ConfirmVideo)
	{
		SetVideo(Original);
	}
	ApplyMix(Original);
	CloseOptions();
}

void UARMenuFlowSubsystem::CloseOptions()
{
	const EPage Source = ParentPage;
	ParentPage = EPage::None;
	ErrorText = FText::GetEmpty();
	RequestedFocus = EMenuFocus::Settings;
	SetPage(Source);
}
