#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Acquisition/ARAcquisitionTypes.h"
#include "ARRewardSessionComponent.generated.h"

class AARPlayerCharacter;
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FARRewardSessionChanged);

/** World chest owns this state. Viewing/closing UI never performs a reward transaction. */
UCLASS(ClassGroup=(Acquisition), meta=(BlueprintSpawnableComponent, DisplayName="상자 보상 선택"))
class ACTION_ROGUELIKE_API UARRewardSessionComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UARRewardSessionComponent();
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="상자 보상", meta=(DisplayName="보상 설정")) FARRewardChestSettings Settings;
	UPROPERTY(BlueprintAssignable, Category="상자 보상", meta=(DisplayName="선택지 상태 변경")) FARRewardSessionChanged OnSessionChanged;
	UFUNCTION(BlueprintCallable, Category="상자 보상", meta=(DisplayName="상자 첫 열기 또는 이어 열기"))
	bool Open(UPARAM(DisplayName="플레이어") AARPlayerCharacter* Player, UPARAM(DisplayName="난수 시드") int32 Seed, UPARAM(DisplayName="오류 설명") FText& Error);
	UFUNCTION(BlueprintPure, Category="상자 보상", meta=(DisplayName="상자 선택 상태 조회")) FARRewardSession GetSession() const { return Session; }
	UFUNCTION(BlueprintPure, Category="상자 보상", meta=(DisplayName="카드 선택 가능 여부"))
	bool CanChoose(UPARAM(DisplayName="카드 식별자") FGuid CardId, UPARAM(DisplayName="불가 사유") FText& Reason) const;
	UFUNCTION(BlueprintCallable, Category="상자 보상", meta=(DisplayName="보상 한 칸 리롤"))
	FARAcquisitionResult Reroll(UPARAM(DisplayName="세션 식별자") FGuid SessionId, UPARAM(DisplayName="카드 식별자") FGuid CardId, UPARAM(DisplayName="카드 버전") int32 Revision);
	UFUNCTION(BlueprintCallable, Category="상자 보상", meta=(DisplayName="상자 보상 선택 확정"))
	FARAcquisitionResult Choose(UPARAM(DisplayName="세션 식별자") FGuid SessionId, UPARAM(DisplayName="카드 식별자") FGuid CardId, UPARAM(DisplayName="카드 버전") int32 Revision);
	UFUNCTION(BlueprintCallable, Category="상자 보상", meta=(DisplayName="상자 정상 넘기기"))
	FARAcquisitionResult Skip(UPARAM(DisplayName="세션 식별자") FGuid SessionId);
	/** Capture contains values/asset references only, never the interacting player. */
	void Capture(FARRewardSession& OutSession, FARRewardChestSettings& OutSettings) const;
	bool Restore(const FARRewardSession& InSession, const FARRewardChestSettings& InSettings);
	/** A world owner disables requests before room cleanup; snapshots remain available. Existing owners default to enabled. */
	void SetRequestsEnabled(bool bEnabled) { bRequestsEnabled=bEnabled; }
private:
	UPROPERTY(Transient) FARRewardSession Session;
	UPROPERTY(Transient) FARRewardChestSettings FrozenSettings;
	UPROPERTY(Transient) TWeakObjectPtr<AARPlayerCharacter> Interactor;
	bool bProcessing = false;
	bool bRequestsEnabled = true;
	bool ValidateSettings(const FARRewardChestSettings& Value, double Luck, FText& Error) const;
	bool Draw(FARRewardSession& Value, int32 ReplaceIndex, bool bGuaranteedSlot, FARResolvedReward& Out, FText& Error) const;
public:
	/** Picks the stats of one stat card (bundle aware). With Random null it only checks that a card can be made. */
	static bool PickStats(const FARRewardGroupDefinition& Group, const FARRewardSession& Session, int32 ReplaceIndex,
		FRandomStream* Random, TArray<FARRewardStatDefinition>& Out);
private:
	bool IsPlayerUsable() const;
	FARAcquisitionResult ValidateRequest(FGuid SessionId, FGuid CardId = FGuid(), int32 Revision = -1) const;
	static FARAcquisitionResult Fail(FName Reason, const TCHAR* Message, EARRequestResult Code = EARRequestResult::Rejected);
};
