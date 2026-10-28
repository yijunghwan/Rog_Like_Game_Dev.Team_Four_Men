# BP_Ork_Archer 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## OnAttackRelease

### OnAttackRelease

붙여넣기: 2026-10-12 00:10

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
    → N4
N4 FireAtAngle
    Attack ← [ENTRY OnAttackRelease].Attack
    Speed ← ArrowSpeed
    MaxDistance ← ArrowMaxDistance
    Height ← ArrowHeight
    AngleOffset ← 30.000000
    → N5
N5 FireAtAngle
    Attack ← [ENTRY OnAttackRelease].Attack
    Speed ← ArrowSpeed
    MaxDistance ← ArrowMaxDistance
    Height ← ArrowHeight
    AngleOffset ← -60.000000
```

