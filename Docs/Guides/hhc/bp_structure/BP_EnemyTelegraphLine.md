# BP_EnemyTelegraphLine 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## EventGraph

### Event ReceiveBeginPlay

붙여넣기: 2026-10-11 21:10

```text
N1 Event ReceiveBeginPlay
    → N2
N2 PrimitiveComponent.CreateDynamicMaterialInstance
    Target ← Plane
    ElementIndex ← 0
    SourceMaterial ← M_EnemyTelegraph_Line
    OptionalName ← None
    → N3
N3 Set MID
    MID ← [PrimitiveComponent.CreateDynamicMaterialInstance].ReturnValue
    → N4
N4 SceneComponent.K2_SetRelativeLocation
    Target ← Plane
    NewLocation ← MakeVector(X=Divide_DoubleDouble(A=Length, B=2.000000), Y=0.0, Z=0.0)
    bSweep ← false
    bTeleport ← false
    → N5
N5 SceneComponent.SetRelativeScale3D
    Target ← Plane
    NewScale3D ← MakeVector(X=Divide_DoubleDouble(A=Length, B=100.000000), Y=Divide_DoubleDouble(A=Width, B=100.000000), Z=1.000000)
    → N6
N6 FaceTo
    Dir ← Facing
```

### Event ReceiveTick

붙여넣기: 2026-10-11 21:10

```text
N1 Event ReceiveTick
    입력: DeltaSeconds:real
    → N2
N2 Macro IsValid
    InputObject ← AimTarget
    Is Valid → N3
    Is Not Valid → N4
N3 FaceTo
    Dir ← Normal(A=MakeVector(X=BreakVector(InVec=Subtract_VectorVector(A=K2_GetActorLocation(Target=AimTarget), B=K2_GetActorLocation())).X, Y=BreakVector(InVec=Subtract_VectorVector(A=K2_GetActorLocation(Target=AimTarget), B=K2_GetActorLocation())).Y, Z=0.0), Tolerance=0.000100)
    → N4
N4 Set Elapsed
    Elapsed ← Add_DoubleDouble(A=[Event ReceiveTick].DeltaSeconds, B=Elapsed)
    → N5
N5 MaterialInstanceDynamic.SetScalarParameterValue
    Target ← MID
    ParameterName ← Progress
    Value ← FClamp(Value=Add_DoubleDouble(A=[Set Elapsed].Output_Get, B=Duration), Min=0.0, Max=1.0)
```

