# BP_PoisonGauge 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## ApplyPoison

### ApplyPoison

붙여넣기: 2026-10-14 17:16

```text
N1 ENTRY ApplyPoison
    → N2
N2 Macro IsValid
    InputObject ← GameplayStatics.GetPlayerCharacter(PlayerIndex=0)
    Is Valid → N3
    Is Not Valid → (없음)
N3 ARCombatBlueprintLibrary.ApplyDamageOverTime
    Spec ← Make ARDamageOverTimeSpec(Damage Request=Make ARCombatDamageRequest(Attacker=Self, Target=GameplayStatics.GetPlayerCharacter(PlayerIndex=0), Delivery=Direct, Attribute=PoisonAttribute, Base Damage=PoisonDamage, Attack Power Coefficient=0.000000, Spell Power Coefficient=0.000000, Guaranteed Hit=False, Apply Evasion=True, Can Crit=True, Guaranteed Critical=False, Apply Amplification=True, Ignore Defense=False, Ignore Shield=False, Apply Absorption=False, Apply on Hit Effects=True, Apply Groggy Damage=True, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Damage Name=PoisonDotName, Damage Name Interval=0.200000, Ignore Damage Name Interval=False, Attack Tag=(TagName=\"\")), Duration=PoisonDuration, Tick Interval=PoisonTickInterval, Dot Name=PoisonDotName, Stack Policy=RefreshSameName, Apply Stagger Each Tick=false, Stagger Template=(BaseStaggerDamage=0.000000,StaggerMultiplier=1.000000,Source=(Category=Other,SourceId=\"\",DisplayName=\"\"),EffectName=\"\"))
    → N4
N4 Set bPoisoned
    bPoisoned ← true
    → N5
N5 Set PoisonEndTime
    PoisonEndTime ← Add_DoubleDouble(A=PoisonDuration, B=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World))
    → N6
N6 SceneComponent.K2_AttachToComponent
    Target ← PoisonFX
    Parent ← RootComponent
    SocketName ← None
    LocationRule ← SnapToTarget
    RotationRule ← KeepWorld
    ScaleRule ← KeepWorld
    bWeldSimulatedBodies ← TRUE
    → N7
N7 SceneComponent.SetVisibility
    Target ← PoisonFX
    bNewVisibility ← true
    bPropagateToChildren ← false
    → N8
N8 PaperFlipbookComponent.PlayFromStart
    Target ← PoisonFX
```

## EventGraph

### Event ReceiveActorBeginOverlap

붙여넣기: 2026-10-14 17:14

```text
N1 Event ReceiveActorBeginOverlap
    입력: OtherActor:object
```

### Event ReceiveBeginPlay

붙여넣기: 2026-10-14 17:14

```text
N1 Event ReceiveBeginPlay
```

### Event ReceiveTick

붙여넣기: 2026-10-14 17:14

```text
N1 Event ReceiveTick
    입력: DeltaSeconds:real
    → N2
N2 Branch
    Condition ← bPoisoned
    true → N3
    false → N7
N3 Branch
    Condition ← GreaterEqual_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=PoisonEndTime)
    true → N4
    false → (없음)
N4 Set bPoisoned
    bPoisoned ← false
    → N5
N5 Set Gauge
    Gauge ← 0.0
    → N6
N6 SceneComponent.SetVisibility
    Target ← PoisonFX
    bNewVisibility ← true
    bPropagateToChildren ← false
N7 Branch
    Condition ← LessEqual_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=LastInPoisonTime), B=0.150000)
    true → N8
    false → N11
N8 Set Gauge
    Gauge ← FMin(A=Add_DoubleDouble(A=Gauge, B=Divide_DoubleDouble(A=Multiply_DoubleDouble(A=[Event ReceiveTick].DeltaSeconds, B=ARTimeBlueprintLibrary.GetTimeGroupRate(TimeGroup=World)), B=FillSeconds)), B=1.000000)
    → N9
N9 Branch
    Condition ← GreaterEqual_DoubleDouble(A=[Set Gauge].Output_Get, B=1.000000)
    true → N10
    false → (없음)
N10 ApplyPoison
N11 Set Gauge
    Gauge ← FMax(A=Multiply_DoubleDouble(A=Subtract_DoubleDouble(A=Gauge, B=Multiply_DoubleDouble(A=[Event ReceiveTick].DeltaSeconds, B=ARTimeBlueprintLibrary.GetTimeGroupRate(TimeGroup=World))), B=DecayPerSecond), B=0.0)
```

