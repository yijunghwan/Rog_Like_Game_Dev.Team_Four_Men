# BP_GroundZone 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## EventGraph

### Event ReceiveBeginPlay

붙여넣기: 2026-10-15 22:48

```text
N1 Event ReceiveBeginPlay
    → N2
N2 Set SpawnTime
    SpawnTime ← ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World)
    → N3
N3 SceneComponent.SetRelativeScale3D
    Target ← ZoneDecal
    NewScale3D ← MakeVector(X=1.000000, Y=Divide_DoubleDouble(A=Radius, B=50.000000), Z=Divide_DoubleDouble(A=Radius, B=50.000000))
    → N4
N4 DecalComponent.CreateDynamicMaterialInstance
    Target ← ZoneDecal
    → N5
N5 MaterialInstanceDynamic.SetVectorParameterValue
    Target ← [DecalComponent.CreateDynamicMaterialInstance].ReturnValue
    ParameterName ← Color
    Value ← ZoneColor
```

### Event ReceiveEndPlay

붙여넣기: 2026-10-15 22:48

```text
N1 Event ReceiveEndPlay
    입력: EndPlayReason:byte
    → N2
N2 Branch
    Condition ← bSlowApplied
    true → N3
    false → (없음)
N3 ARStatsBlueprintLibrary.RemoveStatModifier
    Target ← GameplayStatics.GetPlayerCharacter(PlayerIndex=0)
    Handle ← SlowHandle
```

### Event ReceiveTick

붙여넣기: 2026-10-15 22:48

```text
N1 Event ReceiveTick
    입력: DeltaSeconds:real
    → N2
N2 Branch
    Condition ← GreaterEqual_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=SpawnTime), B=Lifetime)
    true → N3
    false → N4
N3 K2_DestroyActor
N4 Macro IsValid
    InputObject ← GameplayStatics.GetPlayerCharacter(PlayerIndex=0)
    Is Valid → N5
    Is Not Valid → (없음)
N5 Branch
    Condition ← LessEqual_DoubleDouble(A=Vector_Distance2D(V1=K2_GetActorLocation(Target=GameplayStatics.GetPlayerCharacter(PlayerIndex=0)), V2=K2_GetActorLocation()), B=Radius)
    true → N6
    false → N19
N6 Branch
    Condition ← BooleanAND(A=Less_DoubleDouble(A=SlowPercent), B=Not_PreBool(A=bSlowApplied))
    true → N7
    false → N18
N7 ARStatsBlueprintLibrary.ApplyStatModifier
    Target ← GameplayStatics.GetPlayerCharacter(PlayerIndex=0)
    Spec ← Make ARStatModifierSpec(Stat Type=MoveSpeed, Operation=AdditivePercent, Value=SlowPercent, Duration=-1.000000, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Stack Only=False, Stack Group Handle=(Id=00000000000000000000000000000000), Affected by Tenacity=False, HUDDisplay=Hidden, Guarantee Invulnerability=False, Guarantee Evasion=False)
    → N8
N8 Set SlowHandle
    SlowHandle ← [ARStatsBlueprintLibrary.ApplyStatModifier].ReturnValue
    → N9
N9 Set bSlowApplied
    bSlowApplied ← true
    → N10
N10 Branch
    Condition ← bPoisonGauge
    true → N11
    false → N17
N11 ARCombatBlueprintLibrary.ApplyCombatDamage
    Request ← Make ARCombatDamageRequest(Attacker=Self, Target=GameplayStatics.GetPlayerCharacter(PlayerIndex=0), Delivery=Direct, Attribute=DamageAttribute, Base Damage=BaseDamage, Attack Power Coefficient=0.000000, Spell Power Coefficient=0.000000, Guaranteed Hit=False, Apply Evasion=True, Can Crit=True, Guaranteed Critical=False, Apply Amplification=True, Ignore Defense=False, Ignore Shield=False, Apply Absorption=False, Apply on Hit Effects=True, Apply Groggy Damage=True, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Damage Name=DamageName, Damage Name Interval=DamageInterval, Ignore Damage Name Interval=False, Attack Tag=(TagName=\"\"))
    → N12
N12 GameplayStatics.GetActorOfClass
    ActorClass ← BP_PoisonGauge_C
    → N13
N13 Macro IsValid
    InputObject ← [GameplayStatics.GetActorOfClass].ReturnValue
    Is Valid → N14
    Is Not Valid → N15
N14 BP_PoisonGauge_C.ReportPlayerInPoison
    Target ← [GameplayStatics.GetActorOfClass].ReturnValue
    Damage ← BaseDamage
N15 SpawnActorFromClass
    Class ← BP_PoisonGauge_C
    SpawnTransform ← MakeTransform(Location=0, 0, 0, Rotation=0, 0, 0, Scale=1.000000,1.000000,1.000000)
    CollisionHandlingOverride ← AlwaysSpawn
    TransformScaleMethod ← MultiplyWithRoot
    → N16
N16 BP_PoisonGauge_C.ReportPlayerInPoison
    Target ← [SpawnActorFromClass].ReturnValue
    Damage ← BaseDamage
N17 ARCombatBlueprintLibrary.ApplyCombatDamage
    Request ← Make ARCombatDamageRequest(Attacker=Self, Target=GameplayStatics.GetPlayerCharacter(PlayerIndex=0), Delivery=Direct, Attribute=DamageAttribute, Base Damage=BaseDamage, Attack Power Coefficient=0.000000, Spell Power Coefficient=0.000000, Guaranteed Hit=False, Apply Evasion=True, Can Crit=True, Guaranteed Critical=False, Apply Amplification=True, Ignore Defense=False, Ignore Shield=False, Apply Absorption=False, Apply on Hit Effects=True, Apply Groggy Damage=True, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Damage Name=DamageName, Damage Name Interval=DamageInterval, Ignore Damage Name Interval=False, Attack Tag=(TagName=\"\"))
N18 Branch
    Condition ← Greater_DoubleDouble(A=BaseDamage)
    true → N10
    false → (없음)
N19 Branch
    Condition ← bSlowApplied
    true → N20
    false → (없음)
N20 ARStatsBlueprintLibrary.RemoveStatModifier
    Target ← GameplayStatics.GetPlayerCharacter(PlayerIndex=0)
    Handle ← SlowHandle
    → N21
N21 Set bSlowApplied
    bSlowApplied ← false
```

