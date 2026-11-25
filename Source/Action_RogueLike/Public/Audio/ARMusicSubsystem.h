#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Subsystems/WorldSubsystem.h"
#include "ARMusicSubsystem.generated.h"

class UAudioComponent;
class USoundBase;
class UARMapRoomDefinition;
class UARMapRuntimeComponent;
struct FARMapContext;
struct FStreamableHandle;

/** Project Settings → Game → AR OST. Fade times are real seconds (not affected by pause or time dilation). */
UCLASS(Config=Game, DefaultConfig, meta=(DisplayName="AR OST"))
class ACTION_ROGUELIKE_API UARMusicSettings : public UDeveloperSettings
{
	GENERATED_BODY()
public:
	UARMusicSettings();
	virtual FName GetCategoryName() const override { return TEXT("Game"); }
	UPROPERTY(Config, EditAnywhere, Category="OST", meta=(DisplayName="페이드 아웃 시간(초)", ClampMin="0", ClampMax="10")) float FadeOutSeconds = 1.0f;
	UPROPERTY(Config, EditAnywhere, Category="OST", meta=(DisplayName="페이드 인 시간(초)", ClampMin="0", ClampMax="10")) float FadeInSeconds = 1.0f;
	UPROPERTY(Config, EditAnywhere, Category="OST", meta=(DisplayName="교차 페이드", ToolTip="켜면 이전 곡이 줄어드는 동안 새 곡이 함께 커집니다. 끄면 이전 곡이 다 줄어든 뒤 새 곡이 시작합니다.")) bool bCrossFade = true;
	UPROPERTY(Config, EditAnywhere, Category="OST", meta=(DisplayName="일시정지 중 재생", ToolTip="인벤토리·지도·NPC 화면처럼 게임이 일시정지된 동안에도 OST를 계속 재생합니다.")) bool bPlayWhilePaused = true;
	UPROPERTY(Config, EditAnywhere, Category="OST", meta=(DisplayName="음악 사운드 클래스", AllowedClasses="/Script/Engine.SoundClass", ToolTip="모든 OST 재생에 지정합니다. 음량 옵션은 나중에 이 클래스에 연결합니다.")) FSoftObjectPath MusicSoundClass;
	UPROPERTY(Config, EditAnywhere, Category="OST", meta=(DisplayName="동시에 줄어드는 곡 최대 수", ClampMin="1", ClampMax="4")) int32 MaxFadingTracks = 2;
};

/** Runtime only. Volume/target are 0..1 multipliers on the music component. */
USTRUCT()
struct FARMusicTrack
{
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<USoundBase> Sound;
	UPROPERTY() TObjectPtr<UAudioComponent> Component;
	float Volume = 0;
	float Target = 0;
	bool bWaiting = false;
};

/**
 * One background-music owner per game world. Room entry and Blueprint requests use the same rule:
 * same sound continues in place, another sound fades over, empty request fades to silence, last request wins.
 */
UCLASS(meta=(DisplayName="OST 재생 관리"))
class ACTION_ROGUELIKE_API UARMusicSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override { return true; }
	virtual ETickableTickType GetTickableTickType() const override { return IsTemplate() ? ETickableTickType::Never : ETickableTickType::Always; }

	/** Null = stop request. Returns false only while the world is tearing down. */
	bool RequestMusic(USoundBase* Sound);
	/** Loads asynchronously; a newer request discards this one. */
	bool RequestMusicAsset(const TSoftObjectPtr<USoundBase>& Sound);
	USoundBase* GetRequestedMusic() const;

	/** Test/inspection view: sound, current volume, target volume. */
	struct FTrackView { USoundBase* Sound = nullptr; float Volume = 0; float Target = 0; bool bPlaying = false; UAudioComponent* Component = nullptr; };
	TArray<FTrackView> GetTracks() const;
	/** Advances fades by real seconds; used by Tick and automation tests. */
	void Advance(float Seconds);

private:
	UPROPERTY(Transient) TArray<FARMusicTrack> Tracks;
	int32 Active = INDEX_NONE;
	uint32 RequestSerial = 0;
	TSharedPtr<FStreamableHandle> PendingLoad;
	TWeakObjectPtr<UARMapRuntimeComponent> BoundMap;
	float MapSearchDelay = 0;
	bool bEnding = false;

	UFUNCTION() void HandleRoomEntered(const FARMapContext& Context, UARMapRoomDefinition* Room);
	void TryBindMap();
	UAudioComponent* CreateComponent(USoundBase* Sound);
	void StartTrack(FARMusicTrack& Track);
	void HandleFinished(UAudioComponent* Component);
	void StopTrack(FARMusicTrack& Track);
	void TrimFadingTracks();
};

UCLASS(meta=(DisplayName="OST 노드"))
class ACTION_ROGUELIKE_API UARMusicLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category="OST", meta=(WorldContext="WorldContextObject", DisplayName="OST 재생 요청", ToolTip="방 진입과 같은 규칙으로 곡을 요청합니다. 지금 곡과 같으면 이어서 재생, 다르면 페이드 교체, 비우면 페이드아웃 후 무음. 마지막 요청을 따릅니다."))
	static bool RequestMusic(UObject* WorldContextObject, UPARAM(DisplayName="곡") USoundBase* Sound);
	UFUNCTION(BlueprintCallable, Category="OST", meta=(WorldContext="WorldContextObject", DisplayName="OST 정지 요청", ToolTip="'OST 재생 요청'에 곡을 비워 부른 것과 같습니다."))
	static bool StopMusic(UObject* WorldContextObject);
	UFUNCTION(BlueprintPure, Category="OST", meta=(WorldContext="WorldContextObject", DisplayName="현재 OST 조회", ToolTip="마지막으로 받아들인 목표 곡입니다. 페이드아웃 중인 곡은 포함하지 않습니다."))
	static USoundBase* GetRequestedMusic(UObject* WorldContextObject);
};
