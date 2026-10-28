# 현재 팀 플레이어로 맵 실행

2026-10-25 현재 통합본 후속: 시작 맵을 `Test_Level2`로 지정하고 프로젝트 기본 및 `LevelTestXY`/기존 `Test_Level`/`L_ExcaliburTrial`의 GameMode를 테스트2의 기존 `/Game/Game/Tests/Blueprints/BP_TestPlayer`로 맞췄다. 이 게임모드는 이미 `/Game/Game/Objects/Characters/Player/BP_Player_Pixel`을 생성한다. 별도 게임모드를 만들거나 기존 게임모드/플레이어 에셋을 수정하지 않았다. 테스트2와 던전의 실제 자동 생성·빙의·이동·달리기/구르기25검사를 확인했다. 아래 예전 `BP_TestGameMode`/`BP_test_Player` 안내는 과거 연결 기록이다. 근거는 `Saved/PlayerDefaults_20261025`.

연결·검증 기준: 2026-10-13. 공유 작업 브랜치: `feature/map-integration`. 2026-10-14 사용자 요청으로 현재 맵 연결 작업을 개발 중 저장본으로 공유한다. 버전 파일은 기존 `0.3.1`을 유지하며 정식 릴리스·main/update 반영·도트 배율 통일을 의미하지 않는다.

## 실행

후속 방향 수정: 저장된 `LevelTestXY`의 PlayerStart 회전을 Yaw180에서0으로 정렬했다. 위치와 기존 캐릭터·IMC는 유지한다. 기존 맵을 열어 둔 에디터는 저장된 맵을 다시 로드하고 Play한다. 재검사71/71 및 방 전환9회 통과; 카메라 화면 위/오른쪽과 이동 월드 +X/+Y 정렬을 확인했다. 아래69개 검사는 최초 연결 시점의 기록이다. 맵/검 도트 배율은 아직 통일하지 않았다.

Unreal에서 `/Game/LevelTestXY`를 열고 **Play**를 누른다. Simulate가 아니라 Play를 사용한다. 시작 방과 현재 팀 플레이어가 자동 생성된다. 프로젝트 기본 시작 맵은 변경하지 않았다.

- 레벨 GameMode: `/Game/Game/Tests/Blueprints/BP_TestGameMode`
- 생성 플레이어: `/Game/Game/Tests/Player/BP_test_Player`
- 컨트롤러와 입력: 기존 `BP_PlayerController` / `IMC_Player` 재사용
- 방 관리자: `BP_RoomManager`, `RoomClass=BP_RoomBase_XY`

기존 맵 전용 테스트 Pawn의 **레벨 인스턴스만 제거**했다. `BP_TestPlayer`와 자식 Blueprint 에셋은 남겨 두었다. 같은 Pawn을 방마다 옮기므로 방 이동이 플레이어 재생성이나 체력 초기화를 의미하지 않는다.

## 맵 쪽 변경

`BP_RoomManager.PlayerRef`와 시작/문 감지는 `ARPlayerCharacter`를 사용한다. `BP_RoomBase_XY`의 PlayerRef 조회도 새 타입에 맞췄다. 원래 방 생성·좌표·타입·문 잠금 흐름은 유지한다.

`PlaceTeamPlayerInRoom(EnterFrom)`은 실제 바닥과 캡슐을 읽어 높이와 진입 위치를 보정한다.

- 높이: `NavFloor` 월드 Bounds 상단 + 캡슐 Half Height + 2uu. 현재 캡슐 Half Height=96, 바닥 상단=-16이므로 중심 Z=82.
- 이동 평면 원점을 같은 높이로 설정하고 기존 카메라를 Snap한다. 평면 때문에 낙하 상태가 끝나지 않는 경우에는 배치 직후 Falling만 Walking으로 바꾼다. None 등 다른 이동 모드는 강제로 해제하지 않는다.
- 진입 좌표는 각 축 `±max(HalfSize − CapsuleRadius − 50, 0)` 안쪽으로 제한한다. 현재 반경34 / 일반 방 HalfSize224일 때 진입 한계140.
- 문 Actor는 감지 전용이다. XY 방의 네 문 감지 위치를 `HalfSize+8`에서 `HalfSize−24`로 32uu 안쪽 이동했다. 타일 외형·벽 충돌·문 잠금 Blocker는 변경하지 않았다. 현재 큰 캡슐이 벽 모서리에 막히기 전에 문 감지가 가능하며, 새 방의 진입 지점은 감지 영역 밖이다.
- 문 Overlap의 이동 요청은 `Delay(0)`로 다음 프레임에 처리하고, 그때 `BoxCollision.IsOverlappingActor`를 다시 확인한다. 문 잠금 해제 처리 도중 방이 파괴되는 재진입 오류와 이미 떠난 플레이어의 요청을 방지한다.

기존 플레이어·Controller·IMC·GameMode 원본, 공통 C++, Config, 기존 테스트 맵과 엑스칼리버는 수정하지 않았다.

## 검증

실제 Play-In-Editor에서 현재 GameMode로 생성·소유시킨 플레이어를 검사했다. `NullRHI` 환경의 기능 검사이며 최종 화면 렌더·실제 키보드 입력 검사는 아니다. 이동은 `AddMovementInput`, 구르기는 기존 `TryStartRoll`로 검사하고 입력 에셋 참조가 유지됨을 별도로 확인했다.

검증 PC에는 작업 이전부터 수정돼 있던 팀 플레이어·적·별도 테스트 맵이 있다. 이 사용자 변경은 이번 맵 커밋에 포함하지 않는다. 아래 결과는 해당 로컬 환경의 검사이며 원격 저장소를 새로 복제한 환경의 완전 재검사를 의미하지 않는다.

- 기능 검사 69/69 통과: 생성 1회, 빙의, 시작 방 및 15개 방 배치 정보, 바닥·이동 평면·카메라, 이동, 구르기와 스태미나 소비.
- 최종 저장 맵 Blueprint 11개를 새 프로세스에서 로드·재컴파일하여 전부 `BS_UP_TO_DATE` 확인. 컴파일 검사 종료 코드0, 오류0·경고0.
- 네 방향 문 왕복 8회 + 전투 잠금 해제 후 이동 1회, 총 9회. 동일 플레이어·체력 유지 확인.
- 최종 PIE 로그에서 Blueprint 런타임 오류 없음. 에디터 시작 단계의 기존 `LogAutomationTest: Condition failed` 15건은 별개로 남아 있으며 전체 프로젝트 무오류를 보증하지 않는다.
- `Source/Config/Content` 3,195개 파일을 작업 전 SHA256과 비교: 맵 레벨, 맵 BP 3개, 제거된 임시 Pawn 외부 Actor 파일만 변경. `ArtSource` 3,339개 파일도 기존 기록과 일치.

로컬 증거·원본 백업: `Saved/MapPlayerIntegration_20261013`의 `pie.json`, `PIE_final.log`, `integrity.json`, `Backup`. 이 폴더는 Git 공유 대상이 아니다.

`ASSET_MANIFEST.json`은 **원래 맵 전달본**의 기록이므로 이번 수정된 파일과 삭제된 Actor는 일치하지 않는 것이 정상이다. 원본 출처 기록을 현재 파일처럼 덮어쓰지 않는다.

## 이번 범위 밖

실제 팀 적 스폰·사망 등록, 보스 처치, 다음 층 진행, 무기 자동 지급, 패키징 및 최종 화면 검사는 아직 연결·검증하지 않았다. 기존 임시 J/U/O/K 디버그 키와 스테이지 출구 디버그 처리는 본편 구현으로 간주하지 않는다.
