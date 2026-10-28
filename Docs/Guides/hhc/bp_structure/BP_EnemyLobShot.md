# BP_EnemyLobShot 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## EventGraph

### Event ReceiveBeginPlay

붙여넣기: 2026-10-15 23:00

```text
N1 Event ReceiveBeginPlay
    → N2
N2 Set StartTime
    StartTime ← ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World)
```

### Event ReceiveTick

붙여넣기: 2026-10-15 23:00

```text
N1 Event ReceiveTick
    입력: DeltaSeconds:real
    → N2
N2 K2_SetActorLocation
    NewLocation ← Add_VectorVector(A=VLerp(A=StartLoc, B=TargetLoc, Alpha=FClamp(Value=Divide_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=StartTime), B=FlightTime), Min=0.0, Max=1.0)), B=MakeVector(X=0.0, Y=0.0, Z=Multiply_DoubleDouble(A=Multiply_DoubleDouble(A=Multiply_DoubleDouble(A=ArcHeight, B=4.000000), B=FClamp(Value=Divide_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=StartTime), B=FlightTime), Min=0.0, Max=1.0)), B=Subtract_DoubleDouble(A=1.000000, B=FClamp(Value=Divide_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=StartTime), B=FlightTime), Min=0.0, Max=1.0)))))
    bSweep ← false
    bTeleport ← false
    → N3
N3 Branch
    Condition ← GreaterEqual_DoubleDouble(A=FClamp(Value=Divide_DoubleDouble(A=Subtract_DoubleDouble(A=ARTimeBlueprintLibrary.GetTimeGroupSeconds(TimeGroup=World), B=StartTime), B=FlightTime), Min=0.0, Max=1.0), B=1.000000)
    true → N4
    false → (없음)
N4 K2_DestroyActor
```

