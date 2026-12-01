#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Subsystems/WorldSubsystem.h"
#include "ARRoomTransitionSubsystem.generated.h"

class UARMapRuntimeComponent;
class UARRoomTransitionWidget;
class UFont;
class UPaperFlipbook;

/** Project Settings → Game → AR 방 전환. All times are real seconds (not affected by pause or time dilation). */
UCLASS(Config=Game, DefaultConfig, meta=(DisplayName="AR 방 전환"))
class ACTION_ROGUELIKE_API UARRoomTransitionSettings : public UDeveloperSettings
{
	GENERATED_BODY()
public:
	UARRoomTransitionSettings();
	virtual FName GetCategoryName() const override { return TEXT("Game"); }

	UPROPERTY(Config, EditAnywhere, Category="페이드", meta=(DisplayName="페이드 사용", ToolTip="끄면 이전처럼 방을 바로 바꿉니다(검은 화면·이동중 화면 없음).")) bool bEnabled = true;
	UPROPERTY(Config, EditAnywhere, Category="페이드", meta=(DisplayName="나갈 때 페이드(초)", ClampMin="0", ClampMax="3")) float FadeOutSeconds = 0.3f;
	UPROPERTY(Config, EditAnywhere, Category="페이드", meta=(DisplayName="검은 화면 최소(초)", ClampMin="0", ClampMax="3")) float MinBlackSeconds = 0.1f;
	UPROPERTY(Config, EditAnywhere, Category="페이드", meta=(DisplayName="들어올 때 페이드(초)", ClampMin="0", ClampMax="3")) float FadeInSeconds = 0.4f;
	UPROPERTY(Config, EditAnywhere, Category="페이드", meta=(DisplayName="화면 겹침 순서", ToolTip="HUD(10) 위, 런 화면(60) 아래.")) int32 ViewportZOrder = 50;

	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="층 방 미리 읽기", ToolTip="층에 들어갈 때 그 층 방들의 에셋을 백그라운드로 읽어 둡니다.")) bool bPreloadFloorRooms = true;
	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="검은 화면 읽기 예산(ms)", ClampMin="0", ClampMax="200", ToolTip="미리 읽기가 남은 방을 검은 화면에서 기다리는 동안 한 프레임에 비동기 읽기에 더 쓰는 시간입니다.")) float BlackLoadBudgetMs = 40.f;
	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="플레이 중 추가 읽기 예산(ms)", ClampMin="0", ClampMax="20", ToolTip="층 미리 읽기가 남아 있는 동안 플레이 중 한 프레임에 비동기 읽기에 더 쓰는 시간입니다. 0이면 엔진 기본만 씁니다. 에디터 측정에서 켜면 화면이 보이는 동안 끊김이 생겨 기본은 0입니다.")) float BackgroundLoadBudgetMs = 0.f;
	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="층 진입 때 층 전체 읽기 대기", ToolTip="첫 층 시작·다음 층 이동 때 그 층 방들을 모두 읽을 때까지 검은 화면(이동중 화면)을 유지합니다. 끄면 들어갈 방만 기다립니다.")) bool bWaitWholeFloorOnEntry = true;
	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="층 진입 읽기 대기 최대(초)", ClampMin="0", ClampMax="120", ToolTip="넘으면 들어갈 방의 남은 것만 즉시 읽고 진행합니다. 나머지 방은 계속 백그라운드로 읽습니다.")) float FloorEntryWaitMaxSeconds = 60.f;
	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="미리 읽기 대기 최대(초)", ClampMin="0", ClampMax="30", ToolTip="들어갈 방의 미리 읽기가 남아 있으면 검은 화면에서 이 시간까지 비동기로 기다리고, 넘으면 남은 것을 즉시 읽습니다(이전과 같은 방식).")) float PreloadWaitMaxSeconds = 1.0f;
	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="안정 프레임 수", ClampMin="1", ClampMax="30")) int32 StableFrameCount = 3;
	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="안정 프레임 상한(ms)", ClampMin="8", ClampMax="200")) float StableFrameMaxMs = 33.f;
	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="안정 대기 최대(초)", ClampMin="0", ClampMax="10")) float MaxStableWaitSeconds = 1.0f;
	UPROPERTY(Config, EditAnywhere, Category="방 준비 완료", meta=(DisplayName="준비 시점 로그")) bool bLogReadyTimings = true;

	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="표시 대기(초)", ClampMin="0", ClampMax="10", ToolTip="화면이 완전히 검게 된 뒤 이 시간 안에 준비가 끝나지 않으면 표시합니다.")) float LoadingDelaySeconds = 0.5f;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="최소 유지(초)", ClampMin="0", ClampMax="5")) float LoadingMinShowSeconds = 0.3f;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="점 간격(초)", ClampMin="0.05", ClampMax="2")) float DotIntervalSeconds = 0.4f;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="글자")) FText MovingText;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="층 표시 형식", ToolTip="{0} = 층 번호")) FText FloorFormat;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="글꼴", AllowedClasses="/Script/Engine.Font")) FSoftObjectPath Font;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="글자 크기(논리 px)", ClampMin="12", ClampMax="96")) int32 TextPixelSize = 36;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="층 글자 크기(논리 px)", ClampMin="12", ClampMax="96")) int32 FloorPixelSize = 24;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="글자색")) FLinearColor TextColor = FLinearColor(0.91f, 0.71f, 0.37f, 1.f);
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="달리기 플립북", AllowedClasses="/Script/Paper2D.PaperFlipbook")) FSoftObjectPath RunnerFlipbook;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="달리기 표시 배율", ClampMin="1", ClampMax="6")) int32 RunnerScale = 2;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="흙먼지 사용")) bool bShowDust = true;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="흙먼지 플립북", AllowedClasses="/Script/Paper2D.PaperFlipbook")) FSoftObjectPath DustFlipbook;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="흙먼지 색", ToolTip="그림은 그대로 두고 곱하는 색입니다. 검은 바탕에서 어두우면 밝게 합니다.")) FLinearColor DustTint = FLinearColor::White;
	UPROPERTY(Config, EditAnywhere, Category="이동중 화면", meta=(DisplayName="화면 위젯", MetaClass="/Script/Action_RogueLike.ARRoomTransitionWidget", ToolTip="비우면 C++ 기본 화면을 씁니다. 지정한 위젯은 '방 전환 화면' C++ 클래스를 부모로 해야 합니다.")) FSoftClassPath WidgetClass;
};

/** One transition's timeline (real ms from request acceptance). -1 = did not happen. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRoomTransitionTimings
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="방 전환") int32 Serial = 0;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") bool bSucceeded = false;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") bool bFloorChange = false;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") FString Room;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float BlackMs = -1;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float StageStartMs = -1;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float StageEndMs = -1;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float AssetWaitMs = 0;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float StableMs = -1;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") bool bStableCapped = false;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float ReadyMs = -1;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") FString ReadyLimitedBy;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float LoadingOnMs = -1;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float LoadingOffMs = -1;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float RevealedMs = -1;
	UPROPERTY(BlueprintReadOnly, Category="방 전환") float LongestBlackFrameMs = 0;
};

UENUM(BlueprintType)
enum class EARRoomTransitionPhase : uint8
{
	None UMETA(DisplayName="없음"), CoveringOut UMETA(DisplayName="페이드 아웃"), Covered UMETA(DisplayName="검정 도달"),
	Staging UMETA(DisplayName="방 교체"), Settling UMETA(DisplayName="준비 대기"), RevealingIn UMETA(DisplayName="페이드 인")
};

/**
 * 0.8.0.2: black fade + '이동중' screen around map room changes. One per game world with a viewport.
 * The map runtime asks this subsystem to cover the screen before staging a room and reports the staged result;
 * this subsystem decides 'room ready', shows the moving screen when black lasts too long, and fades back in.
 */
UCLASS(meta=(DisplayName="방 전환 연출"))
class ACTION_ROGUELIKE_API UARRoomTransitionSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableWhenPaused() const override { return true; }
	virtual ETickableTickType GetTickableTickType() const override { return IsTemplate() ? ETickableTickType::Never : ETickableTickType::Always; }

	static UARRoomTransitionSubsystem* Get(const UObject* WorldContext);
	/** True when this world can present (setting on, game viewport, local player). Without it the runtime keeps the old instant path. */
	bool CanPresent() const;
	bool IsPresenting() const { return Phase != EARRoomTransitionPhase::None; }
	EARRoomTransitionPhase GetPhase() const { return Phase; }
	const FARRoomTransitionTimings& GetLastTimings() const { return Last; }

	// Called by the map runtime.
	void BeginTransition(UARMapRuntimeComponent* Runtime, FGuid RequestId, int32 TargetFloor, bool bInstantCover, bool bFloorChange);
	void NotifyStageStarted(FGuid RequestId);
	void NotifyStaged(FGuid RequestId, bool bSucceeded, const FString& RoomName, double AssetWaitSeconds);
	void NotifyRequestFinished(FGuid RequestId, bool bSucceeded);

private:
	UPROPERTY(Transient) TObjectPtr<UARRoomTransitionWidget> Widget;
	TWeakObjectPtr<UARMapRuntimeComponent> Runtime;
	EARRoomTransitionPhase Phase = EARRoomTransitionPhase::None;
	FGuid RequestId;
	double AcceptedAt = 0, PhaseStart = 0, BlackAt = 0, StagedAt = 0, LoadingOnAt = 0, LastTickAt = 0;
	float StartAlpha = 0;
	int32 StableFrames = 0;
	int32 CoveredFrames = 0;
	int32 Floor = 1;
	bool bStageWasSuccessful = false;
	bool bLoadingShown = false;
	FARRoomTransitionTimings Current, Last;
	int32 Serial = 0;
	bool EnsureWidget();
	void SetAlpha(float Alpha);
	void ShowLoading(bool bShow, double Now);
	void BeginReveal(double Now);
	void Finish(double Now);
	float Ms(double At) const { return float((At - AcceptedAt) * 1000.0); }
};

UCLASS(meta=(DisplayName="방 전환 조회"))
class ACTION_ROGUELIKE_API UARRoomTransitionLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintPure, Category="맵|방 전환", meta=(WorldContext="WorldContext", DisplayName="마지막 방 전환 시각"))
	static FARRoomTransitionTimings GetLastRoomTransitionTimings(const UObject* WorldContext);
	UFUNCTION(BlueprintPure, Category="맵|방 전환", meta=(WorldContext="WorldContext", DisplayName="방 전환 연출 단계"))
	static EARRoomTransitionPhase GetRoomTransitionPhase(const UObject* WorldContext);
};
