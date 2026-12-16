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
struct ACTION_ROGUELIKE_API FARShopCountLimit
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="제한 식별자")) FName Id;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="최소 진열 수",ClampMin="0")) int32 Minimum=0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="최대 진열 수",ClampMin="0")) int32 Maximum=64;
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
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="진열 수 제한 묶음", ToolTip="서비스 설정의 '종류별 진열 수 제한' 식별자입니다. 같은 값을 적은 그룹들의 진열 수 합계가 그 제한의 최소~최대 안에 들어갑니다(예: 유물 5~8, 기타 1~4).")) FName CountGroupId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(DisplayName="한 칸 공유 묶음", ToolTip="같은 값을 적은 그룹끼리는 진열을 합쳐 1개까지만 냅니다. 묶음 안에 최소 상품 수가 1인 그룹이 있으면 가중치로 하나를 골라 반드시 1개 냅니다(예: 상자 브론즈 · 실버 · 골드 중 한 칸).")) FName ExclusiveGroupId;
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
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상점",meta=(DisplayName="종류별 진열 수 제한",ToolTip="그룹의 '진열 수 제한 묶음'과 같은 식별자로 묶인 그룹들의 진열 수 합계 범위입니다. 그룹 최소 → 공유 묶음 → 제한 최소를 먼저 채우고 남은 칸을 가중치로 채웁니다.")) TArray<FARShopCountLimit> CountLimits;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상점",meta=(DisplayName="처음 리롤 비용",ClampMin="0")) int32 RerollBase=30;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="상점",meta=(DisplayName="회당 추가 리롤 비용",ClampMin="0")) int32 RerollStep=10;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="회복 비용",ClampMin="0")) int32 HealPrice=80;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="체력 회복 방식")) EARHealthRestoreMode HealMode=EARHealthRestoreMode::MaximumPercent;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="체력 회복량",ClampMin="0")) float HealAmount=30;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="패시브 제거 비용",ClampMin="0")) int32 RemovalPrice=60;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="조건 충족 시 골드 선물",ClampMin="0")) int32 GiftGold=30;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="2회째 이용 비용",ClampMin="0",ToolTip="같은 성소의 첫 이용(회복·제거·선물)은 무료입니다. 2회째부터 회복·제거가 이 값에서 시작합니다(0.10.0.7: 150).")) int32 ShrineRepeatPrice=150;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="이용마다 오르는 비용",ClampMin="0",ToolTip="같은 성소에서 한 번 더 이용할 때마다 더합니다(0.10.0.7: +50 → 150·200·250).")) int32 ShrineRepeatPriceStep=50;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="성소",meta=(DisplayName="최대 이용 비용(0=제한 없음)",ClampMin="0")) int32 ShrineRepeatPriceMax=0;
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
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="성소 이용 횟수")) int32 ShrineUses=0;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="결과 확인 필요")) bool bUncertain=false;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="방문 세션")) FGuid SessionId;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="진열 상품")) TArray<FARShopOffer> Offers;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="리롤한 횟수")) int32 Rerolls=0;
	UPROPERTY() FRandomStream Random;
	UPROPERTY() FRandomStream DialogueRandom;
	UPROPERTY() TArray<FName> SpokenRules;
	/** 0.11.0.1 D: 진화 정령과 대화를 시작해 체력·마나를 채웠다(정령마다 1회 = 층마다 1회) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="대화 회복 완료")) bool bTalkHealed=false;
	/** 1.0.3.1: 이 진화 정령에서 무기를 진화했다(진화소 다음 층 게이트가 본다) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly,meta=(DisplayName="진화 완료")) bool bEvolved=false;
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
