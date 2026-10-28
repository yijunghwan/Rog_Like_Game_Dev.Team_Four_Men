# BP_GiantStoneGolem 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## StartGuard

### StartGuard

붙여넣기: 2026-10-23 13:45

```text
N1 ENTRY StartGuard
    입력: StartGuard:struct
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
    → N7
N7 ARActionComponent.ApplyActionStatModifier
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    Spec ← Make ARStatModifierSpec(Stat Type=OverallDamageReduction, Operation=Flat, Value=0.000000, Duration=-1.000000, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"), Stack Only=False, Stack Group Handle=(Id=00000000000000000000000000000000), Affected by Tenacity=False, HUDDisplay=Hidden, Guarantee Invulnerability=true, Guarantee Evasion=False)
```

