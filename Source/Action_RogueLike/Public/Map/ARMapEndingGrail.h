#pragma once
#include "CoreMinimal.h"
#include "Map/MapFacilityPresentation.h"
#include "ARMapEndingGrail.generated.h"

class UPaperSprite;
class UPaperSpriteComponent;
class UTexture2D;
class USoundBase;
class SWidget;
class IInputProcessor;
class ACameraActor;
struct FSlateBrush;

/**
 * 4층 성배방 엔딩(2026-12-11 사용자 결정, 맵 교체 v2 지침 4-12).
 * 성배 앞에서 F → 성배가 위로 떠오르며 빛에 휩싸임 → 화면이 하얗게 → 어두워짐 → 엔딩 그림 한 장 → 메인 메뉴.
 * 방 그림(UARMapRoomArt::Actors)이 성배 단 앞 모서리에 놓는다. 공통 메뉴·캐릭터 코드는 읽고 호출만 한다.
 */
UCLASS(Blueprintable, meta=(DisplayName="맵 엔딩 성배"))
class ACTION_ROGUELIKE_API AARMapEndingGrail : public AMapFacilityNPC
{
	GENERATED_BODY()
public:
	AARMapEndingGrail();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual FText GetInteractionPrompt_Implementation(AARPlayerCharacter* Interactor) const override;
	virtual bool CanInteract_Implementation(AARPlayerCharacter* Interactor, FText& FailureReason) const override;
	virtual FARRequestStatus Interact_Implementation(AARPlayerCharacter* Interactor) override;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="엔딩", meta=(DisplayName="성배 그림")) TObjectPtr<UPaperSprite> GrailArt;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="엔딩", meta=(DisplayName="성배 빛 그림")) TObjectPtr<UPaperSprite> GlowArt;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="엔딩", meta=(DisplayName="엔딩 그림")) TObjectPtr<UTexture2D> EndingImage;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="엔딩", meta=(DisplayName="성배 빛 소리(선택)")) TObjectPtr<USoundBase> LightSound;
	/** 액터 위치(단 앞 모서리 가운데)에서 성배 그림 왼쪽 위까지(px, 오른쪽·아래가 +). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="엔딩", meta=(DisplayName="성배 그림 위치(px)")) FVector2D GrailPixelOffset = FVector2D(-9, -124);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="엔딩", meta=(DisplayName="떠오르는 높이(px)")) float RisePixels = 36.f;
	/** F를 누르면 카메라를 성배 쪽으로 옮기는 시간(플레이어 카메라 설정을 복사한 임시 카메라로 시점만 넘긴다). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="엔딩", meta=(DisplayName="카메라 이동(초)")) float CameraBlendSeconds = 1.0f;
	/** 엔딩 그림이 다 나온 뒤 아무 키로 메인 메뉴에 가기까지 기다리는 시간. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="엔딩", meta=(DisplayName="그림 최소 표시(초)")) float MinImageSeconds = 2.0f;
	/** 0이면 키를 누를 때까지 그림을 둔다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="엔딩", meta=(DisplayName="자동 메인 메뉴(초)")) float AutoReturnSeconds = 15.0f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="엔딩") TObjectPtr<UPaperSpriteComponent> GrailSprite;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="엔딩") TObjectPtr<UPaperSpriteComponent> GlowSprite;

	/** 검증용: -1 시작 전, 0 떠오름·빛, 1 흰 화면, 2 어두워짐, 3 그림, 4 메인 메뉴로 나감. */
	UFUNCTION(BlueprintPure, Category="엔딩") int32 GetEndingPhase() const;
	UFUNCTION(BlueprintPure, Category="엔딩") float GetEndingSeconds() const;
	UFUNCTION(BlueprintPure, Category="엔딩") FVector2D GetOverlayAlpha() const { return FVector2D(WhiteAlpha, ImageAlpha); }
	/** 검증용: 그림 단계에서 키 입력과 같은 처리(메인 메뉴로). */
	UFUNCTION(BlueprintCallable, Category="엔딩") void RequestLeave();

	/** 입력 가로채기에서 부른다(엔딩 중 모든 키·클릭을 막는다). */
	void HandleAnyInput();

private:
	void UpdateArt(double T);
	void UpdateOverlay(double T);
	void ShowOverlay();
	void HideOverlay();
	void OpenMainMenu();
	void FocusCamera(AARPlayerCharacter* Player);
	double Now() const;

	TSharedPtr<SWidget> Overlay;
	TSharedPtr<IInputProcessor> InputBlocker;
	TSharedPtr<FSlateBrush> ImageBrush;
	double StartedAt = -1.0;
	double LeaveAt = -1.0;
	bool bOpenedMenu = false;
	float WhiteAlpha = 0.f;
	float DarkAlpha = 0.f;
	float ImageAlpha = 0.f;
	float LeaveAlpha = 0.f;
	FVector GrailBase = FVector::ZeroVector;
	UPROPERTY(Transient) TObjectPtr<ACameraActor> EndingCamera;
};
