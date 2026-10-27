#pragma once

#include "CoreMinimal.h"
#include "Components/SceneComponent.h"
#include "UObject/Interface.h"
#include "Map/ARMapTypes.h"
#include "ARMapActorContract.generated.h"

class UDataAsset;
class UARMapEncounterComponent;

UENUM(BlueprintType)
enum class EARMapActorRole : uint8
{
	Environment UMETA(DisplayName="상시 환경객체"), NPC UMETA(DisplayName="상시 NPC"),
	Reward UMETA(DisplayName="보상"), Combat UMETA(DisplayName="전투 객체"), Transient UMETA(DisplayName="전투 잔여물")
};

UCLASS(Blueprintable, BlueprintType, EditInlineNew)
class ACTION_ROGUELIKE_API UARMapActorState : public UObject
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보존 상태", meta=(DisplayName="상태 버전")) int32 Version = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보존 상태", meta=(DisplayName="제거·소비 완료")) bool bConsumed = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보존 상태", meta=(DisplayName="보존 위치")) FTransform Transform;
};

UINTERFACE(BlueprintType)
class ACTION_ROGUELIKE_API UARMapActorContract : public UInterface { GENERATED_BODY() };
class ACTION_ROGUELIKE_API IARMapActorContract
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category="맵|상태", meta=(DisplayName="방 객체 상태 기록"))
	bool CaptureMapActorState(UObject* StateOuter, UARMapActorState*& State);
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category="맵|상태", meta=(DisplayName="방 객체 상태 복원"))
	bool RestoreMapActorState(UARMapActorState* State);
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category="맵|수명", meta=(DisplayName="방 객체 활성 설정"))
	void SetMapActorActive(bool bActive);
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category="맵|수명", meta=(DisplayName="방 객체 정리 시작"))
	void BeginMapCleanup(FName Reason);
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category="맵|보상", meta=(DisplayName="보상 객체 준비"))
	bool PrepareMapReward(FName RewardKey, UDataAsset* Config, UARMapActorState* State);
	virtual bool CaptureMapActorState_Implementation(UObject* StateOuter, UARMapActorState*& State);
	virtual bool RestoreMapActorState_Implementation(UARMapActorState* State);
	virtual void SetMapActorActive_Implementation(bool bActive);
	virtual void BeginMapCleanup_Implementation(FName Reason);
	virtual bool PrepareMapReward_Implementation(FName RewardKey, UDataAsset* Config, UARMapActorState* State);
};

UCLASS(ClassGroup=(Map), meta=(BlueprintSpawnableComponent, DisplayName="맵 소환 위치"))
class ACTION_ROGUELIKE_API UARMapSpawnPointComponent : public USceneComponent
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="소환점", meta=(DisplayName="고유 소환점 식별자")) FName MarkerId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="소환점", meta=(DisplayName="공유 소환 규칙 식별자")) FName RuleId;
};

UCLASS(ClassGroup=(Map), meta=(BlueprintSpawnableComponent, DisplayName="맵 객체 배치"))
class ACTION_ROGUELIKE_API UARMapPlacementComponent : public USceneComponent
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배치", meta=(DisplayName="고유 배치 식별자")) FName PlacementId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배치", meta=(DisplayName="생성할 객체")) TSoftClassPtr<AActor> ActorClass;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배치", meta=(DisplayName="객체 수명 역할")) EARMapActorRole Role = EARMapActorRole::Environment;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배치", meta=(DisplayName="상태 보존 사용", ToolTip="상태 보존 객체는 맵 객체 계약 인터페이스를 구현해야 합니다.")) bool bPersistentState = false;
};

UCLASS(ClassGroup=(Map), meta=(BlueprintSpawnableComponent, DisplayName="맵 원래 문맥"))
class ACTION_ROGUELIKE_API UARMapActorContextComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UPROPERTY(BlueprintReadOnly, Category="맵") FARMapContext Context;
	UPROPERTY(BlueprintReadOnly, Category="맵") FName LogicalId;
	UPROPERTY(BlueprintReadOnly, Category="맵") TWeakObjectPtr<UARMapEncounterComponent> Encounter;
	virtual void BeginPlay() override;
};
