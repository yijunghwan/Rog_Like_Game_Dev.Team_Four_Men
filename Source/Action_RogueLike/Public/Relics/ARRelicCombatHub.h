#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "Foundation/Components/ARHealthComponent.h"
#include "Foundation/Status/ARStatusEffectTypes.h"
#include "ARRelicCombatHub.generated.h"

class AARPlayerCharacter;
class UARCombatSubsystem;

/**
 * 유물 재설계 v6 구현 2단계: 유물 전용 공용 장치와 전투 허브.
 * - 전투 허브: 플레이어 기준 적중·처치·피격·회피·막기·보호막 파괴·회복·구르기 시작/끝을 BP 이벤트로 보낸다.
 *   소환·추가 타격의 적중도 "적중"으로 보내고, 추가 타격은 깊이 1로 표시해 추가 타격의 추가 타격을 막을 수 있게 한다(시연 depth).
 * - 기반 7개(불씨·전하·냉기·독·혼불·음표·사냥감)의 상태와 규칙: 시연 HTML(v16)의 값과 순서를 그대로 옮겼다.
 *   세트에 따라 바뀌는 값(상한·지속 시간 등)은 BP가 넘긴다. 그림은 3단계 연출 조립 노드가 이 상태를 읽어 그린다.
 * 시연 좌표(px)는 1px = 3.125cm, 시연 오른쪽 = 월드 +Y, 시연 아래 = 월드 -X.
 */

/** 유물이 주는 피해의 종류(시연 damage 옵션) */
UENUM(BlueprintType)
enum class EARRelicDamageKind : uint8
{
	/** 추가 타격: 적중으로 세지만 깊이 1(시연 dmgHit 기본) */
	Extra UMETA(DisplayName="추가 타격"),
	/** 소환 적중: 적중으로 세고 깊이 0(시연 hitE ..., 0) */
	Summon UMETA(DisplayName="소환 적중"),
	/** 지속 피해: 적중으로 세지 않는다(불탐·독). 치명타·그로기 없음 */
	Tick UMETA(DisplayName="지속 피해"),
	/** 일반 피해: 적중으로 세지 않지만 그로기는 준다(시연 damage(): 화로 폭발·혜성 등) */
	Plain UMETA(DisplayName="일반 피해(적중 아님)")
};

/** 0.10.0.7 5부: 유물 피해의 계수 기준(서류 "AP의 N%" · "SP의 N%" · "적응형의 N%") */
UENUM(BlueprintType)
enum class EARRelicDamageScale : uint8
{
	Adaptive UMETA(DisplayName="적응형(AP·SP 중 큰 값)"),
	AttackPower UMETA(DisplayName="AP"),
	SpellPower UMETA(DisplayName="SP")
};

/** 불씨를 더한 결과 */
UENUM(BlueprintType)
enum class EARRelicEmberResult : uint8
{
	None UMETA(DisplayName="없음"),
	Added UMETA(DisplayName="쌓임"),
	Ignited UMETA(DisplayName="점화"),
	Refreshed UMETA(DisplayName="불탐 연장")
};

/** 혼불의 움직임 단계(시연 w.st) */
UENUM(BlueprintType)
enum class EARRelicWispState : uint8
{
	Join UMETA(DisplayName="합류"),
	Orbit UMETA(DisplayName="공전"),
	Fly UMETA(DisplayName="날아감"),
	Over UMETA(DisplayName="관통 후 지나감"),
	Back UMETA(DisplayName="돌아옴")
};

/** 플레이어 적중 하나 */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicHitInfo
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="대상")) TObjectPtr<AActor> Target = nullptr;
	/** 맞은 자리(대상이 사라져도 남는다) */
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="위치")) FVector Location = FVector::ZeroVector;
	/** 0 = 무기·소환 적중, 1 = 유물 추가 타격 */
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="깊이")) int32 Depth = 0;
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="소환 적중")) bool bSummon = false;
	/** 유물이 아닌 무기 적중(시연 directHit) */
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="무기 적중")) bool bWeapon = false;
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="치명타")) bool bCritical = false;
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="처치")) bool bKilled = false;
	/** 이 적중 전에 이미 전하였나(시연 V.wasCharged: 전하 포크는 구성품이 전하를 걸기 전 상태를 본다) */
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="적중 전 전하")) bool bWasCharged = false;
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="속성")) EARDamageAttribute Attribute = EARDamageAttribute::Physical;
	/** 피해를 준 유물 ID(유물 피해일 때) */
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="유물 ID")) FName RelicId;
	UPROPERTY(BlueprintReadOnly, Category="유물|적중", meta=(DisplayName="전투 결과")) FARCombatDamageResult Result;
};

/** 적 한 명의 기반 상태(시연 e.s) */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicEnemyState
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="유물|상태", meta=(DisplayName="불씨")) int32 Ember = 0;
	/** 남은 불탐 시간(초). 0보다 크면 점화 상태 */
	UPROPERTY(BlueprintReadOnly, Category="유물|상태", meta=(DisplayName="불탐 남은 시간")) float IgniteLeft = 0.f;
	UPROPERTY(BlueprintReadOnly, Category="유물|상태", meta=(DisplayName="전하 남은 시간")) float ChargeLeft = 0.f;
	UPROPERTY(BlueprintReadOnly, Category="유물|상태", meta=(DisplayName="냉기")) int32 Chill = 0;
	UPROPERTY(BlueprintReadOnly, Category="유물|상태", meta=(DisplayName="빙결 남은 시간")) float FrozenLeft = 0.f;
	UPROPERTY(BlueprintReadOnly, Category="유물|상태", meta=(DisplayName="빙결 금")) int32 Cracks = 0;
	UPROPERTY(BlueprintReadOnly, Category="유물|상태", meta=(DisplayName="독")) int32 Poison = 0;
	/** 0.10.0.7 5부 후속(#62): 시간이 정해진 독(N015 맹독 향로) 스택과 남은 시간. 끝나면 그 스택만 빠진다 */
	int32 TimedPoison = 0;
	float TimedPoisonLeft = 0.f;

	float BurnTickLeft = 0.f;
	FARStatusEffectHandle FreezeStun;
	/** 빙결된 시각(얼음이 차오르는 연출, 시연 e.s.frzAt) */
	double FrozenAt = -1000.0;
};

/** 혼불 하나(시연 V.w 원소). 위치는 시연 px 좌표 */
USTRUCT(BlueprintType)
struct ACTION_ROGUELIKE_API FARRelicWisp
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category="유물|혼불", meta=(DisplayName="번호")) int32 Id = 0;
	UPROPERTY(BlueprintReadOnly, Category="유물|혼불", meta=(DisplayName="단계")) EARRelicWispState State = EARRelicWispState::Join;
	UPROPERTY(BlueprintReadOnly, Category="유물|혼불", meta=(DisplayName="월드 위치")) FVector WorldLocation = FVector::ZeroVector;
	/** 시연 px 좌표(그리기용) */
	FVector2D Pos = FVector2D::ZeroVector;
	FVector2D Start = FVector2D::ZeroVector;
	FVector2D TargetPos = FVector2D::ZeroVector;
	TWeakObjectPtr<AActor> Target;
	TArray<TWeakObjectPtr<AActor>> HitActors;
	TArray<FVector2D> Trail;
	float T = 0.f;
	bool bPierce = false;
	/** 0이면 사라지지 않음 */
	float LifeLeft = 0.f;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARRelicHitSignature, const FARRelicHitInfo&, Hit);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARRelicResultSignature, const FARCombatDamageResult&, Result);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARRelicAmountSignature, float, Amount);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARRelicRollStartedSignature, FVector, Direction);
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FARRelicSimpleSignature);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARRelicEnemySignature, AActor*, Target, FVector, Location);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FARRelicWispSignature, int32, WispId, AActor*, Target, FVector, Location);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FARRelicLocationSignature, FVector, Location);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARRelicSetCountSignature, FName, SetId, int32, Count);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FARRelicStacksSignature, AActor*, Target, FVector, Location, int32, Stacks);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FARRelicSkillUsedSignature, FName, SkillId, int32, ActiveRelicSlot);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FARRelicShatterSignature, AActor*, Target, FVector, Location, float, Multiplier);

/** 유물 전용 공용 장치·전투 허브(게임 월드에서만). BP에서 "Get Relic Combat Hub"로 얻는다 */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicCombatHub : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	static constexpr double UnitsPerPixel = 3.125;

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	// ---------------------------------------------------------------- 전투 허브 이벤트
	/** 플레이어(무기·소환·유물 추가 타격)의 적중. 지속 피해는 오지 않는다 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="플레이어 적중")) FARRelicHitSignature OnPlayerHit;
	/** 플레이어가 준 모든 피해(지속 피해 포함)로 적이 죽음 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="플레이어 처치")) FARRelicHitSignature OnPlayerKill;
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="플레이어 피격")) FARRelicResultSignature OnPlayerDamaged;
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="플레이어 회피")) FARRelicResultSignature OnPlayerEvaded;
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="플레이어 막기")) FARRelicResultSignature OnPlayerBlocked;
	/** 공격을 피함(시연 dodge): 회피 확률 발동 또는 구르기 무적 중 막힘. 지속 피해·같은 이름 피해 간격 막힘은 제외 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="플레이어 공격 피함")) FARRelicResultSignature OnPlayerDodged;
	/** 등록된 유물 중 세트 개수가 바뀜 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="세트 개수 바뀜")) FARRelicSetCountSignature OnSetCountChanged;
	/** 방 진입 완료(맵 런타임의 방 진입 완료를 받아 보냄, 시연 enter) */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="방 입장")) FARRelicSimpleSignature OnRoomEntered;
	/** 방 클리어(맵 런타임의 방 클리어, 시연 clear) */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="방 클리어")) FARRelicSimpleSignature OnRoomCleared;
	/** 무기 기본 공격 시작(시연 attack/attacked: 빗나가도). 기본 공격 스킬 실행 = 그 쿨다운이 새로 시작됨으로 감지. 방향 = 바라보는 쪽 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="플레이어 공격 시작")) FARRelicRollStartedSignature OnPlayerAttack;
	/** 기본 공격이 아닌 스킬 사용(무기 스킬·액티브 유물, 시연 qUsed). 쿨다운이 0인 스킬은 잡히지 않음 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="스킬 사용")) FARRelicSkillUsedSignature OnSkillUsed;
	/** 마나·스태미나를 썼을 때(자원 컴포넌트의 소모 변경, 시연 spent) — 양 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="마나 씀")) FARRelicAmountSignature OnManaSpent;
	/** 피격 무효(N094 정적): 무효로 한 피해량 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="피격 무효")) FARRelicAmountSignature OnPlayerNullified;
	/** CC를 막음(N100 봉인패): 남은 막기 횟수 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="CC 막음")) FARRelicAmountSignature OnPlayerCCBlocked;
	/** 비용 0으로 마나 스킬을 씀(N034·N064 등): 원래 비용 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="무료 마나 스킬")) FARRelicAmountSignature OnFreeManaSkill;
	/** 적이 그로기에 빠짐(시연 groggy(e)) */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="적 그로기")) FARRelicEnemySignature OnEnemyGroggy;
	/** 쉬었다 친 한 방(N053 납탄, 1.5초 이상 무기 적중이 없다가) */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="선제 적중")) FARRelicEnemySignature OnLeadHit;
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="스태미나 씀")) FARRelicAmountSignature OnStaminaSpent;
	/** 인수 = 깨지기 전 보호막 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="플레이어 보호막 파괴")) FARRelicAmountSignature OnPlayerShieldBroken;
	/** 인수 = 실제 회복량 */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="플레이어 회복")) FARRelicAmountSignature OnPlayerHealed;
	/** 인수 = 구르는 방향(월드, 길이 1) */
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="구르기 시작")) FARRelicRollStartedSignature OnRollStarted;
	UPROPERTY(BlueprintAssignable, Category="유물|전투 허브", meta=(DisplayName="구르기 끝")) FARRelicSimpleSignature OnRollEnded;

	// ---------------------------------------------------------------- 기반 상태 이벤트(그림·세트 규칙용)
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="점화")) FARRelicEnemySignature OnIgnited;
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="빙결")) FARRelicEnemySignature OnFrozen;
	/** 인수: 대상·자리·피해 배율(1 초과면 큰 깨짐) */
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="빙결 깨짐")) FARRelicShatterSignature OnShattered;
	/** 연쇄 빙결(서리 2세트 등, 냉기 없이 곧바로 얼림) */
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="연쇄 빙결")) FARRelicEnemySignature OnChainFrozen;
	/** 독 중첩이 늘어남(인수: 새 중첩). 독초 3세트 폭발 판정용 */
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="독 늘어남")) FARRelicStacksSignature OnPoisonChanged;
	/** 빙결 중 금이 생김 */
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="빙결 금 생김")) FARRelicEnemySignature OnCracked;
	/** 깨지지 않고 빙결 시간이 다 됨 */
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="빙결 풀림")) FARRelicEnemySignature OnThawed;
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="사냥감 지정")) FARRelicEnemySignature OnPreyMarked;
	/** 혼불이 날아간 대상에 닿음 */
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="혼불 도착")) FARRelicWispSignature OnWispArrived;
	/** 관통 혼불이 지나가며 적을 스침 */
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="혼불 관통")) FARRelicWispSignature OnWispPassed;
	/** 적중이 끊겨 음표 하나가 흩어짐(인수 = 그 음표 자리) */
	UPROPERTY(BlueprintAssignable, Category="유물|기반", meta=(DisplayName="음표 흩어짐")) FARRelicLocationSignature OnNoteFaded;

	// ---------------------------------------------------------------- 유물 피해
	/** 유물 피해. 배율 = 공격력·주문력 중 큰 쪽의 계수(시연 POW 배수: 60% → 0.6, 옛 유물 규칙과 같음). 추가 타격·소환 적중은 플레이어 적중 이벤트로 돌아온다 */
	UFUNCTION(BlueprintCallable, Category="유물|피해", meta=(DisplayName="유물 피해 주기"))
	FARCombatDamageResult ApplyRelicDamage(AActor* Target, float Multiplier, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind = EARRelicDamageKind::Extra, bool bCanCrit = true, bool bGuaranteedCritical = false);
	/** 0.10.0.7 5부: 계수 기준을 고르는 유물 피해(N151 AP 80% · N152 SP 50%/AP 50% · N180 AP 300%). 나머지는 유물 피해 주기와 같다 */
	UFUNCTION(BlueprintCallable, Category="유물|피해", meta=(DisplayName="유물 피해 주기(계수 기준)"))
	FARCombatDamageResult ApplyRelicDamageScaled(AActor* Target, float Multiplier, EARRelicDamageScale Scale, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind = EARRelicDamageKind::Extra, bool bCanCrit = true);
	/** 반경 안 적 모두에게 유물 피해(시연 aoeHit). 맞은 수를 돌려준다 */
	UFUNCTION(BlueprintCallable, Category="유물|피해", meta=(DisplayName="유물 범위 피해", AutoCreateRefTerm="Exclude"))
	int32 ApplyRelicAreaDamage(FVector Center, float RadiusPixels, float Multiplier, EARDamageAttribute Attribute, FName RelicId, const TArray<AActor*>& Exclude, EARRelicDamageKind Kind = EARRelicDamageKind::Extra);

	// ---------------------------------------------------------------- 적 찾기(시연 좌표 단위 px)
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="살아 있는 적"))
	TArray<AActor*> GetLivingEnemies() const;
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="반경 안 적", AutoCreateRefTerm="Exclude"))
	TArray<AActor*> GetEnemiesWithin(FVector Center, float RadiusPixels, const TArray<AActor*>& Exclude) const;
	/** 가까운 순서 */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="가까운 적", AutoCreateRefTerm="Exclude"))
	TArray<AActor*> GetNearestEnemies(FVector From, int32 Count, float RangePixels, const TArray<AActor*>& Exclude) const;

	// ---------------------------------------------------------------- 불씨(시연 addEmber)
	/** 불씨 더하기. 점화 중이면 불탐을 3초 이상으로 늘린다. 상한(기본 3, 화로 2세트 5)에 닿으면 점화 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|불씨", meta=(DisplayName="불씨 더하기"))
	EARRelicEmberResult AddEmber(AActor* Target, int32 Amount = 1, int32 MaxEmbers = 3, float IgniteSeconds = 3.f);
	/** 곧바로 점화(시연 N002 불덩이 도착: 불씨 0·불탐 3초·바로 첫 피해). 점화 이벤트·연출은 보내지 않는다(시연처럼 필요한 유물이 직접 부른다) */
	UFUNCTION(BlueprintCallable, Category="유물|기반|불씨", meta=(DisplayName="점화시키기"))
	void Ignite(AActor* Target, float IgniteSeconds = 3.f);
	UFUNCTION(BlueprintPure, Category="유물|기반|불씨", meta=(DisplayName="점화 중"))
	bool IsIgnited(AActor* Target) const;
	/** 불탐 1초 피해 배율(시연 0.15, 화로 2세트 0.3) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|불씨", meta=(DisplayName="불탐 배율")) float BurnTickMultiplier = .15f;

	// ---------------------------------------------------------------- 전하(시연 charge)
	UFUNCTION(BlueprintCallable, Category="유물|기반|전하", meta=(DisplayName="전하 걸기"))
	void AddCharge(AActor* Target, float Seconds = 5.f);
	UFUNCTION(BlueprintPure, Category="유물|기반|전하", meta=(DisplayName="전하 상태"))
	bool IsCharged(AActor* Target) const;
	/** 전하를 걸고, 걸기 전에 이미 전하였는지 돌려준다(폭풍 코일: 이미 전하였던 적은 기절) */
	UFUNCTION(BlueprintCallable, Category="유물|기반|전하", meta=(DisplayName="전하 걸기(이전 상태)"))
	bool AddChargeReport(AActor* Target, float Seconds = 5.f);
	/** 전하 적에게 들어가는 적중의 그로기 피해를 이만큼 더 준다(구리 접지못 0.2 = +20%). 0이면 끔 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|전하", meta=(DisplayName="전하 적 그로기 추가")) float ChargedGroggyBonus = 0.f;

	// ---------------------------------------------------------------- 냉기·빙결(시연 frostAdd·shatter)
	/** 냉기 더하기. 빙결 중이면 무시. 기준(기본 5)에 닿으면 빙결(기절) — 빙결되면 참 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|냉기", meta=(DisplayName="냉기 더하기"))
	bool AddChill(AActor* Target, int32 Amount = 1, int32 Threshold = 5, float FreezeSeconds = 1.2f);
	UFUNCTION(BlueprintPure, Category="유물|기반|냉기", meta=(DisplayName="빙결 중"))
	bool IsFrozen(AActor* Target) const;
	/** 냉기 없이 곧바로 빙결(시연 freezeNow: 1.5초, 냉기·금 0). 연쇄 빙결 이벤트 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|냉기", meta=(DisplayName="곧바로 빙결"))
	void FreezeNow(AActor* Target, float FreezeSeconds = 1.5f);
	/** 빙결 중 적중에 금 하나(서리 세트). 새 금 수를 돌려준다 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|냉기", meta=(DisplayName="빙결 금 더하기"))
	int32 AddCrack(AActor* Target);
	/** 깨기: 빙결·기절을 풀고 배율 피해(시연 shatter 기본 0.5). 빙결 깨짐 이벤트 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|냉기", meta=(DisplayName="빙결 깨기"))
	void Shatter(AActor* Target, float Multiplier, EARDamageAttribute Attribute, FName RelicId);
	/**
	 * 서리 강화안(결정 v4, 시연 buff_v8 B_FROST): 빙결 중 깊이 0 적중 → 금(최대 3). 3번째 금이나 빙결이 끝날 때 금마다 60%로 깨짐(금 없이 끝나면 그냥 풀림).
	 * 끄면 옛 규칙: 빙결 중 깊이 0 적중에 곧바로 깨짐(자동 깨기 배율)
	 */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|냉기", meta=(DisplayName="서리 금 규칙")) bool bFrostCrackRule = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|냉기", meta=(DisplayName="금당 깨짐 배율")) float CrackShatterMultiplier = .6f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|냉기", meta=(DisplayName="빙결 적중 시 자동 깨기(옛 규칙)")) bool bAutoShatterOnHit = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|냉기", meta=(DisplayName="자동 깨기 배율")) float ShatterMultiplier = .5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|냉기", meta=(DisplayName="냉기 피해 속성")) EARDamageAttribute FrostAttribute = EARDamageAttribute::Magic; // 사용자 결정(2026-11-29): 냉기 피해 = 마법

	// ---------------------------------------------------------------- 독(시연 psnAdd·B_POISON)
	/** 독 더하기(상한 기본 5, 독 세트 2개 8). 독은 1초마다 스택당 배율 피해 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|독", meta=(DisplayName="독 더하기"))
	int32 AddPoison(AActor* Target, int32 Amount = 1, int32 MaxStacks = 5);
	UFUNCTION(BlueprintCallable, Category="유물|기반|독", meta=(DisplayName="독 비우기"))
	void ClearPoison(AActor* Target);
	/** 독 1초 피해의 스택당 배율(시연 0.05) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|독", meta=(DisplayName="독 스택당 배율")) float PoisonTickPerStack = .05f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|독", meta=(DisplayName="독 속성")) EARDamageAttribute PoisonAttribute = EARDamageAttribute::Magic; // 사용자 결정(2026-11-29): 독 피해 = 마법

	UFUNCTION(BlueprintPure, Category="유물|기반", meta=(DisplayName="적 기반 상태"))
	FARRelicEnemyState GetEnemyState(AActor* Target) const;

	// ---------------------------------------------------------------- 범위·원소 공용
	/** 반경 안 적 모두에게 불씨(시연 for (o of within) addEmber). 기름 구역이면 2배 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|불씨", meta=(DisplayName="범위 불씨 더하기"))
	int32 AddEmberInArea(FVector Center, float RadiusPixels, int32 Amount, int32 MaxEmbers, AActor* Exclude);
	UFUNCTION(BlueprintCallable, Category="유물|기반|냉기", meta=(DisplayName="범위 냉기 더하기"))
	int32 AddChillInArea(FVector Center, float RadiusPixels, int32 Amount, int32 Threshold, float FreezeSeconds, AActor* Exclude);
	UFUNCTION(BlueprintCallable, Category="유물|기반|독", meta=(DisplayName="범위 독 더하기"))
	int32 AddPoisonInArea(FVector Center, float RadiusPixels, int32 Amount, int32 MaxStacks, AActor* Exclude, float ExpireSeconds = 0.f);
	/** 지속 시간이 있는 독 더하기(0이면 계속). 더할 때마다 남은 시간을 새로 채운다 */
	int32 AddPoisonTimed(AActor* Target, int32 Amount, int32 MaxStacks, float ExpireSeconds);
	/**
	 * 원소 2배 구역(폭풍 샘의 은그릇, 시연 inBowl): 안의 적은 불씨·냉기·독이 2배로 쌓이고 전하 시간도 2배.
	 * 반지름 0 이하 = 방 전체. 초 0 이하 = 지울 때까지. 구역 번호
	 */
	UFUNCTION(BlueprintCallable, Category="유물|기반", meta=(DisplayName="원소 2배 구역 시작"))
	int32 AddElementBoostArea(FVector Center, float RadiusPixels, float Seconds);
	UFUNCTION(BlueprintCallable, Category="유물|기반", meta=(DisplayName="2배 구역 반지름 바꾸기"))
	void SetBoostAreaRadius(int32 AreaId, float RadiusPixels);
	UFUNCTION(BlueprintPure, Category="유물|기반", meta=(DisplayName="원소 2배 구역 안"))
	bool IsInElementBoostArea(AActor* Target, int32 AreaId) const;
	/** 대상 표식(부식 등): 키·대상마다 초만큼 */
	UFUNCTION(BlueprintCallable, Category="유물|기반", meta=(DisplayName="대상 표식 걸기"))
	void MarkTarget(FName Key, AActor* Target, float Seconds);
	UFUNCTION(BlueprintPure, Category="유물|기반", meta=(DisplayName="대상 표식 있음"))
	bool IsTargetMarked(FName Key, AActor* Target) const;
	UFUNCTION(BlueprintPure, Category="유물|기반", meta=(DisplayName="표식 걸린 적 목록"))
	TArray<AActor*> GetMarkedTargets(FName Key) const;

	/** 불씨 2배 구역(터진 기름주머니). 구역 번호 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|불씨", meta=(DisplayName="불씨 2배 구역 시작"))
	int32 AddEmberBoostArea(FVector Center, float RadiusPixels, float Seconds);
	UFUNCTION(BlueprintCallable, Category="유물|기반|불씨", meta=(DisplayName="불씨 2배 구역 끝"))
	void RemoveEmberBoostArea(int32 AreaId);
	/** 구역 안인가(구역 번호 0 = 아무 구역) */
	UFUNCTION(BlueprintPure, Category="유물|기반|불씨", meta=(DisplayName="불씨 2배 구역 안"))
	bool IsInEmberBoostArea(AActor* Target, int32 AreaId) const;
	UFUNCTION(BlueprintPure, Category="유물|기반|불씨", meta=(DisplayName="불씨 2배 구역 위치"))
	bool GetEmberBoostAreaCenter(int32 AreaId, FVector& Center) const;
	/** 혜성 핵(시연 N115): 불타면 불탐 시간 2배, 아니면 불씨가 있으면 그만큼 더(없으면 1), 전하면 10초 */
	UFUNCTION(BlueprintCallable, Category="유물|기반", meta=(DisplayName="원소 상태 2배"))
	void DoubleElementStates(AActor* Target, int32 MaxEmbers = 3);
	/** 서리 2세트 강화(시연 v10 S02_2): 반경 안 적을 거리 순서로 곧바로 빙결(0.04초 + 거리 비례 0.1초 늦게, 적마다 쿨다운) */
	UFUNCTION(BlueprintCallable, Category="유물|기반|냉기", meta=(DisplayName="주변 연쇄 빙결"))
	void ChainFreezeAround(FVector Center, float RadiusPixels, AActor* Exclude, float CooldownSeconds = 6.f, float FreezeSeconds = 1.5f);

	// ---------------------------------------------------------------- 시간 열쇠(시연 ready·later·V.x > t)
	/** 열쇠가 준비됐으면 참을 돌려주고 초만큼 막는다(시연 ready) */
	UFUNCTION(BlueprintCallable, Category="유물|시간", meta=(DisplayName="쿨다운 확인"))
	bool TryCooldown(FName Key, float Seconds);
	/** 대상마다 따로(시연 ready('boom' + e.id)) */
	UFUNCTION(BlueprintCallable, Category="유물|시간", meta=(DisplayName="대상별 쿨다운 확인"))
	bool TryTargetCooldown(FName Key, AActor* Target, float Seconds);
	/** 열쇠를 초만큼 켠다(시연 V.x = t + s) */
	UFUNCTION(BlueprintCallable, Category="유물|시간", meta=(DisplayName="시간 열쇠 켜기"))
	void StartTimerKey(FName Key, float Seconds);
	UFUNCTION(BlueprintPure, Category="유물|시간", meta=(DisplayName="시간 열쇠 켜짐"))
	bool IsTimerKeyActive(FName Key) const;

	// ---------------------------------------------------------------- 세트
	/** 등록된 유물 중 이 세트(DA 태그 Set.<ID>)의 개수 */
	UFUNCTION(BlueprintPure, Category="유물|세트", meta=(DisplayName="세트 개수"))
	int32 GetSetCount(FName SetId) const;
	/** 세트 효과를 실제로 돌릴 유물인가: 개수가 단계 이상이고, 등록된 세트 유물 중 ID가 가장 앞선 것(세트 효과가 두 번 나지 않게) */
	UFUNCTION(BlueprintPure, Category="유물|세트", meta=(DisplayName="세트 효과 담당", DefaultToSelf="Instance"))
	bool IsSetEffectOwner(const UObject* Instance, FName SetId, int32 Stage) const;

	// ---------------------------------------------------------------- 찾기 보조
	/** 플레이어에서 방향으로 부채꼴(시연 inCone: 거리·각도) 안 적 */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="부채꼴 안 적"))
	TArray<AActor*> GetEnemiesInCone(FVector Origin, FVector Direction, float RangePixels, float HalfAngle) const;
	/** 직선 위 적(시연 onLine: 시작점에서 방향으로 길이 안, 폭 안. 적 기준점은 그림 가운데 6px 위) */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="직선 위 적"))
	TArray<AActor*> GetEnemiesOnLine(FVector Origin, FVector Direction, float LengthPixels, float WidthPixels) const;
	/** 전하 상태인 적(시연 alive().filter(charge > 0), 화면 위쪽부터) */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="전하 적 목록"))
	TArray<AActor*> GetChargedEnemies() const;
	/** 끌어당기기(시연 pullE: 대상 쪽으로 min(거리, 떨어진 거리-12px)×7 px/초를 주고 초마다 0.002배로 줄어듦). 벽에 막힌다 */
	UFUNCTION(BlueprintCallable, Category="유물|기반", meta=(DisplayName="적 끌어당기기"))
	void PullEnemy(AActor* Target, FVector Toward, float DistancePixels);
	/** 밀쳐내기(시연 knockE: 반대쪽으로 거리×7 px/초) */
	UFUNCTION(BlueprintCallable, Category="유물|기반", meta=(DisplayName="적 밀쳐내기"))
	void KnockEnemy(AActor* Target, FVector From, float DistancePixels);
	/** 켜진 시간 열쇠를 초만큼 늘린다(꺼져 있으면 그대로) */
	UFUNCTION(BlueprintCallable, Category="유물|시간", meta=(DisplayName="시간 열쇠 늘리기"))
	void ExtendTimerKey(FName Key, float Seconds);
	/** 시간 열쇠의 남은 초 */
	UFUNCTION(BlueprintPure, Category="유물|시간", meta=(DisplayName="시간 열쇠 남은 시간"))
	float GetTimerKeyRemaining(FName Key) const;

	// ---------------------------------------------------------------- 보호막·플레이어(6단계)
	/** 지금 보호막 / 최대 체력 × 100(시연 P.shield, 최대 체력 100 기준) */
	UFUNCTION(BlueprintPure, Category="유물|보호막", meta=(DisplayName="보호막 %"))
	float GetPlayerShieldPercent() const;
	/** 최대 체력의 %만큼 보호막(시연 gainShield: 둘레에 흰 고리) */
	UFUNCTION(BlueprintCallable, Category="유물|보호막", meta=(DisplayName="보호막 얻기(%)"))
	void GainShieldPercent(float Percent, FName RelicId);
	/** 고정 피해(반사·깨진 보호막 비례 등, 공격력 배율 없음·증폭 없음) */
	UFUNCTION(BlueprintCallable, Category="유물|피해", meta=(DisplayName="유물 고정 피해"))
	FARCombatDamageResult ApplyRelicFlatDamage(AActor* Target, float Amount, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind = EARRelicDamageKind::Plain);
	/** 플레이어 스탯 수정 켜기·끄기(출처 이름마다 하나, 영구). 이미 같은 상태면 아무것도 안 함 */
	UFUNCTION(BlueprintCallable, Category="유물|보호막", meta=(DisplayName="플레이어 스탯 켜기"))
	void SetPlayerStat(FName SourceId, EARStatType StatType, float Value, bool bEnable);
	/** 밀려나지 않음(슈퍼아머) 켜기·끄기 */
	UFUNCTION(BlueprintCallable, Category="유물|보호막", meta=(DisplayName="플레이어 슈퍼아머 켜기"))
	void SetPlayerSuperArmor(FName SourceId, bool bEnable);
	/** 여러 적에게 한 번에 유물 피해(+기절, 0이면 없음). 실제로 맞은 적 목록을 돌려준다(실행 노드라 결과가 고정됨) */
	UFUNCTION(BlueprintCallable, Category="유물|피해", meta=(DisplayName="유물 피해 여럿", AutoCreateRefTerm="Targets"))
	TArray<AActor*> ApplyRelicDamageList(const TArray<AActor*>& Targets, float Multiplier, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind, float StunSeconds);
	// ---------------------------------------------------------------- 흡혈·회복(7단계)
	/** 지금 체력 / 최대 체력(0~1) */
	UFUNCTION(BlueprintPure, Category="유물|흡혈", meta=(DisplayName="플레이어 체력 비율"))
	float GetPlayerHealthFraction() const;
	/** 적 체력 비율(0~1) */
	UFUNCTION(BlueprintPure, Category="유물|흡혈", meta=(DisplayName="적 체력 비율"))
	float GetEnemyHealthFraction(AActor* Target) const;
	UFUNCTION(BlueprintPure, Category="유물|흡혈", meta=(DisplayName="적 최대 체력"))
	float GetEnemyMaxHealth(AActor* Target) const;
	/** 위력 = 공격력·주문력 중 큰 값(시연 POW) */
	UFUNCTION(BlueprintPure, Category="유물|피해", meta=(DisplayName="위력"))
	float GetPlayerPower() const;
	/** 체력 회복(시연 heal). 실제로 오른 양을 돌려준다. 최대 체력 증가분이면 회복 이벤트를 내지 않는다(시연 P.hp += n) */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="체력 회복"))
	float HealPlayer(float Amount, FName RelicId, bool bMaxHealthIncrease = false);
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="체력 회복(%)"))
	float HealPlayerPercent(float Percent, FName RelicId);
	/** 흡혈(builds.js lifesteal: 0.22초마다 모아 적에게서 피 구슬이 날아와 회복. 혈맹 2세트면 buff_v8 상한·넘친 피 → 핏빛 칼날) */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="흡혈"))
	void Lifesteal(AActor* Target, float Amount, FName RelicId);
	/** 혈맹 핏빛 칼날 수(최대 5, 다음 공격과 함께 날아감 — 공격 시작 알림 C1 대기) */
	UFUNCTION(BlueprintPure, Category="유물|흡혈", meta=(DisplayName="핏빛 칼날 수"))
	int32 GetBloodBlades() const { return BloodBlades; }
	/** 적(또는 위치)에서 피 구슬이 날아와 도착하면 회복(relics_v7 N041.kill 등) */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="회복 구슬"))
	void HealOrb(FVector From, float FromOffsetY, float Amount, const FString& Color, float Size, float Duration, float Height, FName RelicId);
	/** HUD 자원 바로 구슬이 날아가 도착하면 회복(engine.js gainFrom) */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="HUD로 회복 구슬"))
	void GainFromHud(FVector From, float FromOffsetY, EARRelicHudBar Bar, float Amount, const FString& Color, FName RelicId);
	/** 여러 적에게 고정 피해. 맞은 적 목록 */
	UFUNCTION(BlueprintCallable, Category="유물|피해", meta=(DisplayName="유물 고정 피해 여럿", AutoCreateRefTerm="Targets"))
	TArray<AActor*> ApplyRelicFlatDamageList(const TArray<AActor*>& Targets, float Amount, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind);
	/** 혈맹 3세트: 쓴 체력 + 넘친 흡혈을 꺼내고 0으로(buff_v8 V.spent) */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="쓴 피 꺼내기"))
	float ConsumeBloodSpent() { const float S = BloodSpent; BloodSpent = 0.f; return S; }
	/** 흡혈 상한(혈맹 2세트: 최대 체력의 50%) 비율, 혈맹이 아니면 0 */
	float GetBloodCapFraction() const;
	/** 플레이어 스탯 수정(출처마다 하나, 영구). 값이 바뀌면 다시 건다. bEnable이 거짓이면 뗀다 */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="플레이어 스탯 값"))
	void SetPlayerStatEx(FName SourceId, EARStatType StatType, EARStatModifierOperation Operation, float Value, bool bEnable);
	/** 정해진 시간 동안 플레이어 스탯(같은 출처는 새로 건다) */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="플레이어 스탯 잠시"))
	void ApplyPlayerStatTimed(FName SourceId, EARStatType StatType, EARStatModifierOperation Operation, float Value, float Seconds);
	/** 정해진 시간 동안 무적(시연 P.inv) */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="플레이어 무적"))
	void SetPlayerInvulnerable(FName SourceId, float Seconds);

	// ---------------------------------------------------------------- 구르기(10단계)
	/** 유물끼리 나누는 이름 붙은 개수(수통 온기 등). 상한 0이면 제한 없음. 새 값 */
	UFUNCTION(BlueprintCallable, Category="유물|공용", meta=(DisplayName="개수 더하기"))
	int32 AddRelicCounter(FName Key, int32 Delta, int32 Max = 0);
	/** 적마다 따로 세는 개수(N093 같은 적 5타째 등). 새 값. 0 이하로 내리면 지움 */
	UFUNCTION(BlueprintCallable, Category="유물|공용", meta=(DisplayName="적별 개수 더하기"))
	int32 AddTargetCounter(FName Key, AActor* Target, int32 Delta);
	UFUNCTION(BlueprintPure, Category="유물|공용", meta=(DisplayName="적별 개수"))
	int32 GetTargetCounter(FName Key, AActor* Target) const { return TargetCounters.FindRef(TPair<FName, TWeakObjectPtr<AActor>>(Key, Target)); }
	/** 적별 개수가 1 이상인 살아 있는 적 */
	UFUNCTION(BlueprintPure, Category="유물|공용", meta=(DisplayName="개수 있는 적"))
	TArray<AActor*> GetEnemiesWithTargetCounter(FName Key) const;
	/** 적별 개수가 있는 살아 있는 적을 돌려주고 그 열쇠의 개수를 모두 비움(실행 노드라 결과 고정) */
	UFUNCTION(BlueprintCallable, Category="유물|공용", meta=(DisplayName="적별 개수 모두 꺼내기"))
	TArray<AActor*> ConsumeTargetCounters(FName Key);
	UFUNCTION(BlueprintCallable, Category="유물|공용", meta=(DisplayName="적별 개수 비우기"))
	void ResetTargetCounter(FName Key, AActor* Target) { TargetCounters.Remove(TPair<FName, TWeakObjectPtr<AActor>>(Key, Target)); }
	UFUNCTION(BlueprintPure, Category="유물|공용", meta=(DisplayName="개수"))
	int32 GetRelicCounter(FName Key) const { return Counters.FindRef(Key); }
	// ---------------------------------------------------------------- 공용 기능 대신(유물 쪽, 공용 코드 수정 없음)
	/** 기본 공격 말고 다른 스킬(무기 스킬·액티브 유물)의 남은 쿨다운을 초만큼 줄임(builds.js reduceCds). 이 아이템의 스킬은 뺌 */
	UFUNCTION(BlueprintCallable, Category="유물|기술", meta=(DisplayName="다른 스킬 쿨다운 줄이기"))
	void ReduceSkillCooldowns(float Seconds, FGuid ExcludeItemInstance);
	/** 정해진 시간 동안 쿨다운이 배율만큼 빨리 흐름(N026 순환 물레: 3배) */
	UFUNCTION(BlueprintCallable, Category="유물|기술", meta=(DisplayName="쿨다운 흐름 배속"))
	void SetCooldownFlowRate(float Rate, float Seconds);
	/** 정해진 시간 동안 플레이어가 적과 부딪히지 않고 지나감(캡슐의 적 채널 응답만 겹침으로, 끝나면 원래대로) */
	UFUNCTION(BlueprintCallable, Category="유물|구르기", meta=(DisplayName="적 통과"))
	void SetPlayerPassEnemies(float Seconds);
	UFUNCTION(BlueprintPure, Category="유물|구르기", meta=(DisplayName="적 통과 중"))
	bool IsPassingEnemies() const { return PassUntil > Now(); }
	/** 정해진 시간 동안 기절·속박 면역 */
	UFUNCTION(BlueprintCallable, Category="유물|구르기", meta=(DisplayName="CC 면역"))
	void ApplyPlayerCCImmunity(float Seconds, FName RelicId);
	/** 체력만 깎음(피격 이벤트·보호막·무적 없이, 최소 체력 남김). 실제로 깎은 양 */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="체력 쓰기"))
	float SpendPlayerHealth(float Amount, float MinRemain = 1.f);
	/** 혈맹 3세트가 다음 직접 적중에 갚을 "쓴 피"에 더함(N040·N131 체력 쓰기) */
	UFUNCTION(BlueprintCallable, Category="유물|흡혈", meta=(DisplayName="쓴 피 더하기"))
	void AddBloodSpent(float Amount) { BloodSpent += FMath::Max(0.f, Amount); }
	/** 마지막 무기 적중(시연 P.lastHit) 뒤 지난 초 */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="마지막 적중 뒤 시간"))
	float GetSecondsSinceWeaponHit() const { return (float)(Now() - LastWeaponHitTime); }

	// ---------------------------------------------------------------- 공용 훅으로 하는 것(사용자 허락 2026-11-29)
	/** 확정 치명 규칙(유물 출처별 켜기). 체력 가득 찬 적(N054) / 사냥감(사냥 3세트) / 표식 열쇠의 적(N065) / 모든 적중(N124 은신) */
	UFUNCTION(BlueprintCallable, Category="유물|치명", meta=(DisplayName="확정 치명: 체력 가득"))
	void SetForceCritFullHealth(FName SourceId, bool bOn) { Toggle(CritFullHp, SourceId, bOn); }
	UFUNCTION(BlueprintCallable, Category="유물|치명", meta=(DisplayName="확정 치명: 사냥감"))
	void SetForceCritPrey(FName SourceId, bool bOn) { Toggle(CritPrey, SourceId, bOn); }
	UFUNCTION(BlueprintCallable, Category="유물|치명", meta=(DisplayName="확정 치명: 표식"))
	void SetForceCritMark(FName MarkKey, bool bOn) { Toggle(CritMarks, MarkKey, bOn); }
	/** 은신(N124): 그동안 적은 대상을 잃고 공격하지 않음, 플레이어 모든 적중 확정 치명 */
	UFUNCTION(BlueprintCallable, Category="유물|치명", meta=(DisplayName="은신"))
	void SetPlayerStealth(float Seconds);
	UFUNCTION(BlueprintCallable, Category="유물|치명", meta=(DisplayName="은신 늘리기"))
	void ExtendPlayerStealth(float Seconds) { if (IsPlayerStealthed()) StealthUntil += Seconds; }
	UFUNCTION(BlueprintPure, Category="유물|치명", meta=(DisplayName="은신 중"))
	bool IsPlayerStealthed() const { return StealthUntil > Now(); }
	UFUNCTION(BlueprintPure, Category="유물|치명", meta=(DisplayName="은신 남은 시간"))
	float GetStealthRemaining() const { return FMath::Max(0.f, (float)(StealthUntil - Now())); }
	/** 그로기(공용 그로기 컴포넌트) */
	UFUNCTION(BlueprintCallable, Category="유물|그로기", meta=(DisplayName="고정 그로기 피해"))
	bool ApplyGroggy(AActor* Target, float Amount);
	UFUNCTION(BlueprintCallable, Category="유물|그로기", meta=(DisplayName="즉시 그로기"))
	bool ForceGroggy(AActor* Target);
	UFUNCTION(BlueprintPure, Category="유물|그로기", meta=(DisplayName="그로기 중"))
	bool IsGroggy(AActor* Target) const;
	/** 적중별 그로기 규칙(유물 출처별): 같은 적 연속 무기 적중마다 +25%(최대 5, N016) / 쉬었다 친 한 방 피해 ×1.6·그로기 ×2(N053) */
	UFUNCTION(BlueprintCallable, Category="유물|그로기", meta=(DisplayName="연속 그로기(쐐기)"))
	void SetWedgeRule(bool bOn) { bWedge = bOn; if (!bOn) { WedgeTarget = nullptr; WedgeCount = 0; } }
	UFUNCTION(BlueprintPure, Category="유물|그로기", meta=(DisplayName="쐐기 대상"))
	AActor* GetWedgeTarget() const { return WedgeTarget.Get(); }
	UFUNCTION(BlueprintPure, Category="유물|그로기", meta=(DisplayName="쐐기 수"))
	int32 GetWedgeCount() const { return WedgeCount; }
	UFUNCTION(BlueprintCallable, Category="유물|그로기", meta=(DisplayName="선제 일격(납탄)"))
	void SetLeadHitRule(bool bOn) { bLeadHit = bOn; }
	/** 그로기 적이 받는 피해 배율·그로기 시간 배율(공성 2세트: 1.5·2) */
	UFUNCTION(BlueprintCallable, Category="유물|그로기", meta=(DisplayName="그로기 적 규칙"))
	void SetGroggyRule(float TakenMultiplier, float DurationMultiplier);
	/** 마나 비용(공용 스킬 비용 훅). 다음 마나 스킬 1회 무료(출처별, 쓰면 꺼짐) / 정해진 시간 동안 비용 배율 */
	UFUNCTION(BlueprintCallable, Category="유물|기술", meta=(DisplayName="다음 마나 스킬 무료"))
	void SetNextManaSkillFree(FName SourceId, bool bOn) { Toggle(FreeMana, SourceId, bOn); }
	UFUNCTION(BlueprintPure, Category="유물|기술", meta=(DisplayName="다음 마나 스킬 무료 중"))
	bool IsNextManaSkillFree(FName SourceId) const { return FreeMana.Contains(SourceId); }
	UFUNCTION(BlueprintCallable, Category="유물|기술", meta=(DisplayName="마나 비용 배율"))
	void SetManaCostMultiplier(FName SourceId, float Multiplier, float Seconds);
	/** 마나 스킬 피해 배율(N107 도가니): 마나 스킬을 쓴 뒤 그 스킬의 피해(쓴 뒤 2초 안 플레이어 비유물 피해) */
	UFUNCTION(BlueprintCallable, Category="유물|기술", meta=(DisplayName="마나 스킬 피해 배율"))
	void SetManaSkillDamageMultiplier(float Multiplier, float Seconds) { ManaSkillDmgMul = Multiplier; ManaSkillDmgUntil = Now() + Seconds; }
	// ---------------------------------------------------------------- 0.10.0.7 5부(B 유물) 피해 플래그
	/** N189 로그: 플레이어가 적에게 주는 모든 피해의 최종 배율(출처마다 하나, 1이면 뗀다) */
	void SetPlayerFinalDamageMultiplier(FName SourceId, float Multiplier) { if (FMath::IsNearlyEqual(Multiplier, 1.f)) FinalDamageMuls.Remove(SourceId); else FinalDamageMuls.Add(SourceId, Multiplier); }
	/** N217 flip-flop: 출처가 하나라도 있으면 플레이어 피해는 치명타가 나지 않는다(확정 치명보다 우선, 사용자 Q40) */
	void SetPlayerNoCrit(FName SourceId, bool bOn) { Toggle(NoCritSources, SourceId, bOn); }
	bool IsPlayerNoCrit() const { return NoCritSources.Num() > 0; }
	/** N189: 다음 플레이어 적중(무기·스킬·액티브 직접 피해, 유물 추가 피해 제외)을 확정 치명으로. 한 번 쓰이면 꺼진다 */
	void SetNextHitGuaranteedCrit(FName SourceId, bool bOn) { Toggle(NextHitCrit, SourceId, bOn); }
	bool HasNextHitGuaranteedCrit(FName SourceId) const { return NextHitCrit.Contains(SourceId); }

	/** 피격 무효(N094): 마지막 피격 뒤 QuietSeconds가 지났으면 다음 피격을 무효로 하고 "피격 무효" 방송 */
	UFUNCTION(BlueprintCallable, Category="유물|보호막", meta=(DisplayName="정적 무효"))
	void SetQuietNullify(bool bOn, float QuietSeconds) { bQuietNullify = bOn; QuietNeed = QuietSeconds; }
	UFUNCTION(BlueprintPure, Category="유물|보호막", meta=(DisplayName="마지막 피격 뒤 시간"))
	float GetSecondsSincePlayerHurt() const { return (float)(Now() - LastPlayerHurt); }
	/** CC 막기 횟수(N100): 남아 있으면 기절·속박을 막고 "CC 막음" 방송 */
	UFUNCTION(BlueprintCallable, Category="유물|보호막", meta=(DisplayName="CC 막기 횟수"))
	void SetCCBlockCharges(int32 Charges) { CCBlockCharges = Charges; }
	UFUNCTION(BlueprintPure, Category="유물|보호막", meta=(DisplayName="CC 막기 남음"))
	int32 GetCCBlockCharges() const { return CCBlockCharges; }

	// ---------------------------------------------------------------- 처치 연쇄(11단계)
	/** 적에게 잠시 스탯(같은 출처는 새로 건다, 시연 taken(e) 등) */
	UFUNCTION(BlueprintCallable, Category="유물|처치 연쇄", meta=(DisplayName="적 스탯 잠시"))
	void ApplyEnemyStatTimed(AActor* Target, FName SourceId, EARStatType StatType, EARStatModifierOperation Operation, float Value, float Seconds);
	/** 골드 얻기(상점과 같은 Money 기본값) */
	UFUNCTION(BlueprintCallable, Category="유물|처치 연쇄", meta=(DisplayName="골드 얻기"))
	void GrantGold(int32 Amount);
	/** 트루흐 트루이스의 면도칼 연쇄 중 */
	UFUNCTION(BlueprintPure, Category="유물|처치 연쇄", meta=(DisplayName="면도칼 연쇄 중"))
	bool IsRazorActive() const;

	/** 방어 무시 유물 피해(N122 그림자 단검 250%) */
	UFUNCTION(BlueprintCallable, Category="유물|피해", meta=(DisplayName="유물 피해(방어 무시)"))
	FARCombatDamageResult ApplyRelicDamageIgnoreDefense(AActor* Target, float Multiplier, EARDamageAttribute Attribute, FName RelicId, EARRelicDamageKind Kind);
	/** 지금 무기가 원거리(지팡이)인가 — 공격 따라 하기(시연 copyAttack weapon === 'ranged') */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="원거리 무기"))
	bool IsRangedWeapon() const;
	/** 시험용: 유물(출처 이름)별 누적 피해(X)·회복(Y)·보호막 %(Z) */
	UFUNCTION(BlueprintPure, Category="유물|시험")
	FVector GetTestRelicStats(FName RelicId) const { const FVector* V = TestRelicStats.Find(RelicId); return V ? *V : FVector::ZeroVector; }
	UFUNCTION(BlueprintCallable, Category="유물|시험")
	TArray<FName> GetTestRelicIds() const { TArray<FName> K; TestRelicStats.GetKeys(K); return K; }
	UFUNCTION(BlueprintCallable, Category="유물|시험")
	void ResetTestRelicStats() { TestRelicStats.Reset(); }
	UFUNCTION(BlueprintPure, Category="유물|기술", meta=(DisplayName="마나 비율"))
	float GetPlayerManaFraction() const;
	UFUNCTION(BlueprintPure, Category="유물|구르기", meta=(DisplayName="스태미나 비율"))
	float GetPlayerStaminaFraction() const;
	/** 지금 구르기 스태미나 비용(최종 스탯) */
	UFUNCTION(BlueprintPure, Category="유물|구르기", meta=(DisplayName="구르기 비용"))
	float GetPlayerRollCost() const;
	/** 구르기 거리(px, 최종 스탯) */
	UFUNCTION(BlueprintPure, Category="유물|구르기", meta=(DisplayName="구르기 거리(px)"))
	float GetPlayerRollDistancePixels() const;
	UFUNCTION(BlueprintCallable, Category="유물|구르기", meta=(DisplayName="스태미나 회복"))
	float RestorePlayerStamina(float Amount, FName RelicId);
	UFUNCTION(BlueprintCallable, Category="유물|구르기", meta=(DisplayName="스태미나 가득"))
	void FillPlayerStamina(FName RelicId);
	/** 마지막 구르기 시작 자리·방향(월드) */
	UFUNCTION(BlueprintPure, Category="유물|구르기", meta=(DisplayName="구르기 시작 자리"))
	FVector GetRollStartLocation() const { return RollStartLoc; }
	UFUNCTION(BlueprintPure, Category="유물|구르기", meta=(DisplayName="구르기 방향"))
	FVector GetRollDirection() const { return RollDir; }
	/** 플레이어를 위치에서 멀어지는 쪽으로 px만큼 밀어냄(벽에 막힘, 시연 N060 바람) */
	UFUNCTION(BlueprintCallable, Category="유물|구르기", meta=(DisplayName="플레이어 밀려남"))
	FVector PushPlayerAway(FVector From, float DistancePixels);
	/** 적에게서 가장 먼 갈 수 있는 자리로 순간이동(relics_v7 N126: 후보 16곳 중 가장 가까운 적이 가장 먼 곳). 이동했으면 새 자리 */
	UFUNCTION(BlueprintCallable, Category="유물|구르기", meta=(DisplayName="포위 밖 순간이동"))
	bool TeleportAwayFromEnemies(FVector& NewLocation);
	/** 플레이어가 움직이는 중(달리기·구르기) */
	UFUNCTION(BlueprintPure, Category="유물|구르기", meta=(DisplayName="움직이는 중"))
	bool IsPlayerMoving() const;

	UFUNCTION(BlueprintPure, Category="유물|보호막", meta=(DisplayName="플레이어 최대 체력"))
	float GetPlayerMaxHealth() const;
	/** 받은 피해 결과의 공격자(살아 있는 적일 때만, 아니면 None) */
	UFUNCTION(BlueprintPure, Category="유물|피해", meta=(DisplayName="피해 공격자"))
	AActor* GetDamageAttacker(const FARCombatDamageResult& Result) const;
	/** 받은 피해 전체(보호막 + 체력) */
	UFUNCTION(BlueprintPure, Category="유물|피해", meta=(DisplayName="받은 피해량"))
	static float GetDamageAmount(const FARCombatDamageResult& Result) { return (float)Result.FinalDamage; }
	/** 이 피해를 보호막이 받았는가(맞기 전에 보호막이 있었음, 시연 hurt의 P.shield > 0) */
	UFUNCTION(BlueprintPure, Category="유물|피해", meta=(DisplayName="보호막이 받음"))
	static bool DidShieldAbsorb(const FARCombatDamageResult& Result) { return Result.ShieldDamage > 0; }
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="구르는 중"))
	bool IsPlayerRolling() const;
	/** 플레이어가 위치에서 반경 px 안인가 */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="플레이어 범위 안"))
	bool IsPlayerInside(FVector Center, float RadiusPixels) const;

	/** 살아 있는 적 중 무작위 하나(시연 es[floor(rnd(0, n))]). 없으면 None */
	UFUNCTION(BlueprintCallable, Category="유물|찾기", meta=(DisplayName="무작위 적"))
	AActor* GetRandomEnemy() const;

	/** 가장 가까운 적 하나(범위 px, 0이면 무제한). 없으면 None */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="가장 가까운 적"))
	AActor* GetNearestEnemy(FVector From, float RangePixels, AActor* Exclude) const;
	/** 한 대상을 빼고 반경 안 적 모두에게 유물 피해(시연 for (o of within) if (o !== e)) */
	UFUNCTION(BlueprintCallable, Category="유물|피해", meta=(DisplayName="유물 범위 피해(하나 제외)"))
	int32 ApplyRelicAreaDamageExcept(FVector Center, float RadiusPixels, float Multiplier, EARDamageAttribute Attribute, FName RelicId, AActor* Exclude, EARRelicDamageKind Kind);
	/** 플레이어가 바라보는 방향(움직임 → 앞) */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="플레이어 방향"))
	FVector GetPlayerFacing() const;
	/** 시연 px만큼 옮긴 위치(오른쪽 +X, 아래 +Y) */
	UFUNCTION(BlueprintPure, Category="유물|찾기", meta=(DisplayName="시연 px만큼 옮기기"))
	static FVector OffsetByPixels(FVector Location, float DX, float DY);

	// ---------------------------------------------------------------- 사냥감
	/** 사냥감 지정. 상한(기본 1, 사냥 세트 4개 2)을 넘으면 가장 오래된 사냥감이 풀린다. 새로 지정되면 참 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|사냥감", meta=(DisplayName="사냥감 지정"))
	bool MarkPrey(AActor* Target, int32 Cap = 1);
	UFUNCTION(BlueprintPure, Category="유물|기반|사냥감", meta=(DisplayName="사냥감인가"))
	bool IsPrey(AActor* Target) const;
	/** 죽은 뒤에도 처치 이벤트 안에서는 참(시연 wasPrey) */
	UFUNCTION(BlueprintPure, Category="유물|기반|사냥감", meta=(DisplayName="사냥감이었나"))
	bool WasPrey(AActor* Target) const;
	UFUNCTION(BlueprintPure, Category="유물|기반|사냥감", meta=(DisplayName="사냥감 목록"))
	TArray<AActor*> GetPreys() const;

	// ---------------------------------------------------------------- 혼불
	/** 혼불 하나를 그 자리에서 합류시킨다(상한 기본 3). 0이 아닌 수명(초)이면 지나서 사라진다. 더하면 참 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|혼불", meta=(DisplayName="혼불 더하기"))
	bool AddWisp(FVector Location, int32 Cap = 3, float LifeSeconds = 0.f);
	/** 하나 터뜨려 없앤다(시연 N029: 마지막 혼불). 있었으면 참, 그 자리를 돌려준다 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|혼불", meta=(DisplayName="혼불 하나 쓰기"))
	bool ConsumeWisp(FVector& Location);
	/** 공전 중인 혼불을 가까운 적부터 차례로 보낸다(시연 N030). 보낸 혼불 자리 목록을 돌려준다 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|혼불", meta=(DisplayName="혼불 날리기"))
	TArray<FVector> LaunchOrbitingWisps(bool bPierce);
	/** 혼불 상한(builds.js wcap: 3 + 혼불 랜턴 3) */
	UFUNCTION(BlueprintPure, Category="유물|기반|혼불", meta=(DisplayName="혼불 상한"))
	int32 GetWispCap() const { return 3 + WispCapBonus; }
	UFUNCTION(BlueprintCallable, Category="유물|기반|혼불", meta=(DisplayName="혼불 상한 더하기"))
	void SetWispCapBonus(int32 Bonus) { WispCapBonus = Bonus; }
	/** 혼불 5세트 큰 혼불 폭발(builds.js: 고리 10→38, 반경 38px 위력의 60%, 그 폭발로 죽은 적마다 혼불 2개) */
	UFUNCTION(BlueprintCallable, Category="유물|기반|혼불", meta=(DisplayName="큰 혼불 폭발"))
	void WispBigBurst(FVector Location);
	UFUNCTION(BlueprintPure, Category="유물|기반|혼불", meta=(DisplayName="혼불 수"))
	int32 GetWispCount() const { return Wisps.Num(); }
	UFUNCTION(BlueprintPure, Category="유물|기반|혼불", meta=(DisplayName="혼불 목록"))
	TArray<FARRelicWisp> GetWisps() const { return Wisps; }

	// ---------------------------------------------------------------- 음표
	/** 음표 더하기(상한 기본 4). 새 개수 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|음표", meta=(DisplayName="음표 더하기"))
	int32 AddNotes(int32 Amount = 1, int32 Cap = 4);
	/** 모두 쓰기. 쓴 음표 자리(월드)를 돌려준다 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|음표", meta=(DisplayName="음표 모두 쓰기"))
	TArray<FVector> ConsumeNotes();
	UFUNCTION(BlueprintPure, Category="유물|기반|음표", meta=(DisplayName="음표 수"))
	int32 GetNoteCount() const { return Notes.Num(); }
	// ---------------------------------------------------------------- 성가(8단계)
	/** 음표 더하기(relics_v7 addNoteN): 상한 4(성가 3세트 6). 성가 5세트면 6개에서 합창 5초(8초마다), 성가 2세트면 가득 찰 때 자동 음파 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|음표", meta=(DisplayName="음표 쌓기"))
	int32 AddSongNotes(int32 Amount = 1);
	/** 음표 상한(성가 3세트 6, 아니면 4) */
	UFUNCTION(BlueprintPure, Category="유물|기반|음표", meta=(DisplayName="음표 상한"))
	int32 GetNoteCap() const;
	/** 음파(builds.js noteWave): 음표마다 사방으로 음표 투사체(위력의 40%, 관통), 고리·타격감, 음표 비움 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|음표", meta=(DisplayName="음파"))
	void NoteWave();
	/** 음표 쓰기(relics_v7 useNotes): 화음 수정이 있으면 음파, 아니면 흩어짐 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|음표", meta=(DisplayName="음표 쓰기"))
	void UseNotes();
	/** 화음 수정(N036): 음표를 쓸 때 음파 */
	UFUNCTION(BlueprintCallable, Category="유물|기반|음표", meta=(DisplayName="음표 쓰면 음파"))
	void SetNoteWaveOnUse(bool bOn) { bNoteWaveOnUse = bOn; }
	UFUNCTION(BlueprintPure, Category="유물|기반|음표", meta=(DisplayName="합창 중"))
	bool IsChorusActive() const { return ChorusUntil > Now(); }

	/** 무기 적중이 끊긴 뒤 음표가 흩어지기 시작하는 시간(시연 2초, 성가 3개 4초) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="유물|기반|음표", meta=(DisplayName="음표 유지 시간")) float NoteHoldSeconds = 2.f;

	// ---------------------------------------------------------------- 좌표 변환(시연 px ↔ 월드)
	static FVector2D WorldToDemo(const FVector& World) { return FVector2D(World.Y / UnitsPerPixel, -World.X / UnitsPerPixel); }
	FVector DemoToWorld(const FVector2D& Demo) const;
	/** 음표 시연 px 좌표(그리기용) */
	const TArray<FVector2D>& GetNotePositions() const { return Notes; }
	/** 마지막 무기 적중 시각(시연 P.lastHit) */
	double GetLastWeaponHitTime() const { return LastWeaponHitTime; }
	AARPlayerCharacter* GetPlayer() const;
	double Now() const;

	/** 시험용: 상태 규칙만 시간 dt만큼 진행(피해·기절 없이) */
	void AdvanceStatesForTest(float DeltaTime) { SimTime += DeltaTime; AdvanceEnemyStates(DeltaTime, false); AdvancePlayerSide(DeltaTime); }
	FARRelicEnemyState& StateForTest(AActor* Target) { return EnemyStates.FindOrAdd(Target); }
	/** 시험용: 스킬 비용 훅 한 번 */
	void SkillCostForTest(const class UARLoadoutItemInstance* Item, FName SkillId, struct FARResourceCost& Cost) { HandleSkillCost(Item, SkillId, Cost); }
	/** 연출이 매 프레임 읽는 적 상태 */
	const TMap<TWeakObjectPtr<AActor>, FARRelicEnemyState>& GetEnemyStatesNative() const { return EnemyStates; }
	/** 사냥감 목록(연출용) */
	const TArray<TWeakObjectPtr<AActor>>& GetPreysNative() const { return Preys; }
	const TArray<FARRelicWisp>& GetWispsNative() const { return Wisps; }
	bool IsEnemyActor(const AActor* Actor) const { return IsEnemy(Actor); }

	static float GetWeaponRelicOnHitScale(const FARSourceInfo& Source);
	void DispatchCombatHit(UARCombatSubsystem& Combat, AActor* Subject, const FARCombatDamageResult& Result);
	float GetActiveOnHitDamageScale() const { return ActiveOnHitDamageScale; }
	void WithOnHitDamageScale(float Scale, TFunctionRef<void()> Callback);
	void ApplyOnHitDamageScale(FARCombatDamageRequest& Request) const;

private:
	float ActiveOnHitDamageScale = 1.0f;
	UFUNCTION() void HandleDamageHit(AActor* Subject, const FARCombatDamageResult& Result);
	UFUNCTION() void HandleDamageReceived(AActor* Subject, const FARCombatDamageResult& Result);
	UFUNCTION() void HandleDamageEvaded(AActor* Subject, const FARCombatDamageResult& Result);
	UFUNCTION() void HandleDamageBlocked(AActor* Subject, const FARCombatDamageResult& Result);
	UFUNCTION() void HandleShieldBroken(AActor* Target, float PreviousShield, EARResourceChangeReason Reason);
	UFUNCTION() void HandleRoomCleared(const struct FARMapContext& Context, class UARMapRoomDefinition* Room);
	UFUNCTION() void HandleRoomEntered(const struct FARMapContext& Context, class UARMapRoomDefinition* Room);
	/** 0.11.0.1 E1: 방을 넘어가면 유물이 월드에 만든 것(연출·투사체·소환물·짧은 그림·VFX 서브시스템의 방 범위 목록·N117 군기)을 모두 지운다.
	 *  남기는 것: 플레이어를 따라가는 연출(오라·스윗 스팟 고리), N179 우왕이 본체 */
	void ClearRoomScopedRelicWorld();
	UFUNCTION() void HandleHealthRestored(AActor* Target, float Applied, const FARSourceInfo& Source, EARHealthRestoreCause Cause);

	void BindPlayer();
	FARRelicHitInfo MakeHitInfo(const FARCombatDamageResult& Result) const;
	bool IsEnemy(const AActor* Actor) const;
	void AdvanceEnemyStates(float DeltaTime, bool bApplyEffects);
	void AdvancePlayerSide(float DeltaTime);
	void AdvanceWisps(float DeltaTime);
	FVector2D WispHome(int32 Index) const;
	FVector2D PlayerDemo() const;
	void ForgetEnemy(AActor* Target);

	TMap<TWeakObjectPtr<AActor>, FARRelicEnemyState> EnemyStates;
	TArray<TWeakObjectPtr<AActor>> Preys;
	struct FBoostArea { int32 Id; FVector2D P; double R; double Until; bool bAllElements = false; };
	TMap<FName, TMap<TWeakObjectPtr<AActor>, double>> Marks;
	/** 원소 2배 구역 안이면 2(아니면 1) */
	int32 ElementBoost(const AActor* Target) const;
	TArray<FBoostArea> BoostAreas;
	int32 NextBoostId = 1;
	TMap<FName, double> Cooldowns;
	TMap<FName, TMap<TWeakObjectPtr<AActor>, double>> TargetCooldowns;
	struct FPendingFreeze { TWeakObjectPtr<AActor> Target; double At; float Seconds; };
	TArray<FPendingFreeze> PendingFreezes;
	struct FDisplace { TWeakObjectPtr<AActor> Target; FVector2D V; };
	TArray<FDisplace> Displaces;
	TSet<FName> PlayerStats;
	TMap<FName, FARSuperArmorHandle> PlayerArmor;
	bool bRoomBound = false;
	TMap<FName, float> PlayerStatValues;
	float StealAcc = 0.f, StealPend = 0.f, BloodOver = 0.f, BloodSpent = 0.f;
	int32 BloodBlades = 0;
	TMap<FName, int32> SetCounts;
	void RefreshSetCounts();
	FVector2D EnemyDemo(const AActor* A) const;
	/** 처치 이벤트가 끝날 때까지 남기는 직전 사냥감(시연 wasPrey) */
	TArray<TWeakObjectPtr<AActor>> RecentlyDeadPreys;
	TArray<FARRelicWisp> Wisps;
	TArray<FVector2D> Notes;
	double ChorusUntil = -100.0;
	bool bNoteWaveOnUse = false;
	int32 NextWispId = 1;
	int32 WispCapBonus = 0;
	TMap<FName, int32> Counters;
	UFUNCTION() void HandleSkillsChanged();
	UFUNCTION() void HandleManaChanged(AActor* Target, float Current, float Maximum, float Delta, EARResourceChangeReason Reason, const FARSourceInfo& Source);
	UFUNCTION() void HandleStaminaChanged(AActor* Target, float Current, float Maximum, float Delta, EARResourceChangeReason Reason, const FARSourceInfo& Source);
	TWeakObjectPtr<class UARManaComponent> BoundMana;
	static void Toggle(TSet<FName>& Set, FName Key, bool bOn) { if (bOn) Set.Add(Key); else Set.Remove(Key); }
	void HandleModifyDamage(struct FARCombatDamageRequest& Request);
	void HandlePreApplyDamage(const struct FARCombatDamageRequest& Request, FARCombatDamageResult& Result);
	void HandlePreCC(AActor* Target, EARCrowdControlType Type, float Duration, bool& bBlock);
	void HandleSkillCost(const class UARLoadoutItemInstance* Item, FName SkillId, struct FARResourceCost& Cost);
	void UpdateGroggyWatch();
	FDelegateHandle ModifyHandle, PreApplyHandle, CCHandle, CostHandle;
	TSet<FName> CritFullHp, CritPrey, CritMarks, FreeMana;
	TMap<FName, float> FinalDamageMuls; // 0.10.0.7 5부
	TSet<FName> NoCritSources, NextHitCrit; // 0.10.0.7 5부
	TMap<FName, TPair<float, double>> ManaCostMul;
	double StealthUntil = -100, ManaSkillDmgUntil = -100, LastPlayerHurt = -100, LastManaSkillAt = -100;
	float ManaSkillDmgMul = 1.f, GroggyTakenMul = 1.f, GroggyTimeMul = 1.f, QuietNeed = 5.f;
	bool bWedge = false, bLeadHit = false, bQuietNullify = false, bSuppressBlockedDodge = false;
	TWeakObjectPtr<AActor> WedgeTarget; int32 WedgeCount = 0;
	int32 CCBlockCharges = 0;
	bool bNextIgnoreDefense = false;
	EARRelicDamageScale NextScale = EARRelicDamageScale::Adaptive; // 0.10.0.7 5부 ApplyRelicDamageScaled
	TMap<FName, FVector> TestRelicStats;  // 시험용: 유물별 피해·회복·보호막(%)
	void TrackRelic(FName RelicId, int32 Axis, float V) { if (V > 0 && !RelicId.IsNone()) TestRelicStats.FindOrAdd(RelicId)[Axis] += V; }
	TSet<TWeakObjectPtr<AActor>> LeadTargets, GroggySeen;
	TMap<TWeakObjectPtr<AActor>, TPair<float, float>> GroggyTimeBase;
	TWeakObjectPtr<class UARStaminaComponent> BoundStamina;
	TMap<FGuid, float> SkillRemaining;
	TWeakObjectPtr<class UARLoadoutComponent> BoundLoadout;
	double FlowUntil = -100, PassUntil = -100; float FlowRate = 1.f; bool bPassApplied = false;
	TEnumAsByte<ECollisionChannel> PassChannel = ECC_Pawn; TEnumAsByte<ECollisionResponse> PassOld = ECR_Block;
	TMap<TPair<FName, TWeakObjectPtr<AActor>>, int32> TargetCounters;
	FVector RollStartLoc = FVector::ZeroVector, RollDir = FVector::ForwardVector;

	TWeakObjectPtr<AARPlayerCharacter> BoundPlayer;
	TWeakObjectPtr<UARHealthComponent> BoundHealth;
	bool bWasRolling = false;
	double LastWeaponHitTime = -1000.0;
	double NextPoisonTick = 0.0;
	double NextNoteFade = 0.0;
	/** 시험 중 플레이어 없이 시연 좌표 기준점을 쓸 때 */
	FVector2D FallbackPlayerDemo = FVector2D::ZeroVector;
	double SimTime = 0.0;
};
