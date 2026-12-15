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
class UARMapRoomPreloader;
class UARLoadoutComponent;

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
	/** 0.8.0.2: room created + first-wave plan and enemy classes loaded + room assets loaded + frames stable. The fade-in starts now. */
	UPROPERTY(BlueprintAssignable, Category="맵|이벤트", meta=(DisplayName="방 준비 완료", ToolTip="방 생성·첫 웨이브 준비·미리 읽기·프레임 안정이 끝난 순간. 이때 페이드 인이 시작되고 웨이브가 활성화됩니다. 페이드가 없으면 방 진입 완료 직후입니다.")) FARMapRoomEvent OnRoomReady;
	/** 0.8.0.2: fade-in finished and input is back. */
	UPROPERTY(BlueprintAssignable, Category="맵|이벤트", meta=(DisplayName="방 전환 화면 끝", ToolTip="페이드 인이 끝나 조작이 돌아온 순간입니다.")) FARMapRoomEvent OnRoomRevealed;
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="맵 실행 시작")) FARMapRequestResult StartMapRun(UARMapFloorDefinition* Floor,int64 Seed);
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="연결 방 이동 요청", ToolTip="상=0, 하=1, 좌=2, 우=3. 원래 방 인스턴스 ID가 필요합니다.")) FARMapRequestResult RequestAdjacentRoom(FGuid RoomInstanceId,uint8 Direction);
	bool CanTravelToVisitedRoom(const FARMapContext& From,FIntPoint Coordinate,FARMapFailure& Failure) const;
	FARMapRequestResult RequestVisitedRoom(const FARMapContext& From,FIntPoint Coordinate);
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 런 원본 시드 조회"))
	bool GetRunSeed(int64& Seed) const;
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="중간 점검방 이동 요청")) FARMapRequestResult RequestCheckpointRoom(FGuid RoomInstanceId);
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="다음 계층 이동 요청")) FARMapRequestResult RequestNextFloor(FGuid RoomInstanceId);
	UFUNCTION(BlueprintCallable, Category="맵|진행", meta=(DisplayName="이동 요청 취소")) bool CancelMapRequest(FGuid RequestId);
	UFUNCTION(BlueprintCallable, Category="맵|복구", meta=(DisplayName="안전 복귀 요청")) FARMapRequestResult RequestSafeReturn(FGuid RoomInstanceId);
	UFUNCTION(BlueprintCallable, Category="맵|복구", meta=(DisplayName="전투 오류 재시도")) FARMapRequestResult RequestEncounterRetry(FGuid RoomInstanceId);
	UFUNCTION(BlueprintCallable, Category="맵|상태", meta=(DisplayName="배치 상태 변경 기록", ToolTip="일회성 사용·파괴 전 호출합니다. 보존 계약의 상태를 복사해 저장합니다.")) bool RecordActorStateChanged(const FARMapContext& Context,FARMapFailure& Failure);
	UFUNCTION(BlueprintCallable, Category="맵|등록", meta=(DisplayName="방 귀속 액터 등록", ToolTip="생성 때 받은 원래 문맥을 사용합니다. 환경·NPC·보상·전투 잔여물의 수명을 구분합니다."))
	bool RegisterRoomActor(const FARMapContext& Context,AActor* Actor,FName LogicalId,EARMapActorRole Role,bool bSaveState,FARMapFailure& Failure);
	/** Also accepts the staged room while its reward actors are being prepared. Read-only. */
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="방 전용 난수 시드 조회",ToolTip="현재 또는 준비 중인 원래 방 문맥과 용도별로 같은 런 시드에서 재현 가능한 난수 시드를 반환합니다."))
	bool GetRoomRandomSeed(UPARAM(DisplayName="원래 방 문맥") const FARMapContext& Context,UPARAM(DisplayName="난수 용도") FName Purpose,UPARAM(DisplayName="난수 시드") int32& Seed) const;
	UFUNCTION(BlueprintCallable, Category="맵|등록", meta=(DisplayName="방 귀속 해제·이관", ToolTip="전투 적 집계를 우회할 수 없습니다. 환경·NPC·보상·잔여물만 이관하며 원래 방에는 재생성 금지 기록을 남깁니다."))
	bool UnregisterRoomActor(const FARMapContext& Context,AActor* Actor,FName LogicalId,AActor* NewOwner,FARMapFailure& Failure);
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 층 번호")) int32 GetFloorNumber() const { return FloorNumber; }
	/** 0.10.0.7 1-C S12: 현재 방이 전투방이고 아직 클리어하지 않았다(방 입장 알림 시점에도 맞다). */
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="클리어 전 전투방인가")) bool IsCurrentRoomUnclearedCombat() const;
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 층 설정")) UARMapFloorDefinition* GetCurrentFloor() const { return CurrentFloor; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="좌표의 방 표시 설정 조회")) UARMapRoomDefinition* GetRoomDefinitionAt(FIntPoint Coordinate) const;
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 지도 복사 조회")) FARMapLayoutResult GetLayout() const { return CurrentLayout; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 방 문맥")) FARMapContext GetContext() const { return CurrentContext; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="현재 방 호스트")) UARMapRoomHostComponent* GetCurrentHost() const { return CurrentHost; }
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="전환 진행 중")) bool IsBusy() const { return TransitionState != EARMapTransitionState::Idle; }
	/** 0.8.0.2: fade/black/moving screen in progress (also after the room swap until the fade-in ends). New requests are rejected. */
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="방 전환 화면 진행 중")) bool IsTransitionPresenting() const { return bPresenting; }
	/** 0.8.0.2: rooms of the current/next floor still loading in the background. */
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="층 미리 읽기 남은 방 수")) int32 GetPendingPreloadCount() const;
	/** True while the screen is black and staging waits for this room's background load. */
	bool IsWaitingForRoomAssets() const { return AssetWaitStart > 0; }
	// Called by UARRoomTransitionSubsystem.
	void NotifyScreenCovered(FGuid RequestId);
	void NotifyPresentationReady(FGuid RequestId);
	void NotifyPresentationRevealed(FGuid RequestId,bool bSucceeded);
	UFUNCTION(BlueprintPure, Category="맵|조회", meta=(DisplayName="원래 맵 문맥 사용 가능", ToolTip="지연 피해·소환 직전에 검사합니다. 이전 방/물리 교체 중 문맥과 종료한 적 전투 문맥은 거절하며 상시 환경은 클리어 후에도 허용합니다.")) bool CanUseMapContext(const FARMapContext& Context) const;
	UFUNCTION(BlueprintCallable, Category="맵|보상", meta=(DisplayName="처치 보상 지급 시작")) bool TryBeginRewardDelivery(const FARMapContext& Context,FName LogicalRewardId,FGuid& DeliveryId);
	UFUNCTION(BlueprintCallable, Category="맵|보상", meta=(DisplayName="처치 보상 지급 결과", ToolTip="지급됨/지급되지 않음/알 수 없음을 구분합니다. 알 수 없음은 재지급하지 않습니다.")) bool ReportRewardOutcome(FGuid DeliveryId,bool bApplied,bool bKnown);
	UFUNCTION(BlueprintCallable, Category="맵|보상", meta=(DisplayName="처치 보상 BP 생성 요청", ToolTip="원래 소환 논리 ID로 한 번 추첨·생성하고 재방문에도 결과를 유지합니다. 실제 효과는 보상 BP가 담당합니다."))
	bool RequestEnemyRewardSpawn(const FARMapContext& Context,const FARMapRewardDefinition& Reward,const FTransform& Transform,FARMapFailure& Failure);
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	FARMapRoomRecord* FindCurrentRecord();
	bool RollClearReward(int32 Floor,FIntPoint Coord,double Chance) const;
	bool IsCurrent(const FARMapContext& Context) const;
	bool AllowsEncounterCallbacks() const { return TransitionState == EARMapTransitionState::Idle || TransitionState == EARMapTransitionState::Dispatching; }
	void NotifyCleared(const FARMapContext& Context);
	bool QueueEnemyDeathReward(const FARMapContext& Context,const FARMapRewardDefinition& Reward,const FTransform& Transform,FARMapFailure& Failure);
	void ProcessPendingEnemyRewards();
	bool CanRequest(FARMapFailure& Failure) const;
	void SyncLegacyView();
	/** 1.0.1.1.2(Q14): 1층 시작방에 무기 없이 있으면 문을 잠근다(무기를 들면 풀림, 다시 들어와도 같은 판정). */
	static bool ShouldLockStartRoomForWeapon(int32 InFloorNumber,bool bStartRoom,bool bCheckpointRoom,const UARLoadoutComponent* Loadout);
	bool IsStartWeaponLockHeld() const { return StartWeaponLock.IsValid(); }
private:
	FGuid StartWeaponLock;
	TWeakObjectPtr<UARMapEncounterComponent> StartWeaponLockRoom;
	TWeakObjectPtr<UARLoadoutComponent> StartWeaponLoadout;
	void UpdateStartWeaponLock(AARPlayerCharacter* Player,UARMapEncounterComponent* Encounter,bool bStartRoom);
	void ReleaseStartWeaponLock();
	UFUNCTION() void HandleStartWeaponLoadoutChanged(int32 Revision);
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
	UPROPERTY() TObjectPtr<UARMapRoomPreloader> Preloader;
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
	bool bStaging = false;
	bool bGroundedPlacement = false;
	// 0.8.0.2 presentation state.
	bool bPresenting = false;      // fade sequence owns this request (input stays locked until the fade-in ends)
	bool bAwaitingCover = false;   // stage must wait until the screen is black
	bool bStageRequested = false;  // a stage was asked for while covering
	bool bEncounterDeferred = false;
	bool bGroundedPending = false;
	FGuid PresentationId;
	double AssetWaitStart = 0, AssetWaitSeconds = 0;
	int32 FloorTag = 0, CurrentFloorTag = 0, PendingFloorTag = 0;
	FTransform GuardTransform, GuardViewTransform;
	FVector GuardVelocity = FVector::ZeroVector, GuardPlane = FVector::ZeroVector;
	TWeakObjectPtr<AActor> GuardViewTarget;
	FIntPoint LastSafeCoord = FIntPoint::ZeroValue;
	struct FDelivery { FName Room; FName Reward; };
	TMap<FGuid,FDelivery> Deliveries;
	FARMapRequestResult Reject(FName Code,const TCHAR* Message) const;
	FARMapRequestResult Accept();
	FARMapRequestResult StageFloorRoom(FIntPoint Coordinate,UARMapRoomDefinition* Definition,uint8 Direction);
	void GenerateFloor(UARMapFloorDefinition* Floor,int32 Number);
	void GenerationFinished(FGuid Id,FARMapLayoutResult Result);
	void StageRoom();
	void Finish(bool bSuccess,FARMapFailure Failure);
	void SetInputGuard(bool bEnabled);
	void StartPreparedEncounter(FGuid RoomId);
	bool BeginPresentation(bool bInstant);
	void QueueStage(FGuid Id);
	void TryStage();
	void StageWhenAssetsReady(FGuid Id);
	void ReleasePresentationGuard();
	void RequestFloorPreload(UARMapFloorDefinition* Floor,const TArray<UARMapRoomDefinition*>& Rooms);
};
