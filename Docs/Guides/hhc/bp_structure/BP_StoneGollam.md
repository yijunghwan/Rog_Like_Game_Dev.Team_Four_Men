# BP_StoneGollam 내부 구조

> 자동 추출: 사용자가 붙여넣은 T3D 중 함수·이벤트별 **최신 붙여넣기** 기준. 그 날짜 뒤에 에디터에서 바꾼 부분은 반영 안 됨(수정 지도 문서의 "추출 이후 변경" 참고). `[노드].핀` = 실행 노드의 출력값, `이름(...)` = 순수 노드 계산식, `?` = 붙여넣기 범위 밖과 연결.

## OnAttackWindupStart

### OnAttackWindupStart

붙여넣기: 2026-10-22 21:32

```text
N1 ENTRY OnAttackWindupStart
    입력: Attack:struct
    → N2
N2 Parent: OnAttackWindupStart
    Attack ← [ENTRY OnAttackWindupStart].Attack
    → N3
N3 ARActionComponent.ApplyActionSuperArmor
    Target ← ActionComp
    Handle ← CurrentAttackHandle
    Spec ← Make ARSuperArmorSpec(Duration=-1.000000, Source=(Category=Other,SourceId=\"\",DisplayName=\"\"))
```

