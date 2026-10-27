#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Foundation/Core/ARFoundationTypes.h"
#include "Map/ARMapRuntimeRecords.h"
#include "ARMapRuntimeComponent.generated.h"

class UARMapGenerationTask;
class UARMapRoomHostComponent;
class UARMapEncounterComponent;
class UInputComponent;
class AARPlayerCharacter;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARMapRoomEvent,const FARMapContext&,Context,UARMapRoomDefinition*,Room);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARMapFloorEvent,int32,FloorNumber,UARMapFloorDefinition*,Floor);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FARMapRequestEvent,FGuid,RequestId,bool,bSucceeded,const FARMapFailure&,Failure);

UCLASS(ClassGroup=(Map), meta=(BlueprintSpawnableComponent, DisplayName="맵 진행 관리자"))
class ACTION_ROGUELIKE_API UARMapRuntimeComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="맵 시작", meta=(DisplayName="시작 층 설정")) TObjectPtr<UARMapFloorDefinition> InitialFloor;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="맵 시작", meta=(DisplayName="기본 시드")) int64 InitialSeed = 1;
	UPROPERTY(BlueprintAssignable, Category="맵|이벤트", meta=(DisplayName="방 진입 완료")) FARMapRoomEvent OnRoomEntered;
	UPROPERTY(BlueprintAssignable, Category="맵|이벤트", meta=(DisplayName="방 클리어")) FARMapRoomEvent OnRoomCleared;
	UPROPERTY(BlueprintAssignable, Category="맵|이벤트", meta=(DisplayName="층 변경 완료")) FARMapFloorEvent OnFloorChanged;
	UPROPERTY(BlueprintAssignable, Category="맵|이벤트", meta=(DisplayName="요청 최종 완료")) FARMapRequestEvent OnRequestFinished;
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="맵 실행 시작")) FARMapRequestResult StartMapRun(UARMapFloorDefinition* Floor,int64 Seed);
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="연결 방 이동 요청", ToolTip="상=0, 하=1, 좌=2, 우=3. 원래 방 인스턴스 ID가 필요합니다.")) FARMapRequestResult RequestAdjacentRoom(FGuid RoomInstanceId,uint8 Direction);
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="중간 점검방 이동 요청")) FARMapRequestResult RequestCheckpointRoom(FGuid RoomInstanceId);
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="다음 계층 이동 요청")) FARMapRequestResult RequestNextFloor(FGuid RoomInstanceId);
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="이동 요청 취소")) bool CancelMapRequest(FGuid RequestId);
	UFUNCTION(BlueprintCallable, Category="맵|복구", meta=(DisplayName="안전 복귀 요청")) FARMapRequestResult RequestSafeReturn(FGuid RoomInstanceId);
	UFUNCTION(BlueprintCallable, Category="맵|복구", meta=(DisplayName="전투 오류 재시도")) FARMapRequestResult RequestEncounterRetry(FGuid RoomInstanceId);
	UFUNCTION(BlueprintCallable, Category="맵|상태", meta=(DisplayName="배치 상태 변경 기록", ToolTip="일회성 사용·파괴 전 호출합니다. 보존 계약의 상태를 복사해 저장합니다.")) bool RecordActorStateChanged(const FARMapContext& Context,FARMapFailure& Failure);
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 층 번호")) int32 GetFloorNumber() const { return FloorNumber; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 층 설정")) UARMapFloorDefinition* GetCurrentFloor() const { return CurrentFloor; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 지도 복사 조회")) FARMapLayoutResult GetLayout() const { return CurrentLayout; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 방 문맥")) FARMapContext GetContext() const { return CurrentContext; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 방 호스트")) UARMapRoomHostComponent* GetCurrentHost() const { return CurrentHost; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="전환 진행 중")) bool IsBusy() const { return TransitionState != EARMapTransitionState::Idle; }
	UFUNCTION(BlueprintCallable, Category="맵|보상", meta=(DisplayName="처치 보상 지급 시작")) bool TryBeginRewardDelivery(const FARMapContext& Context,FName LogicalRewardId,FGuid& DeliveryId);
	UFUNCTION(BlueprintCallable, Category="맵|보상", meta=(DisplayName="처치 보상 지급 결과", ToolTip="지급됨/지급되지 않음/알 수 없음을 구분합니다. 알 수 없음은 재지급하지 않습니다.")) bool ReportRewardOutcome(FGuid DeliveryId,bool bApplied,bool bKnown);
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	FARMapRoomRecord* FindCurrentRecord();
	bool IsCurrent(const FARMapContext& Context) const;
	void NotifyCleared(const FARMapContext& Context);
	bool CanRequest(FARMapFailure& Failure) const;
	void SyncLegacyView();
private:
	UPROPERTY() TObjectPtr<UARMapFloorDefinition> CurrentFloor;
	UPROPERTY() TObjectPtr<UARMapFloorDefinition> PendingFloor;
	UPROPERTY() TArray<TObjectPtr<UARMapRoomDefinition>> Variants;
	UPROPERTY() TArray<TObjectPtr<UARMapRoomDefinition>> PendingVariants;
	UPROPERTY() TMap<FName,FARMapRoomRecord> Records;
	UPROPERTY() FARMapLayoutResult CurrentLayout;
	UPROPERTY() FARMapLayoutResult PendingLayout;
	UPROPERTY() FARMapRoomRecord PendingRecord;
	UPROPERTY() TArray<FARMapSavedActor> PendingCaptured;
	UPROPERTY() FARMapContext CurrentContext;
	UPROPERTY() FARMapContext PendingContext;
	UPROPERTY() TObjectPtr<UARMapRoomHostComponent> CurrentHost;
	UPROPERTY() TObjectPtr<AActor> Candidate;
	UPROPERTY() TObjectPtr<UARMapGenerationTask> Generation;
	UPROPERTY() TObjectPtr<UInputComponent> InputGuard;
	UPROPERTY() TWeakObjectPtr<AARPlayerCharacter> GuardedPlayer;
	FARMovementLockHandle MovementGuard;
	EARMapTransitionState TransitionState = EARMapTransitionState::Idle;
	FGuid RequestId;
	FGuid RunId;
	int32 FloorNumber = 0;
	int64 MasterSeed = 0;
	int32 PendingFloorNumber = 0;
	uint8 EntryDirection = 4;
	bool bFloorChange = false;
	bool bEnding = false;
	FIntPoint LastSafeCoord = FIntPoint::ZeroValue;
	struct FDelivery { FName Room; FName Reward; };
	TMap<FGuid,FDelivery> Deliveries;
	FARMapRequestResult Reject(FName Code,const TCHAR* Message) const;
	FARMapRequestResult Accept();
	void GenerateFloor(UARMapFloorDefinition* Floor,int32 Number);
	void GenerationFinished(FGuid Id,FARMapLayoutResult Result);
	void StageRoom();
	void Finish(bool bSuccess,FARMapFailure Failure);
	void SetInputGuard(bool bEnabled);
	void StartPreparedEncounter(FGuid RoomId);
};
