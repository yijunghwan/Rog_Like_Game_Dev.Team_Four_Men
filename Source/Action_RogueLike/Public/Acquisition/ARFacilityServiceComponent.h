#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Acquisition/ARFacilityTypes.h"
#include "ARFacilityServiceComponent.generated.h"
class AARPlayerCharacter;
class UARDialogueComponent;
class UARMapRuntimeComponent;
class UARMapActorContextComponent;
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FARFacilityChanged);

/** NPC stock/use receipts only; authoritative money/items remain on the player. */
UCLASS(ClassGroup=(Acquisition),meta=(BlueprintSpawnableComponent,DisplayName="NPC 상품·서비스"))
class ACTION_ROGUELIKE_API UARFacilityServiceComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="NPC 서비스",meta=(DisplayName="서비스 설정")) FARFacilitySettings Settings;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="NPC 서비스",meta=(DisplayName="NPC 이름")) FText Speaker;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="NPC 서비스",meta=(DisplayName="화면 제목")) FText Title;
	UPROPERTY(EditAnywhere,BlueprintReadOnly,Category="NPC 서비스",meta=(DisplayName="초상화")) TSoftObjectPtr<UTexture2D> Portrait;
	UPROPERTY(BlueprintAssignable,Category="NPC 서비스",meta=(DisplayName="상품·이용·대사 변경")) FARFacilityChanged OnChanged;
	UFUNCTION(BlueprintPure,Category="NPC 서비스",meta=(DisplayName="현재 상품·이용 기록")) FARFacilityRecord GetRecord() const { return Record; }
	UFUNCTION(BlueprintPure,Category="NPC 서비스",meta=(DisplayName="현재 대사")) FText GetLine() const { return Line; }
	UFUNCTION(BlueprintPure,Category="NPC 서비스",meta=(DisplayName="첫인사 대사 묶음")) FText GetIntroLine() const { return IntroLine; }
	UFUNCTION(BlueprintPure,Category="NPC 서비스",meta=(DisplayName="최근 처리 결과")) FARAcquisitionResult GetLastResult() const { return Last; }
	UFUNCTION(BlueprintPure,Category="NPC 서비스",meta=(DisplayName="현재 리롤 비용")) int32 RerollPrice() const;
	UFUNCTION(BlueprintPure,Category="NPC 서비스",meta=(DisplayName="NPC 자료 준비 완료")) bool IsReady() const;
	UFUNCTION(BlueprintPure,Category="NPC 서비스|개발 확인",meta=(DisplayName="NPC 자료 준비 상태 확인")) FString ReadinessDetails() const;
	UFUNCTION(BlueprintCallable,Category="NPC 서비스",meta=(DisplayName="상품 구매 확정")) FARAcquisitionResult Buy(UPARAM(DisplayName="상품 식별자") FGuid OfferId,UPARAM(DisplayName="표시한 상품 버전") int32 Revision,UPARAM(DisplayName="제거할 패시브 식별자") FGuid PassiveTarget);
	UFUNCTION(BlueprintCallable,Category="NPC 서비스",meta=(DisplayName="미구매 상품 리롤")) FARAcquisitionResult Reroll(UPARAM(DisplayName="화면에 표시한 리롤 횟수") int32 ExpectedRerolls);
	UFUNCTION(BlueprintCallable,Category="NPC 서비스",meta=(DisplayName="무료 무기 진화 확정")) FARAcquisitionResult Evolve(UPARAM(DisplayName="선택한 다음 무기") UARItemDefinition* Candidate);
	UFUNCTION(BlueprintCallable,Category="NPC 서비스",meta=(DisplayName="성소 회복 확정")) FARAcquisitionResult Heal();
	UFUNCTION(BlueprintCallable,Category="NPC 서비스",meta=(DisplayName="성소 패시브 제거 확정")) FARAcquisitionResult RemovePassive(UPARAM(DisplayName="제거할 패시브 식별자") FGuid Target);
	UFUNCTION(BlueprintCallable,Category="NPC 서비스",meta=(DisplayName="성소 골드 선물 수령")) FARAcquisitionResult Gift();
	UFUNCTION(BlueprintPure,Category="NPC 서비스",meta=(DisplayName="성소 선물 조건 만족")) bool CanGift() const;
	UFUNCTION(BlueprintPure,Category="NPC 서비스",meta=(DisplayName="성소 회복이 필요한가")) bool NeedsHealing() const;
	/** First use of this shrine is free; later uses (heal/removal) cost Repeat + Step x (uses - 1), optionally capped. */
	int32 GetShrinePrice() const { return CalculateShrinePrice(Settings,FMath::Max(Record.ShrineUses,Record.bUsed?1:0)); }
	static int32 CalculateShrinePrice(const FARFacilitySettings& Value,int32 Uses);
	/** Shop group allocation only (no relic lookup): minimums, shared one-slot sets, then weights. */
	static bool AllocateOffers(const FARFacilitySettings& Settings,FRandomStream& Random,TArray<FARShopOffer>& Offers,FText& Error);
	int32 GetShrineGiftGold() const { return 75; }
	int32 GetShrineRevision() const { return Record.ShrineRevision; }
	/** Gold paid out by the last successful gamble (random gold) purchase; -1 otherwise. */
	int32 GetLastPayout() const { return LastPayout; }
	bool CanAffordShrineService() const;
	float GetExpectedHealthRecovery() const;
	UFUNCTION(BlueprintPure,Category="NPC 서비스",meta=(DisplayName="상품 구매 가능 조회")) bool CanBuy(UPARAM(DisplayName="상품 식별자") FGuid OfferId,UPARAM(DisplayName="구매 불가 사유") FText& Reason) const;
	bool Open(AARPlayerCharacter* Player,EARFacilityType Kind,FText& Error);
	/** 0.11.0.1 D: 진화 정령과 대화를 시작할 때 1회 체력·마나 가득. 회복했으면 true(이미 했으면 false). Open이 부른다. */
	bool TryEvolutionTalkHeal(AARPlayerCharacter* Player);
	void Close();
	UFUNCTION(BlueprintCallable,Category="NPC 서비스",meta=(DisplayName="변경한 서비스 자료 준비")) void PrepareAssets();
	EARFacilityType GetKind() const { return Kind; }
	AARPlayerCharacter* GetPlayer() const { return Player.Get(); }
	bool Capture(UObject* Outer,UARMapActorState*& State);
	bool Restore(UARMapActorState* State);
	void SetServiceActive(bool Value);
	virtual void BeginPlay() override;
private:
	UPROPERTY(Transient) FARFacilityRecord Record;
	UPROPERTY(Transient) FARAcquisitionResult Last;
	UPROPERTY(Transient) FText Line;
	UPROPERTY(Transient) FText IntroLine;
	UPROPERTY(Transient) TWeakObjectPtr<AARPlayerCharacter> Player;
	EARFacilityType Kind=EARFacilityType::Shop;
	bool bProcessing=false,bActive=true,bPublishing=false;
	int32 LastPayout=-1;
	FARAcquisitionResult Reject(FName Reason,const TCHAR* Message) const;
	FARAcquisitionResult Finish(FARAcquisitionResult Result,FName Event);
	FARAcquisitionResult FinishShrineUse(FARAcquisitionResult Result,FName Event);
	bool ValidateSession() const;
	bool InitializeStock(FText& Error);
	void RollOffer(FARShopOffer& Offer,const TArray<FARShopOffer>& Others,FRandomStream& Random) const;
	const FARShopGroup* Group(FName Id) const;
	FText PickDialogue(FName Event);
	void Say(FName Event);
	void Persist();
	UARMapRuntimeComponent* Map(UARMapActorContextComponent*& Context) const;
};
