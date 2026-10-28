# BP_Goblin 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## ClearTelegraph

### ClearTelegraph

붙여넣기: 2026-10-09 21:13

```text
N1 ENTRY ClearTelegraph
    → N2
N2 Macro IsValid
    InputObject ← Telegraph
    Is Valid → N3
    Is Not Valid → (없음)
N3 K2_DestroyActor
    Target ← Telegraph
```

## OnAttackCleanup

### OnAttackCleanup

붙여넣기: 2026-10-09 21:13

```text
N1 ENTRY OnAttackCleanup
    → N2
N2 Parent: OnAttackCleanup
```

## OnAttackRelease

### OnAttackRelease

붙여넣기: 2026-10-09 21:12

```text
N1 ENTRY OnAttackRelease
    입력: Attack:struct
    → N2
N2 ClearTelegraph
    → N3
N3 SpawnActorFromClass
    Class ← BP_EnemyHitbox_C
    SpawnTransform ← MakeTransform(Location=K2_GetActorLocation(), Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    Attack ← [ENTRY OnAttackRelease].Attack
    Radius ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY OnAttackRelease].Attack).MaxRange
    HalfAngle ← 60.000000
    Facing ← AttackDirection
    → N4
N4 Macro IsValid
    InputObject ← [SpawnActorFromClass].ReturnValue
    Is Valid → N5
    Is Not Valid → (없음)
N5 ARActionHitboxActor.InitializeHitbox
    Target ← [SpawnActorFromClass].ReturnValue
    InActionHandle ← CurrentAttackHandle
    InCombatSource ← Self
    InHitPolicy ← OncePerTarget
    Lifetime ← 0.200000
    → N6
N6 Branch
    Condition ← [ARActionHitboxActor.InitializeHitbox].ReturnValue
    true → N7
    false → N8
N7 BP_EnemyHitbox_C.Activate
    Target ← [SpawnActorFromClass].ReturnValue
N8 K2_DestroyActor
    Target ← [SpawnActorFromClass].ReturnValue
```

## OnAttackWindupStart

### OnAttackWindupStart

붙여넣기: 2026-10-09 21:12

```text
N1 ENTRY OnAttackWindupStart
    입력: Attack:struct
    → N2
N2 Parent: OnAttackWindupStart
    Attack ← [ENTRY OnAttackWindupStart].Attack
    → N3
N3 Branch
    Condition ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY OnAttackWindupStart].Attack).bShowTelegraph
    true → N4
    false → (없음)
N4 SpawnActorFromClass
    Class ← BP_EnemyTelegraph_C
    SpawnTransform ← MakeTransform(Location=Subtract_VectorVector(A=K2_GetActorLocation(), B=MakeVector(X=0.0, Y=0.0, Z=Subtract_DoubleDouble(A=CapsuleComponent.GetScaledCapsuleHalfHeight(Target=CapsuleComponent), B=2.000000))), Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    Radius ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY OnAttackWindupStart].Attack).MaxRange
    HalfAngle ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY OnAttackWindupStart].Attack).HalfAngle
    Facing ← AttackDirection
    Duration ← Scaled(Second=Break S_EnemyAttack(S_EnemyAttack=[ENTRY OnAttackWindupStart].Attack).WindupSeconds)
    → N5
N5 Set Telegraph
    Telegraph ← [SpawnActorFromClass].ReturnValue
    → N6
N6 ARActionComponent.RegisterActionHitbox
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    HitboxActor ← [Set Telegraph].Output_Get
```

