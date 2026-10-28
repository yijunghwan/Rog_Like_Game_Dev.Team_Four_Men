# 현재 맵 구조 조사 — 2026-10-23

> 후속: 이 문서는1단계 조사 당시 스냅샷이다. 이후 사용자가 타일 한 칸1m를 확정하여 [32px/m 보정](MAP_TILE100_KO.md)을 적용했다. 아래 수정 전 치수와 미확정 표기는 당시 기록이다.

사용자 요청의 **1단계: 최신 main 수신과 문서·맵 코드 파악** 결과다. 맵 치수·충돌·이미지·애니메이션 수정과 성소방 추가는 수행하지 않았다. 캐릭터·공통 시스템·상점/성소 로직은 친구 담당 범위로 유지한다.

## 수신 버전과 보존

- 작업 브랜치 `0.2.0`에서 main `8b51c66`/0.3.2 → `7049117`/0.3.3을 fast-forward했다. 수신한 9개 커밋의 주요 변경은 문서 정리, 플레이어 구르기 BP 이벤트, 엑스칼리버·OnHit 작업이다. 이번 수신 구간에 맵 에셋 변경은 없다.
- 기존 로컬 변경 1296개를 `C:/rog_ai/map_review_20261023/pre_update`에 백업했다. 겹친 문서 5개는 병합·복원했고, 이름이 바뀐 유물 상세 기록의 로컬 추가 문장도 보존했다. AGENTS와 유물 README 충돌은 양쪽 안내를 유지해 해결했다.
- 병합 대상과 검증 파일을 제외한 기존 로컬 파일 1290개는 바이트 단위로 동일하다. 수신 Content LFS 파일 7개도 원본 해시와 일치한다. 커밋·푸시는 하지 않았고 index와 미해결 충돌은 비어 있다.
- `ArtSource`는 ignore 유지·실제 Git 추적 0개다. 원본을 업로드하지 않았다.

## 읽은 문서와 첨부 가이드

`AGENTS.md`, `Docs/AI/AI전용.md`, `TEAM_DEVELOPMENT_RULES.md`, 맵 README, `AI_MAP_HANDOFF.md`, `TEAM_PLAYER_INTEGRATION_KO.md`, `PIXEL_TOP_VIEW_SETUP_KO.md`, `MAP_DELIVERY_REVIEW.md`, `ASSET_MANIFEST.json`, 맵 검증 스크립트와 관련 팀 가이드를 참고했다.

사용자가 전달한 `TEAM_MAP_GUIDE.html`의 본문도 저장소판과 비교했다. 저장소판에 **2026-10-13 팀 플레이어 연결 후속 안내 한 문단**이 추가된 것 외에는 표시 본문이 같다. 첨부본으로 최신 저장소 가이드를 덮어쓰지 않았다. 문서의 과거 브랜치·버전·플레이어 미연결 설명은 당시 이력으로 읽어야 한다.

## 실제 구현 위치

맵 생성·방 이동·문 제어는 C++ 맵 클래스가 아니라 다음 Blueprint에 있다. 11개 BP의 117개 그래프와 연결·핀 기본값을 추출해 확인했다.

- `/Game/Map/BP_RoomManager`: 방 좌표·종류 배열, 무작위 연결 구조, 거리 계산, 방 교체, 클리어 이력, 보스 출구와 다음 층 요청을 관리한다.
- `/Game/Map/BP_RoomBase`: 타일 선택·바닥/벽 생성, 기본 문과 진입 위치 기능을 제공한다.
- `/Game/Map/BP_RoomBase_XY`: RoomBase를 상속해 XY 평면 배치, 방 크기, 타일맵 중심, NavFloor, 전투 잠금, 문 애니메이션, 보스 출구를 처리한다. 현재 RoomClass다.
- `/Game/Map/Door/BP_Door`와 Up/Down/Left/Right 자식: 플레이어 겹침을 확인해 RoomManager에 이동을 요청한다. 이동 감지 박스와 통행을 막는 충돌 박스는 별개다.
- `/Game/Map/BP_DebugEnemy`, `BP_TestPlayer`, `BP_TestPlayer_Child_XY`: 기존 맵 시험용 에셋이다. 현재 팀 플레이어를 옛 시험 Pawn으로 교체하면 안 된다.

별도 맵 시험 레벨은 `/Game/LevelTestXY`다. 프로젝트 기본 시작 맵은 여전히 `/Game/Game/Tests/Maps/Test_Level`이며, 두 맵을 혼동하지 않는다. 기본 GameMode는 `BP_TestGameMode`, 그 DefaultPawn은 `/Game/Game/Tests/Player/BP_test_Player`다.

캐릭터 연결에서 읽은 C++는 `ARPlayerCharacter`, `ARBaseCharacter`, `ARCameraFollowComponent` 등 기존 공개 기능이다. 이 조사에서 Source/Config를 직접 수정하지 않았다.

## 생성과 이동 흐름

1. RoomManager가 팀 플레이어 참조를 얻고 `StartStage(15, 2)`로 시작한다. 배치된 Manager도 RoomCount=15, TreasureRoomCount=2, MinBossDistance=2다.
2. `GenerateRandomRoomLayout`이 논리 좌표의 연결 구조를 만들고, BFS 거리와 연결 수로 시작·보스·상점·보물을 배정한다. 기본 구성은 시작 1, 보스 1, 상점 1, 보물 2, 나머지 일반방이다. 배치 재시도 상한은 50회다.
3. **모든 방을 월드에 동시에 늘어놓지 않는다.** `LoadRoom`이 기존 CurrentRoom을 파괴하고 새 방 하나를 월드 원점에 생성한다. RoomCoord는 논리 좌표다.
4. 방 종류에 맞는 타일·문·보스 출구를 구성하고 팀 플레이어를 반대쪽 진입 위치로 옮긴다. 캡슐 크기와 NavFloor 높이를 읽어 위치를 보정하고 이동을 멈춘 뒤 카메라를 SnapToTarget으로 맞춘다.
5. 클리어 좌표는 Manager가 기억해 재방문 시 전투 잠금 재시작을 막는다. 성공한 새 스테이지 생성에서 초기화하며, SaveGame 저장 기능은 아니다.

논리 Up=(0,+1)은 월드 -Y, Down=(0,-1)은 +Y, Left/Right는 -X/+X다. XY 타일맵의 Roll=-90°와 함께 쓰는 기존 규약이므로 부호를 직관만으로 뒤집으면 안 된다.

`E_RoomType`에는 현재 NORMAL=0, START=1, TREASURE=2, SHOP=3, BOSS=4, SPIKE_TRAP=5, OBJECT=6의 **7개 항목**이 있다. 현재 일반 스테이지 배정 흐름은 앞의 5종을 사용한다. 가시 함정·오브젝트는 열거형 항목이 존재하는 것과 실제 콘텐츠/자동 배정이 완성된 것을 구분해야 한다. 성소 전용 항목은 없다.

## 전투 잠금과 다음 층의 연결 계약

- 스포너는 `BeginEncounter` 성공 후 생성한 적을 각각 `RegisterEnemy`에 넣고, 등록이 끝나면 `EndEnemySpawn`을 호출한다.
- 사망 시 **그 적을 등록한 방**의 `NotifyEnemyDefeated`를 호출해야 한다. 등록 적이 모두 제거되고 스폰 완료 상태여야 클리어를 기록하고 문을 연다. 적 Actor를 Destroy하는 것만으로 자동 통지되지는 않는다.
- 보스는 Manager의 `NotifyBossDefeated`도 연결한다. 보스 격파 기록과 방 전투 종료가 모두 만족되어야 출구를 연다.
- 일반 문은 8프레임·0.56초 Timeline을 사용한다. 잠금은 즉시 통행을 막고, 열기는 마지막 프레임/충돌 갱신 후 이동 감지를 허용한다. 보스 출구는 기존 문 타일 3개를 쓴다.
- `OnStageExitRequested`는 다음 층으로 가라는 **요청**이다. 실제 StageController가 수신하고 `StartStage` 결과·실패 복구를 처리해야 한다. 현재 디버그 수신은 출력 후 요청 잠금을 해제한다.
- J/U/O/K 디버그 경로와 DebugEnemy 스폰이 남아 있다. 실제 적 스폰·사망 통지·다음 층 시스템을 이 디버그 기능이 대신 완성한 것은 아니다.

현재 공개 계약에는 실제 적의 사망 자동 바인딩, 저장/불러오기, 자동 웨이브 수명 관리, 전체 방 생성 실패 롤백이 없다. 이런 기능을 이번 조사에서 새로 만들지 않았다.

## 다음 단계의 32px/m 보정에 영향을 주는 값

현재 타일맵은 tile32×32px, PixelsPerUnrealUnit=1, 컴포넌트 scale=1이다. 따라서 **1px=1cm, 100px/m**다. 목표 32px/m는 **1px=3.125cm, PPU=0.32**다. 목표 밀도는 확정됐지만 방·문의 최종 치수는 아직 확정하지 않았다.

`ConfigureRoomSize`의 타일 수는 다음과 같다. 크기는 벽을 포함한 타일맵 전체 기준이며 실제 통행 면적과 구분한다.

- 일반·시작·가시 함정·오브젝트: 15×15타일 → 현재 전체 4.8×4.8m.
- 보물·상점: 11×11타일 → 현재 전체 3.52×3.52m.
- 보스: 25×25타일 → 현재 전체 8×8m.

PPU만 0.32로 바꾸고 타일 수를 유지하면 각각 15m·11m·25m가 된다. 이것은 계산 예시이며 채택한 새 방 크기가 아니다.

함께 검토할 지점은 다음과 같다.

- RoomBase의 타일 생성/벽·문 타일 좌표와 RoomBase_XY의 `(타일 수-1)×16` 중심 계산, NavFloor의 `타일 수×0.32` 스케일 계산.
- `ConfigureRoomEntrances`의 문·진입점 오프셋, 16/32/48cm를 사용하는 문 차단 박스와 보스 출구 감지·충돌 범위. SCS 초기값과 실행 중 설정값은 서로 다를 수 있다.
- `PlaceTeamPlayerInRoom`의 캡슐 반경+50cm 진입 제한과 바닥 높이 보정. 팀 플레이어 캡슐 기본값은 반경34cm·반높이96cm다. 캐릭터 자체의 크기를 임의로 바꾸지 않는다.
- LevelTestXY의 NavMeshBoundsVolume은 중심 원점·extent(300,300,200)cm, 즉 평면6×6m다. 현재 보스방 전체8×8m보다 작으므로 보스방 외곽과 확대 후 AI 이동 가능 범위를 따로 확인해야 한다. Recast는 Dynamic, agent radius35cm·height144cm다.
- 팀 플레이어 BP 카메라 OrthoWidth는 1500cm다. 방 확대 시 화면에 보이는 범위도 담당자와 함께 검토해야 한다. 이 수치는 스프라이트 PPU가 아니다.
- 바닥/벽 타일과 방향별 문 그림, 타일셋 충돌 형상, 각 텍스처 필터·밉맵. 원본 PNG를 먼저 보존하고 판정과 표시 크기를 함께 확인한다.

NPC 월드 도트에는 32px/m를 적용하지만 상점 UI 이미지의 1920×1080 기준에는 월드 PPU를 적용하지 않는다. 기존 유물 범위·피해·쿨다운을 맵 보정에 맞춰 임의 변경하지 않는다.

## 이번 검증과 남은 검증

- 정식 Editor 빌드 성공: `Saved/Logs/BuildEditor.log`.
- 맵 BP 11개 무저장 컴파일: 전부 `BS_UP_TO_DATE`. 117개 그래프 읽기 결과는 `Saved/MapReview_20261023/map_graphs.json`.
- 컴포넌트·실제 저장 레벨 설정 읽기: `Saved/MapReview_20261023/map_settings.json`. 맵·타일·외부 Actor/Object 등 103개 파일의 조사 전후 SHA256 동일, 저장한 에셋 0개.
- Git 수신/로컬 보존 검사: `C:/rog_ai/map_review_20261023/update_verification.json`. 백업과 복구 stash는 정리하지 않고 보존했다.
- 가이드 비교: `C:/rog_ai/map_review_20261023/guide_diff.txt`.

이번에는 실제 PIE 이동·통행·AI 추적·전투·패키지 검증을 실행하지 않았다. 과거 가이드의 PIE 성공 기록을 이번 실행 결과로 표현하지 않는다. 방향별 문에 남은 OLD_BP_Door soft 참조 4개도 원래 전달본의 기록이며, 임의 재저장/삭제로 정리하지 않았다.

**다음은 2단계의 방·문 치수 확정과 32px/m 보정이다.** 사용자와 치수를 정한 뒤 관련 맵 에셋만 수정한다. NPC/UI 개선과 성소 외형·방 종류·연출 제작은 이후 단계로 남긴다.
