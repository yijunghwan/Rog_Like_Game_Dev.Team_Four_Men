#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Components/ActorComponent.h"
#include "GameFramework/Actor.h"
#include "Map/ARMapTypes.h"
#include "ARMapRoomArt.generated.h"

class UPaperSprite;
class UPaperFlipbook;
class UPaperSpriteComponent;
class UPaperFlipbookComponent;
class UBoxComponent;
class UARYSortComponent;
class USoundBase;

/** 한 방향 문 그림. 그림 px 위치에 놓는 8장(0 닫힘 ~ 7 열림). 연결 없는 방향은 바탕의 이어진 벽을 그대로 보인다. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRoomArtDoor
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문", meta=(DisplayName="그림 위치(px, 왼쪽 위)")) FIntPoint PixelMin = FIntPoint::ZeroValue;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문", meta=(DisplayName="프레임(0 닫힘 ~ 7 열림)")) TArray<TObjectPtr<UPaperSprite>> Frames;
};

/** 플레이어·적과 앞뒤 정렬하는 몸 그림(상자·기둥 등). */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRoomArtBodyInfo
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="몸", meta=(DisplayName="그림")) TObjectPtr<UPaperSprite> Sprite;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="몸", meta=(DisplayName="그림 위치(px, 왼쪽 위)")) FIntPoint PixelMin = FIntPoint::ZeroValue;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="몸", meta=(DisplayName="앞 모서리 y(그림 px)")) int32 FrontY = 0;
	/** 있으면 그림 대신 이 플립북을 같은 자리에 반복 재생한다(불꽃이 붙은 화로 등: 몸과 움직이는 부분이 한 부품이라 앞뒤가 어긋나지 않음). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="몸", meta=(DisplayName="움직이는 그림(선택)")) TObjectPtr<UPaperFlipbook> Flipbook;
};

/** 방 그림 위치에 놓는 액터(2026-12-11 엔딩 성배 등). 위치 = 그림 px(앞 모서리 기준), 방이 사라질 때 함께 지운다. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRoomArtActorSpot
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="액터", meta=(DisplayName="액터 클래스")) TSubclassOf<AActor> ActorClass;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="액터", meta=(DisplayName="위치(그림 px)")) FIntPoint Pixel = FIntPoint::ZeroValue;
};

/** 게임 px(게임 방 왼쪽 위 기준, 1m = 32px) 충돌 사각형. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRoomArtRect
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="충돌", meta=(DisplayName="시작(px)")) FIntPoint Min = FIntPoint::ZeroValue;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="충돌", meta=(DisplayName="크기(px)")) FIntPoint Size = FIntPoint::ZeroValue;
	/** 물길·더미·낮은 단처럼 이동만 막고 공격(투사체·추적)은 통과시키는 낮은 장애물(2026-12-11 사용자 결정 "물길 + 낮은 것").
	 *  충돌 종류 PhysicsBody(어떤 공격 추적도 찾지 않음) + Pawn만 막음. 캐릭터 캡슐(Pawn, PhysicsBody 막음)은 막히고 길 찾기에도 장애물로 남는다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="충돌", meta=(DisplayName="낮은 장애물(공격 통과)")) bool bLow = false;
};

/** 다가가면 켜지는 횃불의 빛 그림(불꽃과 같은 순서). 켜질 때 서서히 나타나 벽을 밝힌다. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRoomArtFlameLight
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="횃불", meta=(DisplayName="빛 그림")) TObjectPtr<UPaperSprite> Sprite;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="횃불", meta=(DisplayName="그림 위치(px, 왼쪽 위)")) FIntPoint PixelMin = FIntPoint::ZeroValue;
};

/**
 * 판넬로 그린 방 한 장의 게임 표시 자료(2026-12-06 맵 교체).
 * 그림 판 = (게임 칸 + (2, 4)) × 32px. 그림 좌표 = 게임 좌표 + GameOffset(북벽 앞면이 방 위로 올라간 만큼).
 * 동·서문은 보이는 벽 가운데(게임 행 GR/2 - 1)라 기존 호스트 문 위치보다 한 칸 위다.
 */
UCLASS(BlueprintType, meta=(DisplayName="맵 방 그림"))
class ACTION_ROGUELIKE_API UARMapRoomArt : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="크기", meta=(DisplayName="게임 칸(화면 가로, 세로)")) FIntPoint GameCells = FIntPoint(27, 15);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="크기", meta=(DisplayName="게임 원점(그림 px)")) FIntPoint GameOffset = FIntPoint(32, 96);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="바탕(네 방향 이어진 벽)")) TObjectPtr<UPaperSprite> Base;
	/** 순서는 게임 방향(상=화면 서, 하=화면 동, 좌=화면 남, 우=화면 북). */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="문(서·동·남·북)")) TArray<FARMapRoomArtDoor> Doors;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="몸 그림")) TArray<FARMapRoomArtBodyInfo> Bodies;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="놓을 액터")) TArray<FARMapRoomArtActorSpot> Actors;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="횃불 불꽃")) TObjectPtr<UPaperFlipbook> Flame;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="횃불 불꽃 위치(그림 px)")) TArray<FIntPoint> Flames;
	/** 켜면 불꽃이 처음엔 꺼져 있다가 플레이어가 횃불 아래(그림 y)에서 이 거리 안으로 올라오면 켜진다(2026-12-11 "지나칠 때 켜짐"). 켜진 불은 남는다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="횃불: 다가가면 켜짐")) bool bLightFlamesOnApproach = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="횃불 켜지는 거리(px)", EditCondition="bLightFlamesOnApproach")) int32 FlameLightReachPx = 224;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="횃불 빛 그림(불꽃 순서)", EditCondition="bLightFlamesOnApproach")) TArray<FARMapRoomArtFlameLight> FlameLights;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="횃불 켜지는 소리(선택)", EditCondition="bLightFlamesOnApproach")) TObjectPtr<USoundBase> FlameLightSound;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="바깥 검은 칸")) TObjectPtr<UPaperSprite> Black;
	/** 클리어 보상(상자)을 놓을 그림 px. 켜면 배치 표식 대신 이 자리(보물방 받침대 윗면, 2026-12-12 보물방 장식)에 놓는다. 높이(Z)는 원래 자리 그대로. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="보상 위치 직접 지정")) bool bUseRewardPixel = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="보상 위치(그림 px, 발)", EditCondition="bUseRewardPixel")) FIntPoint RewardPixel = FIntPoint::ZeroValue;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="충돌", meta=(DisplayName="방 안 충돌(게임 px)")) TArray<FARMapRoomArtRect> Blocks;
	/** 시설방: 기존 타일맵 충돌 중 중심이 이 범위(게임 px) 안에 있는 것(시설 소품)을 같은 크기 상자로 복사한다. 옛 벽 띠는 넣지 않는다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="충돌", meta=(DisplayName="기존 시설 충돌 복사 범위(게임 px)")) TArray<FARMapRoomArtRect> HostWindows;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연결", meta=(DisplayName="호스트 크기를 그림에 맞춤")) bool bResizeHost = true;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연결", meta=(DisplayName="벽·문 충돌을 그림 기준으로")) bool bOwnCollision = true;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연결", meta=(DisplayName="기존 바닥 표시 유지(시설방)")) bool bKeepHostFloor = false;
};

/** 보스방 전용 문 그림(2026-12-12 지침 4-17 "두 짝 철문"). 층 설정에 지정하면 보스방과 이어진 문에 일반 문 대신 그린다.
 *  위치는 방 그림의 같은 방향 문 자리(UARMapRoomArt::Doors[D].PixelMin) 기준 상대 px라 방 크기와 상관없이 한 벌로 쓴다. */
UCLASS(BlueprintType, meta=(DisplayName="맵 보스방 문 그림"))
class ACTION_ROGUELIKE_API UARMapBossDoorArt : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="문", meta=(DisplayName="문(서·동·남·북), 위치 = 문 자리 기준 상대 px")) TArray<FARMapRoomArtDoor> Doors;
};

/** 몸 그림 하나. Y 정렬 부품이 앞 모서리(액터 위치)로 플레이어와 앞뒤를 정한다. */
UCLASS(NotBlueprintable, NotPlaceable)
class ACTION_ROGUELIKE_API AARMapRoomArtBody : public AActor
{
	GENERATED_BODY()
public:
	AARMapRoomArtBody();
	UPROPERTY(VisibleAnywhere, Category="몸") TObjectPtr<USceneComponent> Root;
	UPROPERTY(VisibleAnywhere, Category="몸") TObjectPtr<UPaperSpriteComponent> Sprite;
	UPROPERTY(VisibleAnywhere, Category="몸") TObjectPtr<UPaperFlipbookComponent> Flipbook;
	UPROPERTY(VisibleAnywhere, Category="몸") TObjectPtr<UARYSortComponent> YSort;
};

/** RoomArt가 지정된 방의 호스트에 붙어 그림·문·충돌을 맡는다. 기존 방 BP의 문 상태 변수를 읽기만 한다. */
UCLASS(ClassGroup=(Map), NotBlueprintable)
class ACTION_ROGUELIKE_API UARMapRoomArtComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UARMapRoomArtComponent();
	bool Setup(UARMapRoomArt* InArt, FARMapFailure& Failure);
	void SetRoomActive(bool bActive);
	void HideLegacy() const;
	void DestroyBodies();
	UARMapRoomArt* GetArt() const { return Art; }
	/** 그림 px → 호스트 기준 위치(cm). */
	FVector PixelToLocal(double X, double Y, double Z) const;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void OnComponentDestroyed(bool bDestroyingHierarchy) override;
	/** 문 연출: 0~1이면 기존 방 BP 대신 문 그림을 이 열림 정도로 보이고 1이 될 때까지 문 막이를 켜 둔다. 음수면 덮어쓰기를 끈다. */
	void SetDoorOverride(int32 Direction, float Open01);
	/** 기존 방 BP의 문 그림 프레임(0 닫힘 ~ 7 열림). */
	int32 GetHostDoorFrame(int32 Direction) const { return Frame(Direction); }
	bool IsDoorConnected(int32 Direction) const { return Connected(Direction); }
	/** 문 칸 바깥 끝 가운데(호스트 기준 cm). */
	FVector GetDoorEdgeLocal(int32 Direction) const;
	/** 검증용: 켜진 횃불 수. */
	int32 GetLitFlameCount() const;
	int32 GetFlameCount() const { return FlameParts.Num(); }
	/** 보스방과 이어진 방향(비트 1<<D)의 문을 보스방 문 그림으로 바꾼다. 방 준비 때 맵 런타임이 부른다. */
	void SetBossDoors(UARMapBossDoorArt* InBossArt, int32 InMask);
	/** 검증용: 이 방향 문이 보스방 문 그림인지. */
	bool IsBossDoor(int32 Direction) const { return BossDoorSprites.IsValidIndex(Direction) && BossDoorSprites[Direction] != nullptr; }
	/** 검증용: 이 방향 문 그림이 지금 보이는지(일반·보스 문 중 하나). */
	bool IsDoorSpriteVisible(int32 Direction) const;
private:
	UPROPERTY() TObjectPtr<UARMapBossDoorArt> BossArt;
	UPROPERTY() TArray<TObjectPtr<UPaperSpriteComponent>> BossDoorSprites;
	UPROPERTY() TArray<TObjectPtr<UPaperFlipbookComponent>> FlameParts;
	UPROPERTY() TArray<TObjectPtr<UPaperSpriteComponent>> FlameLightParts;
	TArray<double> FlameLitAt;
	TArray<float> DoorOverride;
	void UpdateFlames();
	UPROPERTY() TObjectPtr<UARMapRoomArt> Art;
	UPROPERTY() TArray<TObjectPtr<UPaperSpriteComponent>> DoorSprites;
	UPROPERTY() TArray<TObjectPtr<UBoxComponent>> DoorBlockers;
	UPROPERTY() TArray<TObjectPtr<AActor>> Bodies;
	TArray<int32> ShownFrames;
	struct FShift { TWeakObjectPtr<USceneComponent> Component; FVector LastSet = FVector(FLT_MAX); };
	TArray<FShift> StageExitShifts;
	int32 SideShiftCells = 1;
public:
	/** 시설 창에서 복사한 기존 충돌 상자 수(검증용). */
	UPROPERTY(VisibleInstanceOnly, Category="충돌") int32 HostBlockCount = 0;
private:
	void UpdateDoors();
	void UpdateStageExitShift();
	/** 그림 문 칸의 바깥 끝(방 끝, 호스트 기준 cm). D: 0 서(-Y) 1 동(+Y) 2 남(-X) 3 북(+X). */
	double OuterEdge(int32 D) const;
	/** 방 이동 트리거를 문 세 칸 폭으로 넓히고, 안쪽 면이 방 끝에 오게 둔다(문 칸 끝까지 걸어야 넘어간다). */
	void PlaceDoorTriggers();
	bool Connected(int32 Direction) const;
	int32 Frame(int32 Direction) const;
	bool HostBlocked(int32 Direction) const;
};
