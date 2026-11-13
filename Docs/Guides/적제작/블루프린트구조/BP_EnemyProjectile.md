# BP_EnemyProjectile 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## EventGraph

### Event OnComponentBeginOverlap (Collision)

붙여넣기: 2026-10-15 21:21

```text
N1 Event OnComponentBeginOverlap (Collision)
    입력: OverlappedComponent:object, OtherActor:object, OtherComp:object, OtherBodyIndex:int, bFromSweep:bool, SweepResult:struct
    → N2
N2 Macro IsValid
    InputObject ← Source
    Is Valid → N3
    Is Not Valid → N10
N3 Branch
    Condition ← ARCombatBlueprintLibrary.CanDamageTarget(Attacker=Source, Target=[Event OnComponentBeginOverlap (Collision)].OtherActor).ReturnValue
    true → N4
    false → (없음)
N4 ARCombatBlueprintLibrary.ApplyCombatDamage
    Request ← Make ARCombatDamageRequest(Attacker=Source, Target=[Event OnComponentBeginOverlap (Collision)].OtherActor, Delivery=Direct, Attribute=Break S_EnemyAttack(S_EnemyAttack=Attack).DamageAttribute, Base Damage=0.000000, Attack Power Coefficient=Break S_EnemyAttack(S_EnemyAttack=Attack).AttackPowerCoef, Spell Power Coefficient=0.000000, Guaranteed Hit=False, Apply Evasion=True, Can Crit=True, Guaranteed Critical=False, Apply Amplification=True, Ignore Defense=False, Ignore Shield=False, Apply Absorption=False, Apply on Hit Effects=True, Apply Groggy Damage=True, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Damage Name=Break S_EnemyAttack(S_EnemyAttack=Attack).DamageName, Damage Name Interval=0.200000, Ignore Damage Name Interval=true, Attack Tag=(TagName=\"\"))
    → N5
N5 Branch
    Condition ← BooleanAND(A=Enum ==(A=Break ARCombatDamageResult(ARCombatDamageResult=[ARCombatBlueprintLibrary.ApplyCombatDamage].ReturnValue).Outcome, B=Applied), B=Greater_DoubleDouble(A=BurnCoef))
    true → N6
    false → N7
N6 ARCombatBlueprintLibrary.ApplyDamageOverTime
    Spec ← Make ARDamageOverTimeSpec(Damage Request=Make ARCombatDamageRequest(Attacker=Source, Target=[Event OnComponentBeginOverlap (Collision)].OtherActor, Delivery=Direct, Attribute=Break S_EnemyAttack(S_EnemyAttack=Attack).DamageAttribute, Base Damage=0.000000, Attack Power Coefficient=BurnCoef, Spell Power Coefficient=0.000000, Guaranteed Hit=False, Apply Evasion=True, Can Crit=True, Guaranteed Critical=False, Apply Amplification=True, Ignore Defense=False, Ignore Shield=False, Apply Absorption=False, Apply on Hit Effects=True, Apply Groggy Damage=True, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Damage Name=Shaman_Burn, Damage Name Interval=0.200000, Ignore Damage Name Interval=true, Attack Tag=(TagName=\"\")), Duration=BurnDuration, Tick Interval=BurnInterval, Dot Name=Burn, Stack Policy=RefreshSameName, Apply Stagger Each Tick=True, Stagger Template=(BaseStaggerDamage=0.000000,StaggerMultiplier=1.000000,Source=(Category=Other,SourceId=\"\",DisplayName=\"\"),EffectName=\"\"))
    → N7
N7 Branch
    Condition ← Greater_DoubleDouble(A=Break S_EnemyAttack(S_EnemyAttack=Attack).StaggerPower)
    true → N8
    false → N9
N8 ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult
    DamageResult ← [ARCombatBlueprintLibrary.ApplyCombatDamage].ReturnValue
    BaseStaggerDamage ← Break S_EnemyAttack(S_EnemyAttack=Attack).StaggerPower
    StaggerMultiplier ← 1.0
    EffectName ← None
    → N9
N9 K2_DestroyActor
N10 K2_DestroyActor
```

- 2026-11-12 사용자 재붙여넣기 확인: 화상 DOT는 이미 **Dot Name=Burn, Stack Policy=RefreshSameName**(시간만 갱신, 중첩 안 됨). 10-15 추출본의 None/Independent는 옛 값이었음. 화상 피해는 Base 0 + Source 공격력 × BurnCoef(고정 아님), 화상 틱의 Apply on Hit Effects는 기본 ✔.
- 2026-11-12 화상 피해 확인(코드 ARCombatSubsystem.cpp): 틱 = 시전 후 0.5초부터 0.5초마다, 만료 3초 포함 → **6틱**. 틱마다 공격자의 **그 순간** 공격력 스냅샷 사용(공격자 사망 시 마지막 값) → 틱 피해 = 주술사 공격력 × 0.2(FireballBurnCoef), 총 약 공격력 × 1.2(방어 적용 전). 틱은 회피 불가(bApplyEvasion 강제 false), Can Crit ✔라 틱도 치명타 가능, Stagger Template 0이라 경직 없음. 재적중 갱신 시 ExpireAt=지금+3, **NextTickAt=지금+0.5로 초기화** → 0.5초보다 자주 다시 맞으면 틱이 계속 밀림. 갱신은 피해·시간·간격·속성·치명 설정이 같아야 함(다르면 기존 유지+실패).

### Event OnProjectileStop (ProjectileMovement)

붙여넣기: 2026-10-15 21:21

```text
N1 Event OnProjectileStop (ProjectileMovement)
    입력: ImpactResult:struct
    → N2
N2 K2_DestroyActor
```

### Event ReceiveBeginPlay

붙여넣기: 2026-10-15 21:21

```text
N1 Event ReceiveBeginPlay
    → N2
N2 Set Velocity
    Velocity ← Multiply_VectorVector(A=Facing, B=speed)
    Target ← ProjectileMovement
    → N3
N3 SetLifeSpan
    InLifespan ← Divide_DoubleDouble(A=MaxDistance, B=speed)
```
