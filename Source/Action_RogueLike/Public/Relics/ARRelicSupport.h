// 0.10.0.7 5부 묶음 0: B 유물 공용 장치.
// - 적중 카운터(N146 티끌 · 3묶음 N156·N163·N184·N187·N188·N191·N201): 키마다 전체·대상별·연속 적중 수. 세는 법은 사용자 Q09(대상마다 1회).
// - 지속 회복(N150 · N080식 갱신), 지속시간이 있는 보호막, 구급 세트(S15) 2단계, S07 소환물(N152 터렛).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Subsystems/WorldSubsystem.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "Relics/ARRelicFx.h"
#include "ARRelicSupport.generated.h"

class UPaperFlipbookComponent;
class UARRelicFxDefinition;

UCLASS()
class ACTION_ROGUELIKE_API UARRelicSupportSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()
public:
	/** 구급 세트 2단계(세트_효과.md): 구급 유물로 회복하면 5초 동안 최대 체력 20% 보호막 */
	static constexpr const TCHAR* FirstAidSetId = TEXT("S15");
	static constexpr float FirstAidShieldPercent = 20.f;
	static constexpr float FirstAidShieldSeconds = 5.f;

	static UARRelicSupportSubsystem* Get(const UObject* WorldContext);
	/** 0.10.0.7 5부 N156 네 번째 메아리: 적중 효과를 다시 보내는 동안 적중 카운터는 세지 않는다(사용자 Q10) */
	static bool GIgnoreHitCounting;
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;

	// ---------------------------------------------------------------- 적중 카운터
	/** 적중 1회를 센다(한 공격이 적 3명을 맞히면 3번 부른다). 키 전체 누적 수를 돌려준다 */
	UFUNCTION(BlueprintCallable, Category="유물 5부|적중 카운터", meta=(DisplayName="적중 카운터 더하기"))
	int32 AddHitCount(FName Key, AActor* Target);
	/** 센 뒤 누적 수가 N의 배수면 true(N146 10회마다) */
	UFUNCTION(BlueprintCallable, Category="유물 5부|적중 카운터", meta=(DisplayName="적중 카운터 더하고 N회째"))
	bool AddHitCountEvery(FName Key, AActor* Target, int32 Every, int32& Count);
	UFUNCTION(BlueprintPure, Category="유물 5부|적중 카운터", meta=(DisplayName="적중 카운터 값"))
	int32 GetHitCount(FName Key) const { return Totals.FindRef(Key); }
	UFUNCTION(BlueprintPure, Category="유물 5부|적중 카운터", meta=(DisplayName="대상별 적중 카운터 값"))
	int32 GetTargetHitCount(FName Key, AActor* Target) const;
	/** 같은 대상 연속 적중 수(다른 대상이면 1부터) */
	UFUNCTION(BlueprintCallable, Category="유물 5부|적중 카운터", meta=(DisplayName="연속 적중 더하기"))
	int32 AddConsecutiveHit(FName Key, AActor* Target);
	UFUNCTION(BlueprintCallable, Category="유물 5부|적중 카운터", meta=(DisplayName="적중 카운터 초기화"))
	void ResetHitCount(FName Key);

	// ---------------------------------------------------------------- 회복·보호막
	/** 간격마다 최대 체력의 %를 회복한다(틱 수만큼). 같은 키로 다시 부르면 처음부터 새로(겹치지 않음) */
	UFUNCTION(BlueprintCallable, Category="유물 5부|회복", meta=(DisplayName="지속 회복 시작"))
	void StartHealOverTime(FName Key, float PercentOfMaxHealth, float Interval, int32 Ticks, FName RelicId);
	UFUNCTION(BlueprintPure, Category="유물 5부|회복", meta=(DisplayName="지속 회복 남은 틱"))
	int32 GetHealOverTimeTicksLeft(FName Key) const;
	/** 잃은 체력의 %를 즉시 회복한다. 회복량을 돌려준다 */
	UFUNCTION(BlueprintCallable, Category="유물 5부|회복", meta=(DisplayName="잃은 체력 % 회복"))
	float HealMissingPercent(float Percent, FName RelicId);
	/** 최대 체력의 %만큼, 초 동안 보호막(같은 출처는 교체) */
	UFUNCTION(BlueprintCallable, Category="유물 5부|보호막", meta=(DisplayName="보호막 얻기(%·초)"))
	void GainShieldPercentTimed(float Percent, float Seconds, FName SourceId);
	/** 구급 유물의 회복이 일어났다(패시브 구급 유물이 부른다. 액티브는 사용 때 자동) → 구급 2세트면 보호막 */
	UFUNCTION(BlueprintCallable, Category="유물 5부|회복", meta=(DisplayName="구급 회복 알림"))
	void NotifyFirstAidHeal(FName RelicId);
	int32 GetFirstAidShieldCount() const { return FirstAidShields; }

	// ---------------------------------------------------------------- 소환물(S07)
	/** N152 터렛: 플레이어 앞 거리(cm)에 설치. 수명·간격·사거리·탄은 인자대로 */
	UFUNCTION(BlueprintCallable, Category="유물 5부|소환", meta=(DisplayName="터렛 소환"))
	class AARRelicSummon* SpawnTurret(const UARRelicFxDefinition* Definition, float ForwardCm, float LifeSeconds, float FireInterval, float RangeCm, const TArray<FARRelicShotSpec>& Shots, FName SummonSoundId);

private:
	UFUNCTION() void HandleSkillUsed(FName SkillId, int32 ActiveRelicSlot);
	TMap<FName, int32> Totals;
	TMap<FName, TMap<TWeakObjectPtr<AActor>, int32>> PerTarget;
	struct FStreak { TWeakObjectPtr<AActor> Target; int32 Count = 0; };
	TMap<FName, FStreak> Streaks;
	struct FHot { FTimerHandle Timer; int32 Left = 0; float Percent = 0.f; FName RelicId; };
	TMap<FName, FHot> Hots;
	int32 FirstAidShields = 0;
	void TickHot(FName Key);
};

/** S07 소환물(N152 터렛): 맞지 않고 길을 막지 않는다(사용자 Q16). 피해는 적중이 아니다(사용자 Q08: 소환물 피해 = 일반 피해). */
UCLASS(NotBlueprintable, NotPlaceable)
class ACTION_ROGUELIKE_API AARRelicSummon : public AActor
{
	GENERATED_BODY()
public:
	AARRelicSummon();
	void Setup(const UARRelicFxDefinition* InDefinition, float InLife, float InInterval, float InRangeCm, const TArray<FARRelicShotSpec>& InShots);
	virtual void Tick(float DeltaSeconds) override;
	int32 GetShotsFired() const { return ShotsFired; }
	float GetLifeLeft() const { return Life - Age; }
	FName GetFacingKey() const { return Facing; }
	/** 방향(월드) → 8방향 본체 키(body_E 등). 화면 오른쪽 = +Y, 위 = +X */
	static FName FacingKeyFor(const FVector& Direction);
	/** 다음 탄 번호(0부터, 번갈아) */
	static int32 ShotIndex(int32 Fired, int32 Count) { return Count > 0 ? Fired % Count : 0; }
private:
	UPROPERTY(Transient) TObjectPtr<const UARRelicFxDefinition> Definition;
	UPROPERTY(Transient) TObjectPtr<UPaperFlipbookComponent> BodyComp;
	TArray<FARRelicShotSpec> Shots;
	float Life = 8.f, Interval = 1.f, RangeCm = 1000.f, Age = 0.f, NextShot = 0.f;
	int32 ShotsFired = 0;
	FName Facing = TEXT("body_S");
	void Face(const FVector& Direction);
	void Place();
};

/** BP에서 서브시스템을 꺼내지 않고 바로 부르는 노드(유물 BP를 짧게). */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicSupportLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	UFUNCTION(BlueprintCallable, Category="유물 5부", meta=(WorldContext="WorldContext", DisplayName="적중 세고 N회째"))
	static bool RelicHitEvery(const UObject* WorldContext, FName Key, AActor* Target, int32 Every, int32& Count);
	UFUNCTION(BlueprintCallable, Category="유물 5부", meta=(WorldContext="WorldContext", DisplayName="잃은 체력 % 회복(유물)"))
	static float RelicHealMissingPercent(const UObject* WorldContext, float Percent, FName RelicId);
	UFUNCTION(BlueprintCallable, Category="유물 5부", meta=(WorldContext="WorldContext", DisplayName="지속 회복 시작(유물)"))
	static void RelicStartHealOverTime(const UObject* WorldContext, FName Key, float PercentOfMaxHealth, float Interval, int32 Ticks, FName RelicId);
	/** 두 탄을 번갈아 쏘는 터렛(N152: SP 50% 마법 → AP 50% 물리) */
	UFUNCTION(BlueprintCallable, Category="유물 5부", meta=(WorldContext="WorldContext", DisplayName="터렛 소환(두 탄 번갈아)"))
	static AARRelicSummon* RelicSpawnTurret(const UObject* WorldContext, const UARRelicFxDefinition* Definition, FName RelicId, float ForwardCm, float LifeSeconds, float FireInterval, float RangeCm,
		float Multiplier, EARRelicDamageScale FirstScale, EARDamageAttribute FirstAttribute, FName FirstPart, EARRelicDamageScale SecondScale, EARDamageAttribute SecondAttribute, FName SecondPart, FName SummonSoundId);
};
