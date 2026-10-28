# BP_EnemyTelegraph 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## EventGraph

### Event ReceiveBeginPlay

붙여넣기: 2026-10-15 00:26

```text
N1 Event ReceiveBeginPlay
    → N2
N2 PrimitiveComponent.CreateDynamicMaterialInstance
    Target ← Plane
    ElementIndex ← 0
    SourceMaterial ← M_EnemyTelegraph
    OptionalName ← None
    → N3
N3 Set MID
    MID ← [PrimitiveComponent.CreateDynamicMaterialInstance].ReturnValue
    → N4
N4 MaterialInstanceDynamic.SetScalarParameterValue
    Target ← [Set MID].Output_Get
    ParameterName ← Radius
    Value ← Radius
    → N5
N5 MaterialInstanceDynamic.SetVectorParameterValue
    Target ← [Set MID].Output_Get
    ParameterName ← Facing
    Value ← Conv_VectorToLinearColor(InVec=Facing)
    → N6
N6 MaterialInstanceDynamic.SetScalarParameterValue
    Target ← [Set MID].Output_Get
    ParameterName ← CosHalfAngle
    Value ← SelectFloat(A=DegCos(A=HalfAngle), B=-1.000000, bPickA=Greater_DoubleDouble(A=HalfAngle))
    → N7
N7 SceneComponent.SetRelativeScale3D
    Target ← Plane
    NewScale3D ← MakeVector(X=Divide_DoubleDouble(A=Radius, B=50.000000), Y=Divide_DoubleDouble(A=Radius, B=50.000000), Z=1.000000)
```

### Event ReceiveTick

붙여넣기: 2026-10-09 20:56

```text
N1 Event ReceiveTick
    입력: DeltaSeconds:real
    → N2
N2 Set Elapsed
    Elapsed ← Add_DoubleDouble(A=[Event ReceiveTick].DeltaSeconds, B=Elapsed)
    → N3
N3 MaterialInstanceDynamic.SetScalarParameterValue
    Target ← MID
    ParameterName ← Progress
    Value ← FClamp(Value=Divide_DoubleDouble(A=[Set Elapsed].Output_Get, B=Duration), Min=0.0, Max=1.0)
```

