#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Map/ARMapActorContract.h"
#include "ARMapPersistentActor.generated.h"

/** Optional content base for simple environment/reward actors. Visuals and effects belong in child BPs. */
UCLASS(Blueprintable, meta=(DisplayName="맵 상태 보존 객체 기반"))
class ACTION_ROGUELIKE_API AARMapPersistentActor : public AActor, public IARMapActorContract
{
	GENERATED_BODY()
public:
	AARMapPersistentActor();
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Instanced, Category="보존 상태", meta=(DisplayName="객체 상태", ToolTip="자체 상태 클래스를 지정하고 숫자·이름 등의 값을 보관합니다. 액터·컴포넌트 참조는 넣지 않습니다.")) TObjectPtr<UARMapActorState> State;
	virtual bool CaptureMapActorState_Implementation(UObject* Outer,UARMapActorState*& Out) override;
	virtual bool RestoreMapActorState_Implementation(UARMapActorState* Saved) override;
	virtual void SetMapActorActive_Implementation(bool bActive) override;
	virtual void BeginMapCleanup_Implementation(FName Reason) override;
	virtual bool PrepareMapReward_Implementation(FName RewardKey,UDataAsset* Config,UARMapActorState* Saved) override;
	UPROPERTY(BlueprintReadOnly, Category="보상") FName MapRewardKey;
	UPROPERTY(BlueprintReadOnly, Category="보상") TObjectPtr<UDataAsset> MapRewardConfig;
};
