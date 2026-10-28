# BP_Slime_Base 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## EventGraph

### CustomEvent Evt_DashStep

붙여넣기: 2026-10-11 23:11

```text
N1 CustomEvent Evt_DashStep
    → N2
N2 Branch
    Condition ← BooleanOR(A=GreaterEqual_DoubleDouble(A=Vector_Distance2D(V1=K2_GetActorLocation(), V2=DashStart), B=DashDistance), B=GreaterEqual_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=DashStartTime), B=DashMaxSeconds ))
    true → N3
    false → N4
N3 StopDash
N4 ARMovementControlComponent.RequestActionVelocity
    Target ← MoveComp
    ActionHandle ← CurrentAttackHandle
    Direction ← AttackDirection
    Speed ← DashSpeed
    → N5
N5 Branch
    Condition ← [ARMovementControlComponent.RequestActionVelocity].ReturnValue
    true → (없음)
    false → N6
N6 StopDash
```

### Event ReceiveHit

붙여넣기: 2026-10-11 23:23

```text
N1 Event ReceiveHit
    입력: MyComp:object, Other:object, OtherComp:object, bSelfMoved:bool, HitLocation:struct, HitNormal:struct, NormalImpulse:struct, Hit:struct
    → N2
N2 Branch
    Condition ← bDashing
    true → N3
    false → (없음)
N3 Cast To Pawn
    Object ← [Event ReceiveHit].Other
    CastFailed → N4
N4 Branch
    Condition ← Less_DoubleDouble(A=Abs(A=BreakVector(InVec=[Event ReceiveHit].HitNormal).Z), B=0.700000)
    true → (없음)
    false → (없음)
```

## OnAttackRelease

### OnAttackRelease

붙여넣기: 2026-10-11 23:20

```text
N1 ENTRY OnAttackRelease
    입력: Attack:struct
    → N2
N2 Parent: OnAttackRelease
    Attack ← [ENTRY OnAttackRelease].Attack
    → N3
N3 Set DashStart
    DashStart ← K2_GetActorLocation()
    → N4
N4 Set DashStartTime
    DashStartTime ← ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World)
    → N5
N5 Set bDashing
    bDashing ← true
    → N6
N6 Set HitAttack
    HitAttack ← [ENTRY OnAttackRelease].Attack
    → N7
N7 SetMembers S_EnemyAttack
    StructRef ← [Set HitAttack].Output_Get
    MaxRange ← DashHitRadius
    HalfAngle ← 0.000000
    → N8
N8 SpawnMeleeHitbox
    Attack ← [Set HitAttack].Output_Get
    Lifetime ← DashMaxSeconds 
    → N9
N9 Set DashHitbox
    DashHitbox ← [SpawnMeleeHitbox].Hitbox
    → N10
N10 Macro IsValid
    InputObject ← [Set DashHitbox].Output_Get
    Is Valid → N11
    Is Not Valid → N12
N11 K2_AttachToActor
    Target ← [Set DashHitbox].Output_Get
    ParentActor ← Self
    SocketName ← None
    LocationRule ← KeepWorld
    RotationRule ← KeepWorld
    ScaleRule ← KeepWorld
    bWeldSimulatedBodies ← false
    → N12
N12 ARActionComponent.SetGroupedActionTimerByEvent
    Target ← ActionComp
    ActionHandle ← CurrentAttackHandle
    Event ← CreateEvent -> Evt_DashStep()
    Time ← DashStepInterval
    bLooping ← true
    TimeGroup ← World
    InitialStartDelay ← 0.000000
    InitialStartDelayVariance ← 0.000000
    bMaxOncePerFrame ← true
    → N13
N13 Set DashTimer
    DashTimer ← [ARActionComponent.SetGroupedActionTimerByEvent].ReturnValue
    → N14
N14 Branch
    Condition ← [ARActionComponent.SetGroupedActionTimerByEvent].bSuccess
    true → (없음)
    false → N15
N15 StopDash
```

## OnAttackWindupStart

### OnAttackWindupStart

붙여넣기: 2026-10-11 23:04

```text
N1 ENTRY OnAttackWindupStart
    입력: Attack:struct
    → N2
N2 Parent: OnAttackWindupStart
    Attack ← [ENTRY OnAttackWindupStart].Attack
    → N3
N3 ShowLineTelegraph
    Attack ← [ENTRY OnAttackWindupStart].Attack
    Length ← DashDistance
    Width ← DashLineWidth
```

## StopDash

### StopDash

붙여넣기: 2026-10-11 23:21

```text
N1 ENTRY StopDash
    → N2
N2 Branch
    Condition ← bDashing
    true → N3
    false → (없음)
N3 Set bDashing
    bDashing ← false
    → N4
N4 ARTimeBlueprintLibrary.ClearTimeGroupTimer
    Handle ← DashTimer
    → N5
N5 ARMovementControlComponent.StopMovementImmediately
    Target ← MoveComp
    → N6
N6 Macro IsValid
    InputObject ← DashHitbox
    Is Valid → N7
    Is Not Valid → (없음)
N7 K2_DestroyActor
    Target ← DashHitbox
```

