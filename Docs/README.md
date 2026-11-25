# 문서 안내

2026-11-20 무기 문서 정리: [무기 전체 목차](Content/Weapons/README.md) · [피해·경직 엑셀 사용법](Content/Weapons/수치관리/README.md). 현재 기준/제작 가이드/패치 이력/연출 기록/검증 자료/수치 관리로 구분했고,엑셀에서 현재 값과 기본 경직10 통일 예정 값을 비교한다. 게임 패치는 아직 적용하지 않았다.

담당별 계획: [전체 계획 목차](Plans/README.md) · [YJH 계획·검토·패치별 목차](Plans/YJH/README.md). YJH 문서는 내용과 작성 이력을 대조해 별도 폴더로 분리했고,보스 계획은 기존 위치에 유지했다.

2026-11-19 로컬 기준 버전은 **0.7.1**이다. [엑스칼리버 계열 다음 패치 실행 계획](Plans/YJH/엑스칼리버_계열_패치_실행계획.md)과 [패치 계획서 권장 양식](Plans/YJH/패치_계획서_양식.md)을 추가했다. 새 무기 변경은 계획 단계이며 미구현이다. 아래 날짜별 버전·브랜치·공유 상태는 당시 기록으로 읽고, 현재 기준은 루트 VERSION·작업 기록을 확인한다.

0.6.3 로컬 구현: [무기 리워크·전투 표시·임시 효과음](Content/Weapons/현재기준/WEAPON_REWORK_063_KO.md) · [한국어 설정 가이드](Guides/아이템제작/무기_리워크_전투표시_효과음_설정.html) · [계획·검사 항목](Plans/YJH/0.6.3_무기리워크_피격표시_사운드_패치계획.md). 1스킬 충전 제거·마나20/30+스태미나1, 적 측 피해 숫자와 허수아비, v22 효과·임시 사운드를 연결했다. 배포 버전과 최종 검증 상태는 루트 VERSION·작업 기록을 따른다.

0.6.0 제작 당시 기록: [패치노트](History/PATCH_NOTES_0_6_0_KO.md) · [다음 작업](Plans/YJH/POST_0_6_0_WORK_KO.md) · [획득 기반](Guides/맵환경/ACQUISITION_CORE_GUIDE_KO.md) · [UI 편집](Guides/맵환경/RUN_UI_AUTHORING_GUIDE_KO.md) · [월드 상자](Guides/맵환경/월드_보상상자_제작안내.html) · [실제 구현/검증](Plans/YJH/ACQUISITION_NPC_UI_IMPLEMENTATION_STATUS_KO.md). 이 구간의 날짜·미커밋/공유 표기는 당시 이력이다.

무기 최신 안내: [현재 적용 기준·목차](Content/Weapons/README.md) · [칼리번3단계](Content/Weapons/현재기준/CALIBURN_FAMILY_KO.md) · [Blueprint 사용법](Content/Weapons/제작가이드/EXCALIBUR_BLUEPRINT_USAGE_KO.md) · [0.5.0 이후 로컬 패치](History/YJH/PATCH_NOTES_LOCAL_0_5_0_1_KO.md). 2026-10-30 현재 계승/반동은 모두10 Player초다. 과거 설계와 검증 이력은 현재 규칙과 구분한다.

0.3.3 공유 범위: 사용자 요청으로 루트 유물_작업검증.md의 정리 변경은 커밋에서 제외한다. 원격 파일은 기존 원문을 유지하며, 아래 엑스칼리버 분리 설명은 로컬 정리 이력이다. 새 Docs 기록/안내와 나머지 문서 이동은 함께 공유한다.

문서는 목적별로 구분한다. AI 안내·작업 검증·버전 변경·콘텐츠 기획을 하나의 파일에 섞지 않는다.

```text
Docs/
├─ AI/                    AI 개발 시작 안내
├─ History/               작업 기록·검사 결과·버전 업데이트
├─ Guides/                개발자가 보는 HTML 노드·제작 가이드
├─ Foundation/            공통 시스템 설계·계약·구현 이력
├─ Content/
│  ├─ Relics/             유물 제작 규칙·개별 상세 이력
│  ├─ Weapons/            무기 기획·연출·구현·검증
│  └─ Player/             플레이어 외형·동작·상태 표시
├─ Map/                   맵 제작·통합 안내
└─ Archive/               사용하지 않는 과거 문서
```

- AI에게 작업을 맡길 때: [AI전용](AI/AI전용.md). 자동 작업 규칙의 진입점 AGENTS.md는 프로젝트 루트에 유지한다.
- 현재 작업 상태·실행 전 확인·검사 근거: [작업 기록·검증](History/작업_기록_검증.md).
- 유물 담당자의 기존 작업 문서는 루트 [유물_작업검증.md](../유물_작업검증.md)를 유지한다. 엑스칼리버 전용 기록만 분리했으며 다른 개발자의 유물 기록을 대체·삭제하지 않는다.
- 버전별 업데이트: [CHANGELOG](History/CHANGELOG.md). 현재 버전 값은 루트 [VERSION](../VERSION) 하나를 사용한다.
- 이미지·애니메이션 제작 전 필독 · [프로젝트 기본 아트 제작 방식](Guides/common/ART_PRODUCTION_WORKFLOW_KO.md).
- 실제 제작·노드 사용법: [HTML 가이드 메인](Guides/가이드%20메인%20페이지.html).
- NPC 상품·대사·서비스 제작: [HTML](Guides/맵환경/상점_진화_성소_대사_제작안내.html) · [AI/개발자용 MD](Guides/맵환경/NPC_SERVICE_GUIDE_KO.md). 실제 연결·검사 결과는 구현 진행 기록을 따른다.
- 카메라: [방 경계 박스 배치·플레이어 공통 휠 확대/축소](Guides/맵환경/카메라_경계와_휠확대축소.html). 방에는 위치·크기만 배치하고 줌 수치는 플레이어 CameraFollowComponent에서 설정한다. 기존 BP는 자동 수정하지 않는다.
- 획득·NPC·UI 개발 중: [실제 구현 진행](Plans/YJH/ACQUISITION_NPC_UI_IMPLEMENTATION_STATUS_KO.md), [실행 설계](Plans/YJH/ACQUISITION_NPC_UI_IMPLEMENTATION_PLAN_KO.html), [공용 거래 사용](Guides/맵환경/ACQUISITION_CORE_GUIDE_KO.md), [런 UI 편집](Guides/맵환경/RUN_UI_AUTHORING_GUIDE_KO.md). 실제 월드 상자/NPC 서비스와 UI 기본 연결의 완료 범위를 구분한다.
- 플레이어 디자인 작업: [Docs/Content/Player](Content/Player/README.md).
- 플레이어 몸체 모션: [제작 현황·남은 애니메이션](Content/YJH/Player/PLAYER_ANIMATION_STATUS_KO.md), [구르기 이벤트 안내](Content/YJH/Player/PLAYER_ROLL_EVENTS_KO.md), [구르기 HTML 노드 가이드](Guides/공통/기본조작_키배치_참고서.html#roll-animation-events).
- Git·브랜치·버전 규칙: 루트 [팀 개발 규칙](../TEAM_DEVELOPMENT_RULES.md).
- 콘텐츠 효과·수치는 Content, 수행한 검사와 미해결 사항은 History에 기록한다. 과거 문서의 당시 상태를 현재 구현으로 간주하지 않는다.
