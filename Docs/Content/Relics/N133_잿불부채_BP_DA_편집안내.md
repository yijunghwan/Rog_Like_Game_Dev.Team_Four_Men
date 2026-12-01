# N133 잿불 부채 · BP와 DA 편집

2026-11-30, 로컬0.8.0.5. 전용 C++ 없이 기존 공통 Blueprint API로 실행한다. 에셋 제작에 쓴 Python은 에디터 도구이며 게임 실행에는 필요 없다.

## 데이터 에셋에서 바꿀 값

기준 폴더: `/Game/Game/Objects/Items/Relics/Active/N133`.

| 에셋 | 담당 |
| --- | --- |
| `Data/DA_Relic_N133` | 이름·문구·아이콘·번호133·T3·카탈로그 태그·Runtime BP. SkillDefinitions의 입력 슬롯, 마나0·스태미나0, 기본CD20, CDR사용·공속미적용, Player시계, 액션 중 다른 스킬/구르기/기본이동 차단, 경직/기절 취소 |
| `Data/DA_EmberFanSettings` | 위력계수0.5, 반경250cm·각250°·높이허용150cm, 기본경직10×0.8, 판정0.21초, 후퇴0.30~0.52초·구르기거리×0.85, EvasionSpec(2초·확정회피·무적꺼짐), DamageTemplate, 화염/잔상 플립북·크기·오프셋·투명도·수명, 사운드·볼륨 |
| `Data/BP_EmberFanSettings` | 위 설정DA의 형식. PrimaryDataAsset의 BP 자식으로 필드를 선언하며 매 시전 계산은 하지 않음 |

시전할 때만 주는 회피를 아이템의 `DefaultStatModifiers`에 넣지 않는다. 거기에 넣으면 장착 즉시 상시 적용되는 다른 효과가 된다. 위력은 기존 공통 규칙 `max(AP,SP)`를 읽는다.

## BP가 처리하는 순서

`Runtime/BP_Relic_N133`은 `ARLoadoutItemInstance`의 BP 자식이다. 시전 승인 시 시작 좌표·조준·ActionHandle을 보관하고 설정DA를 읽는다. 0.21초에는 **저장한 시전 좌표/조준**의 부채꼴을 검사해 대상별1회 마법 피해를 주고, 아이템 소유 회피를 적용한다. 0.30초에 공통 `RequestActionDisplacement`로 후퇴하고0.52초에 액션을 끝낸다. 회피는2초 Player수명으로 독립 유지된다.

`SetActionTimerByEvent`·`ApplyItemStatModifier`·`RequestActionDisplacement`·`EndAction` 등 기존 공개 노드를 사용한다. 액션 취소/유물 해제에서 타이머·변위·회피·연출 참조를 정리한다. 세 무기의 벼락·마법검·밸런스DA를 참조하지 않는다.

`Runtime/BP_EmberFanVisual`은 PaperFlipbookActor 자식이다. 엔진 자동 재생을 멈추고 Player시간으로 프레임을 지정해 독립 World감속에도 동기화한다. 화염은 시전 좌표에1초 유지하며, 후퇴 잔상은0.30초에 원점+원본오프셋에 생성되어20/60초 유지한다. 정상 액션 종료0.52초 뒤에도 자체수명만큼 보이고, 취소/해제/방이동에서는 즉시 정리한다.

## 그림과 확인 근거

- 화염은 v08 원본의 wake→body→crest→embers 순으로 같은 픽셀에 합성한60프레임이다. 잔상은 기존 `FB_HTML_retreat`의8장 참조를 재사용한다. 원본 파일은 수정하지 않았다.
- PIE에서 98/98 검사 통과. `Saved/Tools/20261130_0805_n133_final2/`에 결과·실제 액터/프레임 정보·7시점 화면이 있다.
- HTML브라우저 재생은 로컬file URL 정책에 막혀 수행하지 않았다. 원본preview.js/manifest/PNG로 만든 정적 기준과 실제PIE 화면을 직접 비교했다. +X가 화면 위로 보이는 카메라 회전과 배경에 따른 반투명 대비 차이를 구분했다.
- W15 임시 음성을 연결했다. 사용자 최종 음원이 준비되면 설정DA의 Sound만 교체한다. 이번 렌더링 검사는 `-nosound`이므로 실제 음색 청취 검수는 포함하지 않는다.

완성된 에셋 위에 전체 유물 생성기를 다시 실행하지 않는다. 기존132개를 보존했으며 manifest는133번째 행만 추가했다. `Relic.Catalogue.132`는 기존 조회 태그 이름이므로 N133에도 유지한다. 예전132개 전제 일괄 도구는 후속 호환 작업 전 실행하지 않는다.
