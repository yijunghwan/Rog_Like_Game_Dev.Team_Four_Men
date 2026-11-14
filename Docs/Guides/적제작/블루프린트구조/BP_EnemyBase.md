# BP_EnemyBase 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## 07_Lob

### CustomEvent Evt_LobLand

붙여넣기: 2026-10-15 23:28

```text
N1 CustomEvent Evt_LobLand
    → N2
N2 ClearAttackTelegraph
    → N3
N3 DamageCircleAt
    Attack ← LobAttack
    Location ← LobTarget
    Radius ← LobRadius
    → N4
N4 SpawnGroundZone
    Location ← LobTarget
    Radius ← LobRadius
    Lifetime ← LobZoneLifetime
    DamageCoef ← 0.0
    DamageInterval ← 0.500000
    DamageName ← Shaman_WaterZone
    DamageAttribute ← Magic
    ZoneColor ← LobZoneColor
    PoisonGauge ← false
    Slow Percent ← LobSlowPercent
```

## CastTornado

### CastTornado

붙여넣기: 2026-10-16 00:21

```text
N1 ENTRY CastTornado
    → N2
N2 SpawnTornado
    Location ← Add_VectorVector(A=GetFloorLocation(Offset=0.0), B=Multiply_VectorVector(A=AttackDirection, B=TornadoSpawnOffset))
    MoveDir ← AttackDirection
    MoveSpeed ← TornadoMoveSpeed
    PullSpeed ← TornadoPullSpeed
    PullRadius ← TornadoPullRadius
    Radius ← TornadoRadius
    Lifetime ← TornadoLifetime
    DamageCoef ← TornadoDamageCoef
    DamageInterval ← 0.500000
    DamageName ← Shaman_Wind
    DamageAttribute ← Magic
    ZoneColor ← TornadoColor
```

## ComboHit

### ComboHit

붙여넣기: 2026-10-15 00:09

```text
N1 ENTRY ComboHit
    → N2
N2 Branch
    Condition ← bComboReAim
    true → N3
    false → N4
N3 AimAtTarget
    → N4
N4 ClearAttackTelegraph
    → N5
N5 Set ComboLungeEndTime
    ComboLungeEndTime ← Add_DoubleDouble(A=GetGameTimeInSeconds(), B=ComboLungeTime)
    → N6
N6 Set ComboHitsLeft
    ComboHitsLeft ← Subtract_IntInt(A=ComboHitsLeft, B=1)
    → N7
N7 Set NextComboHitTime
    NextComboHitTime ← Add_DoubleDouble(A=GetGameTimeInSeconds(), B=ComboInterval)
    → N8
N8 Set bComboHitPending
    bComboHitPending ← true
```

## ComboLand

### ComboLand

붙여넣기: 2026-10-15 00:09

```text
N1 ENTRY ComboLand
    → N2
N2 Set bComboHitPending
    bComboHitPending ← false
    → N3
N3 SpawnMeleeHitbox
    Attack ← ComboAttack
    Lifetime ← 0.200000
    → N4
N4 Branch
    Condition ← Greater_IntInt(A=ComboHitsLeft)
    true → N5
    false → (없음)
N5 ShowSectorTelegraph
    Attack ← ComboAttack
```

## DamageCircleAt

### DamageCircleAt

붙여넣기: 2026-10-15 23:25

```text
N1 ENTRY DamageCircleAt
    입력: Attack:struct, Location:struct, Radius:real
    → N2
N2 Macro IsValid
    InputObject ← TargetActor
    Is Valid → N3
    Is Not Valid → (없음)
N3 Branch
    Condition ← GreaterEqual_DoubleDouble(A=Vector_Distance2D(V1=K2_GetActorLocation(Target=TargetActor), V2=[ENTRY DamageCircleAt].Location), B=[ENTRY DamageCircleAt].Radius)
    true → N4
    false → (없음)
N4 ARCombatBlueprintLibrary.ApplyCombatDamage
    Request ← Make ARCombatDamageRequest(Attacker=Self, Target=TargetActor, Delivery=Direct, Attribute=Break S_EnemyAttack(S_EnemyAttack=[ENTRY DamageCircleAt].Attack).DamageAttribute, Base Damage=0.000000, Attack Power Coefficient=Break S_EnemyAttack(S_EnemyAttack=[ENTRY DamageCircleAt].Attack).AttackPowerCoef, Spell Power Coefficient=0.000000, Guaranteed Hit=False, Apply Evasion=True, Can Crit=True, Guaranteed Critical=False, Apply Amplification=True, Ignore Defense=False, Ignore Shield=False, Apply Absorption=False, Apply on Hit Effects=True, Apply Groggy Damage=True, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Damage Name=Break S_EnemyAttack(S_EnemyAttack=[ENTRY DamageCircleAt].Attack).DamageName, Damage Name Interval=0.200000, Ignore Damage Name Interval=False, Attack Tag=(TagName=\"\"))
```

## EventGraph

### CustomEvent Evt_BurstShot

붙여넣기: 2026-10-13 15:44

```text
N1 CustomEvent Evt_BurstShot
    → N2
N2 FireBurstShot
    → N3
N3 Branch
    Condition ← LessEqual_IntInt(A=BurstShotsLeft)
    true → N4
    false → (없음)
N4 ARTimeBlueprintLibrary.ClearTimeGroupTimer
    Handle ← BurstTimer
```

### CustomEvent Evt_ComboLungeStep

붙여넣기: 2026-10-15 01:14

```text
N1 CustomEvent Evt_ComboLungeStep
    → N2
N2 Branch
    Condition ← Less_DoubleDouble(A=GetGameTimeInSeconds(), B=ComboLungeEndTime)
    true → N3
    false → N5
N3 ARMovementControlComponent.RequestActionVelocity
    Target ← MoveComp
    ActionHandle ← CurrentAttackHandle
    Direction ← AttackDirection
    Speed ← ComboLungeSpeed
    → N4
N4 Branch
    Condition ← [ARMovementControlComponent.RequestActionVelocity].ReturnValue
    true → (없음)
    false → N5
N5 ARMovementControlComponent.StopMovementImmediately
    Target ← MoveComp
    → N6
N6 K2_ClearAndInvalidateTimerHandle
    Handle ← ComboTimer
```

### CustomEvent Evt_ComboStep

붙여넣기: 2026-10-15 00:08

```text
N1 CustomEvent Evt_ComboStep
    → N2
N2 Sequence
    then_0 → N3
    then_1 → N6
    then_2 → N8
    then_3 → N10
N3 Branch
    Condition ← Less_DoubleDouble(A=GetGameTimeInSeconds(), B=ComboLungeEndTime)
    true → N4
    false → N5
N4 ARMovementControlComponent.RequestActionVelocity
    Target ← MoveComp
    ActionHandle ← CurrentAttackHandle
    Direction ← AttackDirection
    Speed ← ComboLungeSpeed
N5 ARMovementControlComponent.StopMovementImmediately
    Target ← MoveComp
N6 Branch
    Condition ← BooleanAND(A=bComboHitPending, B=GreaterEqual_DoubleDouble(A=GetGameTimeInSeconds(), B=ComboLungeEndTime))
    true → N7
    false → (없음)
N7 ComboLand
N8 Branch
    Condition ← BooleanAND(A=Greater_IntInt(A=ComboHitsLeft), B=GreaterEqual_DoubleDouble(A=GetGameTimeInSeconds(), B=NextComboHitTime))
    true → N9
    false → (없음)
N9 ComboHit
N10 Branch
    Condition ← BooleanAND(A=LessEqual_IntInt(A=ComboHitsLeft), B=GreaterEqual_DoubleDouble(A=GetGameTimeInSeconds(), B=ComboLungeEndTime))
    true → N11
    false → (없음)
N11 ARMovementControlComponent.StopMovementImmediately
    Target ← MoveComp
    → N12
N12 K2_ClearAndInvalidateTimerHandle
    Handle ← ComboTimer
```

### CustomEvent Evt_DashStep

붙여넣기: 2026-10-13 15:58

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

### CustomEvent Evt_LeapStep

붙여넣기: 2026-10-13 19:20

```text
N1 CustomEvent Evt_LeapStep
    → N2
N2 SceneComponent.K2_SetRelativeLocation
    Target ← Sprite
    NewLocation ← MakeVector(X=BreakVector(InVec=RelativeLocation).X, Y=BreakVector(InVec=RelativeLocation).Y, Z=Add_DoubleDouble(A=Multiply_DoubleDouble(A=Multiply_DoubleDouble(A=Multiply_DoubleDouble(A=LeapHeight, B=4.000000), B=FClamp(Value=Divide_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=LeapStartTime), B=LeapDuration), Min=0.0, Max=1.0)), B=Subtract_DoubleDouble(A=1.000000, B=FClamp(Value=Divide_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=LeapStartTime), B=LeapDuration), Min=0.0, Max=1.0))), B=SpriteBaseZ))
    bSweep ← false
    bTeleport ← false
    → N3
N3 Branch
    Condition ← BooleanOR(A=GreaterEqual_DoubleDouble(A=FClamp(Value=Divide_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=LeapStartTime), B=LeapDuration), Min=0.0, Max=1.0), B=1.000000), B=LessEqual_DoubleDouble(A=Vector_Distance2D(V1=K2_GetActorLocation(), V2=LeapTarget), B=10.000000), C=BooleanAND(A=Greater_DoubleDouble(A=FClamp(Value=Divide_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=LeapStartTime), B=LeapDuration), Min=0.0, Max=1.0), B=0.150000), B=Less_DoubleDouble(A=Vector_Distance2D(V1=K2_GetActorLocation(), V2=LeapLastLocation), B=0.500000)))
    true → N4
    false → N5
N4 LandLeap
N5 Set LeapLastLocation
    LeapLastLocation ← K2_GetActorLocation()
    → N6
N6 ARMovementControlComponent.RequestActionVelocity
    Target ← MoveComp
    ActionHandle ← CurrentAttackHandle
    Direction ← Subtract_VectorVector(A=LeapTarget, B=K2_GetActorLocation())
    Speed ← Divide_DoubleDouble(A=Vector_Distance2D(V1=LeapStart, V2=LeapTarget), B=LeapDuration)
    → N7
N7 Branch
    Condition ← [ARMovementControlComponent.RequestActionVelocity].ReturnValue
    true → (없음)
    false → N8
N8 LandLeap
```

### CustomEvent Evt_RecoveryDone

붙여넣기: 2026-10-15 01:14

```text
N1 CustomEvent Evt_RecoveryDone
    → N2
N2 Branch
    Condition ← KismetArrayLibrary.Array_IsValidIndex(TargetArray=Attacks, IndexToTest=CurrentAttackIndex)
    true → N3
    false → (없음)
N3 BlueprintMapLibrary.Map_Add
    TargetMap ← LastAttackTimes
    Key ← Break S_EnemyAttack(S_EnemyAttack=GetArrayItem(Array=Attacks, Dimension 1=CurrentAttackIndex)).AttackId
    Value ← GetGameTimeInSeconds()
    → N4
N4 ARActionComponent.EndAction
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    → N5
N5 OnAttackCleanup
    → N6
N6 Set CurrentAttackIndex
    CurrentAttackIndex ← -1
```

### CustomEvent Evt_UpdateFacing

붙여넣기: 2026-10-15 01:03

```text
N1 CustomEvent Evt_UpdateFacing
    → N2
N2 Branch
    Condition ← bDeadHandled
    true → (없음)
    false → N3
N3 Branch
    Condition ← ARActionComponent.IsActionActive(Target=ActionComp, Handle=CurrentAttackHandle)
    true → N4
    false → N5
N4 UpdateFacing
    Dir ← AttackDirection
N5 Macro IsValid
    InputObject ← TargetActor
    Is Valid → N6
    Is Not Valid → (없음)
N6 UpdateFacing
    Dir ← Subtract_VectorVector(A=K2_GetActorLocation(Target=TargetActor), B=K2_GetActorLocation())
```

### CustomEvent Evt_WindupDone

붙여넣기: 2026-10-09 15:16

```text
N1 CustomEvent Evt_WindupDone
    → N2
N2 Branch
    Condition ← ARActionComponent.IsActionActive(Target=ActionComp, Handle=CurrentAttackHandle)
    true → N3
    false → (없음)
N3 Branch
    Condition ← BooleanAND(A=IsValid(Object=TargetActor), B=Break S_EnemyAttack(S_EnemyAttack=GetArrayItem(Array=Attacks, Dimension 1=CurrentAttackIndex)).bAimOnRelease)
    true → N4
    false → N5
N4 UpdateAttackDirection
    → N5
N5 OnAttackRelease
    Attack ← GetArrayItem(Array=Attacks, Dimension 1=CurrentAttackIndex)
    → N6
N6 ARActionComponent.SetGroupedActionTimerByEvent
    Target ← ActionComp
    ActionHandle ← CurrentAttackHandle
    Event ← [CustomEvent Evt_RecoveryDone].OutputDelegate
    Time ← Scaled(Second=Break S_EnemyAttack(S_EnemyAttack=GetArrayItem(Array=Attacks, Dimension 1=CurrentAttackIndex)).RecoverySeconds)
    bLooping ← false
    TimeGroup ← World
    InitialStartDelay ← 0.000000
    InitialStartDelayVariance ← 0.000000
    bMaxOncePerFrame ← false
    → N7
N7 Branch
    Condition ← [ARActionComponent.SetGroupedActionTimerByEvent].bSuccess
    true → (없음)
    false → N8
N8 Evt_RecoveryDone
```

### CustomEvent StartAttack

붙여넣기: 2026-10-09 15:16

```text
N1 CustomEvent StartAttack
    입력: Index:int
    → N2
N2 ARActionComponent.TryStartAction
    Target ← ActionComp
    Request ← Make ARActionRequest(Time Group=World, LOCGEN_FORMAT_NAMED(NSLOCTEXT("KismetSchema=True, LOCGEN_FORMAT_NAMED(NSLOCTEXT("KismetSchema=True, LOCGEN_FORMAT_NAMED(NSLOCTEXT("KismetSchema=False, LOCGEN_FORMAT_NAMED(NSLOCTEXT("KismetSchema=False, Allow Other Skill Actions While Active=False, Cancel on Other Skill Action=False, Block Roll While Active=true, Block Basic Movement While Active=true, Is Roll Action=False, Skill Group Handle=(Id=00000000000000000000000000000000), Owning Item Instance Id=00000000000000000000000000000000)
    → N3
N3 Branch
    Condition ← Enum ==(A=Break ARRequestStatus(ARRequestStatus=[ARActionComponent.TryStartAction].Status).Result, B=Success)
    true → N4
    false → (없음)
N4 Set CurrentAttackHandle
    CurrentAttackHandle ← [ARActionComponent.TryStartAction].ReturnValue
    → N5
N5 Set CurrentAttackIndex
    CurrentAttackIndex ← [CustomEvent StartAttack].Index
    → N6
N6 Cast To ARAIController
    Object ← GetController()
    → N7
    CastFailed → (없음)
N7 Controller.StopMovement
    Target ← [Cast To ARAIController].AsARAIController
    → N8
N8 UpdateAttackDirection
    → N9
N9 OnAttackWindupStart
    Attack ← GetArrayItem(Array=Attacks, Dimension 1=[CustomEvent StartAttack].Index)
    → N10
N10 ARActionComponent.SetGroupedActionTimerByEvent
    Target ← ActionComp
    ActionHandle ← CurrentAttackHandle
    Event ← [CustomEvent Evt_WindupDone].OutputDelegate
    Time ← Scaled(Second=Break S_EnemyAttack(S_EnemyAttack=GetArrayItem(Array=Attacks, Dimension 1=[CustomEvent StartAttack].Index)).WindupSeconds)
    bLooping ← false
    TimeGroup ← World
    InitialStartDelay ← 0.000000
    InitialStartDelayVariance ← 0.000000
    bMaxOncePerFrame ← false
    → N11
N11 Branch
    Condition ← [ARActionComponent.SetGroupedActionTimerByEvent].bSuccess
    true → (없음)
    false → N12
N12 ARActionComponent.EndAction
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    → N13
N13 OnAttackCleanup
    → N14
N14 Set CurrentAttackIndex
    CurrentAttackIndex ← -1
```

### Event ReceiveActionCancelled

붙여넣기: 2026-10-15 01:14

```text
N1 Event ReceiveActionCancelled
    입력: ActionHandle:struct, Reason:byte
    → N2
N2 Branch
    Condition ← KismetGuidLibrary.EqualEqual_GuidGuid(A=Break ARActionHandle(ARActionHandle=[Event ReceiveActionCancelled].ActionHandle).Id, B=Break ARActionHandle(ARActionHandle=CurrentAttackHandle).Id)
    true → N3
    false → (없음)
N3 OnAttackCleanup
    → N4
N4 Set CurrentAttackIndex
    CurrentAttackIndex ← -1
```

### Event ReceiveBeginPlay

붙여넣기: 2026-10-15 01:14

```text
N1 Event ReceiveBeginPlay
    → N2
N2 Set ActionComp
    ActionComp ← GetActionComponent()
    → N3
N3 Set MoveComp
    MoveComp ← GetMovementControlComponent()
    → N4
N4 Set CurrentAttackIndex
    CurrentAttackIndex ← -1
    → N5
N5 Set SpriteBaseRotation
    SpriteBaseRotation ← RelativeRotation
    → N6
N6 Set SpriteBaseScale
    SpriteBaseScale ← RelativeScale3D
    → N7
N7 K2_SetTimerDelegate
    Event ← CreateEvent -> Evt_UpdateFacing()
    Time ← 0.050000
    bLooping ← true
    bMaxOncePerFrame ← false
    InitialStartDelay ← 0.000000
    InitialStartDelayVariance ← 0.000000
```

### Event ReceiveCharacterDeath

붙여넣기: 2026-10-15 01:14

```text
N1 Event ReceiveCharacterDeath
    입력: KillingDamage:struct
    → N2
N2 Branch
    Condition ← bDeadHandled
    true → (없음)
    false → N3
N3 Set bDeadHandled
    bDeadHandled ← true
    → N4
N4 OnAttackCleanup
    → N5
N5 K2_DestroyActor
```

### Event ReceiveHit

붙여넣기: 2026-10-13 15:58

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
    true → N5
    false → (없음)
N5 StopDash
```

### Event ReceiveTick

붙여넣기: 2026-10-15 01:14

```text
N1 Event ReceiveTick
    입력: DeltaSeconds:real
    → N2
N2 Branch
    Condition ← bDeadHandled
    true → (없음)
    false → N3
N3 RefreshTarget
    → N4
N4 Branch
    Condition ← [RefreshTarget].bValid
    true → N5
    false → N14
N5 Branch
    Condition ← ARActionComponent.IsActionActive(Target=ActionComp, Handle=CurrentAttackHandle)
    true → (없음)
    false → N6
N6 Branch
    Condition ← ARMovementControlComponent.CanBasicMove(Target=MoveComp)
    true → N7
    false → (없음)
N7 FindUsableAttack
    → N8
N8 Branch
    Condition ← GreaterEqual_IntInt(A=[FindUsableAttack].Index)
    true → N9
    false → N10
N9 StartAttack
    Index ← [FindUsableAttack].Index
N10 Branch
    Condition ← GreaterEqual_DoubleDouble(A=Subtract_DoubleDouble(A=GetGameTimeInSeconds(), B=LastPathRequestTime), B=PathRequestInterval)
    true → N11
    false → (없음)
N11 Cast To ARAIController
    Object ← GetController()
    → N12
    CastFailed → (없음)
N12 ARAIController.ARMoveToActor
    Target ← [Cast To ARAIController].AsARAIController
    Goal ← TargetActor
    AcceptanceRadius ← StopDistance
    → N13
N13 Set LastPathRequestTime
    LastPathRequestTime ← GetGameTimeInSeconds()
N14 Cast To ARAIController
    Object ← GetController()
    → N15
    CastFailed → (없음)
N15 Controller.StopMovement
    Target ← [Cast To ARAIController].AsARAIController
```

## FindUsableAttack

### FindUsableAttack

붙여넣기: 2026-10-08 22:22

```text
N1 ENTRY FindUsableAttack
    → N2
N2 Set Dist
    Dist ← GetXYDistanceToTarget()
    → N3
N3 Set Now
    Now ← GetGameTimeInSeconds()
    → N4
N4 Macro ForEachLoop
    Array ← Attacks
    LoopBody → N5
    Completed → N7
N5 Branch
    Condition ← BooleanAND(A=GreaterEqual_DoubleDouble(A=Dist, B=Break S_EnemyAttack(S_EnemyAttack=[Macro ForEachLoop].Array Element).MinRange), B=LessEqual_DoubleDouble(A=Dist, B=Break S_EnemyAttack(S_EnemyAttack=[Macro ForEachLoop].Array Element).MaxRange), C=BooleanOR(A=GreaterEqual_DoubleDouble(A=Subtract_DoubleDouble(A=Now, B=BlueprintMapLibrary.Map_Find(TargetMap=LastAttackTimes, Key=Break S_EnemyAttack(S_EnemyAttack=[Macro ForEachLoop].Array Element).AttackId).Value), B=Break S_EnemyAttack(S_EnemyAttack=[Macro ForEachLoop].Array Element).Cooldown), B=BlueprintMapLibrary.Map_Find(TargetMap=LastAttackTimes, Key=Break S_EnemyAttack(S_EnemyAttack=[Macro ForEachLoop].Array Element).AttackId).ReturnValue))
    true → N6
    false → (없음)
N6 RETURN
    Index ← [Macro ForEachLoop].Array Index
N7 RETURN
    Index ← -1
```

## FireAtAngle

### FireAtAngle

붙여넣기: 2026-10-12 00:14

```text
N1 ENTRY FireAtAngle
    입력: Attack:struct, Speed:real, MaxDistance:real, Height:real, AngleOffset:real
    → N2
N2 Set SavedDirection
    SavedDirection ← AttackDirection
    → N3
N3 Set AttackDirection
    AttackDirection ← RotateAngleAxis(InVect=[Set SavedDirection].Output_Get, AngleDeg=[ENTRY FireAtAngle].AngleOffset, Axis=0.000000,0.000000,1.000000)
    → N4
N4 FireProjectile
    Attack ← [ENTRY FireAtAngle].Attack
    Speed ← [ENTRY FireAtAngle].Speed
    MaxDistance ← [ENTRY FireAtAngle].MaxDistance
    Height ← [ENTRY FireAtAngle].Height
```

## FireBurstShot

### FireBurstShot

붙여넣기: 2026-10-13 15:44

```text
N1 ENTRY FireBurstShot
    → N2
N2 Branch
    Condition ← bBurstReAim
    true → N3
    false → N4
N3 AimAtTarget
    → N4
N4 FireProjectile
    Attack ← BurstAttack
    Speed ← BurstSpeed
    MaxDistance ← BurstMaxDistance
    Height ← BurstHeight
    → N5
N5 Macro DecrementInt
    Value ← BurstShotsLeft
       → (없음)
```

## FireProjectile

### FireProjectile

붙여넣기: 2026-10-12 00:14

```text
N1 ENTRY FireProjectile
    입력: Attack:struct, Speed:real, MaxDistance:real, Height:real
    → N2
N2 Set AttackDirection
    AttackDirection ← 0, 0, 0
    → N3
N3 SpawnActorFromClass
    Class ← BP_EnemyProjectile_C
    SpawnTransform ← MakeTransform(Location=GetFloorLocation(Offset=[ENTRY FireProjectile].Height), Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    Attack ← [ENTRY FireProjectile].Attack
    Source ← Self
    Facing ← AttackDirection
    speed ← [ENTRY FireProjectile].Speed
    MaxDistance ← [ENTRY FireProjectile].MaxDistance
```

## GetFloorLocation

### GetFloorLocation

붙여넣기: 2026-10-11 21:54

```text
N1 ENTRY GetFloorLocation
    입력: Offset:real
    → N2
N2 RETURN
    Location ← Subtract_VectorVector(A=K2_GetActorLocation(), B=MakeVector(X=0.0, Y=0.0, Z=Subtract_DoubleDouble(A=CapsuleComponent.GetScaledCapsuleHalfHeight(Target=CapsuleComponent), B=[ENTRY GetFloorLocation].Offset)))
```

## LandLeap

### LandLeap

붙여넣기: 2026-10-13 22:43

```text
N1 ENTRY LandLeap
    → N2
N2 Branch
    Condition ← bLeaping
    true → N3
    false → (없음)
N3 ARTimeBlueprintLibrary.ClearTimeGroupTimer
    Handle ← LeapTimer
    → N4
N4 ARMovementControlComponent.StopMovementImmediately
    Target ← MoveComp
    → N5
N5 SceneComponent.K2_SetRelativeLocation
    Target ← Sprite
    NewLocation ← MakeVector(X=BreakVector(InVec=RelativeLocation).X, Y=BreakVector(InVec=RelativeLocation).Y, Z=SpriteBaseZ)
    bSweep ← false
    bTeleport ← false
    → N6
N6 Set HitAttack
    HitAttack ← LeapAttack
    → N7
N7 SetMembers S_EnemyAttack
    StructRef ← [Set HitAttack].Output_Get
    MaxRange ← LeapLandRadius
    HalfAngle ← 0.000000
    → N8
N8 SpawnMeleeHitbox
    Attack ← [Set HitAttack].Output_Get
    Lifetime ← 0.200000
```

## OnAttackCleanup

### OnAttackCleanup

붙여넣기: 2026-10-13 16:03

```text
N1 ENTRY OnAttackCleanup
```

## OnAttackWindupStart

### OnAttackWindupStart

붙여넣기: 2026-10-14 15:20

```text
N1 ENTRY OnAttackWindupStart
    입력: Attack:struct
```

## PrepareLeap

### PrepareLeap

붙여넣기: 2026-10-13 18:58

```text
N1 ENTRY PrepareLeap
    입력: Attack:struct
    → N2
N2 Macro IsValid
    InputObject ← TargetActor
    Is Valid → N3
    Is Not Valid → (없음)
N3 Set LeapTarget
    LeapTarget ← Add_VectorVector(A=Multiply_VectorVector(A=FMin(A=LeapMaxDistance, B=Vector_Distance2D(V1=K2_GetActorLocation(), V2=K2_GetActorLocation(Target=TargetActor))), B=AttackDirection), B=K2_GetActorLocation())
    → N4
N4 ShowCircleTelegraph
    Attack ← [ENTRY PrepareLeap].Attack
    Location ← MakeVector(X=BreakVector(InVec=[Set LeapTarget].Output_Get).X, Y=BreakVector(InVec=[Set LeapTarget].Output_Get).Y, Z=BreakVector(InVec=GetFloorLocation(Offset=2.000000)).Z)
    Radius ← LeapLandRadius
```

## PrepareLob

### PrepareLob

붙여넣기: 2026-10-15 23:23

```text
N1 ENTRY PrepareLob
    입력: Attack:struct
    → N2
N2 Set LobAttack
    LobAttack ← [ENTRY PrepareLob].Attack
    → N3
N3 Set LobTarget
    LobTarget ← MakeVector(X=BreakVector(InVec=K2_GetActorLocation(Target=TargetActor)).X, Y=BreakVector(InVec=K2_GetActorLocation(Target=TargetActor)).Y, Z=BreakVector(InVec=GetFloorLocation(Offset=0.0)).Z)
    → N4
N4 ShowCircleTelegraph
    Attack ← [ENTRY PrepareLob].Attack
    Location ← [Set LobTarget].Output_Get
    Radius ← LobRadius
```

## RefreshTarget

### RefreshTarget

붙여넣기: 2026-10-08 22:12

```text
N1 ENTRY RefreshTarget
    → N2
N2 Set TargetActor
    TargetActor ← GameplayStatics.GetPlayerPawn(PlayerIndex=0)
    → N3
N3 Macro IsValid
    InputObject ← [Set TargetActor].Output_Get
    Is Valid → N4
    Is Not Valid → N5
N4 RETURN
    bValid ← ARCombatBlueprintLibrary.CanDamageTarget(Attacker=Self, Target=[Set TargetActor].Output_Get).ReturnValue
N5 RETURN
    bValid ← false
```

## Scaled

### Scaled

붙여넣기: 2026-10-08 21:52

```text
N1 ENTRY Scaled
    입력: Second:real
    → N2
N2 RETURN
    Result ← Divide_DoubleDouble(A=Multiply_DoubleDouble(A=[ENTRY Scaled].Second, B=100.000000), B=FMax(A=ARStatsBlueprintLibrary.GetFinalStat(StatType=AttackSpeed), B=1.000000))
```

## ShowLineTelegraph

### ShowLineTelegraph

붙여넣기: 2026-10-11 22:07

```text
N1 ENTRY ShowLineTelegraph
    입력: Attack:struct, Length:real, Width:real
    → N2
N2 Branch
    Condition ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY ShowLineTelegraph].Attack).bShowTelegraph
    true → N3
    false → (없음)
N3 SpawnActorFromClass
    Class ← BP_EnemyTelegraphLine_C
    SpawnTransform ← MakeTransform(Location=GetFloorLocation(Offset=2.000000), Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    Length ← [ENTRY ShowLineTelegraph].Length
    Width ← [ENTRY ShowLineTelegraph].Width
    Duration ← Scaled(Second=Break S_EnemyAttack(S_EnemyAttack=[ENTRY ShowLineTelegraph].Attack).WindupSeconds)
    AimTarget ← Select(True=TargetActor, Index=Break S_EnemyAttack(S_EnemyAttack=[ENTRY ShowLineTelegraph].Attack).bAimOnRelease)
    Facing ← AttackDirection
    → N4
N4 Set ActiveTelegraph
    ActiveTelegraph ← [SpawnActorFromClass].ReturnValue
    → N5
N5 ARActionComponent.RegisterActionHitbox
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    HitboxActor ← [Set ActiveTelegraph].Output_Get
```

## ShowFanLineTelegraph

### ShowFanLineTelegraph

붙여넣기: 2026-11-10 (카테고리 Telegraph). 여러 갈래 직선 전조. 각도 = (Index − (Count−1)/2) × AngleStep.

```text
N1 ENTRY ShowFanLineTelegraph
    입력: Attack:struct, Length:real, Width:real, Count:int, AngleStep:real
    → N2
N2 Branch
    Condition ← Break S_EnemyAttack(Attack).bShowTelegraph
    true → N3
N3 ForLoop
    FirstIndex ← 0
    LastIndex ← Subtract_IntInt(A=Count, B=1)
    LoopBody → N4
N4 SpawnActorFromClass   (붙여넣을 당시 ErrorType=1 표시)
    Class ← BP_EnemyTelegraphLine_C
    SpawnTransform ← MakeTransform(Location=GetFloorLocation(Offset=2.0), Rotation=0,0,0, Scale=1,1,1)
    Length ← [ENTRY].Length
    Width ← [ENTRY].Width
    Duration ← Scaled(Second=Break S_EnemyAttack(Attack).WindupSeconds)
    AimTarget ← (비움 — 조준 추적 없음, 줄마다 따라가면 한 줄로 겹치기 때문)
    Facing ← RotateAngleAxis(InVect=AttackDirection, AngleDeg=Multiply(Subtract(Conv_IntToDouble(Index), Divide_DoubleDouble(Conv_IntToDouble(Count−1), 2.0)), AngleStep), Axis=0,0,1)
    → N5
N5 TrackEnemyEffect(Source=Self, Effect=[N4].ReturnValue)
    → N6
N6 Set ActiveTelegraph ← [N4].ReturnValue
    → N7
N7 ActionComp.RegisterActionHitbox(Handle=CurrentAttackHandle, HitboxActor=ActiveTelegraph)
```

- 2026-11-10 수정 완료: AimTarget 연결 해제, (Count−1)/2를 실수 나눗셈으로 변경(짝수 갈래도 대칭).

## ShowSectorTelegraph

### ShowSectorTelegraph

붙여넣기: 2026-10-15 00:25

```text
N1 ENTRY ShowSectorTelegraph
    입력: Attack:struct
    → N2
N2 Branch
    Condition ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY ShowSectorTelegraph].Attack).bShowTelegraph
    true → N3
    false → (없음)
N3 SpawnActorFromClass
    Class ← BP_EnemyTelegraph_C
    SpawnTransform ← MakeTransform(Location=GetFloorLocation(Offset=2.000000), Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    Radius ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY ShowSectorTelegraph].Attack).MaxRange
    HalfAngle ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY ShowSectorTelegraph].Attack).HalfAngle
    Facing ← AttackDirection
    Duration ← Scaled(Second=Break S_EnemyAttack(S_EnemyAttack=[ENTRY ShowSectorTelegraph].Attack).WindupSeconds)
    → N4
N4 Set ActiveTelegraph
    ActiveTelegraph ← [SpawnActorFromClass].ReturnValue
    → N5
N5 ARActionComponent.RegisterActionHitbox
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    HitboxActor ← [Set ActiveTelegraph].Output_Get
```

## SpawnGroundZone

### SpawnGroundZone

붙여넣기: 2026-10-14 15:55

```text
N1 ENTRY SpawnGroundZone
    입력: Location:struct, Radius:real, Lifetime:real, DamageCoef:real, DamageInterval:real, DamageName:name, DamageAttribute:byte, ZoneColor:struct
    → N2
N2 SpawnActorFromClass
    Class ← BP_GroundZone_C
    SpawnTransform ← MakeTransform(Location=[ENTRY SpawnGroundZone].Location, Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    Radius ← [ENTRY SpawnGroundZone].Radius
    Lifetime ← [ENTRY SpawnGroundZone].Lifetime
    BaseDamage ← Multiply_DoubleDouble(A=[ENTRY SpawnGroundZone].DamageCoef, B=ARStatsComponent.GetFinalStat(Target=GetStatsComponent(), StatType=AttackPower))
    DamageInterval ← [ENTRY SpawnGroundZone].DamageInterval
    DamageName ← [ENTRY SpawnGroundZone].DamageName
    DamageAttribute ← [ENTRY SpawnGroundZone].DamageAttribute
    ZoneColor ← [ENTRY SpawnGroundZone].ZoneColor
    → N3
N3 RETURN
    Zone ← [SpawnActorFromClass].ReturnValue
```

## SpawnMeleeHitbox

### SpawnMeleeHitbox

붙여넣기: 2026-11-09 (0.6.2 기준 확인) — 입력 Attack, Lifetime, **StunDuration**. Spawn 바로 뒤 `ARMapBlueprintLibrary.TrackEnemyEffect(Source=Self, Effect=히트박스)`가 추가됨(맵 0.6.x). Spawn의 StunDuration ← 입구 StunDuration 연결 정상. 이하 N2~ 는 10-11본 기준.

```text
N1 ENTRY SpawnMeleeHitbox
    입력: Attack:struct, Lifetime:real, StunDuration:real
    → N2
N2 SpawnActorFromClass
    Class ← BP_EnemyHitbox_C
    SpawnTransform ← MakeTransform(Location=K2_GetActorLocation(), Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    Attack ← [ENTRY SpawnMeleeHitbox].Attack
    Radius ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY SpawnMeleeHitbox].Attack).MaxRange
    HalfAngle ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY SpawnMeleeHitbox].Attack).HalfAngle
    Facing ← AttackDirection
    → N3
N3 Macro IsValid
    InputObject ← [SpawnActorFromClass].ReturnValue
    Is Valid → N4
    Is Not Valid → (없음)
N4 ARActionHitboxActor.InitializeHitbox
    Target ← [SpawnActorFromClass].ReturnValue
    InActionHandle ← CurrentAttackHandle
    InCombatSource ← Self
    InHitPolicy ← OncePerTarget
    Lifetime ← [ENTRY SpawnMeleeHitbox].Lifetime
    → N5
N5 Branch
    Condition ← [ARActionHitboxActor.InitializeHitbox].ReturnValue
    true → N6
    false → N8
N6 BP_EnemyHitbox_C.Activate
    Target ← [SpawnActorFromClass].ReturnValue
    → N7
N7 RETURN
    Hitbox ← [SpawnActorFromClass].ReturnValue
N8 K2_DestroyActor
    Target ← [SpawnActorFromClass].ReturnValue
    → N9
N9 RETURN
```

## SpawnTornado

### SpawnTornado

붙여넣기: 2026-10-16 00:01

```text
N1 ENTRY SpawnTornado
    입력: Location:struct, Radius:real, Lifetime:real, DamageCoef:real, DamageInterval:real, DamageName:name, DamageAttribute:byte, ZoneColor:struct, MoveDir:struct, MoveSpeed:real, PullSpeed:real
    → N2
N2 SpawnActorFromClass
    Class ← BP_Tornado_C
    SpawnTransform ← MakeTransform(Location=[ENTRY SpawnTornado].Location, Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    MoveDir ← [ENTRY SpawnTornado].MoveDir
    MoveSpeed ← [ENTRY SpawnTornado].MoveSpeed
    PullSpeed ← [ENTRY SpawnTornado].PullSpeed
    Radius ← [ENTRY SpawnTornado].Radius
    Lifetime ← [ENTRY SpawnTornado].Lifetime
    BaseDamage ← Multiply_DoubleDouble(A=[ENTRY SpawnTornado].DamageCoef, B=ARStatsComponent.GetFinalStat(Target=GetStatsComponent(), StatType=AttackPower))
    DamageInterval ← [ENTRY SpawnTornado].DamageInterval
    DamageName ← [ENTRY SpawnTornado].DamageName
    DamageAttribute ← [ENTRY SpawnTornado].DamageAttribute
    ZoneColor ← [ENTRY SpawnTornado].ZoneColor
    bPoisonGauge ← False
    SlowPercent ← 0.000000
    → N3
N3 RETURN
    Tornado ← [SpawnActorFromClass].ReturnValue
```

## StartBurst

### StartBurst

붙여넣기: 2026-10-13 15:44

```text
N1 ENTRY StartBurst
    입력: Attack:struct, Speed:real, MaxDistance:real, Height:real, Shots:int, Interval:real, bReAim:bool
    → N2
N2 Set BurstAttack
    BurstAttack ← [ENTRY StartBurst].Attack
    → N3
N3 Set BurstSpeed
    BurstSpeed ← [ENTRY StartBurst].Speed
    → N4
N4 Set BurstMaxDistance
    BurstMaxDistance ← [ENTRY StartBurst].MaxDistance
    → N5
N5 Set BurstHeight
    BurstHeight ← [ENTRY StartBurst].Height
    → N6
N6 Set BurstShotsLeft
    BurstShotsLeft ← [ENTRY StartBurst].Shots
    → N7
N7 Set bBurstReAim
    bBurstReAim ← [ENTRY StartBurst].bReAim
    → N8
N8 FireBurstShot
    → N9
N9 Branch
    Condition ← Greater_ByteByte(A=[Set BurstShotsLeft].Output_Get)
    true → N10
    false → (없음)
N10 ARActionComponent.SetGroupedActionTimerByEvent
    Target ← ActionComp
    ActionHandle ← CurrentAttackHandle
    Event ← CreateEvent -> Evt_BurstShot()
    Time ← [ENTRY StartBurst].Interval
    bLooping ← true
    TimeGroup ← World
    InitialStartDelay ← 0.000000
    InitialStartDelayVariance ← 0.000000
    bMaxOncePerFrame ← false
    → N11
N11 Set BurstTimer
    BurstTimer ← [ARActionComponent.SetGroupedActionTimerByEvent].ReturnValue
```

## StartCombo

### StartCombo

붙여넣기: 2026-10-15 00:08

```text
N1 ENTRY StartCombo
    입력: Attack:struct, Hits:int, Interval:real, bReAim:bool
    → N2
N2 Set ComboAttack
    ComboAttack ← [ENTRY StartCombo].Attack
    → N3
N3 Set ComboHitsLeft
    ComboHitsLeft ← [ENTRY StartCombo].Hits
    → N4
N4 Set ComboInterval
    ComboInterval ← [ENTRY StartCombo].Interval
    → N5
N5 Set bComboReAim
    bComboReAim ← [ENTRY StartCombo].bReAim
    → N6
N6 ComboHit
    → N7
N7 ARActionComponent.SetGroupedActionTimerByEvent
    Target ← ActionComp
    ActionHandle ← CurrentAttackHandle
    Event ← CreateEvent -> Evt_ComboStep()
    Time ← 0.020000
    bLooping ← true
    TimeGroup ← World
    InitialStartDelay ← 0.000000
    InitialStartDelayVariance ← 0.000000
    bMaxOncePerFrame ← true
    → N8
N8 Set ComboTimer
    ComboTimer ← [ARActionComponent.SetGroupedActionTimerByEvent].ReturnValue
```

## StartDash

### StartDash

붙여넣기: 2026-10-13 16:01

```text
N1 ENTRY StartDash
    입력: Attack:struct
    → N2
N2 Set DashStart
    DashStart ← K2_GetActorLocation()
    → N3
N3 Set DashStartTime
    DashStartTime ← ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World)
    → N4
N4 Set bDashing
    bDashing ← true
    → N5
N5 Set HitAttack
    HitAttack ← [ENTRY StartDash].Attack
    → N6
N6 SetMembers S_EnemyAttack
    StructRef ← [Set HitAttack].Output_Get
    MaxRange ← DashHitRadius
    HalfAngle ← 0.000000
    → N7
N7 SpawnMeleeHitbox
    Attack ← [Set HitAttack].Output_Get
    Lifetime ← DashMaxSeconds
    → N8
N8 Set DashHitbox
    DashHitbox ← [SpawnMeleeHitbox].Hitbox
    → N9
N9 Macro IsValid
    InputObject ← [Set DashHitbox].Output_Get
    Is Valid → N10
    Is Not Valid → N11
N10 K2_AttachToActor
    Target ← [Set DashHitbox].Output_Get
    ParentActor ← Self
    SocketName ← None
    LocationRule ← KeepWorld
    RotationRule ← KeepWorld
    ScaleRule ← KeepWorld
    bWeldSimulatedBodies ← false
    → N11
N11 ARActionComponent.SetGroupedActionTimerByEvent
    Target ← ActionComp
    ActionHandle ← CurrentAttackHandle
    Event ← CreateEvent -> Evt_DashStep()
    Time ← DashStepInterval
    bLooping ← true
    TimeGroup ← World
    InitialStartDelay ← 0.000000
    InitialStartDelayVariance ← 0.000000
    bMaxOncePerFrame ← true
    → N12
N12 Set DashTimer
    DashTimer ← [ARActionComponent.SetGroupedActionTimerByEvent].ReturnValue
    → N13
N13 Branch
    Condition ← [ARActionComponent.SetGroupedActionTimerByEvent].bSuccess
    true → (없음)
    false → N14
N14 StopDash
```

## StartLeap

### StartLeap

붙여넣기: 2026-10-14 15:22

```text
N1 ENTRY StartLeap
    입력: Attack:struct
    → N2
N2 Set LeapAttack
    LeapAttack ← [ENTRY StartLeap].Attack
    → N3
N3 Set LeapStart
    LeapStart ← K2_GetActorLocation()

(붙여넣을 당시 이벤트에 연결 안 된 실행 노드: Set LeapStartTime, LandLeap, Set SpriteBaseZ, PrimitiveComponent.SetCollisionResponseToChannel, Set bLeaping, Set LeapTimer, ARActionComponent.SetGroupedActionTimerByEvent, Branch)
```

## StartLob

### StartLob

붙여넣기: 2026-10-15 23:24

```text
N1 ENTRY StartLob
    입력: Attack:struct
    → N2
N2 ShowCircleTelegraph
    Attack ← [ENTRY StartLob].Attack
    Location ← LobTarget
    Radius ← LobRadius
    → N3
N3 SpawnActorFromClass
    Class ← BP_EnemyLobShot_C
    SpawnTransform ← GetTransform()
    CollisionHandlingOverride ← Undefined
    TransformScaleMethod ← MultiplyWithRoot
    StartLoc ← K2_GetActorLocation()
    TargetLoc ← LobTarget
    FlightTime ← LobFlightTime
    ArcHeight ← LobArcHeight
    → N4
N4 ARActionComponent.SetGroupedActionTimerByEvent
    Target ← ActionComp
    ActionHandle ← CurrentAttackHandle
    Event ← CreateEvent -> Evt_LobLand ()
    Time ← LobFlightTime
    bLooping ← false
    TimeGroup ← World
    InitialStartDelay ← 0.000000
    InitialStartDelayVariance ← 0.000000
    bMaxOncePerFrame ← false
```

## StopDash

### StopDash

붙여넣기: 2026-10-13 16:02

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

## UpdateFacing

### UpdateFacing

붙여넣기: 2026-10-15 00:57

```text
N1 ENTRY UpdateFacing
    입력: Dir:struct
    → N2
N2 Branch
    Condition ← Greater_DoubleDouble(A=Abs(A=Dot_VectorVector(A=Normal(A=[ENTRY UpdateFacing].Dir, Tolerance=0.000100), B=GetRightVector(InRot=PlayerCameraManager.GetCameraRotation(Target=GameplayStatics.GetPlayerCameraManager(PlayerIndex=0))))), B=0.100000)
    true → N3
    false → (없음)
N3 Set bFacingRight
    bFacingRight ← GreaterEqual_DoubleDouble(A=Dot_VectorVector(A=Normal(A=[ENTRY UpdateFacing].Dir, Tolerance=0.000100), B=GetRightVector(InRot=PlayerCameraManager.GetCameraRotation(Target=GameplayStatics.GetPlayerCameraManager(PlayerIndex=0)))))
    → N4
N4 SceneComponent.SetRelativeScale3D
    Target ← Sprite
    NewScale3D ← MakeVector(X=Multiply_DoubleDouble(A=BreakVector(InVec=SpriteBaseScale).X, B=SelectFloat(A=1.000000, B=-1.000000, bPickA=bFacingRight)), Y=BreakVector(InVec=SpriteBaseScale).Y, Z=BreakVector(InVec=SpriteBaseScale).Z)
    → N5
N5 SceneComponent.K2_SetRelativeRotation
    Target ← Sprite
    NewRotation ← ComposeRotators(A=MakeRotator(X (Roll)=0.0, Y (Pitch)=Multiply_DoubleDouble(A=FClamp(Value=DegAtan2(Y=Abs(A=Dot_VectorVector(A=Normal(A=[ENTRY UpdateFacing].Dir, Tolerance=0.000100), B=GetRightVector(InRot=PlayerCameraManager.GetCameraRotation(Target=[GameplayStatics.GetPlayerCameraManager].ReturnValue)))), X=Dot_VectorVector(A=Normal(A=[ENTRY UpdateFacing].Dir, Tolerance=0.000100), B=GetUpVector(InRot=PlayerCameraManager.GetCameraRotation(Target=GameplayStatics.GetPlayerCameraManager(PlayerIndex=0))))), Min=Subtract_DoubleDouble(B=MaxSpriteTilt), Max=MaxSpriteTilt), B=SelectFloat(A=1.000000, B=-1.000000, bPickA=bFacingRight)), Z (Yaw)=0.0), B=SpriteBaseRotation)
    bSweep ← false
    bTeleport ← false
```
