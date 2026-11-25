# DOT 재부여 옵션과 기존 BP 호환 — 2026-10-23

## 사용 노드

새 콘텐츠는 **Apply Damage Over Time (Options)** / `ApplyDamageOverTimeWithOptions`를 선택한다. Combat Blueprint Library와 Combat Subsystem 양쪽에 제공한다. 기존 `ApplyDamageOverTime`, `ARDamageOverTimeSpec` 필드/이름/순서, `EARDotStackPolicy`의 값은 유지한다. 기존 노드가 자동으로 새 기본값을 받지 않으므로, 타 브랜치의 예전 BP를 열었다고 피해 타이밍이 바뀌지 않게 한다.

`Spec`은 기존 피해 요청/기간/간격/이름/경직 설정이다. 새 노드에서는 **Options.ReapplyPolicy가 Spec.StackPolicy보다 우선**한다. `Options` 핀에 `Make ARDotApplyOptions`를 연결하거나 구조체 핀을 분할해서 설정한다. 연결하지 않은 Options도 아래 새 기본값을 사용한다.

| 옵션 | 새 기본값 | 의미 |
| --- | --- | --- |
| Reapply Policy | RefreshDuration | 비중첩 지속시간 갱신 |
| Reset Damage Tick On Refresh | **False / 체크 해제** | 기존 피해 예약 유지. 체크한 경우에만 다음 피해를 지금+간격으로 다시 예약 |
| Max Stacks | 1 | StackAndRefreshDuration에서만 사용. 중첩할 콘텐츠는 원하는 상한을 명시.1미만은 거절 |

## 세 방식

- **Independent**: 부여마다 별도 DOT. 기존 시간은 변경하지 않는다. DotName은 없어도 되며, 초기화 체크/스택 상한은 사용하지 않는다.
- **RefreshDuration**: 동일 그룹을1개 유지한다. 재부여 때 만료=현재+Duration. 피해 예약은 기본 유지. 같은 Handle 반환.
- **StackAndRefreshDuration**: 상한 전에는 독립 스케줄을 가진 새 스택1개 추가하고, 모든 기존 스택의 만료를 현재+Duration으로 갱신한다. 기존 스택의 피해 예약은 기본 유지하고, 새 스택만 지금+TickInterval에 첫 피해. 상한에서는 추가/교체 없이 전체 기간만 갱신한다.

새 갱신 그룹은 **대상+공격자+Source.Category+SourceId+DotName+재부여 방식**으로 구분한다. 다른 공격자/출처의 효과를 의도치 않게 갱신하지 않는다. 같은 그룹에서 피해 수치·간격·기간·체크/상한 등 정의가 달라지면 요청 전체를 거절하고 기존 효과를 보존한다. 이미 만료된 효과는 새 적용으로 취급하며 지나간 빈 시간을 소급해서 피해 주지 않는다.

StackAndRefreshDuration의 반환 Handle은 새로 추가한 스택의 Handle이며, 상한이면 기존 스택 하나의 Handle이다. `Remove Damage Over Time`은 그 스택 하나만 제거한다. 전체 정리는 기존 Subsystem의 `RemoveDamageOverTimeBySource` / `RemoveAllDamageOverTimeFromTarget`을 사용한다. 화면용 스택 수는 `GetActiveDamageOverTimeCount(Target)`가 해당 대상의 모든 DOT 개수라는 점을 구분한다(특정 그룹 전용 조회가 아님).

## 시간·피해와 주의

DOT는 기존과 동일하게 World시간, 첫 피해는 한 간격 뒤, 밀린 틱은 기존 스케줄러가 처리한다. 주기 재시작을 해제하면 반복 갱신으로 다음 피해를 계속 미루는 현상을 방지한다. 스탯 버프 시스템과는 별개이며 스탯/캐릭터 코드는 바꾸지 않는다.

틱 예약 보존은 무적·사망·같은 피해 이름 제한을 무시한다는 뜻이 아니다. 독립/중첩 DOT도 기본 `DamageNameInterval`을 공유할 수 있다. 매 스택 피해를 모두 허용하려면 콘텐츠가 Damage Request의 `Ignore Damage Name Interval` 등을 의도에 맞게 설정해야 한다. 새 옵션은 이 값을 강제로 변경하지 않는다. 치명타·그로기·온힛·경직도 기존 Request/Spec 규칙을 따른다.

## 기존 콘텐츠와 다른 브랜치

- 기존 노드는 기존 Independent/RefreshSameName 동작(갱신 시 피해 예약 재시작) 그대로다. 기존 Spec에 새 필드를 넣거나 핀을 삭제/이름 변경하지 않았다.
- 기존 노드와 새 노드는 별도 DOT 영역이다. 같은 이름을 섞으면 두 효과가 공존할 수 있으므로, 같은 스킬의 적용 경로를 일부만 새 노드로 옮기지 않는다.
- 일반 BP는 자동 변환하지 않는다. 엑스칼리버는 후속 승인으로 **격발과 장판 두 경로를 모두** RefreshDuration/ResetTick=false로 전환하고 대상 검사0.25초를 별도로 적용했다. [무기 적용·검증](../Content/Weapons/패치이력/EXCALIBUR_FINAL_FIXES_KO.md) 참조. 다른 콘텐츠의 기존 노드는 그대로다.
- 적 제작 브랜치에 통합할 때 공통 소스와 해당 브랜치의 변경을 병합한 뒤 Editor를 종료하고 정식 빌드한다. 타 브랜치 BP를 일괄 재저장하거나 변환하지 않는다. 기존 노드 로딩/핀 보존과 해당 적의 실제 공격을 시험한다.
- 다른 사람이 수정 중인 소스의 병합 충돌이나 이 PC에 없는 로컬 브랜치의 동작까지 무조건 보증하지 않는다. 기존 노드 호환 보존과 새 기능의 선택 도입이 안전 장치다.

## 검증 자료

`Saved/DotOptions_20261023`: 소스 Before·보호 해시, 빌드/자동화/기존 BP 확인 결과. 자동화는 기존 DOT와 새 옵션을 분리해서 검사한다. 정식 빌드/테스트 결과가 있어야 완료로 판단하며, 코드 작성만으로 게임 적용 성공을 주장하지 않는다. 기존 Content/플레이어/무기/아트/맵·버전·커밋/푸시 변경 없음.

최종 결과: Development Editor / Development Game 정식 빌드 성공. 전투 자동화22개(새 옵션5개 포함) 성공, 실패0.316개 저장 BP 조회 중 기존 DOT/MakeSpec 사용10개 BP를 메모리에서 컴파일하고 핀·기본값·연결 동일을 확인했다. 새/구노드와 MakeOptions를 연결한 임시 BP도 컴파일 성공, 초기화 기본 False 확인. 임시 BP는 저장하지 않았고, 보호5,391파일 동일/허용 소스6개만 변경/신규 게임 파일0으로 통과했다. 노드 검색413항목 검사와 diff 공백검사도 통과했다. 다른 브랜치의 미보유 BP·레벨 BP 전수 실행·Shipping/패키징까지 보증하는 결과는 아니다.
