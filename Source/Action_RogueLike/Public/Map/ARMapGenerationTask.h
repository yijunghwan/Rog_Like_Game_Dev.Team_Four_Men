#pragma once

#include "CoreMinimal.h"
#include "Map/ARMapLayoutGenerator.h"
#include "ARMapGenerationTask.generated.h"

DECLARE_DELEGATE_TwoParams(FARMapGenerationCompleted, FGuid, FARMapLayoutResult);

UCLASS()
class ACTION_ROGUELIKE_API UARMapGenerationTask : public UObject
{
	GENERATED_BODY()
public:
	void Start(FGuid TransitionId, FARMapGenerationInput Input, FARMapGenerationCompleted Completed);
	void Cancel();
	virtual void BeginDestroy() override;
private:
	TSharedPtr<std::atomic_bool, ESPMode::ThreadSafe> Token;
};
