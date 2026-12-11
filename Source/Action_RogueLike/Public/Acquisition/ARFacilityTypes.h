#pragma once
#include "CoreMinimal.h"
#include "Acquisition/ARAcquisitionTypes.h"
#include "Map/ARMapActorContract.h"
#include "ARFacilityTypes.generated.h"

UENUM(BlueprintType)
enum class EARFacilityType : uint8 { Shop UMETA(DisplayName="상점"), Evolution UMETA(DisplayName="진화"), Shrine UMETA(DisplayName="성소") };
UENUM(BlueprintType)
enum class EARShopProduct : uint8
{
	Relic UMETA(DisplayName="유물"), RandomStat UMETA(DisplayName="무작위 스탯 강화"),
	Removal UMETA(DisplayName="패시브 유물 제거"), Chest UMETA(DisplayName="보상 상자"), RandomGold UMETA(DisplayName="무작위 골드")
};
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARShopGroup
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="그룹 식별자")) FName Id;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="그룹 이름")) FText Name;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="상품 설명",MultiLine="true")) FText Description;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="상품 아이콘")) TSoftObjectPtr<UTexture2D> Icon;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="상품 종류")) EARShopProduct Kind=EARShopProduct::Relic;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="배정 가중치",ClampMin="0")) double Weight=1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="최소 상품 수",ClampMin="0")) int32 Minimum=0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="최대 상품 수",ClampMin="0")) int32 Maximum=4;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="상품 가격 범위")) FARMoneyRange Price;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="유물 검색 조건",EditCondition="Kind == EARShopProduct::Relic",EditConditionHides)) FARItemTagFilter RelicFilter;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="무작위 강화 후보",EditCondition="Kind == EARShopProduct::RandomStat",EditConditionHides)) TArray<FARRewardStatDefinition> Stats;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="무작위 골드 범위",EditCondition="Kind == EARShopProduct::RandomGold",EditConditionHides)) FARMoneyRange Gold;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="생성할 상자 BP",EditCondition="Kind == EARShopProduct::Chest",EditConditionHides)) TSoftClassPtr<AActor> ChestClass;
};
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARFacilitySettings
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상점",meta=(DisplayName="진열 상품 수",ClampMin="0",ClampMax="64")) int32 OfferCount=6;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상점",meta=(DisplayName="상품 그룹 목록")) TArray<FARShopGroup> Groups;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상점",meta=(DisplayName="처음 리롤 비용",ClampMin="0")) int32 RerollBase=30;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상점",meta=(DisplayName="회당 추가 리롤 비용",ClampMin="0")) int32 RerollStep=10;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="회복 비용",ClampMin="0")) int32 HealPrice=80;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="체력 회복 방식")) EARHealthRestoreMode HealMode=EARHealthRestoreMode::MaximumPercent;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="체력 회복량",ClampMin="0")) float HealAmount=30;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="패시브 제거 비용",ClampMin="0")) int32 RemovalPrice=60;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="조건 충족 시 골드 선물",ClampMin="0")) int32 GiftGold=30;
};
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARShopOffer
{
	GENERATED_BODY()
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="상품 칸 식별자")) FGuid Id;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="상품 버전")) int32 Revision=1;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="원래 그룹")) FName GroupId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="가격")) int32 Price=0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="유물 보상")) FARResolvedReward Reward;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="품절")) bool bSold=false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="후보 없음")) bool bEmpty=true;
};
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARFacilityRecord
{
	GENERATED_BODY()
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="상점 준비 완료")) bool bInitialized=false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="이용 완료")) bool bUsed=false;
	UPROPERTY() int32 ShrineRevision=0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="결과 확인 필요")) bool bUncertain=false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="방문 세션")) FGuid SessionId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="진열 상품")) TArray<FARShopOffer> Offers;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="리롤한 횟수")) int32 Rerolls=0;
	UPROPERTY() FRandomStream Random;
	UPROPERTY() FRandomStream DialogueRandom;
	UPROPERTY() TArray<FName> SpokenRules;
};
UCLASS()
class ACTION_ROGUELIKE_API UARFacilityState : public UARMapActorState
{
	GENERATED_BODY()
public:
	UPROPERTY() FARFacilitySettings Settings;
	UPROPERTY() FARFacilityRecord Record;
	UPROPERTY() FARAcquisitionResult Last;
	UPROPERTY() FText Line;
};
