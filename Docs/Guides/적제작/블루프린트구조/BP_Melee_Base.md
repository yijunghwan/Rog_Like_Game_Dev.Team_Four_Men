# BP_Melee_Base 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## OnAttackRelease

### OnAttackRelease

붙여넣기: 2026-10-13 16:41

```text
N1 ENTRY OnAttackRelease
    입력: Attack:struct
    → N2
N2 Parent: OnAttackRelease
    Attack ← [ENTRY OnAttackRelease].Attack
    → N3
N3 SpawnMeleeHitbox
    Attack ← [ENTRY OnAttackRelease].Attack
    Lifetime ← MeleeHitLifetime
```

## OnAttackWindupStart

### OnAttackWindupStart

붙여넣기: 2026-10-13 16:41

```text
N1 ENTRY OnAttackWindupStart
    입력: Attack:struct
    → N2
N2 Parent: OnAttackWindupStart
    Attack ← [ENTRY OnAttackWindupStart].Attack
    → N3
N3 ShowSectorTelegraph
    Attack ← [ENTRY OnAttackWindupStart].Attack
```

## SpawnMeleeHitbox

> **2026-11-09 사용자 확인: 현재 BP_Melee_Base에는 SpawnMeleeHitbox 오버라이드가 없음.** 호출은 BP_EnemyBase.SpawnMeleeHitbox로 바로 감. 아래는 10-13 당시 기록(폐기됨).

### SpawnMeleeHitbox

붙여넣기: 2026-10-13 16:41

```text
N1 ENTRY SpawnMeleeHitbox
    입력: Attack:struct, Lifetime:real
    → N2
N2 Parent: SpawnMeleeHitbox
    Attack ← [ENTRY SpawnMeleeHitbox].Attack
    Lifetime ← [ENTRY SpawnMeleeHitbox].Lifetime
    → N3
N3 RETURN
    Hitbox ← [Parent: SpawnMeleeHitbox].Hitbox
```
