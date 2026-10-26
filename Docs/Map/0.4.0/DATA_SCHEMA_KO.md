# DA·실행 자료형 상세 설계

연결: [구조 설계](ARCHITECTURE_KO.md) · [실행 API](RUNTIME_API_AND_LIFECYCLE_KO.md)

아래 C++ 이름은 신규 설계 식별자이고 **제작자에게 보이는 이름·분류·설명은 한국어**다. 초기값은 테스트 시작점이며 최종 콘텐츠 밸런스가 아니다.

## 1. 공통 자료형·편집 규칙

| 용도 | 자료형/정책 |
| --- | --- |
| 고유 ID | `FName`. 표시 이름 `FText`와 분리. None 금지, 같은 범위 중복 검사 |
| 수량·거리 | `int32`. 음수는 잘못된 입력. 무제한은 별도 사용 bool로 표현 |
| 가중치 | `double`/BP 실수. 유한한 0 이상 값, 합계 100 제한 없음 |
| 확률 | `float` 0~1. 화면 설명에 0.25=25% 표시. 범위 밖은 임의 보정 대신 입력 오류 안내 |
| 시간 | `float` 초. 0은 즉시, 음수 금지 |
| 위치 | `FTransform`, 방 원점 기준 로컬 변환 |
| 설정 참조 | DA는 타입 제한 `TObjectPtr`. 생성 클래스는 타입 제한 `TSoftClassPtr` |
| 실행 식별자 | `FGuid`. 새 실행/요청의 일회성 유효성 |
| 저장/복원 상태 | `UARMapActorState` 파생 객체. 액터/컴포넌트 참조를 보존 데이터로 사용하지 않음 |

배열 순서는 시드 입력의 일부다. 후보 ID와 표시명은 분리하고 ID 비교는 FName 규약에 맞춰 대소문자만 다른 중복도 거절한다. 편집 후 ID 변경은 기존 실행 기록과의 호환이 깨질 수 있으므로 실행 중 DA를 수정하지 않는다.

### 방 유형 호환

기존 BP 전용 `E_RoomType`는 새 네이티브 UPROPERTY의 직접 자료형으로 선언할 수 없으므로, 한국어 편집용 맵 enum과 명시적 호환 표를 둔다. 새 게임 유형을 추가하는 것이 아니라 기존 9개 코드를 그대로 보존하는 어댑터다. 기존 enum 에셋/번호는 변경하지 않는다.

| 편집 표시 | 코드 |
| --- | --- |
| 일반방 | 0 |
| 시작방 | 1 |
| 보물방 | 2 |
| 상점 | 3 |
| 보스방 | 4 |
| 함정방 | 5 |
| 오브젝트방 | 6 |
| 진화소 | 7 |
| 성소 | 8 |

구현 시 표와 기존 enum을 검사하고 지원하지 않는 코드면 준비 실패로 반환한다. 문자열 enum 이름을 현재 방의 고유 ID로 사용하지 않는다.

## 2. `UARMapFloorDefinition` — 층 설정

| 내부 항목 | 한국어 표시 | 자료형 | 초기값/검사 |
| --- | --- | --- | --- |
| FloorId / DisplayName | 층 식별자 / 층 이름 | FName / FText | ID 필수 |
| TotalRoomCount | 전체 방 수 | int32 | 예제 15. 시작방 포함 |
| StartRoom | 시작방 설정 | 방 DA | 필수 |
| Groups | 방 배정 그룹 | 그룹 구조체 배열 | 고유 GroupId, 일반 후보가 남은 자리를 수용할 수 있어야 함 |
| Requirements | 필수 배정 | 필수 배정 구조체 배열 | 중복 의미는 정규화 |
| CheckpointRoom | 중간 점검방 | 방 DA | 전환을 사용할 경우 필수 |
| NextFloor | 다음 층 설정 | 층 DA 참조 | 없으면 다음 층 요청 실패, 자동 엔딩 아님 |
| GenerationSettings | 지도 생성 설정 | 생성 설정 구조체 | 아래 표 |

층 번호는 DA의 변경 가능한 실행 값이 아니라 진행 컴포넌트에서 관리한다. 동일 DA 재사용과 다른 층 번호는 구분한다.

### 생성 설정 구조체

| 항목 | 초기 구현값 제안 | 의미 |
| --- | --- | --- |
| 최대 지도 생성 시도 | 100회 | N. 성공 보장이나 최종값 아님 |
| 시도당 탐색 단계 상한 | 20,000 | 경로/배정 전체 작업 예산. 안쪽 무한 탐색 차단 |
| 재배정 단계 상한 | 5,000 | 그룹/변형 되돌리기 예산, 위 전체 예산도 함께 소비 |
| 추가 연결 확률 | 0.15 | 유효 미연결 방 쌍당 한 번 추첨 |
| 최대 추가 연결 수 | 2 | 기본 트리 외 추가 간선. 0은 사이클 추가 안 함 |
| 생성 안전 방 수 한도 | 256 | 초기 실행 비용 보호값. 게임 디자인 한도가 아니라 성능 검증 후 조정할 운영 한도 |

거리/외길 수의 수학적 가능성을 이 값으로 사전 판정하지 않는다. 참조/형식 오류와 명시한 운영 한도 위반만 입력 검사하고, 조합의 성립 여부는 실제 제한 탐색으로 판단한다.

## 3. 배정 그룹과 필수 배정

### `FARMapGroupDefinition`

| 항목 | 한국어 표시 | 자료형/규칙 |
| --- | --- | --- |
| GroupId / DisplayName | 그룹 식별자 / 그룹 이름 | FName / FText |
| Weight | 그룹 선택 가중치 | double, 기본 1 |
| MinDistance | 시작방에서의 최소 거리 | int32, 기본 0, 문 통과 횟수 |
| bUseMaxDistance / MaxDistance | 최대 거리 사용 / 최대 거리 | bool / int32 |
| ConnectionRule | 연결 조건 | 제한 없음 / 외길만 / 외길 금지 |
| bUseMaxCount / MaxCount | 최대 배정 수 사용 / 최대 배정 수 | 현재 층의 해당 GroupId 합계 |
| Candidates | 방 후보 | `(방 DA, 후보 가중치)` 배열 |

그룹에는 RoomType 원본을 중복 저장하지 않는다. 같은 방 DA를 다른 그룹에서 다른 가중치로 참조할 수 있다. 한 그룹 안 동일 방 DA 중복 등록은 입력 오류로 표시한다.

### `FARMapRequiredPlacement`

`RequirementId`, `GroupId`, `Count`, 선택적인 `ExactRoom`을 가진다. `ExactRoom`은 해당 그룹의 유효 후보여야 한다. 같은 GroupId/ExactRoom의 반복 항목은 의미를 합산하되, 그룹 수량과 지정 변형 수량이 동시에 요구될 때 지정 변형이 그룹 요구에도 기여하도록 계산한다.

필수 지정은 가중치 확률과 별개다. 가중치 0으로 후보에서 제외한 변형을 동시에 필수 지정하는 상충은 명시적으로 보고한다. 그룹 자체를 필수로 지정한 경우 출현 여부를 가중치로 다시 추첨하지 않는다.

## 4. `UARMapRoomDefinition` — 방 변형

| 항목 | 한국어 표시 | 자료형/초기값 |
| --- | --- | --- |
| VariantId / DisplayName | 방 변형 식별자 / 이름 | FName / FText |
| RoomKind | 방 유형 | 기존 9종 호환 enum |
| MinimumWhenSelected | 선택 시 최소 배치 수 | int32, 기본 1 |
| bUseMaximum / Maximum | 최대 배치 수 사용 / 최대 배치 수 | bool / int32 |
| AllowedDistance | 자체 허용 거리 | 최소/최대 거리 구조체 |
| AllowedEntrances | 허용 출입 방향 | 상/하/좌/우 플래그. 초기 4방향 |
| RoomHostClass | 방 호스트 클래스 | 기존 RoomBase_XY 자식 Actor 클래스 |
| LayoutClass | 내부 배치 BP | Actor 클래스. 초기 9종은 단순 기본 배치로 시작 |
| bUseCombat | 전투 사용 | bool |
| SpawnRules / SharedPatterns | 기본 소환 규칙 / 공유 소환 패턴 | 규칙 구조체 배열 / 패턴 DA 배열. 컴파일 때 RuleId 기준으로 통합 |
| QuotaDefinitions | 공유 소환 제한 | 공통 제한 ID별 범위/최대 정의 배열 |
| Waves | 웨이브 목록 | 아래 구조체 배열 |
| ClearReward | 클리어 보상 생성 설정 | 보상 BP 참조/확률/마커/안전 설정 |

`MinimumWhenSelected=2, Maximum=3`이면 0/2/3개가 가능하다. 필수 여부는 이 DA가 아니라 층 DA에서 지정한다. 방 DA 자체에는 방 선택 가중치가 없다.

## 5. 웨이브와 소환 규칙

### `FARMapWaveDefinition`

| 항목 | 한국어 표시 | 자료형/규칙 |
| --- | --- | --- |
| WaveId | 웨이브 식별자 | 방 DA 안 고유 FName |
| StartCondition | 시작 조건 | 방 준비 / 이전 웨이브 완료 / 전투 경과 시간 / 외부 요청 |
| PreviousWaveId | 선행 웨이브 | 이전 완료 조건일 때만 편집 |
| StartOffsetSeconds | 전투 경과 시작 시간 | 경과 시간 조건일 때만 편집 |
| DelaySeconds | 조건 충족 후 지연 | 0 이상 초 |
| bRequiredForClear | 클리어 필수 | 기본 true. 비필수 요청은 종료 시 취소될 수 있음을 설명 |
| SpawnRuleIds | 소환 규칙 목록 | 방 DA의 기본/공유 패턴에서 찾을 RuleId 배열 |

같은 전투에서 웨이브가 한 번만 시작하도록 상태를 둔다. 선행 웨이브 참조 없음·순환 참조를 입력 검사한다. 외부 요청 필수 웨이브는 호출 계약이 필요함을 편집 경고로 표시한다.

### `UARMapSpawnPattern` / `FARMapSpawnRule`

| 항목 | 한국어 표시 | 규칙 |
| --- | --- | --- |
| RuleId | 소환 규칙 식별자 | 공유 카운터 키 |
| MarkerIds | 사용할 소환점 | 고유 소환점 ID 배열 또는 규칙 ID로 찾은 마커 집합. 둘 중 하나의 선택 방식 사용 |
| EnemyCandidates | 적 후보 | `AARBaseEnemy` 자식 클래스와 상대 가중치 |
| SpawnChance | 생성 확률 | 0~1, 기본 1 |
| ChanceScope | 확률 적용 단위 | 요청 묶음 한 번 / 소환점별. 기본 묶음 한 번 |
| RequestedCount / MinimumCount | 요청 수 / 최소 성공 수 | 동일 묶음의 수량. 확률 미통과는 생성 오류와 구분 |
| LimitScope | 최대 수 집계 범위 | 방 / 웨이브 / 소환자 |
| MaxTotal / MaxAlive | 누적 최대 / 동시 생존 최대 | 각각 사용 여부와 값. 예약 수 포함 여유 계산 |
| SharedQuotaIds | 함께 적용할 공유 제한 | 방 DA에 정의한 제한 ID 배열 |
| bBlocksClear | 클리어 집계 대상 | 기본 true |
| SourceDeathPolicy | 소환자 사망 정책 | 생성된 적 유지/제거, 미실행 예약 취소/유지. 기본 유지+예약 취소 |
| DeathRewardMode | 처치 보상 설정 | 적 기본값 / 별도 보상 설정 / 없음 |
| PlacementSafety | 위치 안전 설정 | 고정/주변 보정 및 반경/횟수 |

`최소 성공 수`는 확률을 통과한 승인 묶음에 적용한다. 확률 미통과 때 최소 수를 강제로 생성하지 않는다. 최소 수가 필수 콘텐츠라면 확률 1과 필요한 최소를 사용한다. 요청 수/최소/최대 충돌은 오류 결과로 전달한다.

`UARMapSpawnPattern`은 PatternId와 규칙 배열을 가진 재사용 묶음이다. 방의 인라인 규칙과 공유 패턴을 통합할 때 동일 RuleId가 서로 다른 정의를 가리키면 오류다. 같은 공유 정의를 여러 웨이브가 참조하는 것은 허용한다.

지점별 확률은 각 소환점을 독립 하위 요청으로 취급한다. 최소 성공 수는 통과한 하위 요청에 적용하며 지점 전체에서 확률과 별개로 최소 수를 강제로 채우지 않는다. 묶음 전체의 최소 수를 보장하려면 묶음 확률 단위/필요 수량을 사용한다. 두 의미를 편집 설명과 검사에서 구분한다.

### `FARMapQuotaDefinition` — 규칙 사이 공유 제한

`QuotaId`, `LimitScope(방/웨이브/소환자)`, 선택적 `MaxTotal`, `MaxAlive`를 가진다. 규칙별 제한과 SharedQuotaIds의 모든 제한을 함께 적용한다. 같은 종류 적을 서로 다른 규칙으로 생성하더라도 같은 QuotaId를 연결하면 통합 제한이 걸린다. 자동으로 모든 같은 클래스의 수량을 제한하는 숨은 규칙은 두지 않는다. 예약 승인 시 관련 카운터를 모두 확보하고 실패하면 확보분을 모두 반환한다.

2026-10-27 최종 점검 사용자 결정: **방이 진행하는 웨이브 소환은 동시 최대가 찼으면 자리가 날 때까지 대기한다.** 아직 확보하지 못한 항목은 제한 카운터 예약과 별도인 수량 대기 목록에 두고 클리어를 막는다. 실제 자리를 확보했을 때만 reservedNew를 증가시킨다. 생성 요청 전체를 한 번에 예약하지 말고 개체 단위로 처리한다.

외부 객체가 즉시 생성하려고 호출하는 BeginExternalSpawn은 여유가 없으면 AtCapacity를 반환한다. 외부 객체는 반환 결과로 행동을 조절하고 거절됐는데 생성하지 않는다. 이 API에 암묵적인 지연 생성을 추가하지 않는다. 웨이브 대기는 관리자가 실제 생성을 소유하므로 내부에서 재개할 수 있는 경우다.

누적 최대 소진·동시 최대0·누락된 제한 정의처럼 기다려도 해결되지 않는 조건은 무한 대기하지 않고 실패를 전달한다. 필요한 최소를 충족하지 못한 필수 소환이면 전투 오류다. 정상 적 전투가 오래 걸린다는 이유만으로 수량 대기에 5초 예약 만료를 적용하지 않는다.

## 6. 배치·보상·안전 자료형

### `FARMapPlacementSafety`

`Mode=Exact/AdjustNearby`, `SearchRadiusCm`, `CandidateLimit`, `bRequireNavigation`, `ClearanceCm`를 가진다. 한국어 선택지는 `지정 위치 고정/주변 위치 보정 허용`이다.

초기 예제는 적/보상의 보정 반경 100cm·후보 12개, 이동 경로 준비 제한 3초로 시작한다. 고정 환경/NPC는 기본 Exact다. 숫자는 검증 후 조정하며 실제 적 크기와 방 경계를 우선한다.

### 보상 생성 설정

`RewardActorClass`, `SpawnChance`, `RewardMarkerId`, 선택적인 `RewardConfig` 데이터 참조, `PlacementSafety`를 갖는다. 맵은 `RewardConfig`를 전달만 하고 돈·유물 후보/효과를 해석하지 않는다.

상자/보상 상태는 `미추첨→미출현 또는 생성대기→생성완료→개봉/소비완료`를 구분한다. 내용물의 세부 상태는 보상 BP의 `UARMapActorState` 파생 데이터가 제공한다.

## 7. 순수 계산용 입력과 결과

### `FARMapGenerationInput`

게임 스레드에서 DA를 검증·정규화한 숫자 배열이다. `Seed`, `Settings`, `StartVariantIndex`, `Groups[]`, `Variants[]`, `Requirements[]`와 원래 ID 대응표를 가진다. 작업 스레드가 UObject·클래스/에셋 로딩을 하지 않는다.

### `FARMapLayoutResult`

- `AttemptIndex`, `AttemptSeed`, `Rooms[]`, `Edges[]`, `Diagnostics`.
- 방 슬롯: `Coord`, `GroupIndex`, `VariantIndex`, `Distance`, `EntranceMask`, `RequirementIds`.
- 간선: 두 좌표를 사전순으로 정규화한 무방향 쌍. 중복 없는 명시적 목록.
- 임시 생성 슬롯에는 `ParentCoord`, `CreationOrdinal`, 후보 도메인·확정 외길 보호 여부를 둔다. 완료 결과에는 필요한 기록만 남긴다.
- `RoomCoords` 등 기존 BP 배열은 이 결과에서 생성하는 호환 출력이다.

## 8. 실행 기록

### 외부 소환 요청 자료형

`FARMapExternalSpawnSpec`는 원래 Context, SourceActor, 소환 패턴/RuleId, 예정 클래스·개수, 최소 성공 수, 예상 지연, 논리 요청 순번과 시작 사유(일반 행동/사망 발동)를 가진다. 실제 생성 위치/연출은 외부 객체가 담당한다. 종류/확률 결과는 아래 소환 결정 기록을 먼저 조회/생성해 확정하고 예약/등록에 같은 PlanKey를 전달한다.

외부 적 콘텐츠의 자체 소환 패턴은 모든 방 DA에 하드코딩하지 않는다. 첫 요청 때 해당 패턴을 전투 규칙 레지스트리에 검증·등록할 수 있게 한다. 이미 같은 RuleId가 다른 정의로 등록됐다면 충돌로 거절한다. 방 공통 제한과 외부 패턴의 제한을 함께 검사하고, 정의가 없는 공유 제한 ID는 무시하지 않고 오류를 반환한다.

### 실행 목록

| 자료형 | 주요 필드 | 수명 |
| --- | --- | --- |
| `FARMapContext` | RunId, FloorRunId, RoomKey, RoomInstanceId, EncounterId, WaveId, SourceLogicalId | 원래 실행을 전달하는 값 |
| `FARMapRoomRecord` | 방 DA/그룹/좌표·연결, 클리어, 보상 상태, 논리 지급 기록, SpawnPlans, ActorStates | 같은 층 재방문 동안 |
| `FARMapWaveRuntime` | 시작/종료 상태, pending request IDs, 살아 있는 logical IDs | 한 EncounterId |
| `FARMapEnemyRecord` | 논리 ID, 약한 Actor 참조, 원래 문맥, Alive/Dead/Removed, 집계/보상·정리 플래그 | 전투/정리까지 |
| `FARMapSpawnReservation` | RequestId, 문맥, 선택 결과, 남은 예약 수, 생성 결과, 제한 카운터 키, 시한 | 완료/취소까지 |
| `FARMapSpawnPlan` | PlanKey, 규칙 정의 버전, 출현/미출현 결과, 선택 클래스/수량·마커/논리 개체 ID | 같은 층의 방 기록. 재전투에도 불변 |
| `FARMapSpawnExecution` | EncounterId, PlanKey, 개체별 Planned/Waiting/Reserved/Alive/Dead/Failed | 새 전투마다 초기화 |
| `FARMapCapacityWaitItem` | PlanKey/개체 순번, 원래 웨이브/제한 키, 대기 이유/순서, 클리어 집계 여부 | 대기 해소·취소·전투 종료까지 |
| `FARMapQuotaRuntime` | total, alive, reservedNew, reservedRepair | 각 제한 범위의 실행. 대체 생성은 새 누적 슬롯과 구분 |
| `FARMapLockToken` | TokenId, RoomInstanceId, 약한 요청자, 사유 | 해제/방 종료까지 |
| `FARMapTransition` | TransitionId, 출발/목적 문맥, 단계, 후보 지도, 이전 방/플레이어 복원 정보 | 요청 종료까지 |
| `FARMapFailure` | 코드, FText 사유, 층/방/웨이브/소환점/대상, 시도, Seed | 결과/개발 기록 |

보존 데이터는 UPROPERTY로 진행 컴포넌트가 소유해 GC 이후에도 유지한다. 실행 액터 참조는 약한 참조로 검사한다. 공개 BP가 컨테이너를 직접 수정하게 노출하지 않고 조회용 복사/뷰를 반환한다.

진행 컴포넌트의 보존 컨테이너는 `UPROPERTY TMap<FName, FARMapRoomRecord>`로 설계한다. 공개 RoomKey를 `Grid_좌표X_좌표Y` 또는 `Checkpoint_구간ID`로 정규화한 키를 사용하고 원래 태그/좌표도 레코드에 보관한다. 음수 좌표를 지원하며 일반 좌표와 중간방 키가 충돌하지 않는다. 방 기록의 상태 객체 배열/포인터 역시 UPROPERTY로 유지한다. 계산기의 FIntPoint 맵은 UObject가 없는 순수 자료이며 별도다.

### 적 구성 결정과 전투 실행의 분리

2026-10-27 최종 점검 사용자 결정: **예외 재전투에서도 처음 결정한 적 종류·수량·출현 확률 결과를 유지한다.** 방 DA의 웨이브 규칙은 최초 전투 준비 때 소환 결정 목록을 만들고 방 기록에 저장한다. 웨이브가 늦게 시작돼도 이미 결정한 결과를 사용한다. 미출현도 저장한다.

객체 자체의 추가 소환은 처음 같은 논리 요청이 들어왔을 때 결정/저장한다. 재전투에서 같은 PlanKey가 다시 들어오면 기존 결정을 반환하고 새로 추첨하지 않는다. 최초 전투에서 없었던 새로운 요청은 그 키의 최초 결정만 수행한다. 객체의 AI 이동/행동 시점 전체를 녹화 재생한다는 뜻은 아니다.

PlanKey는 방/원래 소환자 논리 ID·규칙·논리 요청 순번으로 만들며 EncounterId·실제 Actor/GUID·프레임·시각을 넣지 않는다. 최초 결정 시드는 `Mix64(지도 시드 xor FNV1a64(정규화 PlanKey의 UTF-8))`로 정한다. FNV-1a64는 초기값0xCBF29CE484222325에서 바이트마다 xor 후0x100000001B3을 곱하는 uint64 연산이다. 실행 컨테이너의 GetTypeHash나 요청 도착 순서의 난수 소비를 사용하지 않는다.

외부 객체도 결정 목록 조회의 반환 클래스를 사용한다. 기존 결정과 다른 클래스를 자체 재추첨해 등록하면 PlanMismatch로 거절한다. 객체가 담당하는 생성 시점·패턴 구성·연출과 맵의 재전투 결과 보존은 분리한다.

### `UARMapActorState`와 논리 ID

기본 상태는 `StableId`, `ActorClass`, `LocalTransform`, `bPresent`, `StateVersion`을 가진다. 보상/환경은 파생 상태 클래스에 값·DA 참조로 필요한 내용을 담는다. 상태 객체의 Outer는 진행 컴포넌트로 통일하고 방 액터를 Outer로 두지 않는다. 상태 안에 액터/컴포넌트/위젯 참조를 넣지 않는다.

저장된 상태는 확정 후 불변으로 취급한다. 전환의 롤백 원본과 후보 복원에 같은 가변 UObject를 넘기지 않는다. Capture는 새 상태 객체를 반환하고, 전환용 스냅샷과 Restore 전달용 객체는 깊은 복사한다. DA/클래스 참조는 읽기 전용 공유하되 내부 상태 하위 객체는 복사한다. 모든 캡처가 성공한 뒤에만 새 기록을 확정하며 한 객체 캡처 실패가 이전 기록을 부분 덮어쓰지 않게 한다.

| 대상 | 논리 ID 구성 |
| --- | --- |
| 고정 환경/NPC | 방 기록 키 + 배치 BP의 PlacementId |
| 정규 적 | 방 기록 키 + WaveId + RuleId + MarkerId + 묶음/개체 순번 |
| 추가 소환 적 | 원래 소환자 논리 ID + 규칙 ID + 요청 순번 + 개체 순번 |
| 방 보상 객체 | 방 기록 키 + 보상 슬롯 ID |

단순 생성 재시도와 오류 대체 생성은 원래 논리 ID를 재사용한다. 예외 전투 재시작 시 요청 순번은 해당 전투 패턴의 처음부터 재현하고 지급 기록은 유지한다. 동적 소환 순서가 달라진 새 개체를 과거 개체라고 임의 대응하지 않는다. 추가 소환 보상 자격은 보상 설정이 결정하며 맵이 무조건 보상을 발급하지 않는다.
