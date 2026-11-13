# BP_EnemyTelegraphLineFan 내부 구조

> 부모 = BP_EnemyTelegraphLine. 경로 `/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyTelegraphLineFan`. 2026-11-10 사용자 붙여넣기 기준.
> 여러 갈래 직선 전조가 각도 차이를 유지한 채 AimTarget(플레이어)를 따라가게 하는 자식. `ShowFanLineTelegraph`가 생성(예정).
> 변수: AngleOffset(Float, Expose on Spawn). BeginPlay·ActorBeginOverlap 오버라이드는 비활성(부모 그대로).

## EventGraph

### Event ReceiveTick

```text
N1 Event Tick (DeltaSeconds)
    → N2
N2 Parent: Tick(DeltaSeconds)      (부모가 AimTarget 쪽으로 FaceTo + 진행도 갱신)
    → N3
N3 IsValid(AimTarget)
    Is Valid → N4
N4 FaceTo
    Dir ← RotateAngleAxis(InVect=MakeVector(X=Break(AimTarget.GetActorLocation − GetActorLocation).X, Y=…Y, Z=0), AngleDeg=AngleOffset, Axis=0,0,1)
```

- 2026-11-10 확인: 부모 Tick과 달리 MakeVector 뒤에 Normalize가 없음 → 길이가 거리만큼인 벡터가 FaceTo로 들어감. Normalize 추가 권장.
