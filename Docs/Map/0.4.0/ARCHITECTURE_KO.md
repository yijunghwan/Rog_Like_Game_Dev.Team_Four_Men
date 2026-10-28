# 구조·역할·기존 BP 이행 설계

기준: [최종 계획서](MAP_SYSTEM_FINAL_PLAN_KO.md) · 상태: 구현 전

## 1. 구현 방식 결정

**맵 전용 C++에 자료형·순수 지도 계산·실행 상태/등록 처리를 두고, 기존 BP는 방 구성·표시·상호작용을 맡긴다.**

지도 조건 재검사, 여러 소환 예약, 중복 처리, 취소/복구를 큰 BP 그래프 여러 개에서 따로 구현하면 상태가 갈라지기 쉽다. 이 부분을 맵 전용 컴포넌트로 묶고 다른 개발자는 한국어 DA와 공개 BP 기능을 사용한다.

신규 코드는 `Public/Map` / `Private/Map`에 한정하는 설계다. 기존 Foundation·캐릭터의 공통 노드를 변경하거나 콘텐츠별 분기를 추가하지 않는다. 현재 턴에서는 소스 파일을 생성하지 않는다.

기존 `BP_RoomManager`는 계속 월드의 관리자다. 여기에 진행 컴포넌트를 붙이는 것이며 별도 RunManager/전역 Subsystem을 중복 생성하지 않는다.

## 2. 구성 목록

| 설계 대상 | 기반/소유자 | 책임 |
| --- | --- | --- |
| `UARMapFloorDefinition` | `UDataAsset` | 층 설정과 그룹/후보 |
| `UARMapRoomDefinition` | `UDataAsset` | 방 변형 설정 |
| `UARMapSpawnPattern` | `UDataAsset` | 재사용 소환 규칙. 소규모 설정은 방 DA 안에서도 참조 가능하게 구성 |
| `FARMapLayoutGenerator` | 맵 전용 순수 C++ 계산기 | 입력 스냅샷→논리 지도 결과. 월드/액터/에셋을 직접 조작하지 않음 |
| `UARMapGenerationTask` | 진행 컴포넌트가 소유 | 계산 작업의 시작·취소·게임 스레드 결과 전달 |
| `UARMapRuntimeComponent` | `BP_RoomManager` | 층/방 기록의 원본, 전환 작업, 공개 요청/이벤트 |
| `UARMapEncounterComponent` | 현재 방 BP | 웨이브·적/예약·사망/정리 집계, 문 전투 잠금 |
| `UARMapActorContextComponent` | 등록한 적/외부 생성 액터 | 원래 방/전투·논리 ID 전달. 상태 원본은 관리자에 있음 |
| `UARMapSpawnPointComponent` | 배치 BP | 고유 소환점 ID·규칙 ID·로컬 변환·안전 설정 |
| `UARMapPlacementComponent` | 환경/NPC 배치 대상 | 고유 배치 ID·상시/일시 수명·복원 정책 |
| `UARMapActorState` | 진행 컴포넌트가 소유하는 UObject | 환경/보상 등 직렬화 가능한 실행 상태의 기반 |
| 방 호스트 인터페이스 | `BP_RoomBase_XY` | 타일/문/배치 생성, 진입점·마커 제공, 표시/충돌 전환 |
| 보존/정리 인터페이스 | 환경·보상·NPC 등의 BP | 상태 기록/복원, 피해/예약 중단, 화면/소유 일시정지 정리 |
| 임시 이동 NPC 2종 | 기존 상호작용 인터페이스 | 중간방 이동/다음 층 이동 요청과 결과 안내 |

새 코드/에셋 이름은 이 설계를 구현할 때 확정할 이름이다. 컴포넌트가 아직 존재한다고 가정해서 BP를 연결하지 않는다.

## 3. 단일 원본과 참조 방향

```mermaid
flowchart TD
    F[층 DA] --> R[RoomManager의 진행 컴포넌트]
    D[방 DA와 배치 BP] --> R
    R --> G[순수 지도 계산 작업]
    G --> R
    R --> H[현재 방 호스트 BP]
    H --> E[방 전투 컴포넌트]
    E --> C[등록 적과 소환 예약]
    H --> P[환경 NPC 보상]
    P --> S[보존 상태 기록]
    S --> R
```

| 값/목록 | 원본 소유자 | 다른 곳의 취급 |
| --- | --- | --- |
| 현재 층·층 DA·활성 구간 | 진행 컴포넌트 | 읽기 조회·이벤트. 다른 객체가 직접 +1하지 않음 |
| 논리 지도/좌표/연결/배정 | 현재 층 기록 | 문 표시·이동·BFS·외길 판정은 동일 그래프 사용 |
| 방 클리어/상자/환경·최초 적 구성 결정 | 진행 컴포넌트의 방 기록 | 방 액터 제거/예외 재전투 뒤에도 유지 |
| 활성 웨이브·예약·생존 적 | 해당 방 전투 컴포넌트 | UI/제작 객체가 직접 수량 수정 금지 |
| 액터 귀속/생존 여부 | 등록 레코드 | Context 컴포넌트는 원래 문맥을 전달하는 용도 |
| 문 잠금 | 해당 방 잠금 레지스트리 | 사유별 핸들을 반환하고 자기 핸들만 해제 |
| 플레이어 체력/장비/자원 | 기존 공통 시스템 | 맵에 복제/롤백 값으로 새로 소유하지 않음 |

## 4. 식별자와 무효화 범위

1. `RunId`: 한 번의 실행. 게임 재시작 때 교체.
2. `FloorRunId`: 한 층의 성공한 지도 실행. 새 층 확정 때 교체.
3. `RoomKey`: 일반방은 논리 좌표, 중간방은 별도 구간 키. 같은 층의 기록 식별자.
4. `RoomInstanceId`: 방 액터를 생성할 때마다 새 값. 같은 방 재방문도 교체.
5. `EncounterId`: 전투 시작/예외 재시작 때마다 새 값.
6. `WaveId`: DA 안의 고유 이름. 같은 전투 문맥과 함께 사용.
7. `LogicalActorId`: 배치/소환 계보로 결정되는 재방문·보상용 키. 실제 액터 포인터/새 GUID와 구분.
8. `RequestId`/`TransitionId`: 예약·전환 실행마다 새 값. 중복/늦은 결과 차단.

실행용 GUID는 오래된 콜백을 거절하기 위한 값이다. 재방문 보상 중복 판정은 안정적인 논리 ID를 사용하므로 EncounterId가 바뀌어도 지급 기록이 유지된다.

`RoomKey`는 정수 좌표와 중간방 이름을 하나의 명시적 태그 구조체로 감싼다. `(-1,-1)` 같은 일반 좌표를 중간방 특별값으로 예약하지 않는다.

## 5. 코드/에셋 배치

| 위치 제안 | 내용 |
| --- | --- |
| `Source/Action_RogueLike/Public/Map/` | DA·공개 구조체·컴포넌트·인터페이스 |
| `Source/Action_RogueLike/Private/Map/` | 지도 계산·실행/예약·상태/복구 구현 |
| `Source/Action_RogueLike/Private/Map/Tests/` | 순수 생성·등록/상태·수명 테스트 |
| `/Game/Game/Maps/System/` | 배치 기반 BP·마커·이동 NPC 예제 |
| `/Game/Game/Maps/Data/` | 층·방·소환 DA |
| `/Game/Game/Maps/Layouts/` | 실제 배치 변형 BP |
| `/Game/Game/Maps/Tests/` | 검증용 최소 객체/설정 |

기존 `/Game/Map` BP와 `/Game/LevelTestXY` 레벨은 파일 탐색기로 이동하지 않는다. 새 자료의 배치와 기존 맵 재배치는 별개다.

기존 모듈은 Engine·NavigationSystem·AIModule·GameplayTags 등을 이미 참조한다. 추가 의존성은 실제 구현에서 확인하고 불필요한 플러그인·전역 설정을 넣지 않는다.

## 6. 기존 BP 기능 이행표

아래 왼쪽 이름은 저장된 기존 그래프 조사에서 확인한 기능이다. 오른쪽은 새 설계다.

| 기존 기능 | 이행 방법 | 반드시 확인할 점 |
| --- | --- | --- |
| `StartStage` | 진행 컴포넌트 시작 함수로 전달하는 호환 래퍼 | 기존 2개 숫자 입력은 초기 예제/레거시 설정으로만 변환. 새 규칙의 원본은 층 DA |
| `BuildStageLayout` / `GenerateRandomRoomLayout` | 순수 계산 결과를 받아 적용 | 기존 고정 수량/특수방 공식이 새 DA 조건과 이중 실행되지 않음 |
| `CalculateRoomDistances` / `CountConnectedRooms` | 명시적 연결 그래프를 읽음 | 인접 좌표가 있다고 문이 자동 연결되지 않음 |
| `AssignRoomTypes` | 선택한 방 DA의 유형을 호환 배열에 복사 | 이전 고정 배정기를 다시 실행하지 않음 |
| `ConfigureRoomDoors` / `RequestMove` | 같은 그래프의 연결 여부 검사 | 표시상 막힌 문을 이동 요청만으로 통과하지 않음 |
| `LoadRoom` | 전환 작업의 물리 방 생성/배치 경로로 분리 | 맨 처음 이전 방을 파괴하지 않도록 복구 단계 추가 |
| `GenerateRoomTiles` / 방 크기·입구 설정 | 호스트 BP 안에서 재사용 | 좌표 규약/스케일·NavFloor·플레이어 배치 보존 |
| 시설 NPC 표시 | 초기 DA에서 기존 기능 재사용하거나 배치 BP로 이전 | 동일 NPC가 기존 생성과 새 배치 양쪽에서 중복 생성되지 않음 |
| `BeginEncounter` / `RegisterEnemy` / `EndEnemySpawn` | 전투 컴포넌트로 연결하는 래퍼 | 기존 AliveEnemies가 별도 원본이 되지 않음 |
| `NotifyEnemyDefeated` / `TryFinishEncounter` | 공통 사망 등록 경로로 통합 | 네이티브 사망 구독과 래퍼가 이중 차감하지 않음 |
| 클리어 기록/보스 출구 | 진행 기록과 잠금 결과로 표시 | 보스 사망만으로 남은 웨이브/적을 무시하지 않음 |

호환 배열/변수를 남기더라도 새 원본에서 만든 읽기용 결과로 취급한다. 외부 그래프의 쓰기 참조는 구현 전 검색하고 이행한다. 디버그 J/U/O/K가 실제 전투 종료를 위조하는 경로로 남지 않도록 개발 전용 처리/예제로 분리한다.

## 7. 스레드·타이머·작업 수명

- DA 읽기와 유효 참조 확인은 게임 스레드에서 수행한다.
- 순수 계산 입력은 숫자·ID·배열의 불변 스냅샷으로 만든다. 계산 스레드에서 UObject/월드/액터를 읽지 않는다.
- `UARMapGenerationTask`는 취소 플래그와 세대 번호를 소유한다. 계산 단계가 주기적으로 취소를 검사하고 게임 스레드 결과 전달 때도 원래 TransitionId/관리자 유효성을 검사한다.
- 자동 테스트는 같은 계산기를 동기 실행해 결과를 비교한다. 비동기 완료 순서가 시드 결과를 바꾸지 않는다.
- 물리 방 생성·BP 호출·Nav 질의·등록·사망·이벤트/상태 확정은 게임 스레드에서 처리한다.
- 웨이브/소환 시간은 World 게임 시간을 기본으로 하여 Pause에 멈춘다. 실제 시계 API는 [시간 시스템](../../../Source/Action_RogueLike/Public/Foundation/Time/ARTimeSubsystem.h)을 재사용한다.
- 계산/에셋 준비의 운영상 대기 한도와 게임플레이 지연을 구분한다. 콘텐츠 지연을 실제 벽시계로 흘리지 않는다.
- 동일 프레임의 콜백은 상태를 먼저 갱신하고 외부 이벤트를 뒤에 발행한다. 진입/층 알림 묶음은 Dispatching 중 새 진행 요청을 Busy로 거절하고, 자원 반환이 끝난 RequestFinished는 마지막 외부 호출로 둔다.

## 8. 구현에 영향을 주는 실제 기존 API

| 확인한 자료 | 사용 범위/주의 |
| --- | --- |
| [ARBaseCharacter](../../../Source/Action_RogueLike/Public/Foundation/Characters/ARBaseCharacter.h) | `OnCharacterDeath(Character, KillingDamage)` 외부 구독. 적 자체 BP의 사망 이벤트와 구분 |
| [ARBaseEnemy](../../../Source/Action_RogueLike/Public/Foundation/Characters/ARBaseEnemy.h) | 최소 적 기반. 개별 AI/공격/보상은 자식 콘텐츠 책임 |
| [ARInteractableInterface](../../../Source/Action_RogueLike/Public/Foundation/Interfaces/ARInteractableInterface.h) | 기존 CanInteract/Prompt/Priority/시야/Interact로 이동 NPC 연결 |
| [ARUIManagerComponent](../../../Source/Action_RogueLike/Public/Foundation/Components/ARUIManagerComponent.h) | 단일 화면/CurrentContext와 CloseCurrentScreen 제공. 다중 Pause 토큰 관리 기능으로 오해하지 않음 |
| [적 스폰 가이드](../../Guides/environment/ENEMY_SPAWN_GUIDE_KO.html) | 전용 SpawnEnemy API가 아니라 엔진 Spawn Actor 사용. Owner 설정만으로 등록/사망/정리가 해결되지 않음 |
| [기존 맵 계약](../AI_MAP_HANDOFF.md) | 문/진입/보스 출구·이전 방 콜백/변환 규약 |

현재 외부 생성 적이 자기 사망 이벤트에서 직접 보상을 지급한다면 맵의 중복 보상 기록만으로 지급을 가로챌 수 없다. 해당 보상 BP가 공개 지급 허가/결과 계약에 연결해야 하며 이를 이행 체크 항목으로 둔다.
