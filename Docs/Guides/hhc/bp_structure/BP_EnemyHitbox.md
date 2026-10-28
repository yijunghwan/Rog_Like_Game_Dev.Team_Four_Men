# BP_EnemyHitbox 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## EventGraph

### CustomEvent Activate

붙여넣기: 2026-10-09 17:26

```text
N1 CustomEvent Activate
    → N2
N2 SetActorEnableCollision
    bNewActorEnableCollision ← true
    → N3
N3 Macro ForEachLoop
    Array ← PrimitiveComponent.GetOverlappingActors(Target=Shape)
    LoopBody → N4
    Completed → (없음)
N4 TryHit
    Candidate ← [Macro ForEachLoop].Array Element
```

### Event OnComponentBeginOverlap (Shape)

붙여넣기: 2026-10-09 17:26

```text
N1 Event OnComponentBeginOverlap (Shape)
    입력: OverlappedComponent:object, OtherActor:object, OtherComp:object, OtherBodyIndex:int, bFromSweep:bool, SweepResult:struct
    → N2
N2 TryHit
    Candidate ← [Event OnComponentBeginOverlap (Shape)].OtherActor
```

### Event ReceiveBeginPlay

붙여넣기: 2026-10-09 17:26

```text
N1 Event ReceiveBeginPlay
    → N2
N2 SphereComponent.SetSphereRadius
    Target ← Shape
    InSphereRadius ← Radius
    bUpdateOverlaps ← true
```

### Event ReceiveTargetAccepted

붙여넣기: 2026-10-09 17:26

```text
N1 Event ReceiveTargetAccepted
    입력: Target:object
    → N2
N2 ARCombatBlueprintLibrary.ApplyCombatDamage
    Request ← Make ARCombatDamageRequest(Attacker=GetCombatSource(), Target=[Event ReceiveTargetAccepted].Target, Delivery=Direct, Attribute=Physical, Base Damage=0.000000, Attack Power Coefficient=Break S_EnemyAttack(S_EnemyAttack=Attack).AttackPowerCoef, Spell Power Coefficient=0.000000, Guaranteed Hit=False, Apply Evasion=True, Can Crit=True, Guaranteed Critical=False, Apply Amplification=True, Ignore Defense=False, Ignore Shield=False, Apply Absorption=False, Apply on Hit Effects=True, Apply Groggy Damage=True, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Damage Name=Break S_EnemyAttack(S_EnemyAttack=Attack).DamageName, Damage Name Interval=0.200000, Ignore Damage Name Interval=False, Attack Tag=(TagName=\"\"))
    → N3
N3 Branch
    Condition ← Greater_DoubleDouble(A=Break S_EnemyAttack(S_EnemyAttack=Attack).StaggerPower)
    true → N4
    false → (없음)
N4 ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult
    DamageResult ← [ARCombatBlueprintLibrary.ApplyCombatDamage].ReturnValue
    BaseStaggerDamage ← Break S_EnemyAttack(S_EnemyAttack=Attack).StaggerPower
    StaggerMultiplier ← 1.0
    EffectName ← None
```

## TryHit

### TryHit

붙여넣기: 2026-10-09 17:10

```text
N1 ENTRY TryHit
    입력: Candidate:object
    → N2
N2 Branch
    Condition ← ARCombatBlueprintLibrary.CanDamageTarget(Attacker=GetCombatSource(), Target=[ENTRY TryHit].Candidate).ReturnValue
    true → N3
    false → N7
N3 Branch
    Condition ← Greater_DoubleDouble(A=HalfAngle)
    true → N4
    false → N5
N4 Branch
    Condition ← GreaterEqual_DoubleDouble(A=Dot_VectorVector(A=Normal(A=MakeVector(X=BreakVector(InVec=Subtract_VectorVector(A=K2_GetActorLocation(Target=[ENTRY TryHit].Candidate), B=K2_GetActorLocation())).X, Y=BreakVector(InVec=Subtract_VectorVector(A=K2_GetActorLocation(Target=[ENTRY TryHit].Candidate), B=K2_GetActorLocation())).Y, Z=0.0), Tolerance=0.000100), B=Facing), B=DegCos(A=HalfAngle))
    true → N5
    false → N6
N5 TryAcceptTarget
    Candidate ← [ENTRY TryHit].Candidate
N6 RETURN
N7 RETURN
```

