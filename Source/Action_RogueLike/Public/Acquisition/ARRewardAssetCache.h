#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ARRewardAssetCache.generated.h"

class UARItemDefinition;
struct FStreamableHandle;
struct FARRewardChestSettings;

/** Pins the catalogue and card icons for this world, away from the F/UI call stack. */
UCLASS()
class ACTION_ROGUELIKE_API UARRewardAssetCache : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Deinitialize() override;
	void RequestCatalog();
	bool Prepare(const FARRewardChestSettings& Settings);
	UFUNCTION(BlueprintPure, Category="보상|준비", meta=(DisplayName="보상 이미지와 목록 준비 완료")) bool IsReady() const;
	bool HasCatalog() const { return bCatalogLoaded; }
	FString DebugState() const;
	const TArray<TObjectPtr<UARItemDefinition>>& GetDefinitions() const { return Definitions; }
private:
	void DefinitionsLoaded();
	void RequestIcons();
	void IconsLoaded();
	UPROPERTY(Transient) TArray<TObjectPtr<UARItemDefinition>> Definitions;
	TArray<FSoftObjectPath> DefinitionPaths;
	TSet<FSoftObjectPath> ExtraIcons,RequestedIcons;
	TArray<TSharedPtr<FStreamableHandle>> Handles;
	bool bCatalogRequested=false,bCatalogLoaded=false,bDefinitionsLoading=false,bIconsLoading=false,bIconsDirty=false,bStopping=false;
};
