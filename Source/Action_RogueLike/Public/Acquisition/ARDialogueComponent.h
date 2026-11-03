#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/DataAsset.h"
#include "UObject/Interface.h"
#include "Acquisition/ARAcquisitionTypes.h"
#include "ARDialogueComponent.generated.h"
class AARPlayerCharacter;
/** Optional read-only BP extension, added through the NPC's Class Settings. */
UINTERFACE(BlueprintType,meta=(DisplayName="NPC 별도 대사 조건"))
class ACTION_ROGUELIKE_API UARDialogueConditionProvider : public UInterface { GENERATED_BODY() };
class ACTION_ROGUELIKE_API IARDialogueConditionProvider
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintNativeEvent,BlueprintCallable,Category="대사",meta=(DisplayName="NPC 별도 대사 조건 조회"))
	bool CheckDialogueCondition(UPARAM(DisplayName="조건 식별자") FName Condition,UPARAM(DisplayName="플레이어") AARPlayerCharacter* Player) const;
	virtual bool CheckDialogueCondition_Implementation(FName Condition,AARPlayerCharacter* Player) const { return false; }
};
UENUM(BlueprintType)
enum class EARDialogueValue : uint8
{
	Weapon UMETA(DisplayName="장착 무기"), OwnedItem UMETA(DisplayName="보유 아이템"), OwnedTag UMETA(DisplayName="보유 아이템의 추가 태그"),
	Stat UMETA(DisplayName="최종 스탯"), HealthPercent UMETA(DisplayName="체력 비율(%)"), ManaPercent UMETA(DisplayName="마나 비율(%)"),
	StaminaPercent UMETA(DisplayName="스태미나 비율(%)"), PassiveCount UMETA(DisplayName="패시브 보유 수"), FreeSlots UMETA(DisplayName="빈 패시브 슬롯"),
	Used UMETA(DisplayName="NPC 이용 완료"), Floor UMETA(DisplayName="현재 층"), ResultReason UMETA(DisplayName="최근 처리 사유"),
	Success UMETA(DisplayName="최근 처리 성공"), Custom UMETA(DisplayName="별도 BP 조건")
};
UENUM(BlueprintType)
enum class EARDialogueCompare : uint8
{
	Equal UMETA(DisplayName="같음"), NotEqual UMETA(DisplayName="다름"), Greater UMETA(DisplayName="초과"),
	AtLeast UMETA(DisplayName="이상"), Less UMETA(DisplayName="미만"), AtMost UMETA(DisplayName="이하")
};
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARDialogueCondition
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="조회 항목")) EARDialogueValue Value=EARDialogueValue::Used;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="비교 방식")) EARDialogueCompare Compare=EARDialogueCompare::Equal;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="비교 수치",ToolTip="참/거짓은1/0으로 비교합니다.")) double Number=0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="비교할 무기·아이템")) TSoftObjectPtr<UARItemDefinition> Item;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="태그·처리 사유·별도 조건명")) FName Key;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="조회할 스탯")) EARStatType Stat=EARStatType::Luck;
};
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARDialogueConditionGroup
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="조건을 모두 만족(AND)",ToolTip="끄면 하나 이상 만족(OR)입니다.")) bool bAll=true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="조건 목록")) TArray<FARDialogueCondition> Conditions;
};
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARDialogueRule
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="대사 식별자")) FName Id;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="발생 상황",ToolTip="열기·구매성공·실패·리롤성공·진화성공·회복성공·제거성공·선물성공")) FName Event=TEXT("열기");
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="우선순위")) int32 Priority=0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="같은 NPC에서 한 번만 출력")) bool bOnce=false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="조건 그룹을 모두 만족(AND)")) bool bAllGroups=true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="조건 그룹 목록")) TArray<FARDialogueConditionGroup> Groups;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,meta=(DisplayName="대사 후보",MultiLine="true")) TArray<FText> Lines;
};
UCLASS(BlueprintType,meta=(DisplayName="NPC 조건 대사 모음"))
class ACTION_ROGUELIKE_API UARDialogueDefinition : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly,meta=(DisplayName="대사 규칙 목록")) TArray<FARDialogueRule> Rules;
};
UCLASS(Blueprintable,ClassGroup=(Acquisition),meta=(BlueprintSpawnableComponent,DisplayName="NPC 조건 대사"))
class ACTION_ROGUELIKE_API UARDialogueComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly,Category="대사",meta=(DisplayName="공유 대사 데이터")) TObjectPtr<UARDialogueDefinition> Definition;
	UPROPERTY(EditAnywhere, BlueprintReadOnly,Category="대사",meta=(DisplayName="개별 대사 규칙")) TArray<FARDialogueRule> Rules;
	UPROPERTY(EditAnywhere, BlueprintReadOnly,Category="대사",meta=(DisplayName="기본 대사",MultiLine="true")) FText DefaultLine;
	UFUNCTION(BlueprintNativeEvent,Category="대사",meta=(DisplayName="별도 대사 조건 조회")) bool EvaluateExtraCondition(UPARAM(DisplayName="조건 식별자") FName Condition,UPARAM(DisplayName="플레이어") AARPlayerCharacter* Player) const;
	virtual bool EvaluateExtraCondition_Implementation(FName Condition,AARPlayerCharacter* Player) const;
	FText Select(FName Event,AARPlayerCharacter* Player,bool bUsed,const FARAcquisitionResult& Result,int32 Floor,FRandomStream& Random,TArray<FName>& Spoken) const;
private:
	bool Matches(const FARDialogueCondition& Condition,AARPlayerCharacter* Player,bool bUsed,const FARAcquisitionResult& Result,int32 Floor) const;
};
