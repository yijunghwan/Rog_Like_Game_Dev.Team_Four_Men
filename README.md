# Action_RogueLike — Team Four Men

현재 작업 버전: **0.6.0** · [버전 파일](VERSION) · [0.6.0 패치노트](Docs/History/PATCH_NOTES_0_6_0_KO.md) · [남은 작업](Docs/Plans/POST_0_6_0_WORK_KO.md) · [변경 기록](Docs/History/CHANGELOG.md) · [팀 개발 규칙](TEAM_DEVELOPMENT_RULES.md)

0.5.0 이후 칼리번2종·엑스칼리버/방향 표시·시작 밸런스·방 제작 후속, 획득/거래·월드 상자/클리어 보상, 인벤토리·HUD·미니맵과 상점/진화/성소 NPC·조건 대사를 포함한다. 현재 브랜치는 `codex/acquisition-npc-ui`이며 기존0.6.0 이력을 보존한 추가 공유본이다. 세트 효과 표시·도트 커서·추가 성공 연출·실사용 밸런스는 후속이다. [현재 구현/검증](Docs/Plans/ACQUISITION_NPC_UI_IMPLEMENTATION_STATUS_KO.md) · [UI 제작](Docs/Guides/environment/RUN_UI_AUTHORING_GUIDE_KO.md) · [상자 제작](Docs/Guides/environment/WORLD_REWARD_CHEST_GUIDE_KO.html) · [NPC 제작](Docs/Guides/environment/NPC_SERVICE_GUIDE_KO.html).

새 C++가 포함되어 있으므로 받은 뒤 Editor 빌드 후 실행한다. 기본 테스트 맵은 `Test_Level2`, 새 맵은 `/Game/Game/Maps/Main/LevelTestXY`다. 아래0.5.0/이전 버전 설명은 당시 이력이며 현재 상태는0.6.0 패치노트를 우선한다.

## 이전 통합·제작 이력

[0.5.0 통합 패치노트](Docs/History/PATCH_NOTES_0_5_0_KO.md) · [0.4.1 패치노트](Docs/History/PATCH_NOTES_0_4_1_KO.md) · [0.5.0.1 로컬 제작 기록](Docs/History/PATCH_NOTES_LOCAL_0_5_0_1_KO.md)

이번 0.5.0 통합본은 0.4.1 맵·플레이어 후속에 hhc의 적 콘텐츠를 함께 포함한다. 2층 주술사의 불·물·바람·번개 공격, 공용 장판·토네이도·독 게이지와 3층 골렘 계열을 추가한다. 적 수치는 제작 중이며 최종 밸런스·패키징은 별도 검증한다. [적 수정 지도](Docs/Guides/hhc/ENEMY_BP_MAP_KO.md)를 참고한다.

통합본에 포함한 0.4.1은 0.4.0 이후의 **층·방 DA 기반 맵 생성과 전투 진행 시스템**을 포함한다. 필수 방·거리·막다른 길·상대 가중치, 방 내부 배치, 웨이브·추가 소환, 보상·재방문 기록과 중간 점검방/다음 계층 이동을 설정할 수 있다. 제작 방법은 [맵 콘텐츠 제작 가이드](Docs/Guides/environment/MAP_CONTENT_CREATION_GUIDE_KO.html)를 따른다.

기본 시작 맵은 `Test_Level2`를 유지한다. 새 맵 시스템은 콘텐츠 브라우저의 **콘텐츠 → Game → Maps → Main → LevelTestXY**(`/Game/Game/Maps/Main/LevelTestXY`)에서 실행한다. 새 맵은 `BP_MapGameMode`로 `BP_Player_Pixel`을 생성하며 바닥에서 움직이지 못하던 문제를 수정했다. 시작방 앞쪽에는 F로 획득하는 임시 엑스칼리버 픽업이 있고, 시작방에 다시 들어오면 재생성된다. [현재 폴더 구성과 연결 범위](Docs/Map/0.4.0/GAME_MAPS_LAYOUT_KO.md)를 확인한다.

이전 0.4.0은 0.3.3 이후의 플레이어·엑스칼리버 로컬 작업과 미정식0.3.4 작업분을 통합한 버전이다. [0.4.0 패치노트](Docs/History/PATCH_NOTES_0_4_0_KO.md)와 [통합 검사 기록](Docs/Integration/UPDATE034_INTEGRATION_KO.md)을 보존한다. 당시0.5.0 통합 브랜치는 `codex/integrate-enemies-map041-20261028`이었다.

0.4.0에는 로컬 후속 **0.3.3.3**까지 포함했다. 별도 HTML 연출은 **0.3.3.0**으로 게임과 구분한다. 달리기·마우스 검 대기·효과 앞뒤는 [로컬 기록](LOCAL_PATCHES.md) 및 [표시 설정](Docs/Content/Player/PLAYER_LOCAL_0333_KO.md), 구르기·먼지 기본 연결은 [0.3.3.2 안내](Docs/Content/Player/PLAYER_LOCAL_0332_KO.md)를 따른다. 과거 문서의 버전은 제작 당시 이력이다.

엑스칼리버 AAA·1S의 현재 로컬 아트는 [2026-10-25 확정32×32 검풍](Docs/Content/Weapons/EXCALIBUR_THRUST32_KO.md)이다. 플레이어 양옆을 감싸고 뒤끝이 열린1S/은백색 AAA, 전방200cm와 최신HTML·원본 묶음이 연결돼 있다. 0.3.3.1에서 중심·타이밍·A1S 첫타 수명을 보정했다. 세부는 로컬 패치 기록을 따른다.


팀 저장소: https://github.com/yijunghwan/Rog_Like_Game_Dev.Team_Four_Men

첫 공유 ZIP과 이 저장소는 같은 현재 프로젝트 원본을 사용합니다. 이전 저장소의 `.git`와 커밋 이력은 가져오지 않고 새로운 첫 커밋에서 시작합니다.

Unreal Engine 5.8 기반 싱글플레이 액션 로그라이크의 공통 개발 시스템과 콘텐츠 제작 참고서입니다. C++는 전투·스탯·자원·액션의 공통 판정과 생명주기를 담당하고, Blueprint는 무기·유물·적·투사체·공격 범위·연출을 제작합니다.

현재는 **개발자 통합·검증 단계**입니다. 기능과 참고 문서를 공유하는 저장소이며, 최종 게임 패키지나 안정성이 보증된 정식 릴리스가 아닙니다. 배포 전 확인 사항은 아래에 공개합니다.

이전 0.4.0에 포함한 미정식 0.3.4 작업: **유물 연출32px/m·맵 치수·NPC/시설 화면 연결**

- 유물/이펙트의 표시 배율과 실제 픽셀 밀도, 보호막 화면 아래 방향, 일부 아트 가독성을 보정했습니다. N086은 피해 전 위치 스냅샷을 사용해 즉시 삭제되는 적을 처치해도 연쇄가 이어집니다. 기존 피해·범위·비용 규칙을 유지합니다.
- 타일 한 칸1m·32px/m로 맞추고9종 방 크기·진화소/성소 배정을 적용했습니다. [현재 방 안내](Docs/Map/ROOM_TYPES_AND_SIZES_KO.md)를 참고하세요.
- 기존F 입력을 재사용해 상점/진화소 NPC의 근접 안내·UI 열기·일시정지·버튼/탭/선택/스크롤·닫기 복귀를 연결했습니다. 성소는F안내만 표시합니다. 실제 거래·진화·치유는 기능 담당자가 연결합니다. [연결 안내](Docs/Map/FACILITY_PRESENTATION_KO.md).
- 해당 작업은 `0.3.4` 브랜치에서 공유한 뒤 0.4.0에 통합했습니다. ArtSource·독립 HTML·개인 테스트맵·캐시/빌드 결과물은 제외합니다. 검증 범위와 미검증 항목은 변경 기록을 따르며 정식 릴리스/패키지 배포를 뜻하지 않습니다.

이전 0.3.3 패치: **문서 정리·캐릭터 제작 전 구르기 BP 노드 추가·엑스칼리버 VFX 변경**

- 문서 정리: 작업/검사·버전 기록은 Docs/History, AI 안내는 Docs/AI, 과거 문서는 Docs/Archive로 구분합니다. 루트 유물_작업검증.md의 정리 변경은 공유에서 제외합니다.
- 캐릭터 제작 전 C++ BP 노드: 구르기 방향·지속시간·거리·Action Handle을 받는 On Roll Started와 정상 종료/취소 정보를 받는 On Roll Ended/Cancelled를 추가했습니다. 실제 플레이어 애니메이션 연결은 후속입니다.
- 엑스칼리버 VFX: 별도 손 에셋을 추가하고 마우스 방향에 맞춘 대기 연출·앞뒤 가림을 수정했습니다. 평타·스킬에서 검을 쥔 구간에는 손을 표시하고, 놓거나 꽂아둔 검과 복귀 중에는 숨깁니다. 기존 검 원본·피해/스킬 판정은 유지합니다.

이전 0.3.2 패치: **엑스칼리버 VFX 변경 및 맵 연결**

- 원탁(X 재시전) 동안 World 속도만0.001배로 낮추고 원탁은 Player 시간으로 정상 진행합니다. 종료·취소·사망 정리 시 이전 시간 배율로 복구합니다. 기존 최초 해방의 감속 규칙은 유지합니다.
- 평타3타/1S 검풍을 슬림하게 구분합니다. 평타는 가벼운 은백색,1S는 약간의 금빛·섬광이며 길이만 사거리를 따르고 두께는 실제 판정 폭과 분리합니다. 원탁 대검 폼멜 후광·귀환 잔상과 도트 탑뷰 그림자/필터도 보정했습니다.
- 1스킬 사용 쿨다운은 실제 액션 선후딜 길이와 일치합니다. 충전 회복은 기존10초/CDR, 자동사출은7초이며 AAA 회전/2S 종료 후 새7초를 시작합니다. AAA1S는 검0개여도 사용 가능하고 검을 자동 지급하지 않습니다. 정식 명칭은 호숫가의 여인의 축복입니다.
- 맵 시스템을 연결하고 현재 플레이어의 스폰·방 이동·시작 방향을 보정했습니다. **맵의 최종 도트 크기(cm/px)는 아직 지정하지 않았습니다.** 무기/플레이어와 맵의 배율 통일은 후속 작업입니다.
- 사용자 요청대로 이번 최종 수정은 BP 컴파일·원탁 시간 복구·검풍 연결의 최소 검사만 수행합니다. 전체 회귀·GPU 재촬영·Shipping/패키징은 이번에 다시 수행하지 않습니다. [0.3.2 기록](Docs/Content/Weapons/EXCALIBUR_032_KO.md), [맵 안내](Docs/Map/README.md)를 참고하세요.
- `feature/map-integration`에서 공유하며 update 대상 PR과 이후 main 승인은 별도입니다. 독립 HTML·ArtSource·외부 제작 도구와 별도 개발자 테스트 변경은 이번 커밋에서 제외합니다.

이전 0.3.1 패치: **엑스칼리버 VFX 버그 수정**

- AA1S의 베기 검풍을 별도 연결하고 불필요한90도 회전을 제거했습니다. 후퇴 잔상은 실제 이동 위치를 샘플링한 월드 경로를 따라 남습니다. 취소하면 표시도 즉시 정리합니다.
- 호숫가의 여인의 축복은 본체의 원본 룬 픽셀만 단계별 점등·점멸하며,4자루 완성 시 일회성 강조와 작은 푸른 도트 입자를 표시합니다. 피해·이동·비용·쿨타임·공통 시스템은 유지합니다.
- 작업 기록과 검증은 [AA1S 검풍](Docs/Content/Weapons/EXCALIBUR_AA1S_WIND_FIX_KO.md), [방향](Docs/Content/Weapons/EXCALIBUR_AA1S_DIRECTION_FIX_KO.md), [후퇴 경로](Docs/Content/Weapons/EXCALIBUR_AA1S_RETREAT_PATH_KO.md), [룬 표현](Docs/Content/Weapons/EXCALIBUR_RUNE_PRESENTATION_KO.md)을 참고하세요. 독립 HTML은 별도 공유합니다.

이전 0.3.0 콘텐츠: **엑스칼리버 · 도트 탑뷰 표현 · 자동 투척 일시정지**

- 3차 엑스칼리버의 평타·기사왕의 검술·마법검·횃불빛·계승/원탁, 전용 UI·픽업·시험 맵을 포함합니다. 봉인된 칼리번·칼리번의 진화 기능과 기본 무기 스탯 확정은 별도입니다.
- 도트 탑뷰에 맞춰 시간 기반 안티앨리어싱·모션 블러·심도 흐림을 끄고 무기 노출을 안정화했습니다. 계승 테두리·원탁 12표식·기사별 꼬리·황금 잔상·거대검 후광과 AAA1S 장판 방향을 연결했습니다.
- AAA1S 회전 공격·2S 차징 중 자동 투척의 남은 시간을 보존하고, 두 조건이 끝나면 재개합니다. 수동 Q와 충전·패시브·UI 반복 처리는 기존 규칙을 유지합니다.
- 실제 저장 BP/PIE 검사: 자동 투척62 + 기존 회귀80 = 142체크 통과, 관련 BP6개 컴파일 통과. 표현 패치의 스킬33체크·저장 BP10개·연속 렌더 촬영은 별도 기록입니다. 이번 푸시 준비 중에는 게임을 다시 실행하지 않았습니다.
- [바로 시험하기·인계](Docs/Content/Weapons/EXCALIBUR_AGENT_HANDOFF_KO.md), [도트 표현 검증](Docs/Content/Weapons/EXCALIBUR_PIXEL_PRESENTATION_KO.md), [자동 투척 규칙](Docs/Content/Weapons/EXCALIBUR_AUTO_THROW_PAUSE_KO.md)을 참고하세요. 사람의 최종 조작·전체 FPS·Shipping/패키징과 층별 궁극기 사용권 연동은 미검증 또는 후속 작업입니다.
- `feature/excalibur`의 update 대상 PR용 버전입니다. main/update 직접 반영·정식 릴리스 태그 생성은 하지 않습니다. 독립 HTML 설명서·갤러리·아트 원본·제작 도구는 별도 공유이며 Git에는 실행에 필요한 Content 에셋과 문서만 포함합니다.

기반 0.2.1 패치: **객체 처리 안전성 및 사망·타격 정보 보강**

- 최신 `update`/`main`의 0.2.0을 기준으로 액션 취소·아이템 제거·소모품 재진입·GC 중 객체와 상태를 안전하게 처리하도록 보강했습니다.
- 피해 결과와 사망 이벤트 양쪽에서 `Hit Context`를 통해 타격 당시 대상 좌표·회전·속도, 공격자 좌표 및 공격 출처·피해 이름·공격 태그를 받을 수 있습니다. 기존 노드와 이벤트 연결은 유지합니다.
- 검증: Development Editor/Win64 게임 빌드, 공통 자동 검사93개, 기존 BP292개 컴파일 및 최근 저장한 플레이어 BP 재컴파일 통과. 최신 원격 기준 `작업 브랜치 → update → main` 병합 시뮬레이션 충돌0.
- PR에는 이전에 보존한 테스트 플레이어·적·총 투사체·맵4개의 로컬 변경과 엑스칼리버 기획서 변경도 포함합니다. [필드·연결·콜백 처리 계약](Docs/Foundation/COMMON_CALLBACK_SAFETY_PATCH.md)을 확인하세요. update/main 병합과 배포 태그 확정은 별도입니다.

기반 0.2.0 콘텐츠 추가: **유물 132종·12세트·연출 연결**

- ID 1~132의 유물(액티브27·패시브105)과 12세트24단계, 픽업·아이콘·런타임 동작을 추가했습니다.
- 연출121종965프레임을 임포트하고 실제 발동/종료에 연결했습니다. 세트 보조 Actor와 연출 Actor는 자동 생성됩니다.
- 모든 유물 스킬의 쿨다운 시간 그룹은 Player이며, Short Description은 플레이어용으로 간결하게 정리했습니다.
- 기초 공통 시스템은 main0.1.6을 사용합니다. 기존 DOT의 그로기 미적용 설정을 독립 체크로 보존했습니다.
- 검증: Development Editor 빌드·공통 자동 테스트86개·유물 PIE169개·연출 PIE65개·전체 유물/연출 에셋 저장 참조·컴파일 검사 통과. [대표 플레이 검수](Scripts/Relics/대표_플레이검수.md)와 [제작/검증 기록](Scripts/Relics/README.md)을 참고하세요.
- 알려진 제한: N086은 대상이 사망 즉시 삭제되면 처치 후 연쇄가 발동하지 않습니다. 공통 위치 스냅샷은 0.2.1에 준비됐으나 해당 유물 BP 연결이 필요하며, 원래 맵의 수동 플레이·모든 조합·Shipping/패키징은 미검증입니다.
- ArtSource 원본은 Git에 포함하지 않습니다. 실행에 필요한 임포트 에셋은 Content에 포함하며 Git LFS로 공유합니다. 현재 Test_Level과 플레이어/적/총 BP의 개발자 로컬 테스트 변경도 이 작업 브랜치에 포함합니다.

기반 0.1.6 시스템 패치: **그로기 노드 수정**

- 직접 피해·DOT의 `Apply Groggy Damage` 체크로 실제 체력 피해 기반 그로기를 자동 적용합니다(기본 켜짐).
- `Apply Stagger Damage` / `Apply Stagger Damage From Result`는 경직만 적용하며 불필요한 `Base Groggy Damage` 입력을 제거했습니다.
- DOT의 `Apply Stagger Each Tick`은 경직만 제어하며 그로기 체크와 독립적입니다. 관련 가이드·전체 노드 검색을 갱신했습니다.

그로기는 실드·초과 피해를 제외한 실제 체력 감소량에 그로기 증폭과 % 저항을 반영하며 경직력은 곱하지 않습니다. 별도 경직 노드를 연결하지 않아도 피해 체크가 켜져 있으면 적용됩니다. 기존 그로기 결과 출력은 이미 적용된 결과를 보고하며 다시 게이지를 차감하지 않습니다. 옛 입력에 연결선이나 기본값 외 수치를 저장한 BP는 노드 갱신 후 제거된 핀 정리가 필요할 수 있습니다. 예전 DOT 결합 체크를 껐더라도 새 그로기 체크는 기본 켜짐이므로 그로기가 없어야 하는 콘텐츠는 명시적으로 해제하세요.

앞선 아이템 최초 획득 이력·미보유 중 쿨타임 보존, 직접·DOT 받는 피해 증가/감소, 스킬별 쿨감·공속 비례 쿨타임, 다른 스킬 허용·교체 취소 설정도 유지합니다. Development Editor·게임 빌드와 AR 자동 검사 86건, 저장된 BP 11개 무저장 컴파일을 통과했습니다. 실제 화면 플레이·Shipping·패키징은 별도 검증입니다. 기반 `patch/groggy-node-0.1.6` 변경은 공통 코드·가이드·검사 도구·버전만 포함하며 GUN 백업, 엑스칼리버 기획서와 추가 에셋 변경은 제외합니다. 기반 0.2.0은 update/main에 통합됐으며, 현재0.2.1의 update/main PR 병합·배포 태그 생성은 별도입니다.

팀 버전 규칙은 **콘텐츠 추가 시 두 번째 숫자**, **호환되는 시스템 보강·버그 수정 시 세 번째 숫자**를 올리는 방식입니다. 자세한 예외와 확정 절차는 팀 개발 규칙을 확인하세요.

## 시작할 때 읽을 문서

- **AI와 함께 작업한다면:** [AI전용.md](Docs/AI/AI전용.md)를 먼저 읽도록 전달하세요. 제작 순서, 공통 API 사용 규칙, 정리 책임, 검증 방법이 있습니다.
- **개발 참고서:** [가이드 메인 페이지](Docs/Guides/가이드%20메인%20페이지.html)를 내려받은 프로젝트에서 브라우저로 여세요. 노드 설명과 구조체 핀을 펼쳐 보며 참고할 수 있습니다.
- **노드 찾기:** [전체 Blueprint 노드 검색](Docs/Guides/common/BLUEPRINT_NODE_SEARCH_KO.html)에서 용도와 입력·출력을 검색하세요.

GitHub의 HTML 파일 보기는 실행되는 가이드 페이지가 아닙니다. 저장소를 받은 뒤 로컬에서 HTML을 여세요. AI에게도 `Docs/AI/AI전용.md`만 따로 전달하기보다 관련 `Docs/Guides`와 코드를 함께 제공하는 것이 좋습니다.

| 제작 분야 | 참고 문서 |
| --- | --- |
| 스탯·성장·버프 | [객체별 스탯](Docs/Guides/common/OBJECT_STAT_GUIDE_KO.html), [스탯 조작·수명](Docs/Guides/precautions/STAT_MODIFIER_LIFECYCLE_GUIDE_KO.html) |
| 피해·DOT·회복·실드 | [피해 노드와 공식](Docs/Guides/common/DAMAGE_NODES_FORMULA_GUIDE_KO.html) |
| CC·경직 | [CC·경직](Docs/Guides/common/CC_STAGGER_GUIDE_KO.html) |
| 아이템 | [DA 제작](Docs/Guides/nsh/ITEM_ASSET_CREATION_GUIDE_KO.html), [런타임 기본](Docs/Guides/nsh/RELIC_RUNTIME_BLUEPRINT_NODE_GUIDE_KO.html), [스킬 제작](Docs/Guides/nsh/SKILL_RUNTIME_ACTION_GUIDE_KO.html) |
| 적 | [전체 제작](Docs/Guides/hhc/ENEMY_BLUEPRINT_CREATION_GUIDE_KO.html), [디테일 설정](Docs/Guides/hhc/ENEMY_DETAILS_GUIDE_KO.html), [이동](Docs/Guides/hhc/ENEMY_MOVEMENT_GUIDE_KO.html), [액션](Docs/Guides/hhc/ENEMY_ACTION_GUIDE_KO.html) |
| 환경·드롭·상점 후보 | [적 스폰](Docs/Guides/environment/ENEMY_SPAWN_GUIDE_KO.html), [아이템 검색](Docs/Guides/environment/ITEM_SEARCH_GUIDE_KO.html), [픽업 소환](Docs/Guides/environment/ITEM_PICKUP_SPAWN_GUIDE_KO.html) |
| 제작 시 주의점 | [액션 생명주기](Docs/Guides/precautions/ACTION_LIFECYCLE_GUIDE_KO.html), [스킬 우선순위](Docs/Guides/precautions/SKILL_PRIORITY_GUIDE_KO.html), [시간 그룹](Docs/Guides/precautions/TIME_GROUP_GUIDE_KO.html), [적 이동 점검](Docs/Guides/precautions/ENEMY_MOVEMENT_CHECKLIST_KO.html) |
| 입력 정책 | [기본 조작](Docs/Guides/common/BASIC_CONTROLS_GUIDE_KO.html) |

## 공통 시스템

- 스탯 수정치, 스택 조회·소비, 아이템/액션 귀속 효과, 기본값을 바꾸는 Permanent Flat 및 플레이어 Money.
- 직접 피해·DOT, 속성·피해 공식, 동일 Damage Name 제한, 실드, 체력·마나·스태미나 회복.
- 경직·그로기, 기절·속박, 강인함, 슈퍼아머와 CC 면역.
- Action Handle 기반 시작·종료·취소, 아이템 스킬 사전 조건, 우선순위 묶음과 자원 거래.
- 아이템·액션 전용 타이머, Action Delay, World/Player 시간 그룹.
- 아이템 정의/런타임/획득·장착·버리기·상호작용과 카탈로그 조회.
- CC·이동 잠금 규칙을 이용하는 AR AI Controller와 경로 이동 요청.
- 플레이어 자원 HUD와 상태 변경 이벤트.

공통 시스템은 특정 콘텐츠의 고유 이름을 전제로 하지 않습니다. 개별 콘텐츠를 만들 때 공통 C++에 전용 분기를 추가하기보다 공개 AR 노드와 Blueprint를 재사용하세요. 자동 멀티플레이 지원이나 모든 물리·음향의 독립 시간 처리를 제공하는 것은 아닙니다.

## 개발 환경과 첫 실행

1. Unreal Engine 5.8을 설치하세요. 현재 검사 환경은 Windows / UE 5.8.2입니다. 다른 버전 호환성은 별도로 검증해야 합니다.
2. 해당 엔진이 지원하는 C++ 빌드 도구와 Windows SDK를 준비하세요. 저장소의 `.vsconfig`는 기존 개발 환경의 구성 참고 자료입니다.
3. 저장소를 복제하고 기존 Git LFS 에셋을 받는 환경이라면 Git LFS도 준비하세요. `.gitattributes`에 바이너리 에셋 설정이 있습니다.
4. 별도로 전달되는 아트 원본은 `ArtSource`에 배치하세요. 현재 예제에 필요한 소량의 임포트 아트는 포함되어 있습니다. 향후 별도로 전달되는 게임 아트가 있다면 안내된 버전과 `Content/Game/Art` 경로를 유지하세요.
5. 필요하면 `.uproject`에서 프로젝트 파일을 생성하고, 작업을 저장한 뒤 에디터를 닫은 상태에서 정식 Editor 빌드를 실행하세요.

프로젝트 루트의 PowerShell에서:

```powershell
& .\Scripts\build_editor.ps1
```

기본 엔진 위치는 `C:\Program Files\Epic Games\UE_5.8`입니다. 다르다면:

```powershell
& .\Scripts\build_editor.ps1 -EngineRoot 'D:\Epic Games\UE_5.8'
```

빌드 후 `Action_RogueLike.uproject`를 열고, 필요한 콘텐츠가 있는지 확인하여 `/Game/Game/Tests/Maps/Test_Level`에서 테스트하세요. 단순 Blueprint Compile이나 Live Coding만으로 C++ 반영·구조 변경의 정식 검증을 대신하지 마세요. Editor 빌드 성공은 게임용 빌드·패키징 성공과 별개입니다.

## 제작할 때 꼭 지킬 계약

- **DA는 설정, 런타임 인스턴스는 실행 상태입니다.** 쿨타임·소유자·스택을 DA/CDO에 저장하지 마세요.
- 아이템 스킬은 `Can Execute Item Skill`에서 부작용 없이 조건을 검사하고, `Execute Item Skill`에서 받은 Action Handle로 실행합니다. 정상 완료와 내부 실패 출구에서 액션을 끝내세요. DA 비용을 BP에서 이중 차감하지 마세요.
- 적은 `Try Start Action` 성공 후 받은 핸들로 공격을 실행하고 종료합니다. `On Action Cancelled`에서는 콘텐츠가 직접 소유한 연출·구독·일반 타이머 등을 정리하세요.
- 아이템 보유 효과에는 Item Timer, 행동 중 효과에는 Action Timer를 사용하세요. 전용 예약의 자동 정리가 이미 적용한 일반 버프·독립 Actor·전역 배율까지 되돌려 주는 것은 아닙니다.
- 선택형 시간 그룹 기본값은 World입니다. 적은 World를 권장하고 플레이어 아이템은 의도에 맞춰 선택하세요. 액션 타이머 그룹은 액션 그룹을 자동 상속하지 않습니다.
- 적의 경로 탐색에는 맵 제작자가 준비한 NavMesh가 필요합니다. 없거나 연결되지 않았으면 맵 제작자에게 문의하세요.
- 스탯·자원·상태 내부 값을 직접 대입하거나 일반 피해 경로로 공통 전투 공식을 우회하지 마세요. Success·반환 핸들·실패 이유를 확인하세요.
- 키 추가·변경·건의는 이정환에게 문의하세요. 조작 가이드의 계획과 현재 IA/IMC 연결 상태를 구분하세요.

## 폴더와 공유 범위

문서 전체 위치는 [Docs 문서 목차](Docs/README.md)를 확인하세요. `Docs/AI`는 AI 안내, `Docs/History`는 작업·검증·버전 이력, `Docs/Content`는 개별 콘텐츠 기획입니다.

```text
Source/             공통 C++와 에디터 전용 코드
Config/             태그·충돌·Asset Manager 등 프로젝트 설정
Content/Game/       BP·DA·입력·맵·UI·게임 아트
ArtSource/          아트 편집 원본
Docs/Guides/        로컬 HTML 개발 참고서
Scripts/            빌드·문서 생성·검증 도구
Docs/AI/AI전용.md            AI 에이전트용 개발 안내
```

- 코드·설정·스크립트·문서는 GitHub에서 관리합니다.
- 아트 원본과 대용량 게임 아트는 별도 공유할 수 있습니다. 코드 버전과 필요한 아트 묶음 버전을 맞추고 원래 경로를 유지하세요.
- **BP·DA·IMC·맵도 에셋입니다.** 아트 제외와 전체 에셋 제외는 다릅니다. 기능 에셋 공유 범위는 담당자의 지시를 따릅니다.
- 이번 팀 저장소 초기 이관에는 **현재 BP·DA·입력·테스트 맵 및 필요한 소량의 예제 아트**를 포함합니다. 이전 저장소에 남은 과거 에셋 버전이나 커밋 이력은 이전하지 않습니다.
- `ArtSource`는 별도 공유하며 `.gitignore`에서 제외합니다. `Content/Game/Art` 전체를 제외한 것은 아닙니다. 큰 아트 도입 전 공유 방식을 합의하세요.
- 첫 공유 ZIP에는 `.gitignore`와 `.gitattributes`도 포함합니다. `.gitignore`는 Git 추적 정책이며 ZIP에 자동 적용되는 기능이 아닙니다. 첫 ZIP 자체에서도 빌드 캐시·원본 아트·인증 파일을 제외했습니다.
- `Intermediate`, `.vs`, `Binaries`, `DerivedDataCache`, `Saved` 등 캐시는 `.gitignore`로 제외합니다. 다른 개발자의 PC에서 빌드·IDE 사용 중 다시 만들어집니다.

## 검증 방법

프로젝트 루트에서 문서 검사를 실행할 수 있습니다. Python과 Node.js가 필요합니다.

```powershell
# ZIP에 검사 캐시는 없으므로 노드 카탈로그와 검사 자료를 먼저 생성한다.
python Scripts/generate_node_search_guide.py
python Scripts/validate_development_guides.py --js-json
python Scripts/test_enemy_details_guide.py
python Scripts/test_controls_guide.py
python Scripts/test_timer_guide_references.py
python Scripts/test_other_skill_action_guides.py
python Scripts/test_item_memory_guides.py
python Scripts/test_groggy_health_damage_guides.py
node Scripts/test_node_search_guide.js
node Scripts/test_guide_controls.js
git diff --check
```

Unreal 자동 테스트는 `AR.` 이름 공간을 사용합니다. 실행 명령과 보고서 위치는 [AI전용.md](Docs/AI/AI전용.md)의 검증 항목을 참고하세요. 콘텐츠는 정상 사용뿐 아니라 비용 부족·연타·CC 취소·아이템 해제·소유자 파괴·레벨 종료와 시간 배율 변경을 함께 확인하세요.

HTML을 수정할 때는 `Scripts`의 해당 생성기에도 변경을 반영해야 재생성으로 수정 내용이 사라지지 않습니다. 에셋 생성·이름 변경·재배치 스크립트는 읽기 전용 검사가 아니므로 실행 전에 대상과 쓰기 범위를 확인하세요.

## 배포 전 확인 사항 — 2026-10-04

진단에서 발견한 사항과 후속 수정 상태입니다. 아래 빌드·GC 수정은 현재 작업 브랜치 기준이며 main 반영이나 정식 배포 확정을 뜻하지 않습니다.

1. **비에디터 Development 게임 빌드 — 수정·재검증 완료:** 에디터 전용 메타데이터를 확인하는 자동 테스트 두 묶음을 Editor 빌드에서만 컴파일하도록 제한했습니다. UE 5.8.2 Development Editor와 Development 게임 빌드 모두 성공했습니다. Shipping·패키징 검증과는 별개입니다.
2. **기존 테스트 종료 후 강제 GC 충돌 — 재현 경로 수정·재검증 완료:** 회수 중인 아이템에 해제/취소/UI 콜백을 호출하지 않도록 보호하고 테스트 세계를 명시적으로 정리합니다. 정상 아이템 해제·소유자 파괴 경로는 유지합니다. 새 회귀 검사에서 장착 상태 GC·아이템 해제·소유자 파괴·세계만 종료 후 GC를 30회 반복했고, 최초 `ActiveRelicSlotInput` 종료 후 강제 GC 절차도 충돌 없이 완료했습니다. 일반 플레이에서 모든 종료 상황을 검증했다는 뜻은 아닙니다.
3. **조작 문서와 기본 IMC의 차이:** 검사한 기본 매핑은 WASD·Space·F·E/R·좌클릭입니다. 일부 문서상 조작은 그 기본 목록에 아직 연결되지 않았습니다. 다른 입력 프로필까지 모두 검증한 결과는 아닙니다.
4. Shipping 빌드, 최종 패키지 실행, 다른 PC와 장시간 플레이는 추가 검증이 필요합니다.

해당 진단에서 기존 자동 테스트 68건, BP 10개·아이템 정의 2개 검증, 가이드 HTML 21개 정적 검사, Windows 쿠킹과 화면 없는 600프레임 실행은 통과했습니다. 이 결과는 진단 시점의 로컬 코드·에셋 기준입니다. 이번 이관에서 미해결 문제를 수정하거나 최종 패키지를 새로 검증한 것은 아니며, 전체 시스템의 무결성을 보장하지 않습니다.

후속 빌드·GC 수정 검증에서는 AR 자동 테스트 81건이 성공했습니다(실패 0). 보고서는 `Saved/Automation/GameBuildAndGcFixFinal/index.json`, 최초 충돌 절차의 재검증 로그는 `Saved/Logs/SystemGCAuditFixed.log`입니다. BP·DA·소수점 피해 계산 규칙은 변경하지 않았습니다.

`Docs/Foundation`에는 설계서와 과거 구현 기록이 함께 있습니다. 과거 완료율·테스트 수보다 현재 코드와 최신 검사 결과를 기준으로 판단하세요.

## 0.2.1 공통 안전성 패치 (2026-10-09)

액션 생성/보호 효과 적용 중 취소, 스킬 비용 이벤트의 아이템 제거, 소모품 슬롯 재진입과 GC 보호를 보강했다. 기존 피해·사망 이벤트 결과의 Hit Context에 위치·회전·속도와 출처 스냅샷을 추가하며 기존 노드 서명과 필드를 유지한다. [사용 계약과 검증](Docs/Foundation/COMMON_CALLBACK_SAFETY_PATCH.md)을 참고한다. N086 콘텐츠 연결은 이번에 변경하지 않아 위 즉시 삭제 연쇄 제한은 여전히 남는다. 0.2.1 작업 버전으로 공유하며 update/main 병합과 배포 태그 생성은 별도다.
