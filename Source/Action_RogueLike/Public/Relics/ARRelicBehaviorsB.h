// 0.10.0.7 5부(남은 83종): B 유물 동작. 로직은 C++, DA는 값·문구·태그만 갖는다(작업 방식 7절).
// 유물마다 UARLoadoutItemInstance 자식 클래스 하나를 DA "런타임 동작 클래스"로 바로 쓴다(그래프 없는 런타임 BP를 만들지 않는다).
// 수치는 유물_서류_초안.md(밸런스 6차)와 계획서 14-0 ★ 결정 그대로다. 각 클래스 주석에 서류 줄을 적었다.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "Foundation/Items/ARLoadoutItemInstance.h"
#include "Foundation/Combat/ARDamageTypes.h"
#include "Relics/ARRelicCombatHub.h"
#include "ARRelicBehaviorsB.generated.h"

class UARRelicFxDefinition;
class AARRelicFxPlayer;
class UARRelicRuleSubsystem;
class UARRelicSupportSubsystem;
class UPaperFlipbookComponent;
class UPaperFlipbook;

/** 지속 피해 한 건(N158 · N173 · N206). 대상·키마다 하나, 다시 걸면 시간만 갱신(겹치지 않음) */
struct FARRelicBDot
{
	TWeakObjectPtr<AActor> Target;
	FName RelicId;
	float Multiplier = 0.f;
	EARRelicDamageScale Scale = EARRelicDamageScale::Adaptive;
	EARDamageAttribute Attribute = EARDamageAttribute::Magic;
	float Interval = .5f;
	float Left = 0.f;
	float NextTick = 0.f;
	FName LoopPart;
	FName OffPart;
	TWeakObjectPtr<AARRelicFxPlayer> Loop;
};

/** B 유물 공용 상태: 지속 피해, 시간 느림·정지(N192·N193), 스킬 잠금(N193), 정밀 고리(N164·N224·N225). */
UCLASS()
class ACTION_ROGUELIKE_API UARRelicBSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	static UARRelicBSubsystem* Get(const UObject* WorldContext);
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	/** 지속 피해(겹치지 않고 시간만 갱신). LoopPart/OffPart는 그 유물 연출 정의의 파트(비우면 없음) */
	void ApplyDot(AActor* Target, FName RelicId, float Multiplier, EARRelicDamageScale Scale, EARDamageAttribute Attribute, float Interval, float Duration, FName OnPart, FName LoopPart, FName OffPart);
	int32 GetDotCount(FName RelicId) const;

	/** 나를 뺀 세상 배속(N192 0.5 · N193 거의 0). 사용자 Q27: 적·적 투사체·적 연출이 느려지고 플레이어·플레이어 투사체·소환물은 정상 */
	void StartWorldSlow(FName SourceId, float Rate, float Seconds);
	void StopWorldSlow(FName SourceId);
	float GetWorldSlowRate() const;

	/** N193: 그동안 무기·스킬·유물 사용 불가(이동·구르기만) */
	void BlockSkills(FName SourceId, float Seconds, const UARLoadoutItemInstance* Exempt = nullptr);
	void UnblockSkills(FName SourceId);
	bool AreSkillsBlocked() const;

	/** 정밀 고리: 가진 정밀 유물이 있으면 고리 1벌(사용자 계획 4절: 여러 개여도 1벌) */
	void RefreshPrecisionRing();
	/** 정밀 거리 적중 연출(8방향 hit_). 같은 적중에 여러 정밀 유물이 불러도 한 번 */
	void PlayPrecisionHit(AActor* Target);

	/** 시간 정지·느림 대상인가(플레이어 쪽이 아님) */
	bool ShouldSlowActor(const AActor* Actor) const;

private:
	TArray<FARRelicBDot> Dots;
	TMap<FName, TPair<float, double>> Slows; // 출처 → (배속, 끝나는 시각)
	TMap<FName, double> SkillBlocks;
	TMap<FName, TWeakObjectPtr<const UARLoadoutItemInstance>> SkillBlockExempt;
	TSet<TWeakObjectPtr<AActor>> SlowedActors;
	TWeakObjectPtr<AARRelicFxPlayer> Ring;
	uint64 LastPrecisionFrame = 0;
	double Now() const;
	void ApplySlowToWorld();
	void HandleCanExecute(const UARLoadoutItemInstance* Instance, const struct FARSkillDefinition& Skill, bool& bBlock);
	FDelegateHandle CanExecuteHandle;
	TWeakObjectPtr<class UARLoadoutComponent> BoundLoadout;
};

/**
 * B 유물 동작 공통 바탕. 등록되면 허브·규칙 이벤트에 붙고, 없어지면 뗀다.
 * 유물 ID(N###)는 DA 이름에서 읽는다. 연출은 DA_RelicFx_N###의 파트를 쓴다.
 */
UCLASS(Abstract, NotBlueprintable)
class ACTION_ROGUELIKE_API UARRelicBehaviorB : public UARLoadoutItemInstance
{
	GENERATED_BODY()
public:
	virtual void NativeItemFirstAcquired() override;
	virtual void NativeItemRegistered() override;
	virtual void NativeItemUnregistered(EARItemRemovalReason Reason) override;
	virtual void NativeExecuteItemSkill(FName SkillId, FARActionHandle ActionHandle) override;
	virtual void NativeItemSkillInputReleased(FName SkillId, FARActionHandle ActionHandle) override;
	virtual void NativeItemSkillInputCancelled(FName SkillId, FARActionHandle ActionHandle) override;
	virtual void NativeItemSkillCancelled(FName SkillId, FARActionHandle ActionHandle, EARActionCancelReason Reason) override;
	virtual bool CanExecuteItemSkill_Implementation(FName SkillId, FGameplayTag& FailureTag) const override;
	/** 0.10.0.7 5부 후속: 액티브 칸 게이지(0~1, 음수 = 없음). 쿨타임이 아니라 사용을 막지 않는다(N206 되받이칼 스택) */
	virtual float GetSlotGauge() const { return -1.f; }

	FName RelicId() const;

protected:
	// ------------------------------------------------ 덮어쓸 곳
	virtual void OnRegistered() {}
	virtual void OnRemoved(EARItemRemovalReason Reason) {}
	virtual void OnFirstAcquired() {}
	virtual void OnHit(const FARRelicHitInfo& Hit) {}
	virtual void OnDamaged(const FARCombatDamageResult& Result) {}
	virtual void OnDodged(const FARCombatDamageResult& Result) {}
	virtual void OnCombatEnter() {}
	virtual void OnCombatClear(bool bTookHealthDamage) {}
	virtual void OnAnySkillUsed(FName SkillId, int32 ActiveRelicSlot) {}
	virtual void OnGoldChanged(int32 OldGold, int32 NewGold) {}
	virtual void OnTickBehavior(float DeltaSeconds) {}
	virtual void OnSkill(FARActionHandle Handle) { EndSkillAction(Handle); }
	virtual void OnSkillReleased(FARActionHandle Handle) {}
	virtual void OnSkillInterrupted(FARActionHandle Handle) {}
	virtual bool CanUseSkill() const { return true; }
	/** 0이면 틱 없음 */
	float TickInterval = 0.f;

	// ------------------------------------------------ 도우미
	UARRelicCombatHub* Hub() const;
	UARRelicRuleSubsystem* Rules() const;
	UARRelicSupportSubsystem* Support() const;
	UARRelicBSubsystem* BSys() const;
	AARPlayerCharacter* Player() const { return GetItemOwner(); }
	UARRelicFxDefinition* FxDef() const;
	AARRelicFxPlayer* Play(FName PartOrGroup, AActor* Target = nullptr, FVector Location = FVector::ZeroVector, FVector Direction = FVector::ZeroVector) const;
	void Aura(bool bOn, FName Key = NAME_None) const;
	FName SkillId() const;
	FName Key(const TCHAR* Suffix) const { return FName(*(RelicId().ToString() + TEXT(".") + Suffix)); }
	void EndSkillAction(FARActionHandle Handle) const;
	/** 쿨타임을 지금부터 다시(기본 초에 쿨타임 감소를 적용, 0이면 바로 준비) */
	void SetCooldown(float BaseSeconds);
	double Now() const;
	FVector Aim() const;
	FVector Center() const;
	float MaxHealth() const;
	float HealthFraction() const;
	/** 적중으로 세는 것(사용자 Q08·Q09): 깊이 0(무기·무기 스킬·액티브 직접 피해). 유물 추가 피해·소환물·지속 피해는 아님. N156 메아리 중에는 세지 않는다 */
	static bool IsCountedHit(const FARRelicHitInfo& Hit);
	/** 적중 효과를 일으키는 적중(메아리 N156이 다시 보낸 것 포함). 적중 횟수를 세는 유물은 IsCountedHit(메아리 제외) */
	static bool IsEffectHit(const FARRelicHitInfo& Hit);
	/** 시간 동안 플레이어 스탯(같은 키는 새로 건다) */
	void TimedStat(const TCHAR* Suffix, EARStatType Stat, EARStatModifierOperation Op, float Value, float Seconds) const;
	/** 가진 동안 켜고 끄는 스탯(같은 키는 값을 바꾼다) */
	void HeldStat(const TCHAR* Suffix, EARStatType Stat, EARStatModifierOperation Op, float Value, bool bOn) const;
	void TimedGuaranteedEvasion(float Seconds) const;
	void TimedSuperArmor(float Seconds);
	void TimedCCImmunity(float Seconds);
	/** 경직 판정(서류_규칙: 이 값 이상의 경직 저항이 있는 적에게는 CC가 들어가지 않는다) */
	static bool PassesStaggerCheck(AActor* Enemy, float Check);
	/** 플레이어 자신에게 공허 피해(N202·N203 없앨 때 대가) */
	void VoidSelfDamage(float Amount) const;

	/** Q48 잔상: 현재 플레이어 프레임을 칠해 남긴다 */
	void Ghost() const;

	/** N156 메아리 중(적중 효과를 다시 보낼 때) */
	static bool GIsEchoingHit;

private:
	UFUNCTION() void HandleHit(const FARRelicHitInfo& Hit);
	UFUNCTION() void HandleDamaged(const FARCombatDamageResult& Result);
	UFUNCTION() void HandleDodged(const FARCombatDamageResult& Result);
	UFUNCTION() void HandleCombatEnter();
	UFUNCTION() void HandleCombatClear(bool bTookHealthDamage);
	UFUNCTION() void HandleSkillUsed(FName InSkillId, int32 ActiveRelicSlot);
	UFUNCTION() void HandleGold(int32 OldGold, int32 NewGold);
	void HandleTick();
	FTimerHandle TickTimer;
	double LastTickAt = 0.0;
	mutable TWeakObjectPtr<UARRelicFxDefinition> CachedFx;
};

// =====================================================================================================================
// 패시브

/** N136 아이러니: 체력 피해 없이 전투방 클리어 → 최대 체력 15% 회복(perfect) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N136 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnCombatClear(bool bTook) override; };

/** N142 1회용 갑옷: 처음 얻을 때 줄지 않는 보호막 100(Q14: 깨질 때까지, 없애도 남음, 다시 얻으면 안 줌) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N142 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnFirstAcquired() override; };

/** N147 자가수술대: 체력 30% 이하로 전투방 클리어 → 최대 체력 15% 회복(구급) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N147 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnCombatClear(bool bTook) override; };

/** N149 갑부의 검: 골드 300 이상이면 오라(수치는 DA 동적 스탯) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N149 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnRegistered() override; virtual void OnRemoved(EARItemRemovalReason R) override; virtual void OnGoldChanged(int32 O, int32 N) override; };

/** N154 정찰 갑옷: 전투방 입장 → 10초 최대 체력 25% 보호막 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N154 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnCombatEnter() override; };

/** N155 소기조성: 전투방 입장 → 10초 이속 +20%·공속 +20·주는 피해 +10%·방어력 3종 +30, 보호막 20%(10초), 오라 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N155 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnCombatEnter() override; virtual void OnRemoved(EARItemRemovalReason R) override; FTimerHandle Off; };

/** N156 네 번째 메아리: 무기 적중 4회마다 그 적중의 적중 효과를 1회 더(Q10: 세기는 다시 하지 않음) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N156 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; int32 Count = 0; };

/** N157 흡혈귀: 전투방 입장 → 최대 체력 10% 회복(흡수·받는 피해는 DA) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N157 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnCombatEnter() override; };

/** N158 절대 집중 보주: 체력 70% 이상일 때 적중 → 3초 0.5초마다 SP 25% 마법 지속 피해(갱신) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N158 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; };

/** N159 빛의 망토: 액티브 유물 사용 → 3초 이속 +25%·저지불가·슈퍼아머, 간격 10초 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N159 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnAnySkillUsed(FName S, int32 Slot) override; double Ready = 0.0; };

/** N162 금강불괴!: 1.5초 동안 몸 중심 이동 10cm 미만(Q18) → 움직일 때까지 받는 피해 70% 감소(곱누적) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N162 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N162() { TickInterval = .05f; } protected: virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; FVector Anchor = FVector::ZeroVector; float Still = 0.f; bool bOn = false; bool bInit = false; };

/** N163 칼날 소나기: 공속 +100. 적중 3회 뒤 꺼지고 5초 뒤 다시 켜짐 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N163 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnRegistered() override; virtual void OnRemoved(EARItemRemovalReason R) override; virtual void OnHit(const FARRelicHitInfo& Hit) override; void SetOn(bool b); bool bOn = false; int32 Count = 0; FTimerHandle Back; };

/** N164·N224·N225 스위트 스팟 공용: 정밀 고리 표시 + 거리 적중 연출 */
UCLASS(Abstract) class ACTION_ROGUELIKE_API UARRelicB_Sweet : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnRegistered() override; virtual void OnRemoved(EARItemRemovalReason R) override; virtual void OnHit(const FARRelicHitInfo& Hit) override; virtual void OnSweetHit(AActor* Target) {} };
/** N164 sword: 피해는 DA 거리 조건(250~350cm, 적응형 50%). 여기서는 고리·연출만 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N164 : public UARRelicB_Sweet { GENERATED_BODY() };
/** N224 shield: 거리 적중 → 2.5초 최대 체력 5% 보호막, 간격 5초 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N224 : public UARRelicB_Sweet { GENERATED_BODY() protected: virtual void OnSweetHit(AActor* Target) override; double Ready = 0.0; };
/** N225 Swiftness: 거리 적중 → 2초 이속 +20%·공속 +20(갱신) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N225 : public UARRelicB_Sweet { GENERATED_BODY() protected: virtual void OnSweetHit(AActor* Target) override; };

/** N168 B 정의의 조각: 받은 체력 피해 누적 100마다 체력 20 회복 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N168 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnDamaged(const FARCombatDamageResult& R) override; float Sum = 0.f; };

/** N173 낙인: 적중 → 2초 0.5초마다 적응형 15% 화염 지속 피해(낙인 고유, 갱신, Q19) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N173 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; };

/** N174 마탄: 적중 → 현재 마나 10% 소비, 쓴 마나 1당 SP 10% 마법 추가 피해, 간격 3초 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N174 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; double Ready = 0.0; };

/** N175 생명의 파동: 적중 → 내 현재 체력 30% 물리 추가 피해, 간격 0.5초 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N175 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; double Ready = 0.0; };

/** N183 대기만성: 전투방 입장 15초 뒤 → 클리어까지 이속 +20%·공속 +20·주는 피해 +10%·방어력 3종 +30, 보호막 20%(20초) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N183 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnCombatEnter() override; virtual void OnCombatClear(bool bTook) override; virtual void OnRemoved(EARItemRemovalReason R) override; void Power(bool bOn); FTimerHandle Wait; bool bOn = false; };

/** N184 난입: 적중 3회 → 3초 확정 회피·이속 +30%·슈퍼아머·저지불가, 간격 15초(Q09: 간격 중엔 세지 않음) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N184 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; int32 Count = 0; double Ready = 0.0; };

/** N185 약자멸시: 체력 50% 이하 적 적중 → AP 500% 물리 추가 피해(치명 가능), 간격 15초. Q46: 준비되면 대상 표식 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N185 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N185() { TickInterval = .25f; } protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; void ClearMarks(); double Ready = 0.0; TMap<TWeakObjectPtr<AActor>, TWeakObjectPtr<AARRelicFxPlayer>> Marks; };

/** N187·N188 적중 스택 공용: 적중마다 5초 갱신, 최대 6. Q47: 칸이 찰 때마다 소리 +1반음 */
UCLASS(Abstract) class ACTION_ROGUELIKE_API UARRelicB_Stack : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_Stack() { TickInterval = .1f; } protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; virtual void Apply(int32 N) {} void ShowStacks(); int32 Stacks = 0; double Expire = 0.0; };
/** N187 치명적속도: 스택당 공속 +7, 6스택 사거리 +10 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N187 : public UARRelicB_Stack { GENERATED_BODY() protected: virtual void Apply(int32 N) override; };
/** N188 정복자: 스택당 AP·SP +3, 6스택 흡수 +50 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N188 : public UARRelicB_Stack { GENERATED_BODY() protected: virtual void Apply(int32 N) override; };

/** N189 로그: 주는 피해 최종 ×0.7, 5초 무적중 → 다음 적중 확정 치명, 치명 적중 → 2초 이속 +40% */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N189 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N189() { TickInterval = .1f; } protected: virtual void OnRegistered() override; virtual void OnRemoved(EARItemRemovalReason R) override; virtual void OnHit(const FARRelicHitInfo& Hit) override; virtual void OnTickBehavior(float Dt) override; double LastHit = 0.0; TWeakObjectPtr<AARRelicFxPlayer> ReadyFx; };

/** N190 돌진: 수치는 DA 스탯. 구르는 동안 잔상(Q48)·흙먼지 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N190 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N190() { TickInterval = .05f; } protected: virtual void OnRegistered() override; virtual void OnRemoved(EARItemRemovalReason R) override; virtual void OnTickBehavior(float Dt) override; UFUNCTION() void HandleRoll(FVector Direction); UFUNCTION() void HandleRollEnd(); bool bRolling = false; };

/** N191 결투: 같은 적 연속 적중 3회마다 적응형 80% 물리 추가 피해(Q09: 한 공격은 첫 대상 기준) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N191 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; uint64 LastFrame = 0; TWeakObjectPtr<AActor> Target; int32 Count = 0; };

/** N198 폭풍의 결집: 수치는 DA 무작위 능력치(전투방 매초 2개, 방 20회, 클리어까지). 여기서는 오라 lv1~3(Q30: 1~6·7~13·14~20회)과 bolt */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N198 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N198() { TickInterval = .1f; } protected: virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; int32 Level = 0; int32 Shown = 0; TWeakObjectPtr<AARRelicFxPlayer> Loop; };

/** N201 종언: 같은 적 적중 44회마다(적마다) 4,444 공허 피해 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N201 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnHit(const FARRelicHitInfo& Hit) override; };

/** N202 천사와의 거래: 100처치 변환은 DA(1-C). 100회 전에 버리면 최대 체력 50% 공허 피해. 변환 때 transform */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N202 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnRemoved(EARItemRemovalReason R) override; };

/** N199 복사: 처음 얻을 때 복제 화면(제거 화면 재사용). 고른 유물을 하나 더 얻고 이 유물은 부서진다(Q31). */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N199 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnFirstAcquired() override; };
/** N203 악마와의 거래: 처음 얻을 때 0~N개 고르는 제거 화면. 피격 6회 칸 −1·빈칸 없으면 즉사는 DA(1-C). 버리면 최대 체력 50% 공허 피해 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N203 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnFirstAcquired() override; virtual void OnRemoved(EARItemRemovalReason R) override; };

/** N210 천사의 가호: 사망 막음은 DA(1-C). 부서질 때 revive */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N210 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnRemoved(EARItemRemovalReason R) override; };

/** N217 flip-flop: 치명타가 나지 않는다(Q40: 치명 금지가 이김) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N217 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnRegistered() override; virtual void OnRemoved(EARItemRemovalReason R) override; };

/** N221 관성: 1초마다 이속 +5(최대 +150), 체력 피해를 받으면 처음부터 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N221 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N221() { TickInterval = 1.f; } protected: virtual void OnTickBehavior(float Dt) override; virtual void OnDamaged(const FARCombatDamageResult& R) override; virtual void OnRemoved(EARItemRemovalReason R) override; float Bonus = 0.f; };

/** N223 완벽의 왕관: 수치는 DA 무작위 능력치(무피해 클리어, 가진 동안). 무피해 클리어 때 perfect */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N223 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnCombatClear(bool bTook) override; };

// =====================================================================================================================
// 액티브

/** N176 골참육단: 최대 체력 2.5% 영구 감소(쓸 때 최대 체력 기준 합, Q20: 1 아래로는 불가) → 줄어든 최대 체력 7.5% 회복 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N176 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnSkill(FARActionHandle H) override; virtual bool CanUseSkill() const override; };

/** N178 돈자루: 조준 방향 직선(폭 100cm·800cm, Q22) 적 모두에게 보유 골드 × 8 물리 피해(적중) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N178 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnSkill(FARActionHandle H) override; };

/** N181 유리칼: 0.5초 누르기(범위 표시) → 선딜·후딜대로 부채꼴 282°·400cm 층×500 방어 무시·치명 없음 → 부서짐. 0.5초 전에 떼면 취소(Q52) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N181 : public UARRelicBehaviorB { GENERATED_BODY() public: /** 1.0.1.1.2(Q9): 층별 피해 500 · 2,000 · 4,000 · 4,000(5층 이상 4,000) */ static float DamageForFloor(int32 Floor); protected: virtual void OnSkill(FARActionHandle H) override; virtual void OnSkillReleased(FARActionHandle H) override; virtual void OnSkillInterrupted(FARActionHandle H) override; virtual void OnRemoved(EARItemRemovalReason R) override; void Strike(); void ClearPreview(); FARActionHandle Held; FTimerHandle Charge; bool bStruck = false; UPROPERTY(Transient) TObjectPtr<UPaperFlipbookComponent> Preview; UPROPERTY(Transient) TObjectPtr<AActor> PreviewActor; };

/** N192 아드레날린: 전투방 15초 무피격으로 게이지(방을 나가도 유지, Q27) → 7초 나를 뺀 세상 50%.
 *  12-15 사용자: 게이지는 따로 그리지 않고 액티브 칸 쿨타임으로 보인다(15초 쿨, 전투방 밖에서는 멈춤, 피격하면 다시 15초). */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N192 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N192() { TickInterval = .1f; } float GetGauge() const { return Gauge; } protected: virtual void OnTickBehavior(float Dt) override; virtual void OnDamaged(const FARCombatDamageResult& R) override; virtual void OnSkill(FARActionHandle H) override; virtual void OnRemoved(EARItemRemovalReason R) override; void ResetGauge(); float Gauge = 0.f; bool bPrimed = false; FTimerHandle End; TWeakObjectPtr<AARRelicFxPlayer> Pulse; };

/** N193 시간의 모래시계: 5초 나를 뺀 모든 것 정지, 그동안 이동·구르기만 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N193 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnSkill(FARActionHandle H) override; virtual void OnRemoved(EARItemRemovalReason R) override; FTimerHandle End; TWeakObjectPtr<AARRelicFxPlayer> Loop; };

/** N194 구급상자: 잃은 체력 35% + 10초 1초마다 1%(다시 쓰면 새로) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N194 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnSkill(FARActionHandle H) override; };

/** N195 정당한 영광: 4초 무적·이속 +50%(이동만) → 다시 누름·4초·100cm 안 적 0.7초 → 250cm AP 500%, 둔화 30%(판정 30)·기절(판정 20) 3초 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N195 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N195() { TickInterval = .05f; } protected: virtual void OnRegistered() override; virtual void OnSkill(FARActionHandle H) override; virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; void Explode(); void ModifyCost(const UARLoadoutItemInstance* Instance, FName InSkillId, FARResourceCost& Cost); FDelegateHandle CostHandle; bool bRunning = false; double StartAt = 0.0; float Near = 0.f; FARActionHandle Run; TWeakObjectPtr<AARRelicFxPlayer> Loop; TWeakObjectPtr<AARRelicFxPlayer> Fuse; void Tint(bool bOn); bool bTinted = false; FLinearColor SavedColor = FLinearColor::White; FLinearColor WrittenColor = FLinearColor::White; };

/** N196 결계: 시전 자리(Q29) 500cm 10초. 안의 적 0.5초마다 SP 12.5% 마법 지속 피해, 보호막 10%(10초), 안에서 적응형 최종 +15%·공속 +15. 끝난 뒤 쿨 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N196 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N196() { TickInterval = .1f; } protected: virtual void OnSkill(FARActionHandle H) override; virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; virtual bool CanUseSkill() const override { return !bActive; } void Finish(); bool bActive = false; FVector At = FVector::ZeroVector; double EndAt = 0.0; double NextTick = 0.0; bool bInside = false; TWeakObjectPtr<AARRelicFxPlayer> Loop; };

/** N197 불사르기: 켜기/끄기. 1초마다 125cm SP 25% 화염 지속 피해, 최대 마나 3%/초, 모자라면·기절·사망·없앰 때 꺼짐 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N197 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N197() { TickInterval = .1f; } protected: virtual void OnSkill(FARActionHandle H) override; virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; void SetOn(bool b); bool bOn = false; double NextTick = 0.0; TWeakObjectPtr<AARRelicFxPlayer> AuraLoop; };

/** N204 스펙트럼: 모으기(charge 0.583초: 뒤 마법진 빨·초·파 빛이 프리즘으로 모임) 뒤, 누르는 동안 레이저 2,400cm(벽에서 끊김)·폭 64cm 관통(Q34),
 *  0.25초마다 SP 100%, 초당 마나 20, 이속 −50%. 프리즘은 조준 방향으로 돌고 레이저는 프리즘 끝(피벗 52px 앞)에 붙는다. 떼면 쿨(12-15 사용자) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N204 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N204() { TickInterval = .02f; } static constexpr float RangeCm = 2400.f; protected: virtual void OnSkill(FARActionHandle H) override; virtual void OnSkillReleased(FARActionHandle H) override; virtual void OnSkillInterrupted(FARActionHandle H) override; virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; void Stop(); void Fire(); void PlaceBeam(); bool bOn = false; bool bFiring = false; double FireAt = 0.0; double NextTick = 0.0; float BeamLen = 0.f; FVector BeamFrom = FVector::ZeroVector; FARActionHandle Held; TWeakObjectPtr<AARRelicFxPlayer> Rig; TWeakObjectPtr<AARRelicFxPlayer> BeamBody; TWeakObjectPtr<AARRelicFxPlayer> BeamTip; };

/** N205 난무: 누르는 동안 0.5초마다 1,000cm 안 가장 가까운 적의 동→남→서→북 자리로 순간이동(그 자리가 벽이면 적 위)해 검풍(반경 120cm, Q35) AP 150%,
 *  확정 회피, 초당 스태미나 20, 이동·구르기 불가(DA). 주변 적이 없으면 못 쓰고, 쓰는 중 적이 없어지면 끝나고 쿨(12-15 사용자) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N205 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N205() { TickInterval = .05f; } static constexpr float RangeCm = 1000.f; protected: virtual bool CanUseSkill() const override; virtual void OnSkill(FARActionHandle H) override; virtual void OnSkillReleased(FARActionHandle H) override; virtual void OnSkillInterrupted(FARActionHandle H) override; virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; void Stop(); bool Cut(); bool bOn = false; int32 Side = 0; double NextCut = 0.0; FARActionHandle Held; TWeakObjectPtr<AARRelicFxPlayer> Evade; };

/** N206 되받이 칼 -역류-: 켜면 구르기 키가 패링(Q36). 패링 0.4초 확정 회피 → 이어서 0.3초 받는 피해 50% 감소(1.0.1.1.2), 앞 0.4초에 피하면 성공: 쿨 초기화·스태미나 20·스택 +1. 10스택에 쓰면 돌진 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N206 : public UARRelicBehaviorB { GENERATED_BODY() public: /** 1.0.1.1.2(Q2·Q3·Q4): 확정 회피 0.4초(성공 판정 구간) → 받는 피해 50% 감소 0.3초, 패링 쿨 0.7초, 10스택 돌진 AP 1500% */ static constexpr float EvadeSeconds = .4f; static constexpr float GuardSeconds = .3f; static constexpr double ParryCooldown = .7; static constexpr float DashAttackPower = 15.f; int32 GetStacks() const { return Stacks; } bool IsOn() const { return bOn; } virtual float GetSlotGauge() const override { return IsRegistered() ? FMath::Clamp(Stacks / 10.f, 0.f, 1.f) : -1.f; } protected: virtual void OnSkill(FARActionHandle H) override; virtual void OnDodged(const FARCombatDamageResult& R) override; virtual void OnDamaged(const FARCombatDamageResult& R) override; virtual void OnRemoved(EARItemRemovalReason R) override; void SetOn(bool b); bool Parry(); void ParrySuccess(); void Dash(FARActionHandle H); void ShowStacks(); bool bOn = false; int32 Stacks = 0; double ParryUntil = 0.0; double ParryReady = 0.0; bool bParrySucceeded = false; FTimerHandle GuardDelay; };

/** N207 의료용 키트: 잃은 체력 50% 회복, 런 동안 회복력 +5(Q37), 1회 → N194(DA 다 쓰면 바뀔 유물) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N207 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnSkill(FARActionHandle H) override; };

/** N208 무적버튼: 7초 무적(1.0.1.1.2 Q10, 층마다 1회는 DA), 끝 3초 전 warn(Q38) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N208 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnSkill(FARActionHandle H) override; virtual void OnRemoved(EARItemRemovalReason R) override; FTimerHandle Warn; FTimerHandle End; TWeakObjectPtr<AARRelicFxPlayer> Loop; TWeakObjectPtr<AARRelicFxPlayer> WarnLoop; };

/** N209 이계의 반자동 심판자: 1,500cm 첫 적(Q39)에 9,999 공허 피해(치명 없음), 17회는 DA */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N209 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnSkill(FARActionHandle H) override; };

/** N219 루인 랜스: 1초 모으기(이동 불가, Q41) → 끝날 때 조준 방향으로 구르기 거리 × 3, 폭 100cm 돌진(확정 회피) AP 300%, 방어력 −50% 15초 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N219 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N219() { TickInterval = .02f; } protected: virtual void OnSkill(FARActionHandle H) override; virtual void OnTickBehavior(float Dt) override; virtual void OnRemoved(EARItemRemovalReason R) override; void Dash(FARActionHandle H); void HitAlong(const FVector& From, const FVector& To); FTimerHandle Charge; TWeakObjectPtr<AARRelicFxPlayer> Loop; TWeakObjectPtr<AARRelicFxPlayer> ChargeFx; bool bCharging = false; bool bDashing = false; double DashEnd = 0.0; FVector DashDir = FVector::ZeroVector; FVector LastAt = FVector::ZeroVector; UPROPERTY(Transient) TArray<TObjectPtr<AActor>> Struck; };

/** N220 순간이동: 마우스 위치(같은 방, Q42). 벽 속·바닥 밖이면 플레이어 쪽으로 당겨 가장 가까운 설 수 있는 곳. 높이(Z)는 그대로(12-15) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N220 : public UARRelicBehaviorB { GENERATED_BODY() protected: virtual void OnSkill(FARActionHandle H) override; };

/** N222 마력포: 현재 마나 33%(DA 비용)를 써서 폭 200cm, 사거리 스탯 × 9cm 직선에 (쓴 마나 × 0.15 × SP) 마법 피해(최대 적응형 600%). 방어력 −33%·경직 피해 30(경직되면 7초 둔화 −33%). 마나 1 미만 불가(Q43) */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N222 : public UARRelicBehaviorB { GENERATED_BODY() public: UARRelicB_N222() { TickInterval = .02f; } protected: virtual void OnSkill(FARActionHandle H) override; virtual bool CanUseSkill() const override; virtual void OnRegistered() override; virtual void OnRemoved(EARItemRemovalReason R) override; virtual void OnTickBehavior(float Dt) override; UFUNCTION() void HandleMana(float Amount); void Fire(); float LastSpent = 0.f; double LastSpentAt = -10.0; bool bCharging = false; double FireAt = 0.0; float Mult = 0.f; FARActionHandle Held; TWeakObjectPtr<AARRelicFxPlayer> ChargeFx; };

/** N179 우왕-좌왕 소환수(S07, 상태 기계): 우왕이(대기·돌진) → 좌왕이(떨어짐) → 주움 */
UCLASS(NotBlueprintable, NotPlaceable)
class ACTION_ROGUELIKE_API AARRelicWanderer : public AActor
{
	GENERATED_BODY()
public:
	enum class EState : uint8 { Idle, Dash, Dazed, Cooldown };
	AARRelicWanderer();
	void Setup(class UARRelicB_N179* InOwner);
	virtual void Tick(float DeltaSeconds) override;
	/** 눌러서 바로 돌진(준비되어 있으면, 조준 방향) */
	bool DashNow();
	void ReturnToPlayer();
	EState GetState() const { return State; }
	static FName FacingKey(const FVector& Direction);
private:
	TWeakObjectPtr<class UARRelicB_N179> OwnerRelic;
	UPROPERTY(Transient) TObjectPtr<UPaperFlipbookComponent> Body;
	EState State = EState::Idle;
	FVector Velocity = FVector::ZeroVector;
	float Travelled = 0.f;
	float NextAuto = 5.f;
	float Timer = 0.f;
	FName Facing;
	TWeakObjectPtr<AARRelicFxPlayer> DazedFx;
	/** 1.0.3.1: 떨어진 좌왕이 발밑 '줍기 가능' 노란 고리(pickup 묶음). 줍거나 돌아가면 끈다 */
	TWeakObjectPtr<AARRelicFxPlayer> PickupFx;
	void ClearDazedFx();
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	void StartDash(const FVector& Direction);
	void Fall(AActor* HitEnemy);
	/** 몸 그림: 돌진 wang_dash_방향, 움직임 wang_walk_방향, 섬 wang_idle */
	void Face(const FVector& Direction, bool bDash, bool bMoving);
	void SetBody(FName Key, bool bLoop);
	FVector FollowPoint() const;
	/** 12-15 사용자: 플레이어 둘레를 돌아다님(멈춘 뒤 다음 자리) */
	FVector RoamTarget = FVector::ZeroVector;
	float RoamWait = 0.f;
	bool bRoamSet = false;
	void PickRoam();
	/** 0.11.0.1 E4: 벽에 막혀 못 움직인 누적 시간(초) */
	float StuckTime = 0.f;
	void TeleportToPlayer();
};

/** N179 우왕-좌왕: 자동 돌진(약 5초, 800cm 안 적, 800cm — Q23 600·400cm를 12-15 사용자 요청으로 늘림) AP 100%(소환물 피해, 적중 아님 Q08). 부딪히면 좌왕이 → 주우면 4초 보호막 15%·보상(방마다 1회) → 4초 뒤 다시 */
UCLASS() class ACTION_ROGUELIKE_API UARRelicB_N179 : public UARRelicBehaviorB
{
	GENERATED_BODY()
public:
	void NotifyPickedUp(const FVector& At);
	void NotifyDashHit(AActor* Enemy);
	AARRelicFxPlayer* NotifyFell(AActor* Body);
	/** 1.0.3.1: 떨어졌을 때 줍기 가능 고리(pickup 묶음)를 좌왕이에 붙여 켠다 */
	AARRelicFxPlayer* NotifyPickupReady(AActor* Body);
	UPaperFlipbook* BodyFlipbook(FName Key) const;
protected:
	virtual void OnRegistered() override;
	virtual void OnRemoved(EARItemRemovalReason R) override;
	virtual void OnSkill(FARActionHandle H) override;
	UFUNCTION() void HandleRoomEntered();
	TWeakObjectPtr<AARRelicWanderer> Wanderer;
};
