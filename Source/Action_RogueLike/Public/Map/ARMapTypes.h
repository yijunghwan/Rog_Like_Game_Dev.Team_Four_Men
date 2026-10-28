#pragma once

#include "CoreMinimal.h"
#include "ARMapTypes.generated.h"

UENUM(BlueprintType)
enum class EARMapRoomKind : uint8
{
	Normal UMETA(DisplayName="일반방"), Start UMETA(DisplayName="시작방"),
	Treasure UMETA(DisplayName="보물방"), Shop UMETA(DisplayName="상점"),
	Boss UMETA(DisplayName="보스방"), Trap UMETA(DisplayName="함정방"),
	Object UMETA(DisplayName="오브젝트방"), Evolution UMETA(DisplayName="진화소"),
	Shrine UMETA(DisplayName="성소")
};

UENUM(BlueprintType)
enum class EARMapConnectionRule : uint8
{
	Any UMETA(DisplayName="제한 없음"), Leaf UMETA(DisplayName="외길만"),
	NonLeaf UMETA(DisplayName="외길 금지")
};

UENUM(BlueprintType)
enum class EARMapWaveStart : uint8
{
	RoomReady UMETA(DisplayName="방 준비 완료"), PreviousWave UMETA(DisplayName="선행 웨이브 완료"),
	Elapsed UMETA(DisplayName="전투 경과 시간"), External UMETA(DisplayName="외부 요청")
};

UENUM(BlueprintType)
enum class EARMapQuotaScope : uint8
{
	Room UMETA(DisplayName="방 전체"), Wave UMETA(DisplayName="웨이브별"), Summoner UMETA(DisplayName="소환자별")
};

UENUM(BlueprintType)
enum class EARMapRoomState : uint8
{
	Unvisited UMETA(DisplayName="미진입"), Preparing UMETA(DisplayName="준비 중"),
	Combat UMETA(DisplayName="전투 중"), Cleared UMETA(DisplayName="클리어"), Error UMETA(DisplayName="전투 오류")
};

UENUM(BlueprintType)
enum class EARMapTransitionState : uint8
{
	Idle, Generating, Preparing, Committing, Dispatching
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapDistanceRule
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="거리", meta=(DisplayName="최소 거리", ClampMin="0")) int32 Minimum = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="거리", meta=(DisplayName="최대 거리 사용")) bool bUseMaximum = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="거리", meta=(DisplayName="최대 거리", EditCondition="bUseMaximum", ClampMin="0")) int32 Maximum = 0;
	bool Allows(int32 Value) const { return Value >= Minimum && (!bUseMaximum || Value <= Maximum); }
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapGenerationSettings
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="생성", meta=(DisplayName="최대 지도 생성 시도", ClampMin="1")) int32 MaxAttempts = 100;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="생성", meta=(DisplayName="시도당 탐색 단계 상한", ClampMin="1")) int32 SearchBudget = 20000;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="생성", meta=(DisplayName="재배정 단계 상한", ClampMin="1")) int32 AssignmentBudget = 5000;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="생성", meta=(DisplayName="추가 연결 확률", ClampMin="0", ClampMax="1", ToolTip="0.15는 15%. 미연결 이웃 쌍마다 한 번 추첨합니다.")) double ExtraConnectionChance = 0.15;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="생성", meta=(DisplayName="최대 추가 연결 수", ClampMin="0")) int32 MaxExtraEdges = 2;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="생성", meta=(DisplayName="생성 안전 방 수 한도", ClampMin="1")) int32 RoomSafetyLimit = 256;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapFailure
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="실패", meta=(DisplayName="실패 코드")) FName Code;
	UPROPERTY(BlueprintReadOnly, Category="실패", meta=(DisplayName="원인")) FText Message;
	UPROPERTY(BlueprintReadOnly, Category="실패", meta=(DisplayName="대상 식별자")) FName Subject;
	UPROPERTY(BlueprintReadOnly, Category="실패", meta=(DisplayName="시드")) int64 Seed = 0;
	UPROPERTY(BlueprintReadOnly, Category="실패", meta=(DisplayName="시도 횟수")) int32 Attempts = 0;
	bool IsError() const { return !Code.IsNone(); }
	static FARMapFailure Make(FName Code, const FString& Text, FName Subject = NAME_None);
};

// Bit convention: up=(0,+1), down=(0,-1), left=(-1,0), right=(+1,0).
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapEdge
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="연결") FIntPoint A = FIntPoint::ZeroValue;
	UPROPERTY(BlueprintReadOnly, Category="연결") FIntPoint B = FIntPoint::ZeroValue;
	bool Joins(FIntPoint X, FIntPoint Y) const { return (A == X && B == Y) || (A == Y && B == X); }
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapLayoutRoom
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="방") FIntPoint Coord = FIntPoint::ZeroValue;
	UPROPERTY(BlueprintReadOnly, Category="방") int32 GroupIndex = INDEX_NONE;
	UPROPERTY(BlueprintReadOnly, Category="방") int32 VariantIndex = INDEX_NONE;
	UPROPERTY(BlueprintReadOnly, Category="방") int32 Distance = 0;
	UPROPERTY(BlueprintReadOnly, Category="방") int32 EntranceMask = 0;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapLayoutResult
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="지도") bool bSuccess = false;
	UPROPERTY(BlueprintReadOnly, Category="지도") int32 AttemptIndex = 0;
	UPROPERTY(BlueprintReadOnly, Category="지도") int64 AttemptSeed = 0;
	UPROPERTY(BlueprintReadOnly, Category="지도") TArray<FARMapLayoutRoom> Rooms;
	UPROPERTY(BlueprintReadOnly, Category="지도") TArray<FARMapEdge> Edges;
	UPROPERTY(BlueprintReadOnly, Category="지도") FARMapFailure Failure;
	bool IsConnected(FIntPoint A, FIntPoint B) const;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRoomKey
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="방") bool bCheckpoint = false;
	UPROPERTY(BlueprintReadOnly, Category="방") FIntPoint Coord = FIntPoint::ZeroValue;
	UPROPERTY(BlueprintReadOnly, Category="방") FName CheckpointId;
	FName ToName() const;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapContext
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="문맥") FGuid RunId;
	UPROPERTY(BlueprintReadOnly, Category="문맥") FGuid FloorRunId;
	UPROPERTY(BlueprintReadOnly, Category="문맥") FARMapRoomKey RoomKey;
	UPROPERTY(BlueprintReadOnly, Category="문맥") FGuid RoomInstanceId;
	UPROPERTY(BlueprintReadOnly, Category="문맥") FGuid EncounterId;
	UPROPERTY(BlueprintReadOnly, Category="문맥") FName WaveId;
	UPROPERTY(BlueprintReadOnly, Category="문맥") FName SourceLogicalId;
};
