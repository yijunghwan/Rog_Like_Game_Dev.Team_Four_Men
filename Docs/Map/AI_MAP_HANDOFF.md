# RogueLike 맵 시스템 AI 인수인계

> 2026-10-23 후속: 타일 한 칸을1m×1m(32px/m)로 보정했다. [최신 배율·진입점·문/충돌·내비게이션·검증](MAP_TILE100_KO.md)이 아래 원래32cm 치수보다 우선한다. 방 생성·전투/층 연결 계약은 유지한다.

> 2026-10-13 후속: 현재 팀 프로젝트의 저장 맵은 기존 `BP_test_Player` / `ARPlayerCharacter`에 연결했다. [팀 플레이어 연결 기록](TEAM_PLAYER_INTEGRATION_KO.md)을 먼저 확인한다. 해당 문서의 변경된 PlayerRef·문·스폰 계약이 아래 원본 테스트 Pawn 설명보다 우선한다. 실제 팀 적·층 진행은 미연결이며 기존 캐릭터·공통 C++를 교체하지 않았다.

기준일: 2026-10-10 (Asia/Seoul)

## 1. 용도와 근거

랜덤 방 배치·랜덤 타일 배치 구현 이후 추가된 작업을 포함하는 최신 인수인계이다. 팀원용 설명은 [TEAM_MAP_GUIDE.html](TEAM_MAP_GUIDE.html)을 참고한다.

근거는 사용자가 제공한 Blueprint 복사 텍스트·스크린샷, 플레이 테스트 보고, 이전 CURRENT_WORK_SUMMARY.md이다. 에셋 존재는 확인했지만 .uasset 그래프를 도구로 수정하거나 모든 저장 상태를 직접 검증하지 않았다. 아래 계약은 대화에서 작성·검토한 구조다. 전달 전 에디터에서 컴파일·저장한다.

우선순위: 이 문서 > CURRENT_WORK_SUMMARY.md의 이전 기록. 이전 문서의 “보스 출구 미구현”, “방 크기 미확인”, “문 고정 좌표”를 현재 상태로 해석하지 않는다.

사용자는 Blueprint를 직접 작성한다. 후속 지원은 노드 이름, 핀, Target, 흰 실행선 순서로 설명한다. 그래프 검증은 함수 복사 텍스트/화면으로 한다. 요청 없이 C++로 교체하지 않는다.

## 2. 검증 수준

| 항목 | 확인 수준 |
|---|---|
| 랜덤 방 배치·타입 지정, XY 이동·벽 충돌 | 이전 기록 및 사용자 플레이 확인 |
| Treasure/Shop 11×11, 기본 15×15, Boss 25×25 | 사용자 플레이 확인 |
| 보스 반대편 출구의 초기 감지·요청 전달 | 초기 버전 사용자 테스트 확인 |
| 적 목록, 일반 문 잠금·해제, 재방문 기록 | 임시 Actor 테스트에 대한 사용자 긍정 보고 |
| 일반 문 8프레임 애니메이션 | 최신 노드 연결 검토 완료; 변경 후 플레이 결과 미보고 |
| 보스 처치 AND 전투 클리어, 3타일 출구 애니메이션 | 최신 연결 검토 완료; 최종 플레이 결과 미보고 |
| NavMesh 전체 표시·방 교체 후 생성 | 사용자 확인; 팀원 적 AI 이동은 미검증 |
| 실제 적 생성·사망 시스템, 실제 스테이지 진행 | 팀원 연결 대상, 미완료 |

최종 출구 검토에서 UnlockStageExit 뒤의 즉시 Trigger 활성화 제거, Timeline.Finished 연결, 완료 Frame=7, Blocker 해제 후 Trigger QueryOnly를 확인했다.

## 3. 프로젝트와 에셋

- 프로젝트: C:\UnrealEngine\RogueLike\RogueLike.uproject
- 대화 기준 엔진: UE 5.8.2, EngineAssociation 5.8
- 테스트 레벨: /Game/LevelTestXY (Content/LevelTestXY.umap), 이전 레벨 /Game/LevelTest
- 관리자: /Game/Map/BP_RoomManager
- 현재 방: /Game/Map/BP_RoomBase_XY (BP_RoomBase 자식)
- 부모 방: /Game/Map/BP_RoomBase
- 테스트 플레이어: /Game/Map/BP_TestPlayer_Child_XY (BP_TestPlayer 자식)
- 문 부모: /Game/Map/Door/BP_Door, 방향별 자식 Up/Down/Left/Right
- Enum: /Game/Map/E_Direction, /Game/Map/E_RoomType
- 임시 적: /Game/Map/BP_DebugEnemy (실제 AI가 아님)
- 문 이미지: Content/PixelArt/Tiles/Doors/dungeon_door_closedref_wallblend_v20_split_open_8frames_all_directions_32px.png
- 대응 TileSet: 같은 이름의 _TileSet.uasset

RoomManager.RoomClass는 BP_RoomBase_XY를 사용한다. 상속 덕분에 기존 BP_RoomBase 참조와 부모 호출을 유지한다. 단순 복제본을 자식 대신 사용하지 않는다.

## 4. 좌표와 방 수명

| 방향 | 논리 Int Point 방 좌표 변화 | XY 월드 이동 |
|---|---|---|
| Up | (0,+1) | -Y |
| Down | (0,-1) | +Y |
| Left | (-1,0) | -X |
| Right | (+1,0) | +X |

TileMap Roll=-90. X-Z 구성을 옮길 때 (X,Y,Z) -> (X,-Z,Y). 논리 좌표 부호를 월드 부호와 같게 바꾸지 않는다.

RoomCoords/RoomTypes는 같은 인덱스로 대응한다. 인덱스는 생성 순서이며 좌표나 최단 거리가 아니다. Start=(0,0).

모든 방 Actor를 동시에 배치하지 않는다. LoadRoom이 이전 CurrentRoom을 Destroy하고 현재 방 하나를 원점에 생성한다. 적은 등록 당시 방 참조를 보관해 그 방에 사망 알림을 보낸다. 방 삭제 때 적도 별도로 정리해야 한다. 자동 적 정리·스폰은 아직 구현된 계약이 아니다.

클리어 기록은 RoomManager에 있어 방 재생성에도 유지된다. StartStage의 생성 성공 경로에서 초기화된다. 맵 전환·저장 파일·앱 재실행을 넘는 영구 저장은 없다.

## 5. 랜덤 배치와 스테이지 시작

- 기본 테스트 TotalRoomCount=15, TreasureCount=2.
- 성공한 배치: Start 1, Boss 1, Shop 1, Treasure 요청 수, 나머지 Normal.
- Boss/Shop/Treasure는 전체 배치에서 이웃이 정확히 하나인 막다른 방.
- Boss는 BFS 최단 이동 거리 >= MinBossDistance(기본 2)를 만족하는 후보에서 무작위 선택한다.
- 기존 내부 함수: GenerateRandomRoomLayout, CalculateRoomDistances, CountConnectedRooms, CanUseLayout, AssignRoomTypes, AssignOneSpecialRoom.

### BP_RoomManager 연결점

| 함수/이벤트 | 입력 | 반환/역할 |
|---|---|---|
| BuildStageLayout | TotalRoomCount:int, TreasureCount:int | Success:bool. 배열만 구성, 방 로딩 없음 |
| StartStage | TotalRoomCount:int, TreasureCount:int | Success:bool. 배치 생성 후 Start 방 로딩 |
| NotifyBossDefeated | BossRoomCoord:Int Point | Accepted:bool. 현재 Boss 처치 기록 후 출구 조건 재검사 |
| RequestStageExit | BossRoomCoord:Int Point | Accepted:bool. 유효한 출구 요청 발행 |
| ReleaseStageExitRequest | 없음 | Pending=false; 취소·실패 시 재요청 허용 |
| OnStageExitRequested | BossRoomCoord:Int Point | StageController가 바인딩할 이벤트 디스패처 |

BuildStageLayout은 TreasureCount>=0 AND TotalRoomCount>=TreasureCount+3를 검사한다. 최대 50회 생성·적합성 검사 후 성공 시 타입 지정. Success는 Succeeded 변수이며 생성 성공을 항상 보장하지 않는다.

~~~text
StartStage:
방 변경 중 또는 PlayerRef 무효 -> Success=false
RoomCoords/RoomTypes/RoomCount/TreasureRoomCount 백업
방 변경 플래그=true -> BuildStageLayout
성공:
  Clear ClearedBossRoomCoords
  Clear ClearedEncounterRoomCoords
  StageExitRequestPending=false
  LoadRoom((0,0), EnterFrom=None)
  방 변경 플래그=false -> Success=true
실패:
  백업한 배열·설정 복원
  ReleaseStageExitRequest
  방 변경 플래그=false -> Success=false
~~~

Success=true는 배치 생성과 LoadRoom 호출 완료라는 현재 계약이다. Spawn/SetActorLocation 실패·AI 준비 완료까지 검증하는 값은 아니다. 초기 거절 경로는 Pending을 자동 해제하지 않으므로 호출자는 Success=false이면 ReleaseStageExitRequest를 호출한다.

기존 플래그 실제 MemberName은 blsChangingRoom이다. 비슷한 이름의 새 변수를 만들지 않는다.

기본 BeginPlay는 Player Pawn -> Cast BP_TestPlayer -> PlayerRef 설정 후 StartStage(15,2)를 호출한다. StageController가 첫 스테이지를 시작하면 기존 자동 시작 호출을 교체해 중복을 피한다. PlayerRef 초기화는 유지한다. 팀원 플레이어가 BP_TestPlayer 자식이 아니면 Cast·PlayerRef 타입·출구 비교를 함께 조정한다.

실제 StageController, 스테이지 번호, 최종 스테이지 완료 처리는 팀원 담당이다.

## 6. 방 크기와 로딩

| 타입 | 전체 타일 수 | 월드 크기 | TileMap 상대 위치 | NavFloor 스케일 |
|---|---|---|---|---|
| Treasure / Shop | 11×11 | 352×352 | (-160,-160,0) | (3.52,3.52,0.1) |
| Start / Normal 등 | 15×15 | 480×480 | (-224,-224,0) | (4.8,4.8,0.1) |
| Boss | 25×25 | 800×800 | (-384,-384,0) | (8,8,0.1) |

타일 크기 32, 외곽 벽 포함. ConfigureRoomSize가 상속 변수 Map Width/Height, ResizeMap, TileMap 중심, NavFloor 스케일을 변경한다.

~~~text
XY GenerateRoomTiles:
CurrentRoomType=입력 Room Type
-> ConfigureRoomSize -> Parent GenerateRoomTiles -> ConfigureRoomEntrances

LoadRoom:
기존 방 제거 -> RoomClass Spawn -> CurrentRoom/CurrentRoomCoord 설정
-> RoomTypes 조회 -> GenerateRoomTiles -> ConfigureRoomDoors
-> PlayerRef/CurrentRoom 검사 -> 플레이어 위치 이동
-> ConfigureCurrentRoomStageExit -> 방 변경 플래그=false
~~~

부모 반복은 Width-1/Height-1까지다. GetTileIndexByPosition도 동적 크기로 외곽을 판별한다. 매 타일 RebuildCollision을 제거하고 바깥 반복 Completed 뒤 한 번 실행하도록 안내·검토했다.

HalfWidth=(MapWidth-1)*16, HalfHeight=(MapHeight-1)*16.
문 Actor 거리 Half+8, Spawn 거리 Half-32. Up=-Y, Down=+Y, Left=-X, Right=+X.
DoorBlocker는 벽 중앙 ±Half, 일반 문 Extent=(16,16,32).

| 방향 | 일반 문 타일 X | Y |
|---|---|---|
| Up | MapWidth/2 정수 | 0 |
| Down | MapWidth/2 정수 | MapHeight-1 |
| Left | 0 | MapHeight/2 정수 |
| Right | MapWidth-1 | MapHeight/2 정수 |

## 7. 적 생성과 전투 API

Target은 RoomManager가 아니라 생성된 BP_RoomBase_XY 인스턴스다. CurrentRoom은 부모 타입이므로 Cast To BP_RoomBase_XY를 사용한다.

| 함수 | 입력 | 반환/계약 |
|---|---|---|
| BeginEncounter | 없음 | Accepted:bool. 목록 초기화, 전투·생성 상태 true, 문 잠금 |
| RegisterEnemy | EnemyActor:Actor Object Reference | Accepted:bool. 유효한 적을 전투 중 AddUnique 등록 |
| EndEnemySpawn | 없음 | 생성 상태 false 후 종료 검사 |
| NotifyEnemyDefeated | EnemyActor:Actor Object Reference | Accepted:bool. 실제 RemoveItem 성공 후 종료 검사 |
| TryFinishEncounter | 없음 | 내부. 전투 중 AND 생성 완료 AND 적 0명일 때 종료 |

BeginEncounter는 StageExitManager 유효, CurrentRoomType!=Start, NOT EncounterActive, 클리어 좌표 미포함을 검사한다. Start 거절은 이 API를 사용하는 스폰 경로에 적용된다. 외부에서 직접 생성한 적을 자동 삭제하지 않는다.

RegisterEnemy는 전투 중 추가 소환도 등록 가능하다. 중복은 목록을 늘리지 않고 Accepted=true. NotifyEnemyDefeated의 중복·미등록 알림은 false. Accepted는 처리 성공이며 전투 종료 여부가 아니다.

~~~text
방 로딩 완료·플레이어 배치·방 변경 플래그=false
-> CurrentRoom을 XY로 Cast하고 참조 보관
-> BeginEncounter
-> Accepted=true인 경우만 생성
-> 각 Spawn.ReturnValue를 RegisterEnemy로 등록
-> 모든 초기 생성 완료 후 EndEnemySpawn (0명이어도 호출)

적 처치 확정:
보관한 방.NotifyEnemyDefeated(EnemyActor=해당 적)
-> 사망 연출 / Destroy Actor
~~~

Destroy 전에 알림을 권장한다. 사망·디스폰·강제 Destroy가 자동으로 목록을 정리하지 않으므로 실제 적 시스템에서 정리를 보장한다. 일반 디스폰을 보스 처치로 취급하지 않는다.

비동기 추가 소환 예약이 있다면 적 0명 검사 전에 생성 대기 상태를 포함하도록 확장해야 한다. 현재 EncounterActive=false 이후 등록은 거절된다. 초기 생성 완료를 너무 일찍 알리지 않는다.

~~~text
TryFinishEncounter:
조건 충족 -> EncounterActive=false
관리자 유효 -> RecordEncounterCleared(ClearedRoom=self)
-> SetCombatLocked(false)
관리자 무효 -> 기록 없이 SetCombatLocked(false)
~~~

RecordEncounterCleared는 입력 방 유효·CurrentRoom과 동일·방 변경 중 아님·Start 아님 검사 후 ClearedEncounterRoomCoords에 현재 좌표 AddUnique, 이후 TryUnlockCurrentBossStageExit.

0명으로 생성 완료한 방도 현재는 클리어 기록된다. Shop/Treasure는 고정 전투 제외가 아니다. 스폰 정책에서 선택하며 BeginEncounter가 명시적으로 제외하는 타입은 Start다.

자동 스폰·방 로딩 완료 디스패처는 아직 없다. LoadRoom 후 변경 플래그를 끈 시점에 팀원의 스폰 처리를 연결한다. OnRoomReady 같은 이벤트를 추가할 수 있지만 기존 구현이라고 설명하지 않는다.

## 8. 일반 문 애니메이션

ConnectedUp/Down/Left/Right는 이웃 존재 여부, CombatLocked는 전투 잠금이다. XY SetDoorEnabled는 bEnabled 원본을 Connected에 저장하고 부모에 bEnabled AND NOT CombatLocked를 전달한다.

초기 배치에는 부모 문 설정·ApplyDoorOpening을 사용한다. 애니메이션 중 방.SetDoorEnabled를 반복 호출하면 벽/열린 타일이 프레임을 덮어쓸 수 있다.

| 방향 | Tile Index 계산 | 닫힘 / 열림 |
|---|---|---|
| Up | Frame | 0 / 7 |
| Down | 16+Frame | 16 / 23 |
| Left | 24+Frame | 24 / 31 |
| Right | 8+Frame | 8 / 15 |

ApplyDoorAnimationFrame는 Clamp(0,7), Connected 방향만 SetTile, DoorTileSet 사용, 프레임마다 충돌 갱신 없음.
SetDoorPassageBlocked는 Connected AND Blocked에 따라 방향별 Blocker를 NoCollision/QueryAndPhysics.
SetDoorTravelEnabled는 ChildActor -> Cast BP_Door -> 문 Actor.SetDoorEnabled에 Enabled AND Connected AND NOT CombatLocked를 전달. 감지·숨김만 바꾸고 타일은 변경하지 않는다.

~~~text
SetCombatLocked(Locked):
Locked != CombatLocked이면 CombatLocked=Locked
-> StartDoorAnimation(Opening=NOT Locked)

StartDoorAnimation:
DoorAnimationOpening 저장 -> TravelEnabled(false) -> PassageBlocked(true)
최초 호출이면 DoorAnimationInitialized=true, Timeline 위치 0.56
Opening이면 Play, 아니면 Reverse

TL_DoorAnimation:
0.56초, Linear Float (0,0)/(0.56,7), Loop/AutoPlay=false
Update -> Round -> ApplyDoorAnimationFrame
Finished:
닫힘 -> Frame=0, 차단 유지
열림 AND NOT CombatLocked ->
  Frame=7 -> RebuildCollision -> PassageBlocked(false) -> TravelEnabled(true)
~~~

Play/Reverse는 현재 위치에서 방향만 변경한다. 중복 잠금 요청은 재시작하지 않는다.
Blocker: WorldStatic, Pawn/WorldDynamic Block, 그 외 Ignore, Overlap 생성 false, Navigation 영향 true. 플레이어·적이 WorldStatic을 Block해야 한다.

CloseDoorTile는 XY ApplyDoorOpening.Enabled=false에서 벽 복원용으로 남아 있다. 최종 SetCombatLocked 전투 경로에서는 호출하지 않으므로 닫힘 애니메이션을 벽으로 덮지 않는다.

## 9. 보스방 출구

보스와 잡몹을 같은 AliveEnemies에 등록한다. 적 목록 분리는 필요 없지만 보스 처치 사실은 별도 알림이다.

~~~text
보스 사망:
RoomManager.NotifyBossDefeated(생성 시 보관한 방 좌표)
-> 등록 당시 방.NotifyEnemyDefeated(보스 Actor)
-> 사망 연출/삭제
잡몹: 등록 당시 방.NotifyEnemyDefeated만 호출
~~~

NotifyBossDefeated는 방 변경 중 아님, 입력==현재 좌표, 인덱스 유효, 타입 Boss 검사 후 ClearedBossRoomCoords.AddUnique -> TryUnlockCurrentBossStageExit -> Accepted=true.

TryUnlockCurrentBossStageExit는 CurrentRoom 유효 -> Cast XY -> 실제 방 타입 Boss AND 두 기록 배열 모두 현재 좌표 Contains일 때만 UnlockStageExit.
일반 문은 생성 완료+적 0명, 출구는 추가로 보스 처치 기록 필요. 보스가 먼저 죽어도 잡몹이 남으면 열리지 않는다.

GetBossStageExitDirection은 이웃 수 1을 확인하고 논리 방향 Contains로 입구의 반대 방향을 반환한다. 실패 None/false. 마지막 Right.False 반환도 연결해야 한다.

ConfigureCurrentRoomStageExit:
CurrentRoom 유효 -> Cast XY -> StageExitManager=self 전달 (Boss 분기보다 앞)
-> Boss이면 방향 탐색 -> Found이면 ConfigureStageExit
-> TryUnlockCurrentBossStageExit. 일반 방에도 관리자 참조가 전달된다.

출구 타일은 벽 중앙 Center-1/Center/Center+1, 25×25에서는 11/12/13. 같은 문 프레임을 세 칸 반복하며 전용 96px 출구 그림은 아니다.

Trigger/Blocker는 DefaultSceneRoot 아래, 위치 ±Half. Up/Down: Trigger (48,12,32), Blocker (48,16,32). Left/Right: Trigger (12,48,32), Blocker (16,48,32).
Blocker는 일반 문과 동일 물리 설정. Trigger는 Pawn/WorldDynamic Overlap, 나머지 Ignore, Navigation 영향 false.

~~~text
ConfigureStageExit:
방향 저장, Unlocked=false, Opening=false, Trigger NoCollision
-> Trigger/Blocker 배치 -> InitializeStageExitClosed
InitializeStageExitClosed:
방향!=None -> Frame=0 -> RebuildCollision -> Blocker QueryAndPhysics
UnlockStageExit:
방향!=None AND NOT Unlocked AND NOT Opening
-> StartStageExitOpening만 호출 (즉시 감지 활성화 금지)
StartStageExitOpening:
Opening=true -> Trigger NoCollision -> Blocker QueryAndPhysics
-> Frame=0 -> TL_StageExitAnimation.PlayFromStart
TL_StageExitAnimation:
0.56초, Linear (0,0)/(0.56,7), Loop/AutoPlay=false
Update -> Round -> ApplyStageExitAnimationFrame(방향,Frame)
Finished -> Opening 검사 ->
  Frame=7 -> RebuildCollision -> Opening=false -> Unlocked=true
  -> Blocker NoCollision -> Trigger QueryOnly (마지막)
~~~

ApplyStageExitAnimationFrame는 Clamp(0,7), 방향 Switch, 0..2 반복이다. 미연결 RebuildCollision은 실행되지 않으며 삭제 가능하다.
현재 클리어 Boss 재방문도 닫힌 출구 초기화 후 열림 애니메이션을 다시 재생한다.

Trigger.BeginOverlap:
관리자 유효 AND StageExitUnlocked AND OtherActor==관리자.PlayerRef
-> RequestStageExit(방.RoomCoord). 일반 RequestMove는 호출하지 않는다.

RequestStageExit는 입력==현재 좌표, 보스 처치 기록, NOT Pending, NOT 방 변경, 유효 인덱스, Boss 타입 검사 후 Pending=true -> 디스패처 -> Accepted=true.
전투 클리어·애니메이션 완료는 정상 Trigger 경로에서 보장한다. 외부 직접 호출은 이 두 조건을 함수 자체가 모두 재검사하는 것이 아니므로 Trigger 경로를 사용한다.

## 10. 팀원 StageController 연결

실제 RoomManager 참조를 보관하고 OnStageExitRequested에 한 번 Bind Event한다. 중복 바인딩하지 않는다.

~~~text
수신 이벤트(BossRoomCoord):
다음 스테이지 데이터 -> StartStage(다음 방 수, 다음 Treasure 수)
Success=true: 스테이지 번호 확정, 새 방 스폰 연결
Success=false: 번호 유지, ReleaseStageExitRequest
취소/미처리: ReleaseStageExitRequest
최종 스테이지: 팀원의 게임 완료 흐름
~~~

디스패처는 성공을 반환하지 않는다. RequestStageExit.Accepted는 요청 발행이며 전환 성공이 아니다. 수신자가 없어도 현재 함수는 Pending=true와 Accepted=true가 될 수 있다.

Release는 Pending만 풀고 방·기록·플레이어 위치는 변경하지 않는다. 재감지는 Trigger를 나갔다 재진입할 때 발생한다. 실패 후 위치 복구, 전환 중 이동 제한은 팀원 컨트롤러에서 정한다.

## 11. 테스트 코드와 전달 정리

- RoomManager Auto Receive Input=Player0는 키 테스트용.
- J: BeginEncounter 성공 시 DebugEnemy A/B 생성·등록 후 EndEnemySpawn.
- U/O: DebugEncounterRoom에 A/B NotifyEnemyDefeated 후 Destroy.
- K: NotifyBossDefeated(CurrentRoomCoord). 적 목록 제거와 별개.
- DebugStageExitRequested: Print String 후 ReleaseStageExitRequest 하는 테스트 수신 이벤트.

실제 컨트롤러 바인딩 시 DebugStageExitRequested 바인딩을 제거한다. 함께 두면 Pending이 즉시 풀려 중복 방지가 무력화될 수 있다. 실제 스폰을 연결하면 J/U/O/K와 DebugEnemy 생성 경로를 제거/비활성화한다. 테스트 에셋 보존은 가능하나 실제 플레이에 연결하지 않는다.

## 12. Navigation과 카메라

Recast Runtime Generation=Dynamic. Fixed Tile Pool Size=true, Tile Pool Size=64로 타일 풀 부족을 해결했다. 이전 로그는 "3 tile limit reached". 실제 AI MoveTo·회피·문 잠금 경로 갱신은 팀원 적으로 검증한다.

NavFloor Cube 위치 (0,0,-21), 높이 스케일 0.1, 상면 Z=-16, HiddenInGame=true, BlockAll, Navigation 영향 true. TileMap 영향 true.
Boss 범위용 Bounds Brush X/Y=1000을 안내했으나 실제 최종값 확인 필요. AgentRadius=35/AgentHeight=144는 실제 적에 맞춘 값이 아니다. 잔여 "NAVMESH NEEDS TO BE REBUILT" 해결은 확정되지 않았다.

XY 카메라 안내: 위치 (0,0,800), Rotation (0,-90,-90), Orthographic. Boss 전체 표시용 OrthoWidth=1600은 예시이며 최종 적용값 미확인.

## 13. 남은 검증과 구현 경계

- 최신 일반 문·보스 출구 애니메이션의 실제 그림·충돌·감지 타이밍.
- 복사 실수 수정: 방향별 Connected 변수, TravelEnabled.Down=ConnectedDown.
- ConfigureStageExit 뒤쪽 Target은 StageExitBlocker, Left/Right Extent=(16,48,32).
- DoorTileSet 충돌 및 두 Timeline 충돌 갱신 동시 실행 시 실제 통행.
- 감지 활성화 순간 이미 플레이어가 겹쳐 있어도 요청이 한 번만 발생하는지.
- 실제 컨트롤러의 생성 실패·취소·최종 스테이지.
- 적·추가 소환 등록, 강제 삭제 목록 정리, 방 교체 시 적 정리.
- StartStage의 로딩 실패 반환·완전 롤백은 미구현. 배치 생성 실패만 복원 계약에 포함.
- 네트워크 복제, 세이브, 웨이브 예약 관리, 실제 적 AI, 방 로딩 완료 이벤트는 구현된 것으로 설명하지 않는다.

최종 Boss 테스트:
J -> K -> U (잠금 유지) -> O (일반 문/출구 열림)
-> 완료 전 통행·요청 없음 -> 완료 후 요청 있음.
반대 순서: J -> U -> O (일반 문만 열림) -> K (출구 열림).

## 14. 다음 AI에게 전달할 요청

AI_MAP_HANDOFF.md를 먼저 읽고 이어서 도와줘. 랜덤 배치 이후 XY 전환, 타입별 방 크기, 적 목록 전투 잠금, 재방문 기록, 일반 문/보스 출구 8프레임 애니메이션까지 작성하고 최신 연결을 검토받았어. 실제 적과 StageController는 팀원이 연결할 부분이야. 기존 Blueprint 구조를 유지하고 노드 텍스트를 확인하면서 감지 완료 시점, 보스·잡몹 조건, 실패 복구와 참조 수명을 검증해줘.
