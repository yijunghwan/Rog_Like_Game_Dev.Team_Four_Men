# BP_Orc_Shaman 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## OnAttackWindupStart

### OnAttackWindupStart

붙여넣기: 2026-10-16 00:09

```text
N1 ENTRY OnAttackWindupStart
    입력: Attack:struct
    → N2
N2 SwitchName
    Selection ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY OnAttackWindupStart].Attack).AttackId
    Default → (없음)
    Fire → N3
    Water → N4
    Wind → N5
    Lightning → N6
N3 ShowLineTelegraph
    Attack ← [ENTRY OnAttackWindupStart].Attack
    Length ← FireballMaxDistance
    Width ← 40.000000
N4 PrepareLob
    Attack ← [ENTRY OnAttackWindupStart].Attack
N5 ShowLineTelegraph
    Attack ← [ENTRY OnAttackWindupStart].Attack
    Length ← 1000.000000
    Width ← 150.000000
N6 ShowSectorTelegraph
    Attack ← [ENTRY OnAttackWindupStart].Attack
```

