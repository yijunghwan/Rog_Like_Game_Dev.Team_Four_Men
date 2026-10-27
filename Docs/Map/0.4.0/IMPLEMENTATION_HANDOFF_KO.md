# 맵 시스템 구현 중간 저장·재개 안내

> 이하는 중단 당시의 이력이다. 2026-10-27 재개 이후 실제 기능/검증과 사용 가이드는 [최신 구현 기록](IMPLEMENTATION_STATUS_KO.md)을 우선한다. 아래의 미작성·미검증 표현을 현재 상태로 사용하지 않는다.

기록일: 2026-10-27 · 상태: **사용자 요청으로 중단, 구현 완료 아님**

## 재개할 때 가장 먼저 할 일

1. 루트 AGENTS.md와 [현재 작업 기록](../../History/작업_기록_검증.md)을 실제로 읽는다. 실행 호출 전 기록 읽기 규칙을 계속 지킨다.
2. 작업 폴더는 `Action_RogueLike`, 브랜치는 `codex/map-room-variants`다. 다른 통합 폴더/브랜치로 이동하지 않는다.
3. 기준 원점 수정 후 에셋 저장은 성공했지만 **수정 후 PIE는 아직 실행하지 않았다.** 새 검증을 시작한다.
4. `Scripts/MapDelivery/test_room_runtime_pie.py`를 UnrealEditor의 ExecutePythonScript로 실행한다. 먼저 네 소환점의 실제 좌표/높이가 모두 설정대로인지 `GetMarker`로 확인한다.
5. 전투 전체·재방문·NPC F 상호작용·층 이동을 통과시킨 뒤 아래 미완료 계약과 설계 검증표를 점검한다.
6. 실제 구현/검증에 맞는 한국어 HTML 제작 가이드를 작성한다. 사용자는 다른 개발자가 가이드를 보고 DA/BP 콘텐츠를 만들 수 있기를 원한다. 아직 HTML 파일은 만들지 않았다.

## 이번 중단의 의미

- 사용자 요청: 지금까지 진행 중인 내용을 저장·정리하고 잠시 작업을 멈춰 다음에 이어갈 수 있게 할 것.
- 새 기능 개발이나 추가 PIE/빌드를 계속하지 않는다. 진행하던 에셋 저장의 종료만 확인했다.
- `VERSION`은 0.4.0 그대로다. 이번 결과를 완성/정식 배포로 표현하지 않는다.
- Foundation·캐릭터 소스는 변경하지 않았고 main/update 반영·푸시는 하지 않는다.
- 작업 브랜치에 중간 저장 커밋을 남긴다. 완료 커밋과 구분한다.

## 완료한 파일 작성·연결

### 맵 전용 네이티브 코드

위치는 `Source/Action_RogueLike/Public/Map` / `Private/Map`이다. 기존 MapFacility 파일을 수정한 것이 아니라 `ARMap…` 파일을 추가했다.

| 대상 | 현재 작성된 내용 |
| --- | --- |
| ARMapTypes / Definition | 한국어 편집 항목, 층/방/패턴 DA, 그룹/필수 배정, 웨이브/규칙/공유 제한/보상 설정과 검사 |
| ARMapLayoutGenerator / GenerationTask | UObject 없는 계산 입력, SplitMix64, 필수 트리·외길 보호·추가 연결·BFS·배정·한도·취소, 비동기 계산 |
| ARMapRuntimeComponent | 기존 매니저에 붙이는 진행 원본, 층/방 기록, 비동기 전환, 입력 보호, 이벤트, 안전 복귀/오류 재시도, 보상 지급 중복 방지 |
| ARMapRoomHostComponent | 기존 타일/문/배치 함수 연결, 배치 BP 생성, 환경/NPC/보상 등록, 보존/복원, 전투/퇴장 정리 |
| ARMapEncounterComponent | 웨이브 시작/완료, 수량 대기, 외부 소환 결정·예약·등록·취소, 공유 제한, 사망/삭제 추적, 문 잠금 |
| ARMapActorContract / StateSnapshot | 상태/활성/정리/보상 인터페이스, 소환점/배치/원래 문맥 컴포넌트, 값 복사와 월드 객체 참조 검사 |
| ARMapPersistentActor | 단순 환경/보상용 선택적 상태 보존 기반. 개별 효과/아트는 자식 BP 책임 |
| ARMapLayoutActor | **고정 LayoutOrigin**을 갖는 배치 BP 기반. 첫 소환점이 액터 원점이 되는 문제를 막는다 |
| ARMapTravelNPC | 기존 시설 NPC 아트/F 상호작용을 재사용하는 임시 중간방/다음 층 이동 NPC |
| ARMapBlueprintLibrary / LegacyBridge | 원래 문맥 조회와 기존 BP 함수 호환 연결. 기존 BP 전용 enum/타일 구현을 공통 시스템으로 옮기지 않음 |

에디터 도구: `Source/Action_RogueLikeEditor/*/ARMapAuthoringLibrary.*`.

### 저장된 에셋: 총18개 = 신규16개 + 기존2개

- 신규 `/Game/Game/Maps/Data/Rooms/DA_Room_{Normal,Start,Treasure,Shop,Boss,Trap,Object,Evolution,Shrine}_01` — 기존9종.
- 신규 `DA_Room_Checkpoint_01` — 임시 중간 점검방.
- 신규 `/Game/Game/Maps/Data/Floors/DA_Floor_Example_01`.
- 신규 `/Game/Game/Maps/Layouts/BP_Layout_{Common,Boss,Checkpoint}`.
- 신규 `/Game/Game/Maps/System/BP_Travel_{Checkpoint,NextFloor}`.
- 기존 `/Game/Map/BP_RoomManager`, `/Game/Map/BP_RoomBase_XY`에 컴포넌트와 호환 분기 연결.
- 레벨 파일은 저장/이동하지 않았다. 실제 실행 대상은 `/Game/LevelTestXY`다.

예제 층은 기존15방 분포를 유지한다. 함정/오브젝트 후보 그룹은 가중치0이다. 일반방은 기존 Test_1 적3개/동시2개, 보스는2개 후 다음 웨이브1개로 연결한 검증용 시작점이며 최종 콘텐츠 밸런스가 아니다. 클리어 보상 확률은 기본0이고 보상 세부 내용은 새로 정하지 않았다.

예제 NextFloor는 자기 DA를 참조하여 같은 설정으로 다음 층을 검증할 수 있다. 실제 층 콘텐츠 제작 때 원하는 다음 DA로 바꾼다. 다음 DA 없음은 실패이며 엔딩이 아니다.

## 기존 BP 로직 보존 방식

기존 그래프 노드를 삭제하는 도구 작성은 자동 승인 검토에서 거절됐다. 그 방식은 적용하지 않았다.

대신 `AddMapFunctionAdapter`가 `ARMapRuntimeAdapterV1` 분기를 추가한다. True는 새 관리 경로, False는 원래 첫 실행 노드와 기존 그래프 전체다. 원래 노드와 내부 연결은 보존한다. 실제 저장 전후 노드 이름 포함 관계를 검사했다. 임의로 기존 노드를 삭제하는 변경을 다시 시도하지 않는다.

StartStage/RequestMove/LoadRoom/문 표시/거리·차수 조회/층 출구는 새 관리 경로를 사용한다. 이전 수동 전투/디버그 클리어 함수는 새 관리 상태를 위조하지 못하도록 True 경로에서 종료한다. 예전 DebugEnemy는 새 전투의 정식 등록 예제가 아니다.

## 실제 검증 상태

| 검사 | 결과와 한계 |
| --- | --- |
| 사전 백업 | Source·Config·Content·맵 문서/도구 등5,931파일, 137,058,140바이트 복사 후 전 파일 SHA256 일치. ArtSource 제외 |
| Editor 빌드 | 최신 LayoutOrigin 클래스/에디터 연결 도구까지 통과. 이후 변경은 제작 스크립트의 부모 클래스 조회 방식 수정뿐 |
| 생성기 자동 검사 | 초기 생성기 버전에서 `AR.Map.Generation`3종 통과. 100시드 거리/외길·재현·사이클, 최소/최대·실패·취소, 난수·상대 가중치. 이후 큰 필수 수량의 예산/정수 보완은 재검사 필요 |
| 첫 실제 PIE | 11개 검사 통과: 초기15방 생성, 기존 플레이어/현재 방 연결, 실제 간선 이동, 중복 요청 Busy, 방 ID 갱신/오래된 문맥 거절 |
| 확장 PIE | 예외 복귀, 첫 적 구성/논리 ID 유지, 동시2·대기1, 정상 문 이탈 차단, 5초 이상 대기 확인. 이어지는 대기 재개 검사에서 실패 |
| 실패 원인과 수정 | 첫 소환점이 배치 액터의 루트가 되어 실제 높이가0이었음. `ARMapLayoutActor.LayoutOrigin` 추가 및 배치 BP3개 재연결. 최신 제작 명령은 종료0 / `MAP_RUNTIME_ASSETS_OK 18`. **수정 후 실제 PIE 미실행** |
| 전체 검증표48개 | 설계의 목표 목록이며 전체 통과한 것이 아님 |
| 게임 대상 빌드/패키징 | 미실행 |
| HTML 제작 가이드 | 미작성 |

소환 실패 진단용 Display 로그2곳이 EncounterComponent에 임시로 남아 있다. 원점 수정 검증 후 필요한 Warning/실패 결과만 남기도록 정리한다.

HP0 후 적 자체 OnDamageApplied에서 먼저 제거될 수 있음을 확인해 사망 집계는 IsDead뿐 아니라 현재HP0도 본다. 실제 최초 소환 실패의 주원인은 위 원점 문제였다. 일반 삭제 대체 생성/중복 사망/사망 발동 예약도 별도로 검증해야 한다.

## 다음 구현·검증 작업 목록

1. 원점 수정 후 실제 소환점4개 좌표/높이와 대기 적 재개 확인. 현재 확장 PIE의 실패 지점부터 진행.
2. 같은 PIE 스크립트의 남은 구간: 전투 종료/시체 정리, 클리어방 재방문, 다중 문 잠금/소유자, Pause/취소, 보스 웨이브 사이 공백, F로 중간방→다음 층, 플레이어 객체 유지.
3. 외부 소환 계약 전용 검사: 규칙 충돌/거절 시 생성 금지, 예약 후 지연·완료·취소·만료, 동시/누적/공유 범위, 사망 발동 cap1, 소환자 사망 정책, 건강한 적의 비정상 삭제 대체 생성, 중복 등록/오래된 문맥.
4. 상태/보상 검사: 상시 환경이 전투 정리에서 유지, 퇴장 정리, 소비/파괴 상태가 여러 재방문에도 유지, 상태 입력/출력 복사·강제GC·금지 참조 거절, 미획득 보상/상자 보존·중복 지급 거절.
5. 설계와 공개 API를 대조해 누락을 마저 구현. 특히 **소환 규칙의 DeathRewardMode(적 기본값/별도/없음)와 별도 처치 보상 연결은 아직 빠져 있다.** 현재 TryBeginRewardDelivery/ReportRewardOutcome은 지급 중복 방지 계약만 제공한다. 기존 적이 직접 지급하는 보상은 이 계약을 사용해야 한다.
6. 위치 안전 옵션을 최종 대조: 적 Nav 지연/보정은 작성했으나 미검증, ClearReward의 Safety 옵션 전체 반영과 경로/추가 여유 공간 검사는 재점검 필요. 물리 전환은 진입 캡슐 충돌 검사까지 작성했으나 실패 주입/복원 검증 필요.
7. 기존 방 액터가 준비 중 예상치 못하게 제거되는 경우의 복구, 월드 종료·콜백 재진입, 입력 보호 반환/카메라·이동 복원 계약을 설계와 대조한다.
8. 최신 생성기 자동 검사, 9종·4방향/기존 시설 UI/기존 플레이어·무기 회귀, 비에디터 Development 빌드. 완료/미검증을 구분해 기록.
9. 한국어 HTML 가이드1개 작성: 빠른 시작, 기존 에셋 위치, 새 방 변형/층 DA 제작, 가중치·거리·외길·최소/최대, 고정 원점 아래 소환점/환경/NPC, 웨이브·추가 소환 노드 연결, 문 잠금·이벤트, 보상/상태 보존, 중간방/다음 층, 오류/검증법. 존재하지 않는 노드나 계획만 있는 기능을 제공 중이라고 쓰지 않는다.
10. 실제 구현 상태에 맞춰 설계 인덱스/변경 기록/가이드를 최신화하고 완료 커밋은 검증 후 별도로 남긴다. 푸시/버전 변경은 별도 지시 없으면 하지 않는다.

## 재실행 자료

추적 도구:

- `Scripts/MapDelivery/audit_room_runtime.py`: 기존5개 BP 읽기 전용 조사.
- `Scripts/MapDelivery/create_room_runtime.py`: 에셋 제작/보존 분기 연결. **예제 DA 값을 다시 설정하므로 사용자가 에셋을 편집했다면 먼저 차이 확인. 무조건 재실행하지 않는다.**
- `Scripts/MapDelivery/test_room_runtime_pie.py`: 실제 PIE, 저장하지 않음.
- `Source/Action_RogueLike/Private/Map/Tests/ARMapGenerationTests.cpp`: 생성기 자동 검사.

로컬 증거(IGNORED Saved 아래):

- `Saved/MapImplementation_20261027/legacy_audit.json`, `properties_api.json`.
- `asset_creation.json`, `create-assets.log` — 최신 고정 원점 에셋 저장 성공.
- `runtime_pie.json`, `runtime-pie.log` — **고정 원점 수정 전 실패 결과**, 성공본으로 오인 금지.
- `Automation/index.json`, `generation-tests.log` — 생성기 초기3종 결과.
- `backup_info.json` — 아래 백업 영수증.

UE 경로: `C:/Program Files/Epic Games/UE_5.8/Engine/Binaries/Win64/UnrealEditor.exe` / `UnrealEditor-Cmd.exe`.

Editor 빌드: `Engine/Build/BatchFiles/Build.bat Action_RogueLikeEditor Win64 Development <프로젝트.uproject> -WaitMutex -NoHotReloadFromIDE`.

PIE 실행은 기존 도구처럼 `/Engine/Maps/Entry -ExecutePythonScript=<test_room_runtime_pie.py> -unattended -nop4 -nosound -nosplash -NullRHI`로 하고 별도 로그를 남긴다. Windows에서는 숨김 창으로 실행한다. 엔진/빌드 실행과 Git LFS는 제한된 실행에서 실패하면 필요한 권한으로 실행한다.

## 구현 전 백업

`C:/Users/ghksd/Desktop/game_dev/_Backups/MapSystem_Implementation_20261027_0412e7d0`

기준 커밋: `8a8d3012f35c3374af2c49ad83da82eb827ba23a`. 복사 목록과 SHA256은 백업의 manifest.json에 있다. 사용자 작업이나 새 에셋을 무조건 통째로 덮어쓰지 않고 필요한 파일만 비교해 복원한다.
