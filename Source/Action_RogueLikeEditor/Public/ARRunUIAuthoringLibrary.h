#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Acquisition/ARRunWeaponPreviewDefinition.h"
#include "ARRunUIAuthoringLibrary.generated.h"
class UWidget;
class UUserWidget;
class AARPlayerCharacter;
class UARLoadoutItemInstance;
class UARItemDefinition;
class UTexture2D;
class ULevelEditorPlaySettings;
class UPaperSpriteComponent;
class UPaperFlipbookComponent;
class UARMapRoomHostComponent;
UCLASS()
class ACTION_ROGUELIKEEDITOR_API UARRunUIAuthoringLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
 UFUNCTION(BlueprintCallable, Category="런 UI 제작") static bool PatchShieldHUD();
 UFUNCTION(BlueprintCallable, Category="런 UI 제작", meta=(DisplayName="Designer 지정 요소만 수정")) static bool PatchDesignerView(const FString& AssetPath,const FString& Specification);
 UFUNCTION(BlueprintPure, Category="런 UI 검사",meta=(DisplayName="중첩 위젯 포함 자식 조회")) static TArray<UWidget*> VisualChildren(UWidget* Widget);
 UFUNCTION(BlueprintCallable, Category="런 UI 제작", meta=(DisplayName="Designer 위젯 제작 명세 저장",ToolTip="에디터 제작 전용입니다. 기본값으로 기존 에셋은 보존합니다.")) static bool BuildDesignerView(const FString& AssetPath,const FString& ParentClassPath,const FString& Specification,bool bReplaceExisting=false);
	UFUNCTION(BlueprintCallable, Category="런 UI 제작", meta=(DisplayName="기본 런 UI 에셋 생성", ToolTip="없는 WBP만 생성합니다. 기존 Designer 편집을 덮어쓰지 않습니다.")) static bool BuildWidgetAssets();
	UFUNCTION(BlueprintPure, Category="런 UI 검사", meta=(DisplayName="이름으로 화면 요소 조회")) static UWidget* FindNamedWidget(UPARAM(DisplayName="화면") UUserWidget* Screen,UPARAM(DisplayName="요소 이름") FName Name);
	UFUNCTION(BlueprintCallable, Category="런 UI 검사", meta=(DisplayName="화면 요소 마우스 클릭")) static bool ClickWidget(UPARAM(DisplayName="화면 요소") UWidget* Widget,UPARAM(DisplayName="마우스 버튼") FName MouseButton=TEXT("LeftMouseButton"));
	UFUNCTION(BlueprintCallable, Category="런 UI 검사", meta=(DisplayName="임시 검사 유물 지급", ToolTip="저장하지 않는 PIE 검사 정의를 만들고 실제 획득 경로로 지급합니다."))
	static UARLoadoutItemInstance* GiveProbeRelic(UPARAM(DisplayName="플레이어") AARPlayerCharacter* Player,UPARAM(DisplayName="검사 번호") int32 Id,UPARAM(DisplayName="액티브 유물") bool bActive,UPARAM(DisplayName="아이콘") UTexture2D* Icon);
	/** 0.10.0.7 1-C: 임시 검사 유물(저장되지 않은 정의)에만 버릴 때 골드 · 버릴 수 없음을 넣는다. 저장 에셋이면 false. */
	UFUNCTION(BlueprintCallable, Category="런 UI 검사", meta=(DisplayName="임시 검사 유물 규칙 설정"))
	static bool SetProbeRelicRules(UPARAM(DisplayName="검사 유물") UARLoadoutItemInstance* Item,UPARAM(DisplayName="버릴 때 골드") int32 DiscardGold,UPARAM(DisplayName="버릴 수 없음") bool bCannotDiscard);
	UFUNCTION(BlueprintCallable, Category="런 UI 제작", meta=(DisplayName="승인 시안 레이아웃 적용", ToolTip="기본 WBP 두 개의 Designer 틀을 승인 시안으로 재구성합니다. 먼저 백업합니다.")) static bool ApplyApprovedLayouts();
	UFUNCTION(BlueprintPure, Category="런 UI 검사", meta=(DisplayName="화면 요소 실제 영역")) static FVector4 GetWidgetRect(UWidget* Widget);
	UFUNCTION(BlueprintPure, Category="런 UI 검사", meta=(DisplayName="화면 요소가 실제 창에 표시 중인지 확인")) static bool IsWidgetPresented(UWidget* Widget);
	UFUNCTION(BlueprintPure, Category="런 UI 검사", meta=(DisplayName="현재 보상 버튼 조회")) static UWidget* FindRewardButton(UUserWidget* Screen,int32 Index,bool bReroll);
	UFUNCTION(BlueprintCallable, Category="런 UI 검사", meta=(DisplayName="화면 요소 안으로 포인터 이동")) static bool MovePointer(UWidget* Widget,FVector2D LocalPosition);
	UFUNCTION(BlueprintCallable, Category="런 UI 검사", meta=(DisplayName="화면 요소 안에서 마우스 끌기",ToolTip="검사용. 왼쪽 버튼을 누른 채 From→To(요소 안 좌표)로 Steps번 나눠 움직인 뒤 뗍니다.")) static bool DragWidget(UWidget* Widget,FVector2D FromLocal,FVector2D ToLocal,int32 Steps=6);
	UFUNCTION(BlueprintCallable, Category="런 UI 검사", meta=(DisplayName="화면 요소 위에서 마우스 휠",ToolTip="검사용. 요소 안 좌표에 포인터를 두고 휠을 Delta만큼 굴립니다.")) static bool WheelWidget(UWidget* Widget,FVector2D LocalPosition,float Delta);
	UFUNCTION(BlueprintCallable,Category="런 UI 검사",meta=(DisplayName="자동 촬영용 커서 표시 준비")) static bool PrepareCursorCapture();
	UFUNCTION(BlueprintPure,Category="런 UI 검사",meta=(DisplayName="실제 소프트웨어 커서 그리기 영역")) static FVector4 GetPixelCursorPaintRect(AARPlayerCharacter* Player);
	UFUNCTION(BlueprintPure,Category="런 UI 검사",meta=(DisplayName="실제 포인터 화면 좌표")) static FVector2D GetPointerScreenPosition();
	UFUNCTION(BlueprintCallable, Category="런 UI 제작", meta=(DisplayName="HUD 카메라 앵커 이행")) static bool ApplyCameraAnchors();
	UFUNCTION(BlueprintCallable, Category="런 UI 검사", meta=(DisplayName="지정 크기 게임 창에서 검사 시작")) static bool RequestPlayWindow(int32 Width,int32 Height);
	UFUNCTION(BlueprintPure, Category="런 UI 검사", meta=(DisplayName="실제 카메라 화면 영역")) static FVector4 GetCameraRect(UUserWidget* Widget);
	UFUNCTION(BlueprintPure, Category="런 UI 검사", meta=(DisplayName="게임 캡처 창 원점")) static FVector2D GetCaptureOrigin(UUserWidget* Widget);
	UFUNCTION(BlueprintCallable, Category="런 UI 검사", meta=(DisplayName="검사용 게임 화면 크기 변경")) static bool ResizePlayView(UUserWidget* Widget,int32 Width,int32 Height);
	UFUNCTION(BlueprintCallable, Category="런 UI 제작", meta=(DisplayName="가독성 배치 이행")) static bool ApplyReadabilityLayouts();
	UFUNCTION(BlueprintCallable, Category="런 UI 제작", meta=(DisplayName="승인된 좌측 HUD 배치 적용", ToolTip="백업 후 HUD Designer 틀만 재구성합니다. 소지품·보상 화면과 전투 설정은 변경하지 않습니다.")) static bool ApplyLeftHUDLayout();
	UFUNCTION(BlueprintPure, Category="런 UI 검사") static FVector GetRoomEntrance(UARMapRoomHostComponent* Host,int32 Direction);
	UFUNCTION(BlueprintPure, Category="런 UI 검사", meta=(DisplayName="실제 장착 자세를 미리보기 값으로 읽기")) static FARRunWeaponPreviewPose SampleWeaponPreviewPose(AARPlayerCharacter* Player,UPaperSpriteComponent* Blade,UPaperFlipbookComponent* Body,bool bInFront);
	UFUNCTION(BlueprintPure, Category="런 UI 검사", meta=(DisplayName="아이템 전투 설정 비교용 기록")) static FString DefinitionGameplaySnapshot(UARItemDefinition* Definition);
private:
	UPROPERTY(Transient) TObjectPtr<ULevelEditorPlaySettings> TestPlaySettings;
};
