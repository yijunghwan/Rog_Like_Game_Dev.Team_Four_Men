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
};

/** 게임 px(게임 방 왼쪽 위 기준, 1m = 32px) 충돌 사각형. */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRoomArtRect
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="충돌", meta=(DisplayName="시작(px)")) FIntPoint Min = FIntPoint::ZeroValue;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="충돌", meta=(DisplayName="크기(px)")) FIntPoint Size = FIntPoint::ZeroValue;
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
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="횃불 불꽃")) TObjectPtr<UPaperFlipbook> Flame;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="횃불 불꽃 위치(그림 px)")) TArray<FIntPoint> Flames;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="바깥 검은 칸")) TObjectPtr<UPaperSprite> Black;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="충돌", meta=(DisplayName="방 안 충돌(게임 px)")) TArray<FARMapRoomArtRect> Blocks;
	/** 시설방: 기존 타일맵 충돌 중 중심이 이 범위(게임 px) 안에 있는 것(시설 소품)을 같은 크기 상자로 복사한다. 옛 벽 띠는 넣지 않는다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="충돌", meta=(DisplayName="기존 시설 충돌 복사 범위(게임 px)")) TArray<FARMapRoomArtRect> HostWindows;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연결", meta=(DisplayName="호스트 크기를 그림에 맞춤")) bool bResizeHost = true;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연결", meta=(DisplayName="벽·문 충돌을 그림 기준으로")) bool bOwnCollision = true;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="연결", meta=(DisplayName="기존 바닥 표시 유지(시설방)")) bool bKeepHostFloor = false;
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
private:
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
