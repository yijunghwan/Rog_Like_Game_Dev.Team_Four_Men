#pragma once

#include "CoreMinimal.h"
#include "Foundation/Characters/ARBaseCharacter.h"
#include "ARBaseEnemy.generated.h"

class UAREnemyHealthBarComponent;

/** Minimal enemy base. AI and attack content belong in child Blueprint/C++ classes. */
UCLASS(Blueprintable)
class ACTION_ROGUELIKE_API AARBaseEnemy : public AARBaseCharacter
{
	GENERATED_BODY()

public:
	AARBaseEnemy();

	UFUNCTION(BlueprintPure, Category="적 체력바")
	UAREnemyHealthBarComponent* GetEnemyHealthBar() const { return EnemyHealthBar; }

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="적 체력바", meta=(DisplayName="적 체력바"))
	TObjectPtr<UAREnemyHealthBarComponent> EnemyHealthBar;

	/** 1.0.3.1: 같은 클래스(이 BP 그대로)가 월드에 동시에 이 수를 넘으면 가장 오래된 것부터 없앤다. 0 = 제한 없음.
	 *  예: 아서 꽂힌 검(BP_ArthurRainSword) 40 — 장시간 전투에서 끝없이 쌓여 프레임이 떨어지던 문제 */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="적|성능", meta=(DisplayName="같은 종류 최대 동시 수", ClampMin="0"))
	int32 MaxAliveOfSameClass = 0;

protected:
	virtual void BeginPlay() override;
};

