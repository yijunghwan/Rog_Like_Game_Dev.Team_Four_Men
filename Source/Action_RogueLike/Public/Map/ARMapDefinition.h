#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Map/ARMapTypes.h"
#include "ARMapDefinition.generated.h"

class AARBaseEnemy;
class UARMapRoomDefinition;
class UPaperTileMap;
class UARMapRoomArt;
class UARMapBossDoorArt;

UENUM(BlueprintType)
enum class EARMapDeathRewardMode : uint8
{
	EnemyDefault UMETA(DisplayName="적 기본 보상"), Override UMETA(DisplayName="별도 보상 BP"), None UMETA(DisplayName="처치 보상 없음")
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapPlacementSafety
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="안전 배치", meta=(DisplayName="주변 위치 보정 허용")) bool bAdjustNearby = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="안전 배치", meta=(DisplayName="검색 반경(cm)", ClampMin="0")) float SearchRadiusCm = 100;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="안전 배치", meta=(DisplayName="위치 후보 수", ClampMin="1")) int32 CandidateLimit = 12;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="안전 배치", meta=(DisplayName="이동 경로 확인")) bool bRequireNavigation = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="안전 배치", meta=(DisplayName="필요 여유 반경(cm)", ClampMin="0")) float ClearanceCm = 30;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRewardDefinition
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상", meta=(DisplayName="보상 액터 클래스")) TSoftClassPtr<AActor> ActorClass;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상", meta=(DisplayName="생성 확률", ClampMin="0", ClampMax="1", ToolTip="0.25는 25%. 방마다 한 번 추첨하고 결과를 보존합니다.")) double SpawnChance = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상", meta=(DisplayName="보상 위치 식별자")) FName MarkerId = TEXT("Reward");
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상", meta=(DisplayName="보상 설정 전달")) TObjectPtr<UDataAsset> Config;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상", meta=(DisplayName="안전 배치")) FARMapPlacementSafety Safety;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="보상", meta=(DisplayName="보상 위치 오프셋(cm)", ToolTip="보상 위치 표식에서 이만큼 떨어진 곳에 생성합니다(월드 축). 같은 표식에 상자 여러 개를 놓을 때 씁니다.")) FVector LocationOffset = FVector::ZeroVector;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapEnemyCandidate
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="적 후보", meta=(DisplayName="적 클래스")) TSoftClassPtr<AARBaseEnemy> EnemyClass;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="적 후보", meta=(DisplayName="선택 가중치", ClampMin="0")) double Weight = 1;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapQuotaDefinition
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 제한", meta=(DisplayName="공유 제한 식별자")) FName QuotaId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 제한", meta=(DisplayName="집계 범위")) EARMapQuotaScope Scope = EARMapQuotaScope::Room;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 제한", meta=(DisplayName="누적 최대 사용")) bool bUseMaxTotal = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 제한", meta=(DisplayName="누적 최대", ClampMin="0", EditCondition="bUseMaxTotal")) int32 MaxTotal = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 제한", meta=(DisplayName="동시 생존 최대 사용")) bool bUseMaxAlive = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 제한", meta=(DisplayName="동시 생존 최대", ClampMin="0", EditCondition="bUseMaxAlive")) int32 MaxAlive = 0;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapSpawnRule
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="규칙 식별자")) FName RuleId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="사용할 소환점", ToolTip="비어 있으면 이 규칙 식별자가 같은 소환점을 사용합니다.")) TArray<FName> MarkerIds;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="적 후보")) TArray<FARMapEnemyCandidate> Candidates;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="생성 확률", ClampMin="0", ClampMax="1")) double SpawnChance = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="소환점별 독립 확률", ToolTip="끄면 요청 묶음에 한 번 추첨합니다. 켜면 통과한 지점별로 요청 수/최소 성공 수를 적용합니다.")) bool bChancePerMarker = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="요청 수", ClampMin="0")) int32 RequestedCount = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="최소 성공 수", ClampMin="0")) int32 MinimumCount = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="규칙 수량 제한")) FARMapQuotaDefinition Limit;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="함께 적용할 공유 제한")) TArray<FName> SharedQuotaIds;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="클리어 집계 대상")) bool bBlocksClear = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="소환자 사망 시 생성된 적 제거")) bool bRemoveOnSourceDeath = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="소환자 사망 시 일반 예약 취소")) bool bCancelOnSourceDeath = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="처치 보상", meta=(DisplayName="처치 보상 설정", ToolTip="적 기본 보상 BP는 원래 문맥의 보상 정책과 지급 허가를 조회해야 합니다. 별도 보상 BP는 맵이 생성합니다.")) EARMapDeathRewardMode DeathRewardMode = EARMapDeathRewardMode::EnemyDefault;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="처치 보상", meta=(DisplayName="별도 처치 보상", EditCondition="DeathRewardMode == EARMapDeathRewardMode::Override")) FARMapRewardDefinition DeathReward;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="소환 규칙", meta=(DisplayName="안전 배치")) FARMapPlacementSafety Safety;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapWaveDefinition
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="웨이브", meta=(DisplayName="웨이브 식별자")) FName WaveId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="웨이브", meta=(DisplayName="시작 조건")) EARMapWaveStart StartCondition = EARMapWaveStart::RoomReady;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="웨이브", meta=(DisplayName="선행 웨이브")) FName PreviousWaveId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="웨이브", meta=(DisplayName="전투 경과 시작 시간(초)", ClampMin="0")) float StartOffsetSeconds = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="웨이브", meta=(DisplayName="조건 충족 후 지연(초)", ClampMin="0")) float DelaySeconds = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="웨이브", meta=(DisplayName="클리어 필수")) bool bRequiredForClear = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="웨이브", meta=(DisplayName="소환 규칙 목록")) TArray<FName> SpawnRuleIds;
};

UCLASS(BlueprintType, meta=(DisplayName="맵 소환 패턴"))
class ACTION_ROGUELIKE_API UARMapSpawnPattern : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="소환 패턴", meta=(DisplayName="패턴 식별자")) FName PatternId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="소환 패턴", meta=(DisplayName="소환 규칙")) TArray<FARMapSpawnRule> Rules;
};

UCLASS(BlueprintType, meta=(DisplayName="맵 방 설정"))
class ACTION_ROGUELIKE_API UARMapRoomDefinition : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="방", meta=(DisplayName="방 변형 식별자")) FName VariantId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="방", meta=(DisplayName="이름")) FText DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="방", meta=(DisplayName="방 유형")) EARMapRoomKind RoomKind = EARMapRoomKind::Normal;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="표시", meta=(DisplayName="발견한 방 미니맵 아이콘", ToolTip="비어 있으면 방 유형에 맞는 공통 아이콘을 사용합니다. 미방문 방의 내용은 표시하지 않습니다.")) TSoftObjectPtr<class UTexture2D> MiniMapIcon;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배정", meta=(DisplayName="선택 시 최소 배치 수", ClampMin="1")) int32 MinimumWhenSelected = 1;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배정", meta=(DisplayName="최대 배치 수 사용")) bool bUseMaximum = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배정", meta=(DisplayName="최대 배치 수", ClampMin="0")) int32 Maximum = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배정", meta=(DisplayName="자체 허용 거리")) FARMapDistanceRule AllowedDistance;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배정", meta=(DisplayName="허용 출입 방향", ClampMin="0", ClampMax="15", ToolTip="상=1, 하=2, 좌=4, 우=8. 합산합니다. 15는 네 방향 모두 허용.")) int32 AllowedEntrances = 15;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="방 구성", meta=(DisplayName="방 호스트 클래스")) TSoftClassPtr<AActor> RoomHostClass;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="방 구성", meta=(DisplayName="내부 배치 BP")) TSoftClassPtr<AActor> LayoutClass;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="방 구성", meta=(DisplayName="직접 제작한 방 타일맵", ToolTip="선택 사항. 원래 방과 동일한 크기·타일 단위·레이어 수를 사용합니다. 네 문 주변은 실제 연결에 맞춰 유지됩니다.")) TSoftObjectPtr<UPaperTileMap> TemplateTileMap;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="방 구성", meta=(DisplayName="방 그림(판넬)", ToolTip="선택 사항. 지정하면 이 그림이 바닥·벽·문·충돌을 맡고 호스트 크기를 그림에 맞춥니다(2026-12-06 맵 교체).")) TSoftObjectPtr<UARMapRoomArt> RoomArt;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="전투", meta=(DisplayName="전투 사용")) bool bUseCombat = false;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="전투", meta=(DisplayName="기본 소환 규칙")) TArray<FARMapSpawnRule> SpawnRules;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="전투", meta=(DisplayName="공유 소환 패턴")) TArray<TObjectPtr<UARMapSpawnPattern>> SharedPatterns;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="전투", meta=(DisplayName="공유 소환 제한")) TArray<FARMapQuotaDefinition> Quotas;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="전투", meta=(DisplayName="웨이브 목록")) TArray<FARMapWaveDefinition> Waves;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="보상", meta=(DisplayName="클리어 보상", ToolTip="전투방은 클리어할 때, 전투가 없는 방은 처음 들어올 때 생성 확률을 한 번 추첨합니다.")) FARMapRewardDefinition ClearReward;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="보상", meta=(DisplayName="추가 클리어 보상", ToolTip="클리어 보상이 당첨되면 함께 생성합니다(각 항목의 생성 확률은 쓰지 않음). 예: 보스방 프리즘 + 골드 상자.")) TArray<FARMapRewardDefinition> ExtraClearRewards;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="소리", meta=(DisplayName="OST", ToolTip="방에 들어오면 이 곡을 재생 요청합니다. 비우면 재생 중인 곡을 페이드아웃하고 무음. 지금 곡과 같으면 이어서 재생합니다. 반복 재생하려면 음원의 Looping을 켭니다.")) TSoftObjectPtr<class USoundBase> RoomMusic;
	bool CollectRules(TArray<FARMapSpawnRule>& Out, FARMapFailure& Failure) const;
	UFUNCTION(BlueprintPure, Category="맵|검사", meta=(DisplayName="방 설정 검사")) bool ValidateDefinition(FARMapFailure& Failure) const;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRoomCandidate
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="방 후보", meta=(DisplayName="방 설정")) TObjectPtr<UARMapRoomDefinition> Room;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="방 후보", meta=(DisplayName="선택 가중치", ClampMin="0")) double Weight = 1;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapGroupDefinition
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="그룹", meta=(DisplayName="그룹 식별자")) FName GroupId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="그룹", meta=(DisplayName="그룹 이름")) FText DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="그룹", meta=(DisplayName="그룹 선택 가중치", ClampMin="0")) double Weight = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="그룹", meta=(DisplayName="허용 거리")) FARMapDistanceRule Distance;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="그룹", meta=(DisplayName="연결 조건")) EARMapConnectionRule ConnectionRule = EARMapConnectionRule::Any;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="그룹", meta=(DisplayName="최대 배정 수 사용")) bool bUseMaximum = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="그룹", meta=(DisplayName="최대 배정 수", ClampMin="0")) int32 Maximum = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="그룹", meta=(DisplayName="방 후보")) TArray<FARMapRoomCandidate> Candidates;
};

USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARMapRequiredPlacement
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="필수 배정", meta=(DisplayName="요구 식별자")) FName RequirementId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="필수 배정", meta=(DisplayName="그룹 식별자")) FName GroupId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="필수 배정", meta=(DisplayName="필수 수", ClampMin="1")) int32 Count = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="필수 배정", meta=(DisplayName="지정 방 변형(선택)")) TObjectPtr<UARMapRoomDefinition> ExactRoom;
};

UCLASS(BlueprintType, meta=(DisplayName="맵 층 설정"))
class ACTION_ROGUELIKE_API UARMapFloorDefinition : public UDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="층", meta=(DisplayName="층 식별자")) FName FloorId;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="층", meta=(DisplayName="층 이름")) FText DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="층", meta=(DisplayName="전체 방 수(시작방 포함)", ClampMin="1")) int32 TotalRoomCount = 15;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="층", meta=(DisplayName="시작방 설정")) TObjectPtr<UARMapRoomDefinition> StartRoom;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배정", meta=(DisplayName="방 배정 그룹")) TArray<FARMapGroupDefinition> Groups;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="배정", meta=(DisplayName="필수 배정")) TArray<FARMapRequiredPlacement> Requirements;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="층 이동", meta=(DisplayName="중간 점검방")) TObjectPtr<UARMapRoomDefinition> CheckpointRoom;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="층 이동", meta=(DisplayName="다음 층 설정", ToolTip="설정이 없으면 이동 요청이 실패합니다. 자동 엔딩이 아닙니다.")) TObjectPtr<UARMapFloorDefinition> NextFloor;
	/** 2026-12-12 보스방 전용 문(지침 4-17): 있으면 보스방과 이어진 문(이웃 방 쪽 + 보스방 안)을 방 그림의 일반 문 대신 이 그림으로 그린다. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="그림", meta=(DisplayName="보스방 문 그림(선택)")) TObjectPtr<UARMapBossDoorArt> BossDoorArt;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="지도 생성", meta=(DisplayName="지도 생성 설정")) FARMapGenerationSettings Generation;
};
