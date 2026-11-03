#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ARMapLayoutActor.generated.h"

/** Stable identity root. A spawn point must never become the actor's transform root. */
UCLASS(Blueprintable, meta=(DisplayName="맵 내부 배치 BP 기반"))
class ACTION_ROGUELIKE_API AARMapLayoutActor : public AActor
{
	GENERATED_BODY()
public:
	AARMapLayoutActor();
	virtual void OnConstruction(const FTransform& Transform) override;
	/** Per-layout overrides: inherited component templates and parent BPs stay intact. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배치 제외", meta=(DisplayName="제외한 소환점 ID",ToolTip="이 배치 BP에서만 제외할 소환점입니다. 상속된 원본은 보존됩니다. 복원하려면 목록에서 ID를 지우고 미리보기를 다시 엽니다."))
	TArray<FName> ExcludedSpawnPointIds;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배치 제외", meta=(DisplayName="제외한 객체 배치 ID",ToolTip="이 배치 BP에서만 제외할 객체입니다. 부모 BP를 변경하지 않습니다."))
	TArray<FName> ExcludedPlacementIds;
	void ApplyPlacementExclusions();
};
