#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GameplayTagContainer.h"
#include "Foundation/Items/ARItemTypes.h"
#include "ARItemDefinition.generated.h"

class UARItemInstance;
class UTexture2D;
class UARRunWeaponPreviewDefinition;

/** The one authorable data-asset type for weapons, relics, and consumables. */
UCLASS(BlueprintType)
class ACTION_ROGUELIKE_API UARItemDefinition : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	virtual FPrimaryAssetId GetPrimaryAssetId() const override;

#if WITH_EDITOR
	/** Advisory only: warnings do not change acquisition, saving or skill execution. */
	virtual EDataValidationResult IsDataValid(FDataValidationContext& Context) const override;
#endif

	/** Only call after confirming this is a weapon or relic; consumables have no loadout kind. */
	EARLoadoutItemKind GetItemKind() const;

	UFUNCTION(BlueprintPure, Category="AR|Item")
	bool IsConsumable() const;

	UFUNCTION(BlueprintPure, Category="AR|Item")
	bool HasAdditionalTag(const FString& Tag) const;

	/** The lookup key is (ItemTypeTag, ItemId); 0 is reserved for unassigned content. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Identity", meta=(Categories="Item.Type")) FGameplayTag ItemTypeTag;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Identity", meta=(ClampMin="1")) int32 ItemId = 0;
	/** Free-form family labels. A label may be shared by many item definitions. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Identity") TArray<FString> AdditionalTags;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Display") FText DisplayName;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Display") FText ShortDescription;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Display", meta=(MultiLine="true")) FText DetailedDescription;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Display") TSoftObjectPtr<UTexture2D> Icon;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="인벤토리 무기 미리보기 텍스처", ToolTip="아이콘 대신 실제 검 전체 텍스처를 지정합니다. 전투 외형에는 영향을 주지 않습니다.")) TSoftObjectPtr<UTexture2D> InventoryPreviewTexture;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="인벤토리 장착 자세 자료",ToolTip="실제 대기 장착에서 읽은8방향 표시 자료입니다. 전투에는 영향을 주지 않습니다.")) TSoftObjectPtr<UARRunWeaponPreviewDefinition> InventoryPreviewPose;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Stats") TArray<FARStatModifierSpec> DefaultStatModifiers;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Skills") TArray<FARSkillDefinition> SkillDefinitions;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Runtime") TSubclassOf<UARItemInstance> RuntimeBehaviorClass;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="UI") TArray<FARUIStateDisplayDefinition> UIStateDisplayDefinitions;
	/** Presentation only; does not unregister skills or change legacy HUD behavior. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="런 HUD에서 숨길 스킬")) TSet<FName> RunHUDHiddenSkills;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="런 HUD", meta=(DisplayName="전용 자원 옆에 표시할 스킬")) TSet<FName> RunHUDResourceSkills;

	/** Used only by weapons; other types must leave these fields empty/default. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Evolution") FName EvolutionGroupId = NAME_None;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Evolution", meta=(ClampMin="1")) int32 EvolutionStage = 1;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Evolution") TArray<TSoftObjectPtr<UARItemDefinition>> NextEvolutionCandidates;
};
