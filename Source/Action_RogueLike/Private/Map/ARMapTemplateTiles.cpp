#include "Map/ARMapTemplateTiles.h"
#include "Map/ARMapDefinition.h"
#include "PaperTileMap.h"
#include "PaperTileLayer.h"
#include "PaperTileMapComponent.h"
#include "GameFramework/Actor.h"

#if WITH_EDITOR
#include "Engine/Texture2D.h"
#include "PaperTileSet.h"
#include "TextureCompiler.h"

namespace
{
void FinishFacilityTileTextures(UARMapRoomDefinition* Definition)
{
	if (!Definition || (Definition->RoomKind != EARMapRoomKind::Shop &&
		Definition->RoomKind != EARMapRoomKind::Evolution && Definition->RoomKind != EARMapRoomKind::Shrine)) return;

	const UPaperTileMap* Map = Definition->TemplateTileMap.LoadSynchronous();
	if (!Map) return;

	TArray<UTexture*> PendingTextures;
	for (const UPaperTileLayer* Layer : Map->TileLayers)
	{
		if (!Layer) continue;
		for (int32 Y = 0; Y < Map->MapHeight; ++Y) for (int32 X = 0; X < Map->MapWidth; ++X)
		{
			const UPaperTileSet* TileSet = Layer->GetCell(X,Y).TileSet;
			UTexture2D* Texture = TileSet ? TileSet->GetTileSheetTexture() : nullptr;
			if (Texture && Texture->IsCompiling()) PendingTextures.AddUnique(Texture);
		}
	}
	// A Paper2D draw proxy can retain the sampler it saw on the placeholder resource.
	if (!PendingTextures.IsEmpty()) FTextureCompilingManager::Get().FinishCompilation(PendingTextures);
}
}
#endif

bool UARMapTemplateTiles::EnsureRoomTileSource(AActor* Room,UARMapRoomDefinition* Definition,FARMapFailure& Failure)
{
	auto* Component = IsValid(Room) ? Room->FindComponentByClass<UPaperTileMapComponent>() : nullptr;
	if (!Component) return true; // Other room types may not use Paper2D.
#if WITH_EDITOR
	FinishFacilityTileTextures(Definition);
#endif
	if (Component->TileMap && !Component->TileMap->TileLayers.IsEmpty()) return true;
	auto* Source = Definition ? Definition->TemplateTileMap.LoadSynchronous() : nullptr;
	if (!Source || Source->TileLayers.IsEmpty())
	{
		// Only the known Game/Maps room hierarchy uses this authored base map.
		const UClass* BaseClass = LoadClass<AActor>(nullptr,TEXT("/Game/Game/Maps/Rooms/BP_RoomBase_XY.BP_RoomBase_XY_C"));
		if (BaseClass && Room->IsA(BaseClass)) Source = LoadObject<UPaperTileMap>(nullptr,TEXT("/Game/Game/Maps/Rooms/NewPaperTileMap.NewPaperTileMap"));
	}
	if (!Source || Source->TileLayers.IsEmpty() || !Component->SetTileMap(Source))
	{
		Failure = FARMapFailure::Make(TEXT("MissingRoomTileSource"),TEXT("방의 원본 타일맵을 복구할 수 없습니다. 방 템플릿과 타일맵 설정을 확인하세요."),Definition ? Definition->VariantId : NAME_None);
		return false;
	}
	return true;
}

bool UARMapTemplateTiles::ApplyRoomTiles(AActor* Room,UARMapRoomDefinition* Definition,FARMapFailure& Failure)
{
	if (!Definition) { Failure = FARMapFailure::Make(TEXT("MissingRoomDefinition"),TEXT("방 설정이 없습니다.")); return false; }
	if (Definition->TemplateTileMap.IsNull()) return true;
	auto* Source = Definition->TemplateTileMap.LoadSynchronous();
	auto* Component = IsValid(Room) ? Room->FindComponentByClass<UPaperTileMapComponent>() : nullptr;
	auto* Target = Component ? Component->TileMap.Get() : nullptr;
	if (!Source || !Target) { Failure = FARMapFailure::Make(TEXT("MissingTemplateTileMap"),TEXT("방 타일맵이나 제작한 타일맵을 불러올 수 없습니다."),Definition->VariantId); return false; }
	if (Source->MapWidth != Target->MapWidth || Source->MapHeight != Target->MapHeight ||
		Source->TileWidth != Target->TileWidth || Source->TileHeight != Target->TileHeight ||
		!FMath::IsNearlyEqual(Source->GetPixelsPerUnrealUnit(),Target->GetPixelsPerUnrealUnit()) ||
		Source->TileLayers.Num() != Target->TileLayers.Num())
	{ Failure = FARMapFailure::Make(TEXT("TemplateSizeMismatch"),TEXT("제작한 타일맵의 방 크기·타일 단위·레이어 수가 원래 방과 다릅니다."),Definition->VariantId); return false; }
	Component->MakeTileMapEditable();
	if (!Component->OwnsTileMap()) { Failure = FARMapFailure::Make(TEXT("TemplateNotEditable"),TEXT("방 타일맵을 편집할 수 없습니다."),Definition->VariantId); return false; }
	for (int32 Layer=0; Layer<Source->TileLayers.Num(); ++Layer)
	{
		const auto* SourceLayer = Source->TileLayers[Layer].Get();
		if (!SourceLayer) { Failure = FARMapFailure::Make(TEXT("TemplateLayerMissing"),TEXT("제작한 타일맵의 레이어가 없습니다."),Definition->VariantId); return false; }
		for (int32 Y=0; Y<Source->MapHeight; ++Y) for (int32 X=0; X<Source->MapWidth; ++X)
		{
			// Preserve the doorway cells: their appearance depends on actual map connections.
			const bool DoorX = (X==0 || X==Source->MapWidth-1) && FMath::Abs(Y-Source->MapHeight/2)<=1;
			const bool DoorY = (Y==0 || Y==Source->MapHeight-1) && FMath::Abs(X-Source->MapWidth/2)<=1;
			if (!DoorX && !DoorY) Component->SetTile(X,Y,Layer,SourceLayer->GetCell(X,Y));
		}
	}
	Component->RebuildCollision();
	return true;
}
