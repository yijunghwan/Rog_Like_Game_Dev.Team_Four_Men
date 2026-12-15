#pragma once
#include "CoreMinimal.h"
#include "Foundation/Interaction/ARItemPickupActors.h"
#include "Map/ARMapActorContract.h"
#include "ARPassiveSlotReward.generated.h"

class UPaperSprite;
class UPaperSpriteComponent;
class UWidgetComponent;
class UTexture2D;

/**
 * 0.11.0.1 C: 1~3층 보스 클리어 보상 '유물 칸 +3'. 방 DA의 추가 클리어 보상에 BP(BP_Reward_RelicSlot)를 넣는다.
 * F로 획득하면 최대 패시브 유물 수를 영구로 올리고, 소비 상태를 방 기록에 남겨 재방문 때 다시 나오지 않는다.
 */
UCLASS(Blueprintable, meta=(DisplayName="유물 칸 보상"))
class ACTION_ROGUELIKE_API AARPassiveSlotReward : public AARItemPickupBase, public IARMapActorContract
{
	GENERATED_BODY()
public:
	AARPassiveSlotReward();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual bool CanInteract_Implementation(AARPlayerCharacter* Player, FText& Reason) const override;
	virtual FARRequestStatus Interact_Implementation(AARPlayerCharacter* Player) override;
	virtual bool CaptureMapActorState_Implementation(UObject* StateOuter, UARMapActorState*& State) override;
	virtual bool RestoreMapActorState_Implementation(UARMapActorState* State) override;
	virtual void SetMapActorActive_Implementation(bool bActive) override;
	virtual void BeginMapCleanup_Implementation(FName Reason) override;
	virtual bool PrepareMapReward_Implementation(FName Key, UDataAsset* Config, UARMapActorState* State) override;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="유물 칸 보상", meta=(DisplayName="늘릴 유물 칸 수", ClampMin="1")) int32 SlotAmount = 3;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="유물 칸 보상", meta=(DisplayName="보상 그림 표시")) TObjectPtr<UPaperSpriteComponent> IconSprite;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="상호작용", meta=(DisplayName="F 안내 표시")) TObjectPtr<UWidgetComponent> Prompt;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="유물 칸 보상", meta=(DisplayName="보상 그림")) TObjectPtr<UPaperSprite> Sprite;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상호작용", meta=(DisplayName="F 안내 이미지")) TArray<TObjectPtr<UTexture2D>> PromptFrames;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="유물 칸 보상", meta=(DisplayName="그림 표시 위치(도트)")) FVector2D VisualOffsetPixels = FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상호작용", meta=(DisplayName="F 안내 높이(도트)")) float PromptHeightPixels = 28.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="유물 칸 보상", meta=(DisplayName="위아래 흔들림(도트)", ClampMin="0")) float BobPixels = 2.f;

	UFUNCTION(BlueprintPure, Category="유물 칸 보상", meta=(DisplayName="유물 칸 보상 획득 완료")) bool IsConsumed() const { return bConsumed; }
protected:
	UFUNCTION(BlueprintImplementableEvent, Category="유물 칸 보상", meta=(DisplayName="유물 칸 보상 획득")) void ReceiveClaimed(AARPlayerCharacter* Player);
private:
	void UpdatePresentation();
	void ApplyActive();
	bool Persist();
	bool bConsumed = false, bActive = true, bCleaning = false;
	float Elapsed = 0.f;
};
