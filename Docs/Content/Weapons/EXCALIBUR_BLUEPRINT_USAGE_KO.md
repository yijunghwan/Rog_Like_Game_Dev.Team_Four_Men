# 엑스칼리버 Blueprint 사용·수정 안내

> 2026-10-29 최신: [봉인된 칼리번·칼리번·엑스칼리버](CALIBURN_FAMILY_KO.md)에 새 픽업/DA/런타임 위치·단계별 차이·진화 연결·검증 범위를 정리했다. 평타/검술은 현행 엑스칼리버와 공유하며 충전2/2/3·벼락15/30/45로 구분한다. 계승은10 Player초(보호·날개·게이지 포함), 반동7초다. 아래7초 계승/1·2차 미제작 문구는 과거 상태다.

> **2026-10-16 원탁·충전 변경:** 기사검12타/왕의일격1타 모두 OnHit=true, 왕의일격 AP6+SP6(확정치명타·실드무시 유지). 최초 X 실제 계승 발동 성공 시만1스킬3충전, 재시전 충전/진행도 유지, 반동 시작 시0충전/회복 대기 새로 시작이다. 기본10Player초/CDR 회복은 반동 중에도 진행한다. [적용·검증·복구](EXCALIBUR_ROUND_ONHIT_CHARGES_KO.md). 버전0.3.3/커밋·푸시는 변경하지 않았다.

> **0.3.1 후퇴 경로:** AA1S 잔상은 실제 이동 위치의4월드구간에 남으며 벽/취소를 따른다. [실제 경로·443체크](EXCALIBUR_AA1S_RETREAT_PATH_KO.md). 이전 검풍/방향/룬 후속도 이번 버전에 함께 공유한다.

> **AA1S 방향 후속:** 검풍에 잘못 추가했던90도를 제거해 마우스 방향으로 베고 반대로 후퇴한다. 실제8방향 그림/이동 및 회귀293체크 통과. [상세](EXCALIBUR_AA1S_DIRECTION_FIX_KO.md). 기존 룬·다른 스킬·게임플레이는 유지했다. 로컬 적용, 커밋/푸시 없음.

> **보유 룬 표현 후속:** 원본 룬22픽셀만 단계별로 점등·점멸하며4자루에서 일회성 완성 강조와 검신을 따르는 작은 푸른 입자를 표시한다. 기존 손잡이의 적중 효과 반복은 숨긴다. [상세·재적용·371체크 검증](EXCALIBUR_RUNE_PRESENTATION_KO.md)을 확인한다. 로컬 적용 완료, 커밋/푸시하지 않았다.

> **AA1S 검풍 후속:** 기존 후퇴 속도선과 별도로 베기 검풍을 연결했다. 실행 시작 공속·방향·범위를 따르며 종료/취소/드롭 시 정리한다. [상세·재적용](EXCALIBUR_AA1S_WIND_FIX_KO.md)을 확인한다. 로컬 수정이며 버전 변경·커밋/푸시는 아직 하지 않았다.

> **자동 투척 후속:** AAA1S 회전 공격/2S 시전·차징 중에는 남은 자동 투척 시간을 보존하고 두 조건이 모두 끝난 뒤 재개한다. 정지 중 획득 갱신은 남은5초로 반영하며 충전·벼락·UI 및 수동Q 규칙은 유지한다. [적용·검증](EXCALIBUR_AUTO_THROW_PAUSE_KO.md)을 먼저 확인한다. 이번 후속은 로컬 변경이며 아직 커밋/푸시하지 않았다.

> **2026-10-12 최신 후속 수정:** 마법검 상한4, 보유 수 변화 및 풀스택 검술 유효 적중/획득 시도에 자동 사출5 Player초 갱신. AAA1S 회전 시작에1개 획득 시도. 콤보 완료 후1.0 Player초, 구르기/다른 스킬 승인 시 초기화. 원탁 용 문양/원/출격 전12검은 플레이어 중심, 기사검의 추가1.25배 확대 제거/동일 cm·px. 최신 상세/도구 위치는 [에이전트 인계](EXCALIBUR_AGENT_HANDOFF_KO.md), 실제 결과는 [이번 검증](EXCALIBUR_MAGIC_ROUND_FIX_VALIDATION_KO.md)를 우선한다.

> 2026-10-12 전체 연출 수정·재검수: 평시 우선권/복귀/후퇴/마법검/횃불 거대검/계승·원탁을 보강했다. [전체 비교 결과](EXCALIBUR_ANIMATION_PARITY_AUDIT_KO.md)를 확인한다.

2026-10-29 벼락 최신 규칙은 [45스택 개편](EXCALIBUR_LIGHTNING45_KO.md)을 따른다. 평타+1/1스킬+3(AAA1S는꽂기만), 관통경계15/30/45,10초마다15감소/HP피격당9감소, 최대치적중갱신·계승45고정. 이전 사용당5회기회/30스택 설명은 대체한다.

2026-10-12 · UE 5.8 · 대상은 **3차 엑스칼리버**다. 봉인된 칼리번/칼리번의 아트는 임포트했지만 두 단계의 별도 DA·진화 거래는 이번 제작에 포함하지 않는다.

일반 Unreal Blueprint 노드로 저장했다. 추가 게임 C++나 캐릭터·공통 시스템 수정은 없다. `Scripts/Weapons/Excalibur`의 Python은 에디터에서 그래프를 작성·검사하는 제작 도구이며 게임 실행에 필요하지 않다. 기존 무기 Item Id 1과 DA/런타임 경로를 유지했다. 이번 후속 수정과 제작 결과는 사용자 승인으로 feature/excalibur에 공유한다. 버전0.2.1/공유 기준본은 변경하지 않는다.

## 1. 먼저 시험하는 방법

1. Content Browser에서 `/Game/Game/Tests/Weapons/Excalibur/L_ExcaliburTrial`을 연다.
2. 에디터의 **Play**를 실행한다. Simulate는 플레이어 자동 생성·소유 방식이 달라 조작 시험에 사용하지 않는다.
3. 시험 설정 Actor가 기존 `BP_test_Player`에 무기를 지급한다. 빨간 표식 세 개가 시험 적이며 추가 픽업도 배치돼 있다.
4. 좌클릭 평타, 우클릭 기사왕의 검술, Shift 횃불빛, Q 마법검 투척, X 계승/재시전을 사용한다. WASD/구르기는 기존 플레이어 입력을 사용한다.
5. 기사왕의 검술은 획득 직후 충전 0이다. 기본 10 Player초마다 1회 충전되고 온힛으로 현재 충전 대기만 줄어든다. 계승 사용권은 같은 플레이어의 해당 DA 최초 획득에1회 지급하며 드롭/재획득으로 다시 지급하지 않는다.

시험 맵만 공격력 +20, 주문력 +30, 사거리 +100 및 표적 최대 체력 +10000을 추가한다. 실제 무기 기본 스탯 확정값이 아니다. 플레이어 그림은 기존 갤러리 32×32 임시 몸을 별도 Actor가 따라가는 방식이다. 캐릭터 BP를 수정한 것이 아니다.

## 2. 저장 위치와 역할

무기 기능 루트: `/Game/Game/Objects/Items/Weapons/Excalibur`

| 에셋 | 역할 |
| --- | --- |
| `DA/DA_Excalibur` | 기존 무기 정의. 런타임, 스킬 5개, 비용·사용 쿨·입력 태그·아이콘·UI 상태 정의 |
| `RunTime/BP_Excalibur_W` | 획득/해제, 입력 진입, 콤보·충전·벼락·보유 마법검, 패시브 이벤트 |
| `Actors/BP_Excalibur_Attack` | 실행별 Action Handle, 공격 시계·피해·이동·2스킬 독립 격발·원탁 기사검/왕의 일격 |
| `Actors/BP_Excalibur_OwnerEffects` | 플레이어가 소유하는 아발론 누적, 횃불빛 지속 버프, 계승·감속 복구·반동·전용 UI |
| `Actors/BP_Excalibur_Visual` | 본체 검 이동·각도, 검풍·룬·열기·문양·대검·특수 적중/회복 효과 |
| `Actors/BP_Excalibur_MagicSword` | 대기/공격 회전/투척 상태, 충돌·관통 횟수·회복·선택된 시간 그룹 |
| `Actors/BP_Excalibur_GroundField` | 발동 위치에 남는 독립 불 장판과 World 시간 피해 |
| `BP_Excalibur_Pickup` | 기존 공용 픽업 부모로 DA 획득 |
| `UI/WBP_ExcaliburState` | 키·스킬 아이콘, 실수 쿨, 충전 수·다음 충전, 벼락, 계승/붉은 반동 게이지 |
| `Effects/BP_Excalibur_KingShake` | 왕의 일격 카메라 흔들림. 실행 Actor가 0.22 Player초 후 중지 |

임포트한 아트/머티리얼은 `/Game/Game/Art/Items/Weapons/Excalibur`의 `Textures`, `Sprites`, `Flipbooks`, `Materials`에 있다. 전용 시험 에셋은 `/Game/Game/Tests/Weapons/Excalibur`에 분리했다. `DA_ReplacementFixture`는 해제 경계 시험용 비어 있는 대체 무기이며 실제 콘텐츠가 아니다.

## 3. 함수로 나눈 구현

`BP_Excalibur_W`에서 다음 진입 함수를 열면 된다. 비용과 최초 액션 생성은 기존 공통 시스템이 처리하므로 콘텐츠 함수에서 같은 비용을 다시 소비하거나 새 액션을 만들지 않는다.

| 기능 | 런타임 진입 함수 | 후속 처리 |
| --- | --- | --- |
| 평타 | `StartBasicAttack`, `DispatchBasicAttack`, `StartBasicFirst/Second/Third` | Attack의 `TickMelee`, `StartPrimaryHit`, `FinishCombo` |
| 기사왕의 검술 | `StartKnightSwordsmanship`, `StartSkill1_1S/A1S/AA1S/AAA1S` | 실행 Kind 11/12/13/14로 분리; AAA1S 격발은 `StartSecondHit` |
| 횃불빛 | `StartTorchLight` | `ConfigureFirstHit`, `HandleTorchRelease`, `FireTorchNormal`, `CommitTorchFullAttack`, `FireTorchFullAttack`, `ApplyTorchBuff` |
| 마법검 | `GrantHeldSword`, `BeginSwordOrbit`, `TryLaunchSword` | 검 Actor의 `TickSword`, 충돌·유효 적중·검별 회복 |
| 계승 | `StartInheritance`, `GrantInheritanceUses` | OwnerEffects의 `ActivateInheritance`, `EndInheritance` |
| 원탁 | `StartRoundTable` | `InitializeRound`, `SpawnRoundKnights`, `PlayRoundStage`, `TickKnight`, `FireKingsStrike`, `CompleteRoundTable` |
| 패시브 | `RecordAvalonKill`, `SetLightningStacks`, 피해/온힛 콜백 | OwnerEffects의 일반 플레이어 수명 스탯 조작, 효과별 Source Id 정리 |

실제 저장 그래프의 함수 이름을 기준으로 수정한다. 일반 함수에 Delay/Timeline을 넣지 않고 그룹 시계 또는 기존 Item Timer로 진행한다. 실행 Actor마다 Action Handle을 보관해 이전 액션의 취소 콜백이 새 액션을 지우지 않게 했다.

## 4. 시간과 판정

- 평타/검술/차징/계승/원탁·시전 연출·UI는 Player 시간이다. 일반 마나검 비행·불 장판·화상은 World 시간이다.
- 황금검은 발사 때 Player 시계로 고정한다. 계승 중에도 정상 속도로 날아가며 수명은 2 Player초다. 일반 검은 2 World초다.
- 사거리 환산은 `S=max(현재 Range,0)/BaseRange`이며 기본 BaseRange는 100이다. 해당 길이·반경·검풍이 선형으로 늘어난다.
- 평타 1·2/A1S/AA1S는 250도·반경 200cm×S, AAA1S 원형은 반경 250cm×S다. 평타 3/1S는 전방 이동 캡슐을 쓴다. 편집 시험 치수와 피해 계수를 구분한다.
- 2스킬은 최소 1초, 완충 3초다. 완충 시 3초에 End Action, 발동 위치/방향을 저장한 독립 Actor가 +0.24 Player초에 250도·반경 350cm×S로 격발한다. 이후 CC·무기 교체·기본 사망으로 공격을 되돌리지 않는다.
- AAA1S는 0.6초 꽂기에 Physical AP×1.0, 1.5초에 Magic SP×1.0 및 독립 장판/마법검 회전 시작과 End Action이다. 0.3초 검 회수 외형은 다음 행동을 막지 않는다.
- **사용자 승인 시험값:** 원탁 기사검은 폭 75cm, 왕의 일격은 원형 반경 250cm. `BP_Excalibur_Attack` Class Defaults의 `KnightWidth`, `KingsRadius`에서 변경한다. 기사검은 Actor별 1회, 마지막 대검은 별도의 1회다.
- 원탁은 1.3/2.0/2.7초에 단계별 표적·AP/SP를 조회한다. 12자루의 서로 다른 승인 좌표 곡선을 사용하고 마지막 네 자루는 중앙을 가로지른다. 왕의 일격은 4.42초, 종료는 5.7초다.
- 캡슐과 적 경계를 포함한 XY 거리, 높이 차, 벽 차단, 한 논리 타격의 Actor별 중복을 검사한다. 잔류 검풍·꽂힌 대검·파편에 추가 피해를 부여하지 않는다.

## 5. 수정할 곳

DA에서 기본 비용·쿨타임·공속/쿨감 적용·입력 태그·아이콘을 수정한다. 소모 마나가 가변인 횃불빛은 BP에서 소비율을 계산하므로 DA 마나 비용은 0을 유지한다. X는 DA 쿨 0과 별도로 지급된 사용권을 소비한다.

런타임 Class Defaults에는 기준 사거리와 콘텐츠 상태/타이머가 있다. 실행별 계수·시간은 Attack의 각 설정 함수, 검 이동·파티클은 Visual/MagicSword의 함수와 샘플 배열에 있다. 자동 생성 도구를 다시 실행할 때도 유지하려면 대응 제작 스크립트의 값도 함께 수정한다. 에디터에서 손본 그래프를 생성기로 무심코 덮어쓰지 않는다.

도트 기준은 **플레이어 32×32**, 본체/기사검 32×64, 마법검 24×40, 거대검 128×256, 아이콘 32×32다. 원본은 리사이즈하지 않았다. 현재 `pixels_per_unreal_unit=1`에 표시 배율 3.125를 곱해 **시험용 1px=3.125cm**로 사용한다. 최종 도트 크기를 확정한 것은 아니다. 월드 도트 크기를 바꿀 때 Visual PixelSize뿐 아니라 검 길이/폭·공전 위치·마법검 속도·시험 캐릭터·카메라도 함께 맞춘다.

마법검은 폼멜 쪽 피벗 `(12,3)`을 사용한다. 캡슐 반경+5cm 지점에 손잡이 끝을 두고 칼끝은 바깥을 향한다. 대기는 검들이 같은 마우스 방향을 향해 평행하며, 공격 회전은 XY의 정확한 원이다. 사거리 스탯으로 공전 반경을 늘리지 않는다. 시험 몸 기준 전체 길이100cm/검신80cm/폭16cm다.

### 에디터 시작 오류 복구 기록 (2026-10-12)

`Cannot replace existing object of a different class / Default__ARItemInstance` 시작 오류는 번호가 붙은 핫리로드 Runtime DLL과 일반 Runtime DLL의 중복 로드로 확인했다. 에디터 종료 후 현재 소스의 정식 Development Editor 빌드(`-NoHotReload`)로 DLL과 모듈 메타데이터를 재생성하여 복구했다. 원본 프로젝트에서 에디터 시작·시험 맵 Play 23체크를 통과했고 해당 오류와 중복 테스트 등록은 발생하지 않았다. Source/Config/Content/.uproject는 변경하지 않았다. 상세 기록·복구 전 바이너리 백업은 `Saved/EditorStartupRepair_20261012`에 있다. 게임 BP나 Content 삭제로 해결할 오류가 아니다.

## 6. 해제·사망·후속 연결

아발론 누적은 General/플레이어 수명으로 남긴다. 콤보·충전·벼락·보유 검·구독은 해제 때 정리한다. 이미 발사한 검/생성 장판/확정 완충 격발과 횃불빛 버프는 각각의 독립 수명으로 처리한다.

계승 정상 종료·원탁 완료는 이전 World 배율을 복구하고 마나0/벼락0/보유검0 및 7초 받는 피해100% 증가 반동을 적용한다. 사망·시전 취소·재획득 정리는 감속을 복구하지만 반동을 새로 부여하지 않는다. 사망 뒤 확정 격발은 남아도 사망자에게 새 횃불빛 버프를 부여하지 않는다.

2026-10-12 임시 시험 설정: 무기 런타임의 `On Item First Acquired`에서 `GrantInheritanceUses(1)`을 호출하여 처음 획득하는 플레이어에게 계승 사용권 1회를 지급한다. 시험 맵에서는 별도 추가 지급하지 않는다. 같은 플레이어/DA 재획득에서는 최초 획득 이벤트가 다시 발생하지 않아 사용권을 재지급하지 않는다. 런타임 변수인 남은 사용권을 드롭 후 자동 보존하는 기능은 이번 변경에 포함하지 않는다.

외부 층/보상 담당 BP는 무기 런타임의 `GrantInheritanceUses(Amount)`를 호출해 이후 사용권을 지급한다. 자동 층당 지급은 아직 연결하지 않았다. 새로운 플레이어/레벨/SaveGame의 스택 보존·진화 및 여러 시스템의 동시 감속 소유권은 별도 연동이다. 실제 Player Actor를 Destroy하면 남은 공격은 정리한다; 기본 사망과 Actor 파괴는 다르다.

현재 2스킬 Fire+Physical은 기존 피해 노드 두 요청으로 구현한다. 같은 치명타/회피 결과를 공유하고 온힛은 한 번이지만 공통 시스템의 피격 이벤트는 성분별 발생한다. 원자적인 단일 피해 거래로 바뀐 것은 아니다. AP/SP만 콘텐츠 발사/단계 시점에 저장하고 공통 방어·증폭·치명타 전부의 공격 스냅샷을 보장하지 않는다.

SFX 파일은 제공되지 않아 연결하지 않았다. 원래 2스킬/원탁/특수 효과 Canvas를 엔진 Sprite/Flipbook/곡선/머티리얼로 옮긴 콘텐츠 시제품이며 최종 외형 승인은 실제 게임에서 다시 받는다. 패키징·Shipping 빌드와 최종 캐릭터 카메라 조합의 검증은 별도다.

## 7. 검증 기록

전용 BP/UI/시험 설정10종의 저장·컴파일 및 카탈로그 검사를 통과했다. Texture312/Sprite312/Flipbook21/머티리얼2종이 저장돼 있다. 플레이 시험은7보고서129체크를 통과했고 실제 렌더11장/런타임 오류0 및 별도 Widget/Caption 검사를 확인했다. 실제 Blueprint 저장·컴파일과 실제 플레이를 구분한다. `Saved/Excalibur`에 JSON/log를 남겼고 `Scripts/Weapons/Excalibur/test_excalibur_*.py`는 새 시험 세계에서 기존 입력/비용/액션/피해/시간 API를 호출한다.

| 보고서 | 확인 범위 |
| --- | --- |
| `pie.json` | 17항목: 획득·5스킬·평타/비용·콤보·중복·충전·A1S/마법검/벼락 |
| `skills_pie.json` | 33항목: 투척·첫 적중 회복·최소/완충·독립 피해·버프·계승·반동·시간 복구 |
| `boundary_pie.json` | 21항목: 적중 전 취소·보호막만 피해·실제 무기 교체/해제·완충 유지·재획득·누적/버프 보존 |
| `death_pie.json` | 16항목: 마나0 시전·기본 사망 후 확정 격발·사망자 버프 차단·감속/보유검 정리 |
| `round_pie.json` | 11항목: 승인 저장 치수, 기사검12개·왕의 일격, 피해·완료·액션/시간 복구 |
| `trial_pie.json` | 저장 시험 맵의 Play, 기본 플레이어/입력 매핑·획득·UI·충전 검증 결과 |
| `walls_pie.json` | 8항목: 실제 WorldStatic 벽의 근접/투척 피해 차단·검 삭제·액션 종료 |
| `Render/report.json` | 실제 Unreal SceneCapture 이미지 11장 및 Widget/Caption 상태. HTML 시안 캡처가 아니다 |

이 기록은 검증 시점의 콘텐츠 시험이다. 모든 적/맵/장비 조합, 직접 사람 조작과 밸런스·최종 출시 품질을 보증하지 않는다. 최신 통합 결과는 [작업 검증 기록](../../History/작업_기록_검증.md)이 우선한다.

관련: [확정 계획](EXCALIBUR_IMPLEMENTATION_PLAN.md), [기존 노드 제작 점검](EXCALIBUR_BLUEPRINT_IMPLEMENTATION_REVIEW.md), [키·효과·상세 판정 HTML](../../../../Weapon_Design_Gallery/ImplementationGuide/index.html).

## 2026-10-12 연출·조작 보강

ComboGrace=1.0 Player초, InputBufferWindow=.2 Player초는 런타임 편집값이다. 평시 복귀 .18초, AAA1S 회수 .3초, 동작 간 연결 .08초. 마법검은39×23px 대기/39px 공격 원형과 중앙 피벗(12,19), 생성 .28초/모드 전환 .18초를 사용하며 새 검도 회전에 합류한다. 기사검 KnightVisualScale=1.0이며 본체검과 동일 cm/px다. 거대검은 차징/독립 베기용 빛 프레임과 원탁의 실제 검 머티리얼을 구분한다.

재생성은 rebuild_visual_repair.py 또는 rebuild_presentation.py→rebuild_complete.py의 최종 repair_visual_parity.py를 포함해야 한다. 개별 옛 생성기만 실행하면 보강된 그래프가 덮어써질 수 있다. 저장/재생성 작업은 플레이·촬영 프로세스가 에셋 파일을 열고 있을 때 동시에 하지 않는다. 보강 상세·전체 비교·검증 근거는 위 비교 결과를 따른다.
