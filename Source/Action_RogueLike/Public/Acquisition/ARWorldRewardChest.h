#pragma once
#include "CoreMinimal.h"
#include "Foundation/Interaction/ARItemPickupActors.h"
#include "Map/ARMapActorContract.h"
#include "Acquisition/ARAcquisitionTypes.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "ARWorldRewardChest.generated.h"

class UARRewardSessionComponent;
class UPaperSprite;
class UPaperSpriteComponent;
class UPaperFlipbook;
class UPaperFlipbookComponent;
class UWidgetComponent;
class UTexture2D;
class UMaterialInterface;
class AARRewardChest;
enum class EARUIScreen : uint8;

/** Value/asset-only state. The selector owns one of these, never a saved world actor. */
UCLASS()
class ACTION_ROGUELIKE_API UARRewardChestState : public UARMapActorState
{
	GENERATED_BODY()
public:
	UPROPERTY() FARRewardSession Session;
	UPROPERTY() FARRewardChestSettings Settings;
	UPROPERTY() int32 Seed=0;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARChestCandidate
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="상자 추첨 설정")) FARWeightedChoice Selection;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="생성할 실제 상자 BP", EditCondition="!bNoChest")) TSoftClassPtr<AARRewardChest> ChestClass;
	/** 0.11.0.1: 이 후보가 뽑히면 상자를 만들지 않는다(빈 결과도 저장해 재방문 때 다시 굴리지 않음). 상자 BP는 비워 둔다 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="상자 없음")) bool bNoChest=false;
};

UCLASS()
class ACTION_ROGUELIKE_API UARChestSelectorState : public UARMapActorState
{
	GENERATED_BODY()
public:
	UPROPERTY() TSoftClassPtr<AARRewardChest> SelectedClass;
	/** 0.11.0.1: '상자 없음'이 뽑혔다(SelectedClass는 비어 있음) */
	UPROPERTY() bool bNoChest=false;
	UPROPERTY() double SelectionLuck=0;
	UPROPERTY() int32 Seed=0;
	UPROPERTY(Instanced) TObjectPtr<UARRewardChestState> ChestState;
};

/** Standalone placement or one managed child of a selector. Payment stays in RewardSession/Acquisition. */
UCLASS(Blueprintable, meta=(DisplayName="월드 보상 상자"))
class ACTION_ROGUELIKE_API AARRewardChest : public AARItemPickupBase, public IARMapActorContract
{
	GENERATED_BODY()
public:
	AARRewardChest();
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual bool CanInteract_Implementation(AARPlayerCharacter* Player,FText& Reason) const override;
	virtual FARRequestStatus Interact_Implementation(AARPlayerCharacter* Player) override;
	virtual bool CaptureMapActorState_Implementation(UObject* StateOuter,UARMapActorState*& State) override;
	virtual bool RestoreMapActorState_Implementation(UARMapActorState* State) override;
	virtual void SetMapActorActive_Implementation(bool bActive) override;
	virtual void BeginMapCleanup_Implementation(FName Reason) override;
	virtual bool PrepareMapReward_Implementation(FName Key,UDataAsset* Config,UARMapActorState* State) override;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="상자 보상", meta=(DisplayName="상자 보상 선택")) TObjectPtr<UARRewardSessionComponent> RewardSession;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="상자 이미지")) TObjectPtr<UPaperSpriteComponent> ChestSprite;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="개봉 애니메이션 표시")) TObjectPtr<UPaperFlipbookComponent> OpeningSprite;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="상호작용", meta=(DisplayName="F 안내 표시")) TObjectPtr<UWidgetComponent> Prompt;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="닫힌 상자")) TObjectPtr<UPaperSprite> ClosedSprite;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="열린 상자")) TObjectPtr<UPaperSprite> OpenedSprite;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="개봉 애니메이션")) TObjectPtr<UPaperFlipbook> OpeningAnimation;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="등장 상자 애니메이션")) TObjectPtr<UPaperFlipbook> AppearanceBodyAnimation;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="공용 등장 효과")) TObjectPtr<UPaperFlipbook> AppearanceEffectAnimation;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="개봉 연출 시간(초)",ClampMin="0.1",ClampMax="1")) float OpeningSeconds=.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="표시 재질")) TObjectPtr<UMaterialInterface> VisualMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상호작용", meta=(DisplayName="F 안내 이미지")) TArray<TObjectPtr<UTexture2D>> PromptFrames;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="상자 표시 위치(도트)")) FVector2D VisualOffsetPixels=FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상호작용", meta=(DisplayName="F 안내 높이(도트)")) float PromptHeightPixels=28;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 외형", meta=(DisplayName="완료 후 사라지는 시간(초)",ClampMin="0.05",ClampMax="5")) float CompletionSeconds=.45f;
	UFUNCTION(BlueprintPure, Category="상자 보상", meta=(DisplayName="상자 보상 지급 완료")) bool IsConsumed() const;
	UFUNCTION(BlueprintPure, Category="상호작용", meta=(DisplayName="상자 F 안내 표시 중")) bool IsPromptVisible() const;
	UFUNCTION(BlueprintPure, Category="상호작용", meta=(DisplayName="상자 개봉 연출 중")) bool IsOpening() const { return bOpening; }
	UFUNCTION(BlueprintPure, Category="상호작용", meta=(DisplayName="상자 보상 준비 완료")) bool IsRewardReady() const { return bAssetsReady; }
	/** Internal creation seed is a value, not an RNG advance caused by looking at the chest. */
	void AssignSeed(int32 Value) { RewardSeed=Value; bSeedAssigned=true; }
protected:
	UFUNCTION(BlueprintImplementableEvent, Category="상자 연출", meta=(DisplayName="상자 첫 개봉")) void ReceiveFirstOpened();
	UFUNCTION(BlueprintImplementableEvent, Category="상자 연출", meta=(DisplayName="상자 보상 처리 완료")) void ReceiveConsumed();
private:
	UFUNCTION() void SessionChanged();
	UFUNCTION() void OpeningScreenRequested(EARUIScreen Screen,UObject* Context);
	UFUNCTION() void OpeningPlayerDied(AActor* Target,const FARCombatDamageResult& Damage);
	bool CanOpenFor(AARPlayerCharacter* Player,FText& Reason) const;
	void RefreshRewardAssets();
	void CancelOpening();
	void FinishOpening();
	float OpeningDuration() const { return FMath::IsFinite(OpeningSeconds)?FMath::Clamp(OpeningSeconds,.1f,1.f):.5f; }
	void UpdatePresentation();
	bool UpdateAppearance(UPaperFlipbookComponent* Component,const FVector& At,const FQuat& Facing) const;
	void CloseOwnedScreen();
	bool PersistState();
	int32 RewardSeed=0;
	UPROPERTY(Transient) TWeakObjectPtr<AARPlayerCharacter> OpeningPlayer;
	UPROPERTY(VisibleAnywhere, Category="상자 외형", meta=(DisplayName="등장 상자 표시")) TObjectPtr<UPaperFlipbookComponent> AppearanceBodySprite;
	UPROPERTY(VisibleAnywhere, Category="상자 외형", meta=(DisplayName="공용 등장 효과 표시")) TObjectPtr<UPaperFlipbookComponent> AppearanceEffectSprite;
	bool bSeedAssigned=false,bActive=true,bCleaning=false,bRestoring=false,bOpened=false,bOpening=false,bAssetsReady=false,bFinishing=false,bRecorded=false;
	float OpeningElapsed=0,CompletionElapsed=0,RecordRetry=0;
	float AppearanceElapsed=0;
	bool bRestoredForAppearance=false;
};

/** Registered map reward anchor. Its selected child is owned/cleaned/captured only here. */
UCLASS(Blueprintable, meta=(DisplayName="보상 상자 종류 선택"))
class ACTION_ROGUELIKE_API AARChestSelector : public AActor, public IARMapActorContract
{
	GENERATED_BODY()
public:
	AARChestSelector();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual bool CaptureMapActorState_Implementation(UObject* StateOuter,UARMapActorState*& State) override;
	virtual bool RestoreMapActorState_Implementation(UARMapActorState* State) override;
	virtual void SetMapActorActive_Implementation(bool bActive) override;
	virtual void BeginMapCleanup_Implementation(FName Reason) override;
	virtual bool PrepareMapReward_Implementation(FName Key,UDataAsset* Config,UARMapActorState* State) override;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 종류", meta=(DisplayName="상자 후보 목록")) TArray<FARChestCandidate> Candidates;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 종류", meta=(DisplayName="행운 1당 가중치 증가량", ToolTip="행운으로 확률 증가 후보의 기본 가중치에 행운 × 이 값을 더합니다(0.10.0.7). 예: 70·30·10, 실버·골드 체크, 행운 1 → 70·31·11.",ClampMin="0")) double LuckPercentPerPoint=1;
	UFUNCTION(BlueprintPure, Category="상자 종류", meta=(DisplayName="선택된 실제 상자")) AARRewardChest* GetChest() const;
	UFUNCTION(BlueprintPure, Category="상자 종류", meta=(DisplayName="생성 때 확정된 행운")) double GetSelectionLuck() const { return SelectionLuck; }
	UFUNCTION(BlueprintPure, Category="상자 종류", meta=(DisplayName="상자 없음이 뽑힘")) bool IsNoChestSelected() const { return bSelected && bNoChestSelected; }
	bool ChildStateChanged();
private:
	UPROPERTY(Transient) TObjectPtr<AARRewardChest> Chest;
	UPROPERTY(Transient) TObjectPtr<UARRewardChestState> LastChestState;
	UPROPERTY(Transient) TSoftClassPtr<AARRewardChest> SelectedClass;
	double SelectionLuck=0;
	int32 Seed=0;
	bool bSelected=false,bActive=true,bCleaning=false,bRestoring=false,bNoChestSelected=false;
	bool SelectAndSpawn();
	void MarkNoChest();
	bool SpawnSelected(UARRewardChestState* Saved);
	void DestroyChild();
};
