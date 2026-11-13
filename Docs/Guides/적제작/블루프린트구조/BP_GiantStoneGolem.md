# BP_GiantStoneGolem 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## StartGuard

### StartGuard

붙여넣기: 2026-11-09 (10-23본의 중복 무적 노드 N7 삭제 확인)

```text
N1 ENTRY StartGuard
    입력: StartGuard:struct (S_EnemyAttack)
    → N2
N2 Set GuardAttack
    GuardAttack ← [ENTRY StartGuard].StartGuard
    → N3
N3 Set bGuarding
    bGuarding ← true
    → N4
N4 Set bParried
    bParried ← false
    → N5
N5 ARActionComponent.ApplyActionStatModifier
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    Spec ← Make ARStatModifierSpec(Stat Type=OverallDamageReduction, Operation=Flat, Value=0.000000, Duration=-1.000000, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Stack Only=False, Stack Group Handle=(Id=00000000000000000000000000000000), Affected by Tenacity=False, HUDDisplay=Hidden, Guarantee Invulnerability=true, Guarantee Evasion=False)
    → N6
N6 Set GuardModHandle
    GuardModHandle ← [ARActionComponent.ApplyActionStatModifier].ReturnValue
    → (끝, 연결 없음 — 다음: Bind Event to On Damage Blocked)
```

## DoParry

### DoParry

붙여넣기: 2026-11-09

```text
N1 ENTRY DoParry
    → N2
N2 Set bParried
    bParried ← true
    → N3
N3 SpawnMeleeHitbox
    Attack ← GuardAttack
    Lifetime ← 1.0   (안내값 0.2 — 수정 필요)
    StunDuration ← ParryStunDuration
```

## OnAttackRelease

### OnAttackRelease

붙여넣기: 2026-11-09 (부모 = BP_Melee_Base — 부모는 모든 공격에 SpawnMeleeHitbox)

```text
N1 ENTRY OnAttackRelease
    입력: Attack:struct
    → N2
N2 Switch on Name
    Selection ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY].Attack).AttackId
    Slash → N3 / Default → N3 / Guard → (없음: 가드 발동 때 판정 안 냄)
N3 Parent: OnAttackRelease
    Attack ← [ENTRY].Attack
```

## OnAttackWindupStart

### OnAttackWindupStart

붙여넣기: 2026-11-09 (부모 = BP_Melee_Base)

```text
N1 ENTRY OnAttackWindupStart
    입력: Attack:struct
    → N2
N2 Switch on Name
    Selection ← Break S_EnemyAttack(S_EnemyAttack=[ENTRY].Attack).AttackId
    Slash → N3 / Default → N3 / Guard → N5
N3 Parent: OnAttackWindupStart (BP_Melee_Base: 부채꼴 전조)
    Attack ← [ENTRY].Attack
    → N4
N4 ARActionComponent.ApplyActionSuperArmor
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    Spec ← Make ARSuperArmorSpec(Duration=-1, Source=Other)
N5 StartGuard
    StartGuard ← [ENTRY].Attack
```
