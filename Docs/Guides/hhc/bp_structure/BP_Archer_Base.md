# BP_Archer_Base 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## ClearAimLine

### ClearAimLine

붙여넣기: 2026-10-11 21:29

```text
N1 ENTRY ClearAimLine
    → N2
N2 Macro IsValid
    InputObject ← AimLine
    Is Valid → N3
    Is Not Valid → (없음)
N3 K2_DestroyActor
    Target ← AimLine
```

## OnAttackCleanup

### OnAttackCleanup

붙여넣기: 2026-10-11 21:29

```text
N1 ENTRY OnAttackCleanup
    → N2
N2 Parent: OnAttackCleanup
    → N3
N3 ClearAimLine
```

## OnAttackRelease

### OnAttackRelease

붙여넣기: 2026-10-11 23:45

```text
N1 ENTRY OnAttackRelease
    입력: Attack:struct
    → N2
N2 Parent: OnAttackRelease
    Attack ← [ENTRY OnAttackRelease].Attack
    → N3
N3 FireProjectile
    Attack ← [ENTRY OnAttackRelease].Attack
    Speed ← ArrowSpeed
    MaxDistance ← ArrowMaxDistance
    Height ← ArrowHeight
```

## OnAttackWindupStart

### OnAttackWindupStart

붙여넣기: 2026-10-11 21:29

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
    Class ← BP_EnemyTelegraphLine_C
    SpawnTransform ← MakeTransform(Location=Subtract_VectorVector(A=K2_GetActorLocation(), B=MakeVector(X=0.0, Y=0.0, Z=Subtract_DoubleDouble(A=CapsuleComponent.GetScaledCapsuleHalfHeight(Target=CapsuleComponent), B=2.000000))), Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    Length ← ArrowMaxDistance
    Width ← AimLineWidth
    Duration ← Scaled(Second=Break S_EnemyAttack(S_EnemyAttack=[ENTRY OnAttackWindupStart].Attack).WindupSeconds)
    AimTarget ← Select(True=TargetActor, Index=Break S_EnemyAttack(S_EnemyAttack=[ENTRY OnAttackWindupStart].Attack).bAimOnRelease)
    Facing ← AttackDirection
    → N5
N5 Set AimLine
    AimLine ← [SpawnActorFromClass].ReturnValue
    → N6
N6 ARActionComponent.RegisterActionHitbox
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    HitboxActor ← [Set AimLine].Output_Get
```

