# 맵 기능 인수인계

방별 레벨 제작과 기존 제작 도구 통합 논의는 동료와 상의할 때까지 보류 중이다. [방 제작 방식 개선 인수인계](ROOM_LEVEL_AUTHORING_HANDOFF_KO.md)에 재개할 때 필요한 구조와 검증 범위를 정리했다.

## 현재 0.4.1 — 구현과 제작 안내

층·방 DA, 웨이브/추가 소환, 보상·재방문·문 잠금과 계층 이동을 구현했다. [0.4.1 패치노트](../History/PATCH_NOTES_0_4_1_KO.md), [콘텐츠 제작 HTML](../Guides/맵환경/층_방_소환_제작가이드.html), [현재 폴더·이동 수정 기록](0.4.0/GAME_MAPS_LAYOUT_KO.md)을 먼저 확인한다. 실행 레벨은 **`/Game/Game/Maps/Main/LevelTestXY`**다.

`0.4.0` 하위 폴더명은 설계를 시작한 기준 버전이다. 아래의 구현 전·예전 버전/경로 설명은 단계별 이력이며 현재 상태를 뜻하지 않는다.

## 2026-10-27 0.4.0 기준 구현 전 상세 설계

**[0.4.0 설계 폴더 목차](0.4.0/README.md)를 먼저 읽는다.** 이번 최종/누적 계획서를 하위 폴더로 이동하고, 데이터 자료형·객체 역할·함수별 생성 의사코드·실행 상태/입출력·복구·테스트 명세를 별도 문서로 작성했다. 기존 크기/문/시설 등 아래 자료는 참고 문서로 유지한다. 현재 산출물은 설계 문서이며 실제 게임 기능 구현은 아직이다.

## 2026-10-27 맵 시스템 최종 계획서

**[맵 시스템 최종 계획서](0.4.0/MAP_SYSTEM_FINAL_PLAN_KO.md)를 구현 기준으로 먼저 읽는다.** 확정된 데이터 역할, 방 생성 순서, 환경/전투/재방문/보상 경계, 중간방·이동 NPC2종, 공개 연결 기능, 실패 처리와 제작/검증 순서를 정리했다. 현재는 설계 확정·구현 전이다. [기존 계획서](0.4.0/FLOOR_ROOM_VARIANTS_AND_ENCOUNTER_PLAN_KO.md)는 누적 논의와 이전 대안의 이력으로 보존한다.

## 2026-10-27 층별 필수 방·방 변형·적 소환 핵심 설계 정리 완료

[구현 전 계획서](0.4.0/FLOOR_ROOM_VARIANTS_AND_ENCOUNTER_PLAN_KO.md)의 핵심 설계를 정리했다. 층/방 DA·필수 트리와 제한적 순환·웨이브/외부 소환·환경 유지·재방문/정리·임시 이동 NPC2종·안전/실패 처리·공개 이벤트·한국어 편집 요구를 포함한다. 보상 내부 행동은 보상 BP가 담당하고 맵은 생성/호출과 중복·보존 연결을 맡는다. 실제 수치/명칭과 구현 방법은 제작 과정에서 구체화한다. 기존 Map 문서11개를 모두 검토했으며, 이번에는 문서만 정리했고 실제 DA/BP 제작·게임 검증·버전 변경은 하지 않았다.

## 2026-10-25 NPC 근접 F·상점/진화소 표시 연결

[현재 시설 화면과 친구용 연결 안내](FACILITY_PRESENTATION_KO.md)를 먼저 읽는다. 기존F 입력/상호작용/UIManager를 재사용해 방 중앙 NPC·대기·근접F·상점/진화소 열기·일시정지·탭/선택/스크롤/버튼·닫기 복귀를 연결했다. 성소는F안내만 표시한다. 실제 거래/진화/치유는 친구 담당이다. 아래 방 크기 작업 당시의 ‘NPC 미배치’ 문구는 그 단계의 기록이다.

## 2026-10-24 방 크기·진화소/성소 추가

[현재9종 방 크기와 배정 안내](ROOM_TYPES_AND_SIZES_KO.md)가 최신 기준이다. 일반17m, 시작/보물11m, 상점/진화소/성소/함정/오브젝트15m, 보스25m(벽 포함), 한 칸1m·32px/m를 유지한다. 기본15개 방에 진화소/성소를 각각1개 추가하고 일반방을8개로 줄인다. NPC/시설 배치와 거래/진화/치유 시스템은 별도다. 아래2026-10-23 이전 방 종류·치수/매니페스트는 당시 기록이다.

## 2026-10-23 현재 상태

사용자 브랜치 `0.2.0`에 main0.3.3 수신·맵 조사를 완료한 뒤, 사용자 확정으로 **타일 한 칸1m×1m**를 적용했다. [최신 배율·치수·검증 안내](MAP_TILE100_KO.md)를 먼저 읽는다. [수정 전 구조 조사](MAP_CURRENT_STRUCTURE_20261023_KO.md)와 아래 브랜치/버전/32cm 치수는 당시 이력이다.

## 2026-10-13 팀 플레이어 연결 후속

현재 `feature/map-integration`에서는 `/Game/LevelTestXY`의 Play가 기존 팀 플레이어 `BP_test_Player`를 자동 생성한다. PlayerRef·문 감지·바닥 높이·진입 위치를 맵 쪽에서 연결했고, 이동·구르기·네 방향 문 왕복·잠금 해제 경로를 실제 PIE로 검사했다. [현재 실행법과 변경·검증 범위](TEAM_PLAYER_INTEGRATION_KO.md)를 먼저 읽는다. 아래 내용은 **원래 맵 전달본 기록**이며 플레이어 미연결 및 버전 0.2.1 표기는 전달 당시 상태다. 현재 공유 작업 버전은 0.3.2이며 **맵 최종 도트 크기(cm/px)는 아직 지정하지 않았다.** 무기/플레이어와의 배율 통일은 후속 작업이고 실제 적·층 진행은 여전히 후속 연결 대상이다.

기준: 2026-10-10, UE 5.8.2. update 기반 별도 브랜치에서 검토할 맵 기능 묶음이다. PR 생성·main/update 병합·릴리스 버전 변경은 하지 않는다.

## 먼저 읽기

- [현재 2D 도트 렌더·그림자 설정](PIXEL_TOP_VIEW_SETUP_KO.md): 2026-10-14 후속, 픽셀 배율은 미변경.
- [팀원용 기능·연결 가이드](TEAM_MAP_GUIDE.html): 로컬 브라우저로 열기. 이미지 내장, 인터넷 없이 사용.
- [AI용 상세 구조](AI_MAP_HANDOFF.md): 함수 계약·상태·참조 수명·검증 수준.
- [파일 목록과 SHA256](ASSET_MANIFEST.json): 실제 업로드 에셋과 원본 일치 검사.

이 문서들에 등장하는 RogueLike.uproject는 제작자의 원본 프로젝트다. 팀 프로젝트는 기존 Action_RogueLike.uproject를 유지한다.

## 두 커밋으로 분리

1. 맵 기능·의존 에셋·문서: Content/Map, 필요한 Content/PixelArt/Tiles, Docs/Map, 검증 스크립트.
2. 선택적 테스트 레벨: LevelTestXY.umap, 해당 ExternalActors/ExternalObjects, 참조 HLOD 설정.

본편에 기능만 적용하려면 첫 커밋만 선택할 수 있다. 두 번째 커밋은 먼저 첫 번째 커밋이 적용되어야 한다. World Partition 레벨은 .umap만 복사하면 안 되며 두 번째 커밋의 외부 에셋을 함께 적용한다.

원래 /Game/Map 및 /Game/PixelArt 경로를 보존했다. 참조를 유지하기 위해 일반 파일 탐색기로 폴더를 이동하지 않는다. 팀의 Content/Game 구조로 옮기려면 Unreal 에디터에서 이동하고 Redirector와 전체 참조를 검사한다.

## 기존 팀 작업 보존

- Source, Config, Action_RogueLike.uproject, 기존 캐릭터·공통 시스템·본편 에셋을 교체하지 않는다.
- VERSION은 기준 브랜치 값 0.2.1을 유지한다. 통합·릴리스 버전은 담당자가 정한다.
- Binaries, Intermediate, Saved, DDC, .vs, 인증 정보, ArtSource 원본을 공유하지 않는다.
- .uasset/.umap/PNG는 기존 Git LFS 정책을 따른다. 내려받을 때 LFS 객체가 필요하다.

## 적용 순서

1. 기존 팀 프로젝트에 이 브랜치의 선택한 커밋을 적용하고 git lfs pull을 실행한다.
2. 기존 Paper2D 플러그인을 유지하고 UE 5.8.2에서 에셋을 열어 컴파일한다.
3. 별도 테스트를 원하면 /Game/LevelTestXY를 연다. 프로젝트 기본 시작 맵은 자동 변경하지 않았다.
4. 본편 레벨에서는 BP_RoomManager를 배치하고 RoomClass=BP_RoomBase_XY를 설정한다.
5. 팀 플레이어는 ARPlayerCharacter 계열이므로 기존 BP_TestPlayer Cast·PlayerRef 타입·출구 OtherActor 비교를 담당자가 연결한다. 테스트 플레이어로 팀 캐릭터를 덮어쓰지 않는다.
6. 팀 스포너에서 BeginEncounter 성공 → 각 RegisterEnemy → EndEnemySpawn을 연결한다.
7. 팀 적의 On Character Death 또는 사망 디스패처에서 등록 당시 방.NotifyEnemyDefeated를 호출한다. 보스는 관리자.NotifyBossDefeated도 먼저 호출한다.
8. 실제 StageController가 OnStageExitRequested를 수신하고 StartStage 결과를 처리한다.
9. DebugStageExitRequested 바인딩, J/U/O/K 임시 키, DebugEnemy 스폰 경로는 본편 연결에서 제외한다.

적 연결 참고: [팀 적 스폰 가이드](../Guides/맵환경/적소환_확률_참고서.html), [팀 적 제작 가이드](../Guides/적제작/적_블루프린트_제작가이드.html).

자동 스폰·기존 팀 사망 이벤트 자동 바인딩·플레이어 자동 교체는 하지 않았다. 해당 콘텐츠 담당자가 연결해야 한다.

## 검증과 남은 항목

- 원본 에셋 의존성은 Unreal AssetRegistry의 hard/soft package 참조로 수집했다.
- 맵 관련 Blueprint 11개를 원본 저장 없이 로드·컴파일했고 BS_UP_TO_DATE로 확인했다.
- 독립 Blueprint 검토 프로젝트에서 재검사한 결과는 MAP_DELIVERY_REVIEW.md에 기록한다.
- 파일 SHA 검사와 Git LFS 무결성 검사를 수행한다.
- 실제 팀 적·플레이어·StageController로 플레이하거나 팀 C++를 새로 빌드한 결과는 아니다.

방향별 문 BP에 OLD_BP_Door_Up/Down/Left/Right로 향하는 잔여 soft package 참조 4개가 있다. 해당 파일은 원본에 없으며 hard dependency가 아니다. 원본 로딩·컴파일에는 오류가 없었다. 경로를 임의 삭제하거나 에셋을 재저장해 숨기지 않았으며 매니페스트에 기록했다. 실제 적용 후 필요한 경로라면 담당자가 Unreal 참조 도구로 정리한다.

최신 애니메이션은 대화에서 노드 연결 검토까지 완료했다. 최종 화면·통행·감지 타이밍은 HTML의 테스트 항목으로 확인한다.
