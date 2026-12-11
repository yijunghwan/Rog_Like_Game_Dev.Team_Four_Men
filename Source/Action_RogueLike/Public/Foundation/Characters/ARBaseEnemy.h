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
};

