#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraModifier.h"
#include "GameFramework/Actor.h"
#include "ARMapDoorCinematic.generated.h"

class ACameraActor;
class AARPlayerCharacter;
class UARMapRoomArtComponent;
class USoundBase;

/** 맵 연출 공용: 지금 플레이어 화면 설정(직교 폭·가로 기준 축 포함)을 복사한 임시 카메라를 Focus가 화면 가운데에 오게 만든다. */
namespace ARMapCinema
{
	ACTION_ROGUELIKE_API ACameraActor* SpawnViewCamera(AARPlayerCharacter* Player, const FVector& Focus);
}

/** 맵 연출용 화면 흔들림(문이 열릴 때 등). 세기는 Amplitude(cm)를 바꿔 조절하고 0이면 흔들지 않는다. */
UCLASS(NotBlueprintable)
class ACTION_ROGUELIKE_API UARMapShakeModifier : public UCameraModifier
{
	GENERATED_BODY()
public:
	float Amplitude = 0.f;
	virtual bool ModifyCamera(float DeltaTime, FMinimalViewInfo& InOutPOV) override;
private:
	double Time = 0.0;
};

UENUM(BlueprintType)
enum class EARMapDoorCinematicMode : uint8
{
	/** 플레이어가 문에 다가가면 화면이 살짝 흔들리며 천천히 열린다(그 전까지 닫혀 있다). */
	Approach UMETA(DisplayName="다가가면 열림"),
	/** 방을 클리어하면(기존 방 BP가 문을 열기 시작하면) 카메라가 문으로 가서 천천히 연 뒤 돌아온다. 그동안 입력을 막는다. */
	AfterClear UMETA(DisplayName="클리어 후 열림")
};

/**
 * 4층 문 연출(2026-12-11 사용자 결정 "카메라 이동 + 천천히").
 * 방 그림 DA의 "놓을 액터"로 방에 붙는다. 방 그림 컴포넌트의 문 열림 덮어쓰기로 문 그림 0→7과 문 막이를 직접 다룬다.
 * 캐릭터·공통 시스템 코드는 고치지 않고 입력 끄기·시점 넘기기만 호출한다.
 */
UCLASS(Blueprintable, meta=(DisplayName="맵 문 연출"))
class ACTION_ROGUELIKE_API AARMapDoorCinematic : public AActor
{
	GENERATED_BODY()
public:
	AARMapDoorCinematic();
	virtual void Tick(float DeltaTime) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** 0 서 · 1 동 · 2 남 · 3 북(게임 방향, 방 그림 컴포넌트와 같음). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="문 방향(0 서·1 동·2 남·3 북)")) int32 Direction = 3;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="방식")) EARMapDoorCinematicMode Mode = EARMapDoorCinematicMode::Approach;
	/** 다가가면 열림: 문 칸 바깥 끝에서 이 거리(px) 안에 들어오면 시작. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="다가가는 거리(px)")) float ApproachPixels = 192.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="열리는 시간(초)")) float OpenSeconds = 2.4f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="카메라 이동(초)")) float PanSeconds = 1.1f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="열린 뒤 머무름(초)")) float HoldSeconds = 0.7f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="흔들림(cm)")) float ShakeCm = 3.0f;
	/** 클리어 후 열림에서 카메라가 볼 곳: 문 칸 바깥 끝에서 방 안쪽으로 이 거리(px). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="카메라 초점 안쪽 거리(px)")) float FocusInsetPixels = 96.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="문 소리(선택)")) TObjectPtr<USoundBase> OpenSound;
	/** 클리어 후 열림: 방에 들어온 뒤 이 시간 동안은 문을 닫힌 그림으로 둔다(전투 시작 전 잠깐 열린 문 그림이 봉인문을 열어 보이지 않게). 그 안에 닫힌 문을 보지 못하면 이미 클리어한 방으로 보고 놓아준다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문 연출", meta=(DisplayName="처음 닫아 두는 시간(초)")) float InitialHoldSeconds = 3.0f;

	/** 검증용: -1 대기, 0 카메라 이동, 1 여는 중, 2 머무름, 3 카메라 복귀, 4 끝. */
	UFUNCTION(BlueprintPure, Category="문 연출") int32 GetPhase() const { return Phase; }
	UFUNCTION(BlueprintPure, Category="문 연출") float GetOpenAlpha() const { return OpenAlpha; }
	/** 검증용: 조건을 기다리지 않고 바로 시작한다. */
	UFUNCTION(BlueprintCallable, Category="문 연출") void StartNow();

private:
	UARMapRoomArtComponent* FindArt() const;
	AARPlayerCharacter* Player() const;
	void Begin();
	void Finish();
	void SetShake(float Cm);
	double Now() const;

	int32 Phase = -1;
	double StartedAt = 0.0;
	float OpenAlpha = 0.f;
	bool bLocked = false;
	bool bSoundPlayed = false;
	bool bArmed = false;
	bool bReturning = false;
	double WaitStartedAt = -1.0;
	bool bReleasedWait = false;
	UPROPERTY(Transient) TObjectPtr<ACameraActor> Camera;
	TWeakObjectPtr<UARMapShakeModifier> Shake;
};
