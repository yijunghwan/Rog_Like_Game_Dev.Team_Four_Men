#pragma once
#include "CoreMinimal.h"
#include "Acquisition/ARFacilityTypes.h"
#include "Acquisition/ARRunUIStyle.h"
#include "Components/ActorComponent.h"
#include "Engine/EngineBaseTypes.h"
#include "Foundation/UI/ARUITypes.h"
#include "Map/ARMapTypes.h"
#include "ARRunUIComponent.generated.h"
class AARPlayerCharacter;
class UARRunUIWidget;
class UARFacilityServiceComponent;
class UARRunHUDWidget;
class UARRunUIStyle;
class UARRewardSessionComponent;
class UARMapRuntimeComponent;
class UARMapRoomDefinition;
class UARMapFloorDefinition;
class UGameViewportClient;
class SWidget;
struct FARMapContext;
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FARRunUIRefresh);

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRunMapNode
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly) FIntPoint Coordinate=FIntPoint::ZeroValue;
	UPROPERTY(BlueprintReadOnly) bool bVisited=false;
	UPROPERTY(BlueprintReadOnly) bool bCurrent=false;
	UPROPERTY(BlueprintReadOnly) TObjectPtr<UARMapRoomDefinition> Definition;
};
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRunMapView
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly) TArray<FARRunMapNode> Nodes;
	UPROPERTY(BlueprintReadOnly) TArray<FARMapEdge> Edges;
};

/** One UIManager occupancy, with internal inventory/detail/confirmation navigation. */
UCLASS(ClassGroup=(Acquisition), meta=(BlueprintSpawnableComponent, DisplayName="런 UI 연결"))
class ACTION_ROGUELIKE_API UARRunUIComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UARRunUIComponent();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* Function) override;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면 연결", meta=(DisplayName="새 런 UI 사용", ToolTip="기존 테스트 플레이어와 시설 화면은 기본 경로를 유지합니다.")) bool bEnabled=false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면 연결", meta=(DisplayName="공통 스타일")) TObjectPtr<UARRunUIStyle> Style;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면 연결", meta=(DisplayName="기본 화면 클래스")) TSubclassOf<UARRunUIWidget> RootClass;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="화면 연결", meta=(DisplayName="기본 HUD 클래스")) TSubclassOf<UARRunHUDWidget> HUDClass;
	UFUNCTION(BlueprintCallable, Category="런 UI", meta=(DisplayName="상자 선택 화면 열기")) bool OpenReward(UPARAM(DisplayName="상자 선택") UARRewardSessionComponent* Chest,UPARAM(DisplayName="난수 시드") int32 Seed);
	UFUNCTION(BlueprintCallable, Category="런 UI", meta=(DisplayName="화면 강제 종료", ToolTip="보상/스킵을 지급하지 않고 화면만 닫습니다.")) void ForceClose();
	bool OpenFacility(UARFacilityServiceComponent* Service,EARFacilityType Kind);
	UFUNCTION(BlueprintPure, Category="런 UI", meta=(DisplayName="표시할 패시브 순서 조회")) TArray<FGuid> GetPassiveOrder();
	UFUNCTION(BlueprintCallable, Category="런 UI", meta=(DisplayName="패시브 표시 순서 변경")) bool ReorderPassive(UPARAM(DisplayName="옮길 유물") FGuid Source,UPARAM(DisplayName="대상 위치 유물") FGuid Target);
	UFUNCTION(BlueprintPure, Category="런 UI", meta=(DisplayName="활성 기본 화면")) UARRunUIWidget* GetRoot() const { return Root; }
	UPROPERTY(BlueprintAssignable, Category="런 UI", meta=(DisplayName="화면 새로고침 요청")) FARRunUIRefresh OnRefresh;
	AARPlayerCharacter* Player() const;
	UFUNCTION(BlueprintPure, Category="런 UI", meta=(DisplayName="새 런 HUD 사용 중")) static bool UsesRunHUD(UPARAM(DisplayName="플레이어") AActor* Actor);
	int32 GetFloorNumber() const;
	UFUNCTION(BlueprintPure, Category="런 UI", meta=(DisplayName="발견한 지도 표시 조회")) FARRunMapView GetMiniMap() const;
	/** Display only: graph displacement projected using the actual room entrances and camera. */
	FVector2D MiniMapScreenOffset(FIntPoint Delta) const;
	UFUNCTION(BlueprintPure,Category="런 UI|커서",meta=(DisplayName="현재 커서 표시 설정 조회")) FARRunCursorStyle GetPixelCursorStyle(UPARAM(DisplayName="화면 조작 커서") bool& bMenu) const;
	UFUNCTION(BlueprintPure,Category="런 UI|커서",meta=(DisplayName="맞춤 커서 연결 중")) bool IsPixelCursorInstalled() const { return PixelCursorSlate.IsValid(); }
	UFUNCTION(BlueprintPure,Category="런 UI|커서",meta=(DisplayName="커서 클릭 연출 진행률",ToolTip="연출 중0~1, 연출이 없으면-1입니다. 표시 전용이며 클릭이나 거래를 실행하지 않습니다.")) float GetPixelCursorClickProgress() const;
private:
 UPROPERTY(Transient) TArray<TObjectPtr<class UARRunCursorView>> DesignerCursors;
	TWeakObjectPtr<UGameViewportClient> CursorViewport;
	TSharedPtr<SWidget> PixelCursorSlate;
	TMap<int32,TSharedPtr<SWidget>> PreviousCursorWidgets;
	bool bPreviousSoftwareCursors=false,bLastCursorMenu=false;
	UPROPERTY(Transient) FARRunCursorStyle LastCursorStyle;
	void UpdatePixelCursor();
	void ReleasePixelCursor();
	UPROPERTY(Transient) TObjectPtr<UARRunUIWidget> Root;
	UPROPERTY(Transient) TObjectPtr<UARMapRuntimeComponent> Map;
	UPROPERTY(Transient) TArray<FGuid> PassiveOrder;
	UPROPERTY(Transient) TMap<FIntPoint,TObjectPtr<UARMapRoomDefinition>> VisitedRooms;
	FGuid DiscoveryFloor;
	TOptional<EMouseCaptureMode> LastGameCapture;
	TOptional<EMouseCaptureMode> RestoreCapture;
	bool bWasPaused=false;
	bool bOwnsPause=false;
	bool bOwnsScreen=false;
	float MapSearchDelay=0;
	UFUNCTION() void Opened(EARUIScreen Screen,UObject* Context);
	UFUNCTION() void Closed(EARUIScreen Screen);
	UFUNCTION() void Back(EARUIScreen Screen);
	UFUNCTION() void LoadoutChanged(int32 Revision);
	UFUNCTION() void StatChanged(AActor* Actor,EARStatType Stat,float Old,float New);
	UFUNCTION() void CapacityChanged(int32 Maximum);
	UFUNCTION() void RoomChanged(const FARMapContext& Context,UARMapRoomDefinition* Room);
	UFUNCTION() void FloorChanged(int32 Number,UARMapFloorDefinition* Floor);
	void FindMap();
};
