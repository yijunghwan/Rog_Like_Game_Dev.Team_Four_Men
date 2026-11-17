# BP_BossBase 내부 구조

> 보스 공통 부모(부모 = BP_EnemyBase). 2026-11-10 사용자 붙여넣기 기준. 경로 `/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase`.
> 변수: bPhase2, Phase2HpRatio(0.6), Phase2GroggyTime(2.0 임시), GroggyFlipbook, SavedFlipbook, GroggyTimer, SummonedActors. 함수: OnPhase2Start(비움, 자식 오버라이드), RegisterSummon, KillSummons.

> **2026-11-16 현재:** 4보스 CDO `bPhase2 = true`, `Phase2HpRatio 0` → Evt_HealthChanged 조건이 성립하지 않아 EnterPhase2·전환 그로기·OnPhase2Start(늑대 포효)가 실행되지 않음(페이즈 없음). 스킬 선택 = FindUsableAttack 오버라이드(오래 안 쓴 것 우선), 잠금 = SkillLocks 1.5, OnAttackRelease 앞 GridStrike/BulletStrike(엑셀 패턴 시트, 현재 지정 없음). 수치·규칙 전체는 Docs/Content/Enemies/Art/ENEMY_SKILL_TABLE.html.

## EventGraph

### Event BeginPlay

```text
N1 Event BeginPlay
    → N2
N2 Parent: BeginPlay (BP_EnemyBase)
    → N3
N3 Bind Event to OnHealthChanged
    Target ← GetHealthComponent()
    Event ← Create Event(Evt_HealthChanged)
```

### Evt_HealthChanged (Target, CurrentHealth, MaxHealth, Delta, Reason)

```text
N1 Evt_HealthChanged
    → N2
N2 Branch
    Condition ← AND( NOT(bPhase2), CurrentHealth > 0, CurrentHealth ÷ MaxHealth <= Phase2HpRatio )
    true → EnterPhase2
```

### EnterPhase2 (Custom Event)

```text
N1 EnterPhase2
    → N2
N2 Set bPhase2 ← true
    → N3
N3 Set SavedFlipbook ← Sprite.GetFlipbook()
    → N4
N4 IsValid(GroggyFlipbook)
    Is Valid → N5
    Is Not Valid → (연결 없음 — 2026-11-10 확인: N6으로 연결 필요)
N5 Sprite.SetFlipbook(GroggyFlipbook)
    → N6
N6 ApplyCrowdControl(Target=Self, Stun, Duration=Phase2GroggyTime, bAffectedByTenacity=false)
    → N7
N7 SetTimerByEvent(Evt_EndPhase2Groggy, Time=Phase2GroggyTime, Looping=false)
    → N8
N8 Set GroggyTimer ← [N7].ReturnValue
```

### Evt_EndPhase2Groggy

```text
N1 Evt_EndPhase2Groggy
    → N2
N2 IsValid(SavedFlipbook)
    Is Valid → Sprite.SetFlipbook(SavedFlipbook) → N3
    Is Not Valid → N3
N3 OnPhase2Start
```

### Event On Groggy Gauge Depleted (2026-11-14 Claude, setup_boss_groggy.py)

```text
N1 Event On Groggy Gauge Depleted   (C++는 알림만, 자동 기절 없음)
    → N2
N2 Branch  Condition ← IsDead(GetHealthComponent())
    true → (없음)
    false → N3
N3 Branch  Condition ← K2_IsTimerActiveHandle(GroggyTimer)   (2페이즈 그로기 중)
    true → GetStaggerComponent().ResetGroggyGauge(-1)
    false → N4
N4 ApplyCrowdControl(Target=Self, Stun, Duration=GroggyStunTime, bAffectedByTenacity=false)
    → N5
N5 K2_SetTimerDelegate(Evt_EndGaugeGroggy, Time=GroggyStunTime) → Set GaugeGroggyTimer
```

### Evt_EndGaugeGroggy

```text
N1 Evt_EndGaugeGroggy → GetStaggerComponent().ResetGroggyGauge(-1)   (가득 채우고 잠금 해제)
```

디테일: StaggerComponent `Use Groggy Gauge` = true(CDO). 게이지 값은 자식 보스 BaseStats(MaxGroggy·GroggyRecoveryDelay·GroggyRecoveryPerSecond).

### 스킬 사용 제한 (2026-11-14 Claude, setup_boss_skill_gate.py)

```text
변수: SkillIds(Name[]), SkillFirstDelays(Real[]), SkillLocks(Real[])  — 같은 순서의 병렬 배열, 없는 공격 = 기본(제한 없음)
      CombatWatchTimer(TimerHandle), LockUntil(Real)

PushAttackReady(Id, Cooldown, ReadyAt)
    T = ReadyAt − Cooldown
    Branch( NOT Map_Find(LastAttackTimes, Id).found OR T > 찾은 값 ) → Map_Add(LastAttackTimes, Id, T)
    (FindUsableAttack은 Now − LastAttackTimes[Id] >= Cooldown일 때 사용 → ReadyAt부터 사용 가능)

Event BeginPlay … Bind OnHealthChanged → K2_SetTimerDelegate(Evt_WatchCombat, 0.25, Looping) → Set CombatWatchTimer
Evt_WatchCombat → IsValid(TargetActor) → ClearAndInvalidateTimer(CombatWatchTimer)
    → ForEach Attacks: i = Find(SkillIds, AttackId) ≥ 0 → PushAttackReady(AttackId, Cooldown, Now + SkillFirstDelays[i])

OnAttackCleanup (오버라이드, 후딜 끝·취소 때 호출)
    Parent → IsValidIndex(Attacks, CurrentAttackIndex) → i = Find(SkillIds, 끝난 AttackId) ≥ 0
    → LockUntil = Now + SkillLocks[i] → ForEach Attacks(스킬만) PushAttackReady(AttackId, Cooldown, LockUntil)
```

## 사용자 제작 패턴 (2026-11-15 Claude, setup_boss_grid_strike.py / setup_boss_bullet_strike.py)

값은 엑셀 `패턴`·`탄막` 시트 → balance_to_json.py → apply_enemy_balance.py로 각 보스 CDO에 들어감(BP에서 직접 고치지 말 것).

```
GridStrike (Attack) → bUsed
    Array_Clear(GridPickList) → ForEach GridSkills: == Attack.AttackId → Array_Add(GridPickList, i)
    → 비었으면 Return false
    → 첫 사용이면 GridCenter = GetFloorLocation, bGridCenterSet = true
    → 무작위 i: Cells = GridCells[i] (81글자) → ForLoop 0..80: d = 글자 숫자 > 0
        → SpawnActor BP_BossTelegraph(상자, 칸 크기 = GridHalf×2/9, Duration = GridWarn[i] + (d−1)×GridBeat[i])
        → SpawnActor BP_CoreBlast(같은 칸 중심, Radius = 칸×0.62, Attack) → TrackSpawnedEffect
    → Return true

BulletStrike (Attack) → bUsed
    Array_Clear(BulletPatPickList) → ForEach BulletPatSkills: == AttackId → Add → 비었으면 Return false
    → BulletPatPickId = BulletPatIds[무작위 줄]
    → ForEach 줄(BulletPatIds == PickId): ForLoop r < BulletPatRepeat
        → SpawnActor BP_BossBulletWave(Boss = self, Attack, Count, StartAngle = Start + r×Rotate, Spread, Speed, bAim,
          Delay = Time + r×Gap, MaxDistance = BulletPatRange) → TrackSpawnedEffect
    → Return true

BP_BossBulletWave: BeginPlay → SetTimer(Evt_Fire, max(Delay, 0.01))
    Evt_Fire → IsValid(Boss) → 기준 방향 = bAim이면 플레이어 쪽(수평) 아니면 +X
    → ForLoop k < Count: 각도 = Spread ≥ 359.9면 Start + k×360/Count, 아니면 Start − Spread/2 + Spread×k/(Count−1)
    → SpawnActor BP_EnemyProjectile(보스 바닥 + Height, Facing, Speed, MaxDistance, Source = Boss, Attack) → DestroyActor
```
각 보스 OnAttackRelease: ClearWindupTelegraph → GridStrike → BulletStrike → Branch(OR) → 거짓일 때만 원래 스킬 분기.

## SummonAround (SummonClass: BP_EnemyBase Class, Count: int, Radius: double)

2026-11-12 사용자 붙여넣기. 늑대 포효·던전 코어 소환 공용.

```text
N1 ENTRY → N2
N2 ForLoop(First=0, Last=Count − 1)
    LoopBody → N3
N3 SpawnActorFromClass(Class=SummonClass)
    SpawnTransform ← MakeTransform(Location = GetActorLocation(self)
        + RotateAngleAxis(InVect=MakeVector(Radius,0,0),
                          AngleDeg=Conv_IntToDouble(Index) × 360 ÷ Conv_IntToDouble(Count), Axis=0,0,1))
    CollisionHandlingOverride = Undefined      ★ Try To Adjust Location, Don't Spawn If Still Colliding로 변경 필요
    → N4
N4 IsValid(N3.ReturnValue)
    Is Valid → N5
N5 RegisterSummon(Summon ← (미연결))          ★ N3.ReturnValue 연결 필요
```

### 2026-11-12 맵 외부 소환판 (Pattern: 맵 소환 패턴, RuleId: Name, Radius: double) — 위 직접 생성판 대체

지역 변수: Encounter(맵 방 전투 관리), Reservation(Guid), Plan(ARMapSpawnPlan). 멤버 변수 SummonActionCount(int).

```text
N1 ENTRY → Set Encounter ← 객체의 원래 방 전투 관리자(Actor=미연결→Self)
N2 IsValid(Encounter)
    Is Not Valid → PrintString("소환완료")        ★ 문구 반대: "맵 문맥 없음: 소환 생략"으로
    Is Valid → Set SummonActionCount ← +1
N3 Encounter.외부 소환 예약(Spec ← Make ARMapExternalSpawnSpec(
        원래 문맥=객체의 원래 맵 문맥(Actor=미연결→Self), 소환자=Self, 패턴=Pattern, 규칙=RuleId,
        논리 요청 식별자=StringToName(Concat("“Summon/”", GetObjectName(Self), "“/”", IntToString(SummonActionCount))),
        사망 발동 false, 대기 5))
N4 Branch(ReturnValue) true → Set Reservation → Set Plan → ForEach(Break Plan.Enemies)
N5 LoopBody → Encounter.예약된 적 생성·등록(Reservation, PlanItem=Index,
        Transform=MakeTransform(Location=미연결(0,0,0)))          ★ 위치 미연결
    (각도 계산 IntToDouble(Index)×360÷Length(Enemies)는 만들었으나 출력 미연결, Radius 입력 미사용)
N6 Completed → (미연결)                                            ★ 외부 소환 완료(Reservation) 필요
```

- 2026-11-12 3차 붙여넣기: Location ← RotateAngleAxis(...) + GetActorLocation(self) 연결 완료 → **SummonAround 연결 완료**(Print 문구만 "소환완료" 그대로, 동작 무관). 실제 방 테스트 대기.
- 2026-11-12 2차 붙여넣기: 외부 소환 완료(Completed) 연결됨, Self 연결됨, 따옴표 제거됨. Location ← RotateAngleAxis(MakeVector(Radius,0,0), Index×360÷Length) **만** 연결 → self GetActorLocation 더하기 누락(월드 원점 주변 원에 생성). Print 문구 "소환완료" 그대로.
- 2026-11-12 확인(1차): ① Transform Location이 (0,0,0) → 월드 원점에 생성. ② 외부 소환 완료 누락 → 예약이 5초 뒤 만료 처리(ReservationExpired). ③ Is Not Valid 문구 "소환완료"는 반대 의미. ④ Concat 문자열에 “ ” 따옴표 문자가 그대로 들어감(동작엔 문제 없음, 지워도 됨).

- 2026-11-12 확인(직접 생성판): RegisterSummon의 Summon 핀 미연결 → 소환수가 목록에 안 들어가 보스 사망 시 같이 안 사라짐. CollisionHandlingOverride Undefined → 벽·다른 적과 겹쳐 생기거나 클래스 설정에 따라 안 생김.

### Event ReceiveCharacterDeath (KillingDamage)

```text
N1 Event ReceiveCharacterDeath
    → N2
N2 ClearAndInvalidateTimerByHandle(GroggyTimer)
    → N3
N3 KillSummons
    → N4
N4 Parent: ReceiveCharacterDeath(KillingDamage)
```
