#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Map/ARMapActorContract.h"
#include "ARMapVisualWorkbench.generated.h"

class UARMapRoomDefinition;
class UARMapPlacementComponent;
class UPaperSprite;
class UPaperTileMap;
class UStaticMesh;
class UBlueprint;

/** Editor-only room authoring actor. Generated actors are transient and never enter gameplay. */
UCLASS(meta=(DisplayName="맵 방 시각 제작 도구"))
class ACTION_ROGUELIKEEDITOR_API AARMapVisualWorkbench : public AActor
{
	GENERATED_BODY()
public:
	AARMapVisualWorkbench();
	virtual bool IsEditorOnly() const override { return true; }
	virtual void Destroyed() override;

	UPROPERTY(EditAnywhere, Category="1. 방 선택", meta=(DisplayName="편집할 방 DA")) TObjectPtr<UARMapRoomDefinition> RoomDefinition;
	UPROPERTY(EditAnywhere, Category="1. 방 선택", meta=(DisplayName="미리볼 문 방향", ClampMin="0", ClampMax="15", ToolTip="상=1, 하=2, 좌=4, 우=8. 실제 문은 지도 연결에 따라 달라집니다.")) int32 DoorMask = 15;
	UPROPERTY(VisibleAnywhere, Transient, Category="1. 방 선택", meta=(DisplayName="현재 상태")) FText Status;
	UPROPERTY(EditAnywhere, Category="2. 소환점 추가", meta=(DisplayName="새 소환점 ID")) FName NewMarkerId = TEXT("Enemy_New");
	UPROPERTY(EditAnywhere, Category="2. 소환점 추가", meta=(DisplayName="새 소환 규칙 ID")) FName NewRuleId = TEXT("BasicEnemies");
	UPROPERTY(EditAnywhere, Category="3. 객체 배치 추가", meta=(DisplayName="새 배치 ID")) FName NewPlacementId = TEXT("Object_New");
	UPROPERTY(EditAnywhere, Category="3. 객체 배치 추가", meta=(DisplayName="배치할 객체 클래스")) TSoftClassPtr<AActor> NewPlacementClass;
	UPROPERTY(EditAnywhere, Category="3. 객체 배치 추가", meta=(DisplayName="객체 역할")) EARMapActorRole NewPlacementRole = EARMapActorRole::Environment;
	UPROPERTY(EditAnywhere, Category="3. 객체 배치 추가", meta=(DisplayName="상태 보존 사용")) bool bNewPlacementPersistent = false;
	UPROPERTY(EditAnywhere, Category="4. 템플릿 장식", meta=(DisplayName="추가할 정적 메시")) TObjectPtr<UStaticMesh> DecorationMesh;
	UPROPERTY(EditAnywhere, Category="4. 템플릿 장식", meta=(DisplayName="추가할 도트 스프라이트")) TObjectPtr<UPaperSprite> DecorationSprite;
	UPROPERTY(EditAnywhere, Category="4. 방 타일 편집", meta=(DisplayName="새 타일맵 이름")) FName NewTileName = TEXT("TM_Room_VisualExample");
	UPROPERTY(EditAnywhere, Category="미리보기 선택", meta=(DisplayName="선택할 ID")) FName SelectId;
	UPROPERTY(EditAnywhere, Category="미리보기 선택", meta=(DisplayName="객체 배치 선택", ToolTip="끄면 소환점 ID를 선택합니다.")) bool bSelectPlacement = false;

	UFUNCTION(BlueprintCallable, CallInEditor, Category="1. 방 선택", meta=(DisplayName="방과 배치 미리보기 열기")) void BuildPreview();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="1. 방 선택", meta=(DisplayName="미리보기 닫기")) void ClearPreview();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="1. 방 선택", meta=(DisplayName="방 템플릿 BP 열기")) void OpenRoomBlueprint();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="1. 방 선택", meta=(DisplayName="배치 BP 열기")) void OpenLayoutBlueprint();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="2. 소환점 추가", meta=(DisplayName="소환점 추가")) void AddSpawnPoint();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="3. 객체 배치 추가", meta=(DisplayName="객체 배치 추가")) void AddPlacement();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="4. 템플릿 장식", meta=(DisplayName="정적 메시 장식 추가")) void AddMeshDecoration();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="4. 템플릿 장식", meta=(DisplayName="스프라이트 장식 추가")) void AddSpriteDecoration();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="4. 방 타일 편집", meta=(DisplayName="방 타일맵 사본 만들고 연결")) void CreateTileTemplate();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="4. 방 타일 편집", meta=(DisplayName="연결된 방 타일맵 열기")) void OpenTileTemplate();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="5. 저장", meta=(DisplayName="배치 BP에 반영하고 저장")) void SaveLayout();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="5. 저장", meta=(DisplayName="방 템플릿 BP에 반영하고 저장")) void SaveTemplate();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="미리보기 선택", meta=(DisplayName="ID에 해당하는 표시점 선택")) void SelectHandle();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="미리보기 선택", meta=(DisplayName="ID에 해당하는 항목 삭제",ToolTip="선택할 ID의 소환점이나 객체 배치를 제거합니다. 이 BP에서 만든 객체는 삭제하고 상속된 객체는 이 BP에서만 제외합니다. 배치 BP에 반영하고 저장으로 확정합니다.")) void DeleteSelectedId();
	UFUNCTION(BlueprintCallable, CallInEditor, Category="미리보기 선택", meta=(DisplayName="ID에 해당하는 객체 배치 복원",ToolTip="선택할 ID에 입력한 제외 객체를 원래 위치에 복원합니다. 배치 BP에 반영하고 저장으로 확정합니다.")) void RestorePlacement();
	UFUNCTION(BlueprintPure, Category="맵|제작 도구") AActor* GetPreviewRoom() const { return PreviewRoom; }
	UFUNCTION(BlueprintPure, Category="맵|제작 도구") AActor* GetPreviewLayout() const { return PreviewLayout; }
	UFUNCTION(BlueprintPure, Category="맵|제작 도구") AActor* GetSpawnHandle(FName Id) const;
	UFUNCTION(BlueprintPure, Category="맵|제작 도구") AActor* GetPlacementHandle(FName Id) const;

private:
	UPROPERTY(VisibleInstanceOnly, Transient, Category="미리보기", meta=(AllowPrivateAccess="true", DisplayName="미리보기 방")) TObjectPtr<AActor> PreviewRoom;
	UPROPERTY(VisibleInstanceOnly, Transient, Category="미리보기", meta=(AllowPrivateAccess="true", DisplayName="미리보기 배치 BP")) TObjectPtr<AActor> PreviewLayout;
	UPROPERTY(VisibleInstanceOnly, Transient, Category="미리보기", meta=(AllowPrivateAccess="true", DisplayName="소환점 표시 목록")) TMap<FName,TObjectPtr<AActor>> SpawnHandles;
	UPROPERTY(VisibleInstanceOnly, Transient, Category="미리보기", meta=(AllowPrivateAccess="true", DisplayName="객체 배치 표시 목록")) TMap<FName,TObjectPtr<AActor>> PlacementHandles;
	UPROPERTY(Transient) TArray<TObjectPtr<AActor>> VisualActors;
	UPROPERTY(Transient) TArray<TObjectPtr<UActorComponent>> PendingDecorations;
	UPROPERTY(Transient) TSet<FName> PendingPlacementNodeRemovals;
	AActor* SpawnHandle(FName Id,const FTransform& Transform,const TCHAR* Kind);
	void SpawnVisual(UClass* Class,AActor* Handle);
	UARMapPlacementComponent* FindPlacement(FName Id) const;
	AActor* ShowPlacement(const UARMapPlacementComponent& Placement);
	void RemoveOwnedPlacement(UARMapPlacementComponent& Placement);
	bool CheckEditor();
	bool SaveLayoutBlueprint();
	void SelectComponent(UActorComponent* Component);
	void Report(const FString& Message);
};
