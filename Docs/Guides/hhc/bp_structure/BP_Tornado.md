# BP_Tornado 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## EventGraph

### Event ReceiveActorBeginOverlap

붙여넣기: 2026-10-16 00:26

```text
N1 Event ReceiveActorBeginOverlap
    입력: OtherActor:object

(붙여넣을 당시 이벤트에 연결 안 된 실행 노드: CharacterMovementComponent.AddImpulse)
```

### Event ReceiveBeginPlay

붙여넣기: 2026-10-16 00:26

```text
N1 Event ReceiveBeginPlay
    → N2
N2 Parent: ReceiveBeginPlay
```

### Event ReceiveTick

붙여넣기: 2026-10-16 00:26

```text
N1 Event ReceiveTick
    입력: DeltaSeconds:real
    → N2
N2 Parent: ReceiveTick
    DeltaSeconds ← [Event ReceiveTick].DeltaSeconds
    → N3
N3 K2_SetActorLocation
    NewLocation ← Add_VectorVector(A=K2_GetActorLocation(), B=Multiply_VectorVector(A=Multiply_VectorVector(A=MoveDir, B=MoveSpeed), B=[Event ReceiveTick].DeltaSeconds))
    bSweep ← false
    bTeleport ← false
    → N4
N4 Macro IsValid
    InputObject ← GameplayStatics.GetPlayerCharacter(PlayerIndex=0)
    Is Valid → N5
    Is Not Valid → (없음)
N5 Branch
    Condition ← LessEqual_DoubleDouble(A=Vector_Distance2D(V1=K2_GetActorLocation(Target=GameplayStatics.GetPlayerCharacter(PlayerIndex=0)), V2=K2_GetActorLocation()), B=PullRadius)
    true → (없음)
    false → (없음)
```

