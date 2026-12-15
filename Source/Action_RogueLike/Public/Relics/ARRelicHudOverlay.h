// 유물 전용 HUD 겹침 화면(재설계 v6 7단계). 공용 HUD(UARResourceHUDWidget)는 고치지 않고 위치만 읽어,
// 그 위에 시연 drawHud의 유물 표시(자원 바 한 번 밝아짐 hudPulse, 혈맹 흡혈 상한 눈금 hudBars)를 그린다.
#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "ARRelicHudOverlay.generated.h"

class UProgressBar;
class UARResourceHUDWidget;

UENUM(BlueprintType)
enum class EARRelicHudBar : uint8
{
	Health UMETA(DisplayName="체력"),
	Mana UMETA(DisplayName="마나"),
	Stamina UMETA(DisplayName="스태미나"),
};

UCLASS(NotBlueprintable)
class ACTION_ROGUELIKE_API UARRelicHudOverlay : public UUserWidget
{
	GENERATED_BODY()

public:
	/** 바가 0.3초 하얗게(시연 V.hudPulse) */
	void Pulse(EARRelicHudBar Bar, float Seconds);
	/** 체력 바 위 눈금(0이면 없음, 시연 S12_2.hudBars: 최대 체력의 50%·35%) */
	void SetHealthMark(float Fraction) { HealthMark = Fraction; }
	/** 칼집 지연 피해(relics_v7 N125.hudBars): 체력 끝에서 나눠 받을 양만큼 줄무늬(최대 체력 비율) */
	void SetHealthPending(float Fraction) { HealthPending = Fraction; }
	/** 스태미나 바 초록 테두리(builds.js S03_2.hudBars: 가득 찬 동안 구르기 무료) */
	void SetStaminaOutline(bool bOn) { bStaminaOutline = bOn; }
	/** 스태미나 채움을 회색으로(builds.js N081.hudBars: 회복 정지) */
	void SetStaminaGrey(bool bOn) { bStaminaGrey = bOn; }
	/** 순환 물줄기(relics_v7 N024·N025.hudBars): 0 = 마나 바 밑, 1 = 스태미나 바 밑, 채움 비율(음수면 숨김) */
	void SetFlowLine(int32 Index, float Fraction) { if (Index >= 0 && Index < 2) Flow[Index] = Fraction; }
	/** 체력 바 왼쪽 위 기준 시연 px 자리의 화면 픽셀(시연 HUD 좌표: 바 왼쪽 x + 8, 위 y + 6) */
	bool GetHudPoint(float DX, float DY, FVector2D& OutViewportPixel) const;
	/** 유물 아이콘 숫자(engine.js drawHud icons: 자원 패널 오른쪽에 24px 아이콘, 꺼지면 흐림, 깜빡이면 금빛 테두리, 오른쪽 아래 숫자) */
	void SetCounter(FGuid Id, UTexture2D* Icon, int32 Count, bool bOn, float Blink);
	void RemoveCounter(FGuid Id);
	/** 자동 시험용: 아이콘 칸 수와 첫 칸 자리 */
	FString DescribeCountersForTest() const;
	/** 0.10.0.7 5부 N192: 아이콘 칸 아래 게이지(0~1, 음수면 없음). 숫자는 Count < 0이면 그리지 않는다 */
	void SetCounterFill(FGuid Id, float Fraction);
	/** 0.10.0.7 5부 Q49: 변환으로 얻은 유물 아이콘을 따라갈 액터 머리 위에 잠깐 띄운다 */
	void AddIconPop(UTexture2D* Icon, AActor* Follow, float Seconds);
	bool GetCounterIconCenter(FGuid Id, FVector2D& OutViewportPixel) const;
	/** 바의 채워진 끝(시연 HUDPOS) 화면 픽셀 좌표 */
	bool GetBarFillEnd(EARRelicHudBar Bar, FVector2D& OutViewportPixel) const;

protected:
	virtual int32 NativePaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements,
		int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	UProgressBar* FindBar(EARRelicHudBar Bar) const;
	mutable TWeakObjectPtr<UARResourceHUDWidget> CachedHud;
	float PulseLeft[3] = { 0.f, 0.f, 0.f };
	float HealthMark = 0.f, HealthPending = 0.f;
	bool bStaminaOutline = false, bStaminaGrey = false;
	bool bHideCounters = false;
	float Flow[2] = { -1.f, -1.f };
	struct FCounter { FGuid Id; TWeakObjectPtr<UTexture2D> Icon; int32 Count = 0; bool bOn = true; float Blink = 0; float Fill = -1.f; };
	struct FIconPop { TWeakObjectPtr<UTexture2D> Icon; TWeakObjectPtr<AActor> Follow; float Age = 0.f, Life = 1.f; FVector2D Local = FVector2D::ZeroVector; bool bOnScreen = false; };
	TArray<FIconPop> IconPops;
	TArray<FCounter> Counters;
	UPROPERTY(Transient) TArray<TObjectPtr<UTexture2D>> CounterIcons;
	bool CounterSlot(int32 Index, FVector2D& OutAbsPos, double& OutUnit) const;
};
