#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ARMapArrivalCinematic.generated.h"

class UPaperSprite;
class UPaperFlipbook;
class UPaperSpriteComponent;
class UPaperFlipbookComponent;
class UARYSortComponent;
class AARPlayerCharacter;
class USoundBase;

/**
 * 시작방 도착 마법진 연출(2026-12-12 지침 4-14 "도착 마법진 (추천)" · "포털 열림→닫힘 (추천)" · 1층도 같게).
 * 방 그림 DA의 "놓을 액터"로 마법진 가운데(플레이어가 나타나는 자리)에 놓인다.
 * 층에 들어와 플레이어가 마법진 위에 있으면(문으로 다시 들어온 것은 제외) 방 전환 페이드 동안 플레이어를 숨기고 입력을 막은 뒤:
 *   빛 판 3장이 바깥 → 안으로 켜짐 → 승인 포털 열림 → 플레이어 나타남 → 포털 닫힘(거꾸로)·빛이 안 → 바깥으로 꺼짐 → 입력 풀림.
 * 캐릭터·공통 시스템 코드는 고치지 않고 숨김·입력 끄기만 호출한다.
 */
UCLASS(Blueprintable, meta=(DisplayName="맵 도착 연출"))
class ACTION_ROGUELIKE_API AARMapArrivalCinematic : public AActor
{
	GENERATED_BODY()
public:
	AARMapArrivalCinematic();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** 빛 판(바깥 테·글자 띠·안쪽 고리 순서). 왼쪽 위 피벗 스프라이트. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="빛 판(바깥→안)")) TArray<TObjectPtr<UPaperSprite>> GlowLayers;
	/** 빛 판 왼쪽 위 - 마법진 가운데(그림 px). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="빛 판 위치(가운데 기준 px)")) FIntPoint GlowOffsetPx = FIntPoint(-65, -37);
	/** 승인 포털 열림 플립북(피벗 = 포털 발). 닫힘은 거꾸로 재생한다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="포털 열림")) TObjectPtr<UPaperFlipbook> PortalOpen;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="도착 소리(선택)")) TObjectPtr<USoundBase> ArriveSound;

	/** 이 거리(px) 안에 플레이어가 있으면 층에 막 들어온 것으로 본다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="도착 판정 거리(px)")) float ArriveRadiusPx = 40.f;
	/** 방이 보인 뒤 이 시간 안에 플레이어가 마법진 위에 없으면(문으로 들어옴) 연출하지 않는다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="판정 시간(초)")) float DecideSeconds = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="빛 판 간격(초)")) float GlowStepSeconds = 0.1f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="포털 열림 시작(초)")) float PortalStartSeconds = 0.3f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="플레이어 나타남(초)")) float PlayerShowSeconds = 1.2f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="포털 닫힘 시작(초)")) float CloseStartSeconds = 1.3f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="포털 닫힘 시간(초)")) float CloseSeconds = 0.4f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="입력 풀림(초)")) float InputSeconds = 1.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="도착 연출", meta=(DisplayName="빛 꺼지는 시간(초)")) float GlowFadeSeconds = 0.25f;

	/** 검증용: -1 판정 중, 0 숨기고 페이드 기다림, 1 연출 중, 4 끝(연출 안 함 포함). */
	UFUNCTION(BlueprintPure, Category="도착 연출") int32 GetPhase() const { return Phase; }
	/** 검증용: 이번 방에서 연출을 했는지. */
	UFUNCTION(BlueprintPure, Category="도착 연출") bool HasPlayed() const { return bPlayed; }
	UFUNCTION(BlueprintPure, Category="도착 연출") float GetElapsed() const;
	UFUNCTION(BlueprintPure, Category="도착 연출") bool IsInputLocked() const { return bLocked; }
	UFUNCTION(BlueprintPure, Category="도착 연출") float GetGlowAlpha(int32 Layer) const;
	UFUNCTION(BlueprintPure, Category="도착 연출") int32 GetPortalFrame() const;

private:
	UPROPERTY(VisibleAnywhere, Category="도착 연출") TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere, Category="도착 연출") TObjectPtr<UPaperFlipbookComponent> Portal;
	UPROPERTY(VisibleAnywhere, Category="도착 연출") TObjectPtr<UARYSortComponent> YSort;
	UPROPERTY(Transient) TArray<TObjectPtr<UPaperSpriteComponent>> Glows;
	TArray<TWeakObjectPtr<AActor>> HiddenActors;

	AARPlayerCharacter* Player() const;
	bool TransitionCovering() const;
	void Arm(AARPlayerCharacter* P);
	void ShowPlayer();
	void HidePlayerActors(AARPlayerCharacter* P);
	void Release();
	void Finish();
	double Now() const;

	int32 Phase = -1;
	double ActiveAt = -1.0;
	double StartedAt = 0.0;
	bool bLocked = false;
	bool bPlayerHidden = false;
	bool bPlayed = false;
	bool bSoundPlayed = false;
	TArray<float> GlowAlpha;
};
