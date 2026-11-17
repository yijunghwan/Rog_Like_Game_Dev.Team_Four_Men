# BP_Boss_Wolf 내부 구조

> 늑대 우두머리(1층 보스, 부모 = BP_BossBase). 경로 `/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf`.
> 2026-11-10 사용자 붙여넣기 기준으로 함수별 기록. 투사체 `BP_WolfSlash`(부모 BP_EnemyProjectile, 경로 `Blueprints/Base/BP_WolfSlash`, 충돌 구체만 크게 = 폭 1.5m 목표).


## 2026-11-16 현재 구조 요약 (아래 함수별 기록은 11-10 붙여넣기 기준이라 이 요약이 우선)

| 공격 | 선딜(OnAttackWindupStart) | 발동(OnAttackRelease) | 반복·연결 |
|---|---|---|---|
| Bite (기본) | WolfSkillAnim → 부채꼴 전조 | StartCombo(ComboHitsP2 5) + 전진 | — |
| Dash | Run 그림 → 조준선 | StartDash(Pawn 충돌 무시) → Evt_DashSlash 타이머 | StopDash → 멈춤 DashPause + 조준선 → 다음 돌진(DashChainCount 4), 끝 → Evt_ArmChainEnd → Evt_ChainEnd |
| Leap | LeapP2 그림 → PrepareLeap 착지 원 | StartLeap | LandLeap → 고리 시작(Evt_LeapRing) → LeapRepeatsP2 3까지 Evt_LeapAgain/Prep/Go |
| GroundSlam | ClawCombo 그림 → 원 전조(SlamHitRadius) | CastGroundSlam → SlamCenter → Evt_GroundSlam | 원 피해 + FireShockwave ×ShockwaveCount, SlamHits 2 |
| Roar | Roar 그림 | Branch(Roar) → CastRoar(버프 + SummonAround) | — |
| (패시브) | — | Evt_Bleed: RandomBoolWithWeight(BleedChance) | — |

ClawFrenzy·CastClawFrenzy·Evt_Frenzy는 그래프에 남아 있지만 공격 목록에 없어 쓰이지 않는다. 그로기 취소 목록: Evt_GroundSlam, Evt_Frenzy, Evt_LeapAgain/Prep/Go, Evt_LeapRing, Evt_DashSlash.

## FireSlash (Attack, AngleOffset)

`BP_EnemyBase.FireProjectile` 복사본. 생성 클래스만 `BP_WolfSlash`로 바꾸고, Facing을 AngleOffset만큼 Z축 회전.

```text
N1 ENTRY FireSlash (Attack: S_EnemyAttack, AngleOffset: Float)
    → N2
N2 SpawnActorFromClass(Class=BP_WolfSlash)
    SpawnTransform ← MakeTransform(Location=GetFloorLocation(Offset=0.0), Rotation=0,0,0, Scale=1,1,1)
    Attack ← [ENTRY].Attack
    Source ← Self
    Facing ← RotateAngleAxis(InVect=AttackDirection, AngleDeg=[ENTRY].AngleOffset, Axis=0,0,1)
    Speed = 1000 (기획 900으로 변경 필요)
    MaxDistance = 1500 (기획 900으로 변경 필요)
    BurnCoef = 0
    → N3
N3 TrackEnemyEffect(Source=Self, Effect=[N2].ReturnValue)
```

- 2026-11-10 확인: GetFloorLocation Offset이 0이라 바닥 높이에서 생성됨 → 0보다 크고 200 미만 높이로 바꿀 것(임시 60 권장, 수치 일괄 조정 때 확정).

## 출혈 패시브 (EventGraph)

2026-11-12 사용자 붙여넣기. 변수 Tuning|Bleed: BleedChance, BleedCoef, BleedDuration, BleedInterval, BleedName.

```text
Event BeginPlay → Parent: BeginPlay(BP_BossBase)
    → Bind Event to OnDamageHit (Target ← Get ARCombatSubsystem, Event ← CreateDelegate(Evt_Bleed))

Evt_Bleed (Subject: Actor, Result: ARCombatDamageResult)
    → Branch(Condition ← AND(Subject == Self, RandomBoolWithWeight(Weight ← BleedChance)))
    true → ApplyDamageOverTime(Spec ← Make ARDamageOverTimeSpec(
             DamageRequest ← Make ARCombatDamageRequest(Attacker=Self,
                 Target=Break(Break(Result).HitContext).Target, Direct, Physical,
                 Base Damage 0, Attack Power Coefficient ← BleedCoef,
                 Can Crit ✘, Apply on Hit Effects ✘, Damage Name ← BleedName,
                 Ignore Damage Name Interval ✔),
             Duration ← BleedDuration, Tick Interval ← BleedInterval, Dot Name ← BleedName,
             Stack Policy = RefreshSameName, Apply Stagger Each Tick ✘))
```

- 2026-11-12 확인: 연결 정상. 화상과 차이 = Can Crit ✘(틱 치명타 없음), Apply on Hit Effects ✘(의도, 연쇄 방지), Apply Stagger Each Tick ✘(화상도 경직량 0이라 차이 없음). 플레이 테스트 대기.

## LandLeap (오버라이드)

2026-11-11 사용자 붙여넣기 기준. 도약 1회 + 2페이즈 착지 뒤 내리찍기 예약. 부모 LandLeap은 행동을 끝내지 않음(착지 히트박스만) → 행동 타이머 유지됨.

```text
N1 ENTRY LandLeap
    → N2
N2 Branch(Condition ← bLeaping)      (부모가 bLeaping을 보므로 부모 호출 전에 판정)
    true  → N3
    false → N3b Parent: LandLeap → 끝
N3 Parent: LandLeap                  (기본 착지 피해, 반지름 LeapLandRadius)
    → N4
N4 Branch(Condition ← bPhase2)
    true → N5
    false → 끝
N5 Set SlamLocation ← GetFloorLocation(Offset=0.0)
    → N6
N6 ActionComp.SetGroupedActionTimerByEvent
    ActionHandle ← (미연결)           ★ CurrentAttackHandle 연결 필요
    Event ← CreateDelegate(Evt_Slam)
    Time ← SlamDelay
    bLooping ← false, TimeGroup = World
```

- 2026-11-11 확인: N6 ActionHandle 미연결 → `CurrentAttackHandle` 연결 안내.
- Evt_Slam(EventGraph): DamageCircleAt(Attack=LeapAttack, Location=SlamLocation, Radius=SlamRadius).
- 2026-11-11 사용자 플레이 확인: 도약 1회 + 2페이즈 내리찍기 정상 동작("잘되").
