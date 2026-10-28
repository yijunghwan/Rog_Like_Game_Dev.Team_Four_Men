#pragma once
#include "CoreMinimal.h"
#include "Map/MapFacilityPresentation.h"
#include "ARMapTravelNPC.generated.h"

UCLASS(Blueprintable, meta=(DisplayName="맵 임시 층 이동 NPC"))
class ACTION_ROGUELIKE_API AARMapTravelNPC : public AMapFacilityNPC
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="층 이동", meta=(DisplayName="다음 계층 이동", ToolTip="끄면 보스 클리어 후 중간 점검방으로 이동합니다.")) bool bNextFloor = false;
	virtual FText GetInteractionPrompt_Implementation(AARPlayerCharacter* Interactor) const override;
	virtual FARRequestStatus Interact_Implementation(AARPlayerCharacter* Interactor) override;
};
