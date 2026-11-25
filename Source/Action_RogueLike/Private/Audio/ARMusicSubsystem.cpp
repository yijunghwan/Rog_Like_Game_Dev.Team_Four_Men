#include "Audio/ARMusicSubsystem.h"

#include "Components/AudioComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Map/ARMapDefinition.h"
#include "Map/ARMapRuntimeComponent.h"
#include "Misc/App.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundClass.h"
#include "UObject/UObjectIterator.h"

UARMusicSettings::UARMusicSettings()
{
	MusicSoundClass = FSoftObjectPath(TEXT("/Game/Game/Audio/SC_Music.SC_Music"));
}

bool UARMusicSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World && (World->WorldType == EWorldType::Game || World->WorldType == EWorldType::PIE) && Super::ShouldCreateSubsystem(Outer);
}

TStatId UARMusicSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UARMusicSubsystem, STATGROUP_Tickables);
}

void UARMusicSubsystem::Deinitialize()
{
	bEnding = true;
	if (PendingLoad) { PendingLoad->CancelHandle(); PendingLoad.Reset(); }
	if (UARMapRuntimeComponent* Map = BoundMap.Get()) Map->OnRoomEntered.RemoveDynamic(this, &UARMusicSubsystem::HandleRoomEntered);
	for (FARMusicTrack& Track : Tracks) StopTrack(Track);
	Tracks.Reset(); Active = INDEX_NONE;
	Super::Deinitialize();
}

void UARMusicSubsystem::TryBindMap()
{
	UWorld* World = GetWorld();
	if (!World || BoundMap.IsValid()) return;
	for (TObjectIterator<UARMapRuntimeComponent> It; It; ++It)
	{
		if (It->GetWorld() == World && !It->HasAnyFlags(RF_ClassDefaultObject) && !It->IsBeingDestroyed())
		{
			BoundMap = *It;
			It->OnRoomEntered.AddUniqueDynamic(this, &UARMusicSubsystem::HandleRoomEntered);
			// The first room may have been entered before this subsystem found the map. Catch up once,
			// unless a Blueprint request already arrived (last request wins).
			const FARMapContext Context = It->GetContext();
			if (RequestSerial == 0 && !It->IsBusy() && It->GetCurrentHost() && !Context.RoomKey.bCheckpoint)
				if (const UARMapRoomDefinition* Room = It->GetRoomDefinitionAt(Context.RoomKey.Coord)) RequestMusicAsset(Room->RoomMusic);
			return;
		}
	}
}

void UARMusicSubsystem::HandleRoomEntered(const FARMapContext& Context, UARMapRoomDefinition* Room)
{
	// Floor changes arrive here too, as the first room of the new floor.
	RequestMusicAsset(Room ? Room->RoomMusic : TSoftObjectPtr<USoundBase>());
}

bool UARMusicSubsystem::RequestMusicAsset(const TSoftObjectPtr<USoundBase>& Sound)
{
	if (bEnding) return false;
	if (Sound.IsNull()) return RequestMusic(nullptr);
	if (USoundBase* Loaded = Sound.Get()) return RequestMusic(Loaded);
	const uint32 Serial = ++RequestSerial;
	if (PendingLoad) PendingLoad->CancelHandle();
	TWeakObjectPtr<UARMusicSubsystem> WeakThis(this);
	PendingLoad = UAssetManager::GetStreamableManager().RequestAsyncLoad(Sound.ToSoftObjectPath(), [WeakThis, Sound, Serial]()
	{
		UARMusicSubsystem* Self = WeakThis.Get();
		if (!Self || Self->bEnding || Self->RequestSerial != Serial) return;
		Self->PendingLoad.Reset();
		Self->RequestMusic(Sound.Get());
		Self->RequestSerial = Serial; // RequestMusic bumped it; keep the completed load as the latest request.
	});
	return true;
}

bool UARMusicSubsystem::RequestMusic(USoundBase* Sound)
{
	if (bEnding) return false;
	++RequestSerial;
	if (PendingLoad) { PendingLoad->CancelHandle(); PendingLoad.Reset(); }
	if (Tracks.IsValidIndex(Active) && Tracks[Active].Sound == Sound) return true; // same song: continue in place
	const UARMusicSettings* Settings = GetDefault<UARMusicSettings>();
	if (Tracks.IsValidIndex(Active)) Tracks[Active].Target = 0.0f;
	Active = INDEX_NONE;
	if (!Sound) return true;
	// A song that is still fading out is revived from its current position and volume.
	const int32 Existing = Tracks.IndexOfByPredicate([Sound](const FARMusicTrack& Track) { return Track.Sound == Sound; });
	if (Existing != INDEX_NONE)
	{
		Tracks[Existing].Target = 1.0f;
		Active = Existing;
		return true;
	}
	FARMusicTrack& Track = Tracks.AddDefaulted_GetRef();
	Track.Sound = Sound;
	Track.Target = 1.0f;
	Active = Tracks.Num() - 1;
	const bool bOthersAudible = Tracks.ContainsByPredicate([&Track](const FARMusicTrack& Other) { return &Other != &Track && Other.Volume > 0.0f; });
	Track.bWaiting = !Settings->bCrossFade && bOthersAudible;
	if (!Track.bWaiting) StartTrack(Track);
	TrimFadingTracks();
	return true;
}

UAudioComponent* UARMusicSubsystem::CreateComponent(USoundBase* Sound)
{
	UWorld* World = GetWorld();
	if (!World || !Sound) return nullptr;
	UAudioComponent* Component = UGameplayStatics::CreateSound2D(World, Sound, 1.0f, 1.0f, 0.0f, nullptr, false, false);
	if (!Component) return nullptr; // e.g. -nosound; the track state is still kept.
	const UARMusicSettings* Settings = GetDefault<UARMusicSettings>();
	Component->bIsUISound = Settings->bPlayWhilePaused;
	if (USoundClass* SoundClass = Cast<USoundClass>(Settings->MusicSoundClass.TryLoad())) Component->SoundClassOverride = SoundClass;
	Component->OnAudioFinishedNative.AddUObject(this, &UARMusicSubsystem::HandleFinished);
	return Component;
}

void UARMusicSubsystem::StartTrack(FARMusicTrack& Track)
{
	Track.bWaiting = false;
	const float FadeIn = GetDefault<UARMusicSettings>()->FadeInSeconds;
	Track.Volume = FadeIn > 0.0f ? 0.0f : 1.0f;
	Track.Component = CreateComponent(Track.Sound);
	if (Track.Component)
	{
		Track.Component->SetVolumeMultiplier(FMath::Max(Track.Volume, 0.001f));
		Track.Component->Play(0.0f);
	}
}

void UARMusicSubsystem::HandleFinished(UAudioComponent* Component)
{
	// Fallback loop for sounds imported without Looping. Looping assets never finish here.
	const FARMusicTrack* Track = Tracks.FindByPredicate([Component](const FARMusicTrack& Each) { return Each.Component == Component; });
	if (!bEnding && Track && Track->Target > 0.0f && IsValid(Component)) Component->Play(0.0f);
}

void UARMusicSubsystem::StopTrack(FARMusicTrack& Track)
{
	if (IsValid(Track.Component))
	{
		Track.Component->OnAudioFinishedNative.RemoveAll(this);
		Track.Component->Stop();
		Track.Component->DestroyComponent();
	}
	Track.Component = nullptr;
}

void UARMusicSubsystem::TrimFadingTracks()
{
	const int32 Limit = FMath::Max(1, GetDefault<UARMusicSettings>()->MaxFadingTracks);
	int32 Fading = 0;
	for (int32 Index = Tracks.Num() - 1; Index >= 0; --Index)
	{
		if (Index == Active || Tracks[Index].Target > 0.0f) continue;
		if (++Fading > Limit)
		{
			StopTrack(Tracks[Index]);
			Tracks.RemoveAt(Index);
			if (Active > Index) --Active;
		}
	}
}

void UARMusicSubsystem::Advance(float Seconds)
{
	const UARMusicSettings* Settings = GetDefault<UARMusicSettings>();
	bool bAnyAudibleOther = false;
	for (int32 Index = 0; Index < Tracks.Num(); ++Index)
	{
		FARMusicTrack& Track = Tracks[Index];
		if (Track.bWaiting) continue;
		const float Time = Track.Target > Track.Volume ? Settings->FadeInSeconds : Settings->FadeOutSeconds;
		Track.Volume = Time > 0.0f ? FMath::FInterpConstantTo(Track.Volume, Track.Target, Seconds, 1.0f / Time) : Track.Target;
		if (IsValid(Track.Component)) Track.Component->SetVolumeMultiplier(FMath::Max(Track.Volume, 0.001f));
		if (Index != Active && Track.Volume > 0.0f) bAnyAudibleOther = true;
	}
	for (int32 Index = Tracks.Num() - 1; Index >= 0; --Index)
	{
		if (Index != Active && Tracks[Index].Target <= 0.0f && Tracks[Index].Volume <= 0.0f)
		{
			StopTrack(Tracks[Index]);
			Tracks.RemoveAt(Index);
			if (Active > Index) --Active;
		}
	}
	if (Tracks.IsValidIndex(Active) && Tracks[Active].bWaiting && !bAnyAudibleOther) StartTrack(Tracks[Active]);
}

void UARMusicSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (bEnding) return;
	if (!BoundMap.IsValid())
	{
		MapSearchDelay -= FApp::GetDeltaTime();
		if (MapSearchDelay <= 0.0f) { MapSearchDelay = 1.0f; TryBindMap(); }
	}
	// Real frame time: fades keep their length during pause and impact slow motion.
	Advance(static_cast<float>(FApp::GetDeltaTime()));
}

USoundBase* UARMusicSubsystem::GetRequestedMusic() const
{
	return Tracks.IsValidIndex(Active) ? Tracks[Active].Sound.Get() : nullptr;
}

TArray<UARMusicSubsystem::FTrackView> UARMusicSubsystem::GetTracks() const
{
	TArray<FTrackView> Out;
	for (const FARMusicTrack& Track : Tracks)
	{
		FTrackView& View = Out.AddDefaulted_GetRef();
		View.Sound = Track.Sound; View.Volume = Track.Volume; View.Target = Track.Target; View.Component = Track.Component;
		View.bPlaying = IsValid(Track.Component) && Track.Component->IsPlaying();
	}
	return Out;
}

bool UARMusicLibrary::RequestMusic(UObject* WorldContextObject, USoundBase* Sound)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::LogAndReturnNull) : nullptr;
	UARMusicSubsystem* Music = World ? World->GetSubsystem<UARMusicSubsystem>() : nullptr;
	return Music && Music->RequestMusic(Sound);
}

bool UARMusicLibrary::StopMusic(UObject* WorldContextObject)
{
	return RequestMusic(WorldContextObject, nullptr);
}

USoundBase* UARMusicLibrary::GetRequestedMusic(UObject* WorldContextObject)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::LogAndReturnNull) : nullptr;
	const UARMusicSubsystem* Music = World ? World->GetSubsystem<UARMusicSubsystem>() : nullptr;
	return Music ? Music->GetRequestedMusic() : nullptr;
}
