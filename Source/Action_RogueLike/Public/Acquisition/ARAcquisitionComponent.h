#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Acquisition/ARAcquisitionTypes.h"
#include "Foundation/Items/ARItemTypes.h"
#include "ARAcquisitionComponent.generated.h"

class AARPlayerCharacter;
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARAcquisitionFinished, const FARAcquisitionResult&, Result);

/** Coordinates requests; authoritative money and items remain in Stats/Loadout. */
UCLASS(ClassGroup=(Acquisition), meta=(BlueprintSpawnableComponent, DisplayName="획득·거래 처리"))
class ACTION_ROGUELIKE_API UARAcquisitionComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UARAcquisitionComponent();
	UFUNCTION(BlueprintCallable, Category="획득|거래", meta=(DisplayName="보상 지급 또는 상품 구매 확정"))
	FARAcquisitionResult ExecuteReward(UPARAM(DisplayName="확정 보상") const FARResolvedReward& Reward,
		UPARAM(DisplayName="구매 비용") int32 Price, UPARAM(DisplayName="요청 식별자") FGuid RequestId);
	UFUNCTION(BlueprintCallable, Category="획득|거래", meta=(DisplayName="유물 제거 또는 파괴 확정"))
	FARAcquisitionResult ExecuteRelicRemoval(UPARAM(DisplayName="대상 인스턴스") FGuid InstanceId,
		UPARAM(DisplayName="대상 종류") EARLoadoutItemKind Kind, UPARAM(DisplayName="비용") int32 Price,
		UPARAM(DisplayName="요청 식별자") FGuid RequestId);
	UFUNCTION(BlueprintCallable, Category="획득|거래", meta=(DisplayName="무기 진화 확정"))
	FARAcquisitionResult ExecuteEvolution(UPARAM(DisplayName="다음 무기") UARItemDefinition* Candidate,
		UPARAM(DisplayName="요청 식별자") FGuid RequestId);
	UFUNCTION(BlueprintCallable, Category="획득|거래", meta=(DisplayName="회복 서비스 확정"))
	FARAcquisitionResult ExecuteHealing(UPARAM(DisplayName="체력 회복 방식") EARHealthRestoreMode Mode,
		UPARAM(DisplayName="회복량") float Amount, UPARAM(DisplayName="비용") int32 Price,
		UPARAM(DisplayName="요청 식별자") FGuid RequestId);
	UFUNCTION(BlueprintPure, Category="획득|조회", meta=(DisplayName="현재 보유 골드")) double GetMoney() const;
	UFUNCTION(BlueprintPure, Category="획득|조회", meta=(DisplayName="거래 처리 중")) bool IsProcessing() const { return bProcessing; }
	UFUNCTION(BlueprintPure, Category="획득|조회", meta=(DisplayName="최근 거래 결과")) FARAcquisitionResult GetLastResult() const { return LastResult; }
	UFUNCTION(BlueprintCallable, Category="유물|보유 한도", meta=(DisplayName="층별 패시브 한도 적용")) bool ApplyFloorCapacity(UPARAM(DisplayName="현재 층") int32 Floor);
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="유물|보유 한도", meta=(DisplayName="층별 한도 사용")) bool bUseFloorCapacities = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="유물|보유 한도", meta=(DisplayName="층별 최대 패시브 수", EditCondition="bUseFloorCapacities", ToolTip="첫 항목이1층입니다. 미설정 층은 현재 값을 유지합니다.7개 초과도 지원합니다.")) TArray<int32> FloorCapacities = {3,5,7};
	UPROPERTY(BlueprintAssignable, Category="획득|이벤트", meta=(DisplayName="거래 처리 완료")) FARAcquisitionFinished OnAcquisitionFinished;
private:
	struct FReceipt { FString Key; FARAcquisitionResult Result; };
	TMap<FGuid,FReceipt> Receipts;
	UPROPERTY(Transient) FARAcquisitionResult LastResult;
	bool bProcessing = false;
	AARPlayerCharacter* Player() const;
	bool Prepare(FGuid Id, const FString& Key, FARAcquisitionResult& Result) const;
	FARAcquisitionResult Finish(FGuid Id, const FString& Key, FARAcquisitionResult Result);
	FARAcquisitionResult Failure(FGuid Id, EARRequestResult Code, FName Reason, const TCHAR* Message) const;
};
