#include "Acquisition/ARRewardAssetCache.h"
#include "Acquisition/ARAcquisitionTypes.h"
#include "Foundation/Items/ARItemDefinition.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"

bool UARRewardAssetCache::ShouldCreateSubsystem(UObject* Outer) const
{
	const auto* World=Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && World && World->IsGameWorld();
}
bool UARRewardAssetCache::IsReady() const
{ return !bStopping && !bDefinitionsLoading && !bIconsLoading && !bIconsDirty && (!bCatalogRequested || bCatalogLoaded); }
FString UARRewardAssetCache::DebugState() const
{
	int32 Pending=0; for (const auto& H:Handles) if (H && !H->HasLoadCompleted()) ++Pending;
	return FString::Printf(TEXT("World=%s Requested=%d Catalog=%d DefinitionsLoading=%d IconsLoading=%d IconsDirty=%d Stopping=%d Definitions=%d Paths=%d Handles=%d Pending=%d"),
		*GetWorld()->GetName(),bCatalogRequested,bCatalogLoaded,bDefinitionsLoading,bIconsLoading,bIconsDirty,bStopping,Definitions.Num(),DefinitionPaths.Num(),Handles.Num(),Pending);
}
bool UARRewardAssetCache::Prepare(const FARRewardChestSettings& Settings)
{
	if (bStopping) return false;
	bool NeedsCatalog=false;
	for (const auto& Group:Settings.Groups)
	{
		if (Group.Selection.Weight<=0) continue;
		NeedsCatalog|=Group.Kind==EARRewardKind::Relic;
		if (Group.Kind==EARRewardKind::Stat)
		{
			const auto AddIcon=[this](const FARRewardStatDefinition& Stat)
			{
				if (Stat.Icon.IsNull()) return;
				const auto Path=Stat.Icon.ToSoftObjectPath();
				if (!ExtraIcons.Contains(Path)) { ExtraIcons.Add(Path); bIconsDirty=true; }
			};
			AddIcon(Group.Stat); for (const auto& Stat:Group.StatPool) AddIcon(Stat);
		}
	}
	if (NeedsCatalog) RequestCatalog();
	if (!bDefinitionsLoading && !bIconsLoading && bIconsDirty) RequestIcons();
	return IsReady();
}
void UARRewardAssetCache::RequestCatalog()
{
	if (!bStopping && !bCatalogRequested)
	{
		bCatalogRequested=true; bDefinitionsLoading=true;
		auto& Manager=UAssetManager::Get(); TArray<FPrimaryAssetId> Ids;
		Manager.GetPrimaryAssetIdList(FPrimaryAssetType(TEXT("ARItem")),Ids);
		for (const auto& Id:Ids)
		{
			const auto Path=Manager.GetPrimaryAssetPath(Id);
			if (Path.IsValid()) DefinitionPaths.AddUnique(Path);
		}
		if (DefinitionPaths.IsEmpty()) DefinitionsLoaded();
		else
		{
			auto Handle=Manager.GetStreamableManager().RequestAsyncLoad(DefinitionPaths,FStreamableDelegate::CreateUObject(this,&ThisClass::DefinitionsLoaded));
			if (Handle) Handles.Add(MoveTemp(Handle));
			else { UE_LOG(LogTemp,Warning,TEXT("보상 목록 비동기 준비 요청에 실패했습니다.")); DefinitionsLoaded(); }
		}
	}
}
void UARRewardAssetCache::DefinitionsLoaded()
{
	if (bStopping) return;
	for (const auto& Path:DefinitionPaths)
		if (auto* Definition=Cast<UARItemDefinition>(Path.ResolveObject())) Definitions.AddUnique(Definition);
	bCatalogLoaded=true; bDefinitionsLoading=false; bIconsDirty=true;
	if (!bIconsLoading) RequestIcons();
}
void UARRewardAssetCache::RequestIcons()
{
	if (bStopping || bDefinitionsLoading || bIconsLoading) return;
	bIconsDirty=false; TArray<FSoftObjectPath> Paths;
	auto Add=[&](const FSoftObjectPath& Path)
	{
		if (Path.IsValid() && !RequestedIcons.Contains(Path)) { RequestedIcons.Add(Path); Paths.Add(Path); }
	};
	for (const auto& Definition:Definitions) if (Definition) Add(Definition->Icon.ToSoftObjectPath());
	for (const auto& Path:ExtraIcons) Add(Path);
	if (Paths.IsEmpty()) return;
	bIconsLoading=true;
	auto Handle=UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,FStreamableDelegate::CreateUObject(this,&ThisClass::IconsLoaded));
	if (Handle) Handles.Add(MoveTemp(Handle));
	else { UE_LOG(LogTemp,Warning,TEXT("보상 아이콘 비동기 준비 요청에 실패했습니다.")); IconsLoaded(); }
}
void UARRewardAssetCache::IconsLoaded()
{
	if (bStopping) return;
	bIconsLoading=false; if (bIconsDirty) RequestIcons();
}
void UARRewardAssetCache::Deinitialize()
{
	bStopping=true;
	for (auto& Handle:Handles) if (Handle) Handle->CancelHandle();
	Handles.Empty(); Definitions.Empty(); DefinitionPaths.Empty(); ExtraIcons.Empty(); RequestedIcons.Empty();
	Super::Deinitialize();
}
