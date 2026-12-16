#pragma once
#include "CoreMinimal.h"
#include "Map/MapFacilityPresentation.h"
#include "ARMapTravelNPC.generated.h"

class UARLoadoutComponent;

UCLASS(Blueprintable, meta=(DisplayName="맵 임시 층 이동 NPC"))
class ACTION_ROGUELIKE_API AARMapTravelNPC : public AMapFacilityNPC
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="층 이동", meta=(DisplayName="다음 계층 이동", ToolTip="끄면 보스 클리어 후 중간 점검방으로 이동합니다.")) bool bNextFloor = false;
	virtual FText GetInteractionPrompt_Implementation(AARPlayerCharacter* Interactor) const override;
	virtual FARRequestStatus Interact_Implementation(AARPlayerCharacter* Interactor) override;
	/** 1.0.1.1.2(Q15): 진화소(중간 점검방)의 다음 층 이동은 지금 무기가 진화 가능하면 막는다. 진화할 것이 없으면(최종 단계·무기 없음) 열림.
	 *  1.0.3.1: 이 방의 진화 정령에서 이미 진화했으면(정령은 1회만 진화) 다음 단계가 남아 있어도 열림 */
	static bool IsBlockedByEvolution(bool bInNextFloor,bool bInCheckpointRoom,const UARLoadoutComponent* Loadout,bool bEvolvedInRoom=false);
	static FText GetEvolutionBlockedMessage();
private:
	bool IsBlockedForPlayer(const AARPlayerCharacter* Interactor) const;
	bool HasEvolvedInThisRoom() const;
	mutable bool bEvolvedSeen = false;
};
