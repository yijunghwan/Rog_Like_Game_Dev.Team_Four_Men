# 공통 콜백 안전성 및 피해·사망 정보 보강

작성일: 2026-10-09 · 적용 대상: Action_RogueLike 0.2.1 작업 브랜치 (기반0.2.0)

사용자가 공통 코드 수정 1·2·3과 피해·사망 정보 확장을 승인한 작업이다. 공통 패치는 유물별 효과·BP·DA·맵을 수정하지 않는다. 0.2.1 PR에는 앞서 로컬 보존한 테스트 에셋4개와 기획서 변경도 포함하며 update/main 병합은 별도다.

## 기존 노드와의 호환

기존 함수명, 이벤트 이름, 인자, 결과 구조체 이름과 기존 필드는 유지한다. 피해 결과의 Hit Context에 읽기 전용 필드를 추가한다. 이미 연결한 피해·사망 이벤트와 Break 노드의 기존 연결을 제거하지 않는다. 새 출력이 안 보이는 편집 중 노드는 Refresh Node로 필드를 갱신할 수 있다. 강제 저장·전체 BP 재생성은 하지 않는다.

## 1. 액션 생성·효과 적용 중 콜백

Try Start Action의 이동 잠금 변경 이벤트에서 액션이 취소되면 미귀속 잠금을 회수하고 빈 Action Handle과 Rejected를 반환한다. 이벤트에서 다른 액션을 생성해 저장 배열이 커져도 원래 배열 포인터를 재사용하지 않는다. Set Action Basic Movement Blocked는 해제할 잠금을 먼저 분리하고 콜백 후 핸들로 다시 조회한다.

Apply Action Super Armor / Apply Action CC Immunity도 변경 이벤트 뒤에 액션·효과가 아직 유효한지 확인한다. 액션이 종료됐으면 새 효과를 회수하고 Success=false와 빈 핸들을 반환한다. 아이템 귀속 보호 효과도 아이템 해제 콜백의 경우 같은 원칙을 적용한다. 정상 호출의 기존 효과와 지속시간은 유지한다.

## 2. 스킬 비용 거래

실행 후보는 등록 배열 원소의 포인터를 유지하는 대신 레코드 값으로 보존하고, 진행 중 인스턴스의 강제 GC를 보호한다. 마나·스태미나 소비 이벤트와 액션 생성 이벤트 후 등록 상태·소유자·시작한 액션을 재확인한다.

후보 아이템 제거 또는 액션 취소로 커밋이 불가능해지면 새 액션을 취소하고 이미 지불한 자원만 Restore로 되돌린다. 결과는 실패와 빈 Skill Group Handle이며, 새 쿨타임이나 콘텐츠 실행을 기록하지 않는다. 종료 중인 소유자에게 환급 콜백을 보내지 않는다. 환급은 기존 자원 최대치 제한을 따른다. 정상 승인된 실행의 취소 후 환급 정책을 새로 만든 것은 아니다.

## 3. 소모품 슬롯

- 획득·사용·드롭·자동 슬롯 정리 도중 같은 컴포넌트의 추가 획득/사용/드롭 요청은 Blocked로 거절한다.
- 등록 콜백 전에 슬롯을 예약하고, 소모품 사용 효과 전에 해당 인스턴스를 슬롯에서 분리한다.
- 생성·사용·해제 중 인스턴스와 진행 중 컴포넌트를 강하게 참조해 명시적 GC에 보호한다.
- On Consumable Unregistered는 Is Registered=false를 관찰한다. 콜백 동안 기존 Slot Index를 조회할 수 있고, 반환 후 INDEX_NONE으로 정리한다. 재귀 해제는 재호출하지 않는다.
- 콜백에서 최대 슬롯 스탯을 변경하면 현재 작업이 끝난 뒤 슬롯 수를 반영한다. 줄어든 슬롯의 기존 드롭 실패 보존/재시도 정책은 유지한다.
- 소유자 EndPlay 중에는 새 획득·사용을 허용하지 않고 슬롯을 먼저 분리해 종료 콜백의 중복을 막는다.

## 4. 피해와 사망에서 같은 스냅샷 읽기

피해 시점의 Actor 위치·회전·속도와 공격 출처를 결과 Hit Context에 저장한다. Health/Character/Combat 콜백 전에 캡처하므로 이벤트가 Actor를 움직이거나 삭제해도 값은 유지한다. 새로운 사망 이벤트를 중복 호출하지 않으며 기존 이벤트 순서도 유지한다.

| 새 Hit Context 필드 | 용도 |
| --- | --- |
| Has Target Spatial Snapshot | 대상 위치·회전·속도가 실제로 캡처되었는지 확인 |
| Target Location Snapshot | 타격 당시 대상 Actor 원점의 월드 위치 |
| Target Rotation Snapshot | 타격 당시 대상 Actor 월드 회전 |
| Target Velocity Snapshot | 타격 당시 대상의 속도 |
| Has Attacker Spatial Snapshot | 공격자 위치를 캡처했는지 확인. 공격자 없는 DOT 등은 false 가능 |
| Attacker Location Snapshot | 타격 당시 공격자 Actor 원점의 월드 위치 |
| Source Snapshot | 원래 피해 요청의 Source Category / Source Id / Display Name (현재 FARSourceInfo의3개 필드) |
| Damage Name Snapshot | 원래 피해 요청의 Damage Name |
| Attack Tag Snapshot | 원래 피해 요청의 Attack Tag |

위치는 충돌 지점/접촉 법선이 아니라 Actor 원점이다. Attacker/Target 같은 UObject 참조는 삭제 이후 유효성을 보장하지 않는다. Source Snapshot에는 Source Object 필드가 없다(2026-10-11 현재 헤더 기준으로 문서 정정). 삭제 이후 연출·연쇄의 기준점에는 위치 값과 캡처 여부 플래그를 사용한다. 위치가 (0,0,0)이어도 정상 위치일 수 있으므로 0인지로 캡처 성공을 판정하지 않는다.

피해 노드 Return Value / On Damage Hit / On Damage Received / On Damage Applied:

```text
Damage Result → Break ARCombatDamageResult → Hit Context
→ Break ARDamageHitContext → Target Location Snapshot 등
```

사망 이벤트:

```text
Event On Character Death → Killing Damage
→ Break ARCombatDamageResult → Hit Context
→ Break ARDamageHitContext → Target Location Snapshot 등
```

Health Component의 On Death와 Character의 기존 On Character Death 디스패처도 같은 Killing Damage 결과로 조회한다. 현재 위치를 나중에 다시 조회하지 않는다. 직접 이벤트와 Bind에 같은 사망 처리를 이중 연결하지 않는다.

경직/그로기 후속 적용의 IsUsable은 여전히 살아 있는 Target 참조를 요구한다. 위치 스냅샷을 추가했다고 사라진 Actor에 피해나 경직을 다시 적용할 수 있게 바꾸지 않는다. 사망 이벤트는 그로기 후속 처리 이전이므로 그 이벤트에서 최종 그로기 계산까지 끝났다고 가정하지 않는다.

N086은 OnDamageHit에서 별도 추가 피해를 요청하고 현재 대상 참조의 위치를 읽는 기존 콘텐츠다. 공통 정보가 준비되어도 해당 BP가 새 위치 필드를 사용하도록 연결하기 전에는 즉시 삭제 대상의 연쇄 제한이 자동으로 해소되지 않는다. 이번 요청으로 해당 유물 콘텐츠는 변경하지 않는다.

## 검증

실제 콜백에서 생성 중 액션 취소·배열 증가, 보호 효과 적용 중 취소, 비용 소비 중 아이템 드롭·GC, 소모품 중첩 사용/획득/드롭·GC·슬롯 감소·소유자 파괴, 피해 이벤트에서 이동한 적의 사망·즉시 삭제를 검증한다. 등록 해제/슬롯 감소 콜백에서 소유자가 파괴되는 경우에도 종료된 슬롯이 다시 생성되지 않음을 확인했다.


2026-10-09 완료 결과:

- Development Editor 및 Win64 Development 게임 빌드 성공.
- `AR.` 자동 검사 93개 성공(기존 86개 + 신규 콜백/스냅샷 회귀 7개), 경고·실패 0. 등록 중 파괴와 슬롯 감소 중 파괴를 같은 회귀 검사에서 확인한다.
- 기존 BP 292개 무저장 컴파일 성공, 콘텐츠 1931개/그래프 1348개 검사와 아이템 DA 카탈로그 검사 오류 0. 콘텐츠 파일 수정 없음.
- 기존 문서 계약 검사 6종, HTML 21개/로컬 링크 1746개, 노드 검색 JS 검사 및 생성기 구문 검사 통과.
- 한영 Foundation 참고서와 노드 검색 가이드에 새 정보·연결 방법 반영. 재생성 시 안내가 유지되도록 생성기도 수정.
- Git 공백 검사 통과. 위 검증 당시에는 커밋·푸시·버전 변경이 없었고, 이후 사용자 요청으로0.2.1 표기 및 update 대상 PR용 공유를 진행한다. 사람의 실제 플레이/최종 패키징 검증은 이번 검증에 포함하지 않음.

근거: `Saved/Logs/CommonSafetyPatch20261009Build.log`, `Saved/Logs/CommonSafetyPatch20261009GameBuild.log`, `Saved/Automation/CommonSafetyPatch20261009Final/index.json`, `Saved/CommonSafetyPatch20261009/assets.json`. 초기 신규 검사 설정은 에디터 Actor 스크립트 실행 허용을 기존 테스트와 동일하게 보완했고, 최종 전체 재검사는 위와 같이 통과했다.
