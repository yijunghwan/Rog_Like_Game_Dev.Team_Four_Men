# BP_BossBase 내부 구조

> 보스 공통 부모(부모 = BP_EnemyBase). 2026-11-10 사용자 붙여넣기 기준. 경로 `/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_BossBase`.
> 변수: bPhase2, Phase2HpRatio(0.6), Phase2GroggyTime(2.0 임시), GroggyFlipbook, SavedFlipbook, GroggyTimer, SummonedActors. 함수: OnPhase2Start(비움, 자식 오버라이드), RegisterSummon, KillSummons.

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
