#pragma once
#include "CoreMinimal.h"
#include "Map/ARMapActorContract.h"
#include "Map/ARMapDefinition.h"
#include "ARMapRuntimeRecords.generated.h"

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRequestResult
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="요청") bool bAccepted = false;
	UPROPERTY(BlueprintReadOnly, Category="요청") FGuid RequestId;
	UPROPERTY(BlueprintReadOnly, Category="요청") FARMapFailure Failure;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapPlannedEnemy
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") FName LogicalId;
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") TSoftClassPtr<AARBaseEnemy> EnemyClass;
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") FName MarkerId;
};
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapSpawnPlan
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") FName PlanKey;
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") FName RuleId;
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") FName WaveId;
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") int32 Minimum = 0;
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") bool bPassedChance = false;
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") bool bExternalGeneration = false;
	UPROPERTY(BlueprintReadOnly, Category="소환 결정") TArray<FARMapPlannedEnemy> Enemies;
};

USTRUCT()
struct FARMapSavedActor
{
	GENERATED_BODY()
	UPROPERTY() FName LogicalId;
	UPROPERTY() bool bRemoved = false;
	UPROPERTY() FTransform Transform;
	UPROPERTY() TObjectPtr<UARMapActorState> State;
	UPROPERTY() TSoftClassPtr<AActor> ActorClass;
	UPROPERTY() EARMapActorRole Role = EARMapActorRole::Environment;
};

USTRUCT()
struct FARMapSavedReward
{
	GENERATED_BODY()
	UPROPERTY() FName Key;
	UPROPERTY() FARMapRewardDefinition Definition;
	UPROPERTY() bool bSelected = false;
	UPROPERTY() FTransform Transform;
};

USTRUCT()
struct FARMapRoomRecord
{
	GENERATED_BODY()
	UPROPERTY() FARMapRoomKey Key;
	UPROPERTY() TObjectPtr<UARMapRoomDefinition> Definition;
	UPROPERTY() bool bCleared = false;
	UPROPERTY() bool bRewardRolled = false;
	UPROPERTY() bool bRewardSelected = false;
	UPROPERTY() TArray<FARMapSavedActor> Actors;
	UPROPERTY() TArray<FARMapSpawnPlan> SpawnPlans;
	UPROPERTY() TArray<FARMapSavedReward> KillRewards;
	UPROPERTY() TSet<FName> DeliveredRewards;
	UPROPERTY() TSet<FName> UnknownRewards;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapExternalSpawnSpec
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="외부 소환", meta=(DisplayName="원래 문맥")) FARMapContext Context;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="외부 소환", meta=(DisplayName="소환자")) TObjectPtr<AActor> Source;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="외부 소환", meta=(DisplayName="추가 소환 패턴")) TObjectPtr<UARMapSpawnPattern> Pattern;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="외부 소환", meta=(DisplayName="규칙 식별자")) FName RuleId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="외부 소환", meta=(DisplayName="논리 요청 식별자", ToolTip="같은 행동의 재시도에는 같은 ID를 사용합니다. 이전 전투의 첫 결정도 재사용합니다.")) FName PlanKey;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="외부 소환", meta=(DisplayName="사망 발동 소환", ToolTip="사망 발동 예약은 소환자가 제거돼도 전투가 끝날 때까지 유지합니다.")) bool bDeathTriggered = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="외부 소환", meta=(DisplayName="예약 대기 한도(초)", ClampMin="0.01")) float ReservationSeconds = 5;
};
