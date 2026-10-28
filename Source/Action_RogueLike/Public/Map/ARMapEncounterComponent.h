#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Map/ARMapRuntimeRecords.h"
#include "UObject/ObjectKey.h"
#include "ARMapEncounterComponent.generated.h"

class UARMapRuntimeComponent;
class UARMapRoomHostComponent;
class AARBaseCharacter;
struct FARCombatDamageResult;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARMapEncounterFault,const FARMapFailure&,Failure);

UCLASS(ClassGroup=(Map), meta=(BlueprintSpawnableComponent, DisplayName="맵 방 전투 관리"))
class ACTION_ROGUELIKE_API UARMapEncounterComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UARMapEncounterComponent();
	bool PrepareEncounter(UARMapRuntimeComponent* Runtime,UARMapRoomHostComponent* Host,FARMapFailure& Failure);
	void ActivateEncounter();
	void Shutdown();
	void SetFault(const FARMapFailure& Failure);
	void NoteEnemyBeginPlay(AActor* Actor);
	virtual void TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* ThisTick) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	UFUNCTION(BlueprintCallable, Category="맵|웨이브", meta=(DisplayName="외부 웨이브 시작 요청")) bool RequestWaveStart(const FARMapContext& Context,FName WaveId,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|소환", meta=(DisplayName="추가 소환 구성 조회·결정")) bool ResolveMapSpawnPlan(const FARMapExternalSpawnSpec& Spec,FARMapSpawnPlan& Plan,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|소환", meta=(DisplayName="방 적 소환 요청", ToolTip="맵이 배치 소환점에서 생성합니다. 동시 상한이 차면 자리가 생길 때까지 대기합니다.")) bool RequestMapEnemySpawn(const FARMapContext& Context,FName RuleId,FName LogicalRequestId,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|소환", meta=(DisplayName="외부 소환 예약")) bool BeginExternalSpawn(const FARMapExternalSpawnSpec& Spec,FGuid& Reservation,FARMapSpawnPlan& Plan,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|소환", meta=(DisplayName="외부 생성 적 등록")) bool RegisterExternalEnemy(FGuid Reservation,AARBaseEnemy* Enemy,int32 PlanItem,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|소환", meta=(DisplayName="예약된 적 생성·등록", ToolTip="BeginPlay 전에 원래 문맥과 사망 집계를 연결합니다. 성공 뒤 외부 소환 완료를 호출하세요."))
	bool SpawnReservedEnemy(FGuid Reservation,int32 PlanItem,const FTransform& Transform,AARBaseEnemy*& Enemy,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|소환", meta=(DisplayName="외부 소환 완료")) bool CompleteExternalSpawn(FGuid Reservation,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|소환", meta=(DisplayName="외부 소환 취소")) bool CancelExternalSpawn(FGuid Reservation);
	UFUNCTION(BlueprintCallable, Category="맵|정리", meta=(DisplayName="전투 종료 정리 객체 등록")) bool RegisterCombatCleanupActor(const FARMapContext& Context,AActor* Actor,FName LogicalId,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|문", meta=(DisplayName="방 문 잠금 요청")) FGuid AcquireRoomDoorLock(AActor* Requester,FName Reason);
	UFUNCTION(BlueprintCallable, Category="맵|문", meta=(DisplayName="방 문 잠금 해제")) bool ReleaseRoomDoorLock(AActor* Requester,FGuid Token);
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="방 문 잠김 여부")) bool IsDoorLocked() const;
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 방 전투 상태")) EARMapRoomState GetEncounterState() const { return State; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="생존 적 수 조회")) int32 GetAliveEnemyCount() const;
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="생성 대기 수 조회")) int32 GetPendingSpawnCount() const;
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="원래 맵 진행 관리자")) UARMapRuntimeComponent* GetRuntime() const { return Runtime; }
	UFUNCTION(BlueprintPure, Category="맵|보상", meta=(DisplayName="적 처치 보상 정책 조회", ToolTip="적 자체 보상 BP는 적 기본 보상 모드일 때만 지급 허가를 요청합니다. 별도 보상 BP 모드는 맵에서 생성합니다."))
	bool GetEnemyDeathRewardPolicy(const FARMapContext& Context,EARMapDeathRewardMode& Mode,FName& RewardKey) const;
	UPROPERTY(BlueprintAssignable, Category="맵|이벤트", meta=(DisplayName="방 전투 오류")) FARMapEncounterFault OnEncounterFault;
	UPROPERTY(BlueprintReadOnly, Category="맵|조회", meta=(DisplayName="최근 전투 오류")) FARMapFailure LastFailure;
private:
	UPROPERTY() TObjectPtr<UARMapRuntimeComponent> Runtime;
	UPROPERTY() TObjectPtr<UARMapRoomHostComponent> Host;
	UPROPERTY() TObjectPtr<UARMapRoomDefinition> Definition;
	UPROPERTY() TArray<FARMapSpawnRule> Rules;
	UPROPERTY() FARMapContext Context;
	EARMapRoomState State = EARMapRoomState::Unvisited;
	bool bActive = false, bStopping = false;
	double StartedAt = 0;
	struct FWave { bool bRequested = false, bStarted = false, bComplete = false; double EligibleAt = -1; };
	TArray<FWave> Waves;
	struct FWaiting { FName Plan; int32 Item = 0; FName Source; int32 Repairs = 0; bool bUseTransform = false; FTransform Transform; double RetryAt = 0; };
	TArray<FWaiting> Waiting;
	TSet<FName> IssuedPlans;
	TMap<FName,TSet<int32>> SuccessfulItems;
	struct FCount { int32 Total = 0, Alive = 0, Reserved = 0, ReservedNew = 0; TSet<FName> Credited; };
	TMap<FString,FCount> Counts;
	struct FReservation
	{
		FName Plan, Wave, SourceId;
		TWeakObjectPtr<AActor> Source;
		TSet<int32> Pending;
		TArray<FString> Keys;
		double ExpiresAt = 0;
		int32 Registered = 0, Minimum = 0;
		bool bDeath = false;
	};
	TMap<FGuid,FReservation> Reservations;
	struct FEnemy
	{
		TWeakObjectPtr<AARBaseEnemy> Actor;
		FObjectKey Identity;
		FName LogicalId, Plan, Wave, Source;
		int32 Item = 0, Repairs = 0;
		bool bAlive = true, bBlocks = true, bInitializing = false;
		FTransform SpawnTransform;
		TArray<FString> Keys;
	};
	TArray<FEnemy> Enemies;
	struct FLock { TWeakObjectPtr<AActor> Owner; FName Reason; };
	TMap<FGuid,FLock> Locks;
	TSet<FName> DeathSources;
	TSet<FName> ClosedDeathSources;
	const FARMapSpawnRule* Rule(FName Id) const;
	FARMapSpawnPlan* Plan(FName Key);
	double Now() const;
	bool ValidContext(const FARMapContext& Given,FARMapFailure& Failure) const;
	bool MakePlan(FName Key,FName RuleId,FName Wave,FARMapSpawnPlan& Out,FARMapFailure& Failure,bool bExternal = false);
	bool QuotaKeys(const FARMapSpawnRule& Rule,FName Wave,FName Source,TArray<TPair<FString,FARMapQuotaDefinition>>& Out,FARMapFailure& Failure) const;
	bool Reserve(FName PlanKey,const TArray<int32>& Items,FName Source,FGuid& Id,FARMapFailure& Failure,bool bRepair = false);
	void ReleasePending(FReservation& Reservation);
	void ReconcileDeaths();
	void MarkDead(FEnemy& Enemy,bool bAwardReward = true,bool bRecordDeath = true);
	void UpdateDoors();
	void ProcessWaiting();
	void EvaluateWaves();
	UFUNCTION() void EnemyDied(AARBaseCharacter* Enemy,const FARCombatDamageResult& KillingDamage);
	UFUNCTION() void EnemyDestroyed(AActor* Enemy);
};
