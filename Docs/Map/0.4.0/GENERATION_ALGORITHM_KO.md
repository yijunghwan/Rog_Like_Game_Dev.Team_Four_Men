# 방 생성 상세 알고리즘

입출력 자료형: [자료형 설계](DATA_SCHEMA_KO.md) · 실행/적용: [실행 설계](RUNTIME_API_AND_LIFECYCLE_KO.md)

## 1. 계산기의 계약

`BuildLayout(Input, CancelToken) -> Success(Layout) | Failed(Diagnostics) | Cancelled`

- 월드·액터·DA를 변경하지 않는 순수 계산이다.
- 성공 결과는 전체 연결/배정이 검증된 완성본이다. 부분 결과를 현재 층에 적용하지 않는다.
- 수학적 불가능 판정기를 선행하지 않는다. 실제 탐색이 실패한 이유와 한도를 기록한다.
- 방 수 안전 한도, 참조 없음, 중복 ID, 잘못된 수치 같은 입력 형식 검사는 먼저 수행한다.
- 필수 배정 수 `Count`는 먼저 확보할 수다. 이후 추가 등장 상한은 그룹/변형 최대 수가 통제한다. 정확히 그 수만 필요하면 최대 수도 같은 값으로 설정한다.

## 2. 내부 자료구조

| 자료 | 구성/역할 |
| --- | --- |
| Slots | 좌표→방 슬롯. 생성 순번, 필수 그룹/변형 제약, 보호 외길 여부 |
| Edges | 정규화된 무방향 간선 집합 |
| Parent | 2차 좌표 확장 때 기억한 기존 이웃. 아직 실제 간선이 아님 |
| Distances | 명시적 Edges에서 계산한 BFS 거리 |
| GroupCounts / VariantCounts | 현재 배정의 수량. 되돌리기와 함께 갱신 |
| Domains | 슬롯별 가능한 그룹/변형 인덱스 |
| UndoStack | 추가한 좌표·간선·배정·카운터 변경의 역연산 |
| Budget | 전체 탐색/재배정 단계 수와 취소 플래그 |

좌표/후보 집합은 정렬한 뒤 섞는다. TMap/TSet의 순회 순서로 난수를 소비하지 않는다. 같은 입력·시드·설계 버전이면 같은 결과/실패 기록을 재현할 수 있게 한다.

## 3. 난수와 가중치 함수

마스터 시드에서 시도 번호별 시드를 안정적인 혼합 함수로 만든다. 다시 topology/extra-edge/group/variant 스트림을 분리해, 표시 기능이나 비동기 완료 순서가 결과를 바꾸지 않게 한다. 혼합 함수와 배열 정렬 규약은 코드에 고정하고 테스트 벡터로 보존한다. 프로세스마다 달라질 수 있는 해시를 사용하지 않는다.

V1 난수 구현은 부호 없는 64bit SplitMix64로 고정한다. 매 호출 state에 `0x9E3779B97F4A7C15`를 더하고, `z=(z xor (z>>30))*0xBF58476D1CE4E5B9`, 이어 `z=(z xor (z>>27))*0x94D049BB133111EB`, 마지막 `z xor (z>>31)`을 반환한다. 오버플로는 uint64 모듈러 연산이다. 초기 state=0의 첫 출력은 `0xE220A8397B1DCDAF`이며 이를 단위 시험 벡터로 사용한다.

시도 시드는 `Mix64(MasterSeed xor uint64(attempt+1)*0xD1B54A32D192ED03)`로 파생하고, 4개 단계 스트림은 그 결과와 고정 태그1/2/3/4를 xor한 값을 다시 Mix64해 초기화한다. Mix64는 입력에 위 두 곱셈/시프트 변환을 적용하는 순수 함수다. [0,1) 값은 `(Next64() >> 11) * 2^-53`이다. 배열 선택은 uint64 rejection sampling으로 modulo 편향을 피하고, Fisher-Yates 셔플의 각 인덱스 선택에 같은 함수를 쓴다. 드문 난수 재추첨도 단계 예산/취소 검사를 소비한다.

```text
WeightedPick(validCandidates, stream):
    ordered = 후보 ID 순으로 정렬한 양수 가중치 목록
    total = 유한한 double 누적 합
    if ordered 비어 있음 or total <= 0: return NoCandidate
    u = 결정적 [0, 1) 난수
    target = u * total
    누적 구간 [이전 합, 현재 합)에 target이 속한 첫 후보 반환
```

0/1 확률은 난수 없이 미통과/통과 처리한다. 실제 구현 난수의 상단 경계는 [0,1)로 보장한다. 후보마다 확률을 따로 굴려 여러 개를 뽑는 방식으로 대체하지 않는다.

되돌리기에서는 실패한 후보를 해당 선택점의 미시도 목록에서 제외한다. 다음 후보는 남은 후보의 가중치로 뽑는다. 단순 조건 없는 추첨에서는 원래 상대 비중이고, 조건/수량/최종 지도 성립에 따른 결과 변화는 허용한다. 모든 유효 지도를 균등 추첨한다고 주장하지 않는다.

## 4. 전체 처리

```text
BuildLayout(input):
    CheckInputShape(input)               // 형식/참조/운영 한도
    for attempt in 0 .. MaxAttempts-1:
        if cancelled: return Cancelled
        work = 새 지도 + 시작방(0,0)
        streams = MakeStreams(seed, attempt)
        budget = 새 시도 예산

        if !PlaceRequiredNonLeaves(work): record failure; continue
        if !PlaceRequiredLeaves(work): record failure; continue
        if !FillRemainingCoordinates(work): record failure; continue
        if !ConnectParents(work): record failure; continue
        AddOptionalEdges(work)
        if !ValidateRequiredTopology(work): record failure; continue
        if !AssignGroups(work): record failure; continue
        if !AssignVariants(work):
            제한 재배정으로 Group 선택점까지 되돌림
            if 끝까지 실패: record failure; continue
        if !ValidateCompletedLayout(work): record failure; continue
        return Success(immutable layout)
    return Failed(관측한 단계/원인별 횟수 + 대표 사례 + seed)
```

각 내부 함수도 예산을 소비한다. 내부에서 무제한 재시도하지 않는다. 취소는 탐색/큰 루프의 일정 간격마다 검사하고 결과 전달 직전에도 검사한다.

## 5. 필수 그룹 트리

### 5.1. 순서와 대상

필수 요구를 같은 의미끼리 정규화하고 외길만 조건과 나머지로 나눈다. 외길이 아닌 필수 그룹부터 하나씩 배치한 뒤 외길 필수 그룹을 배치한다.

같은 단계 안에서는 실제 후보 여유가 작은 요구를 먼저 시도하는 정렬을 사용하되, 동순위는 시드로 섞는다. 이 순서는 성공률을 높이는 구현 선택이며 필수 좌표/방향을 고정하는 정책이 아니다.

필수 수량 정규화는 GroupId별로 지정 변형 요구부터 묶는다. 지정 없는 그룹 확보 수가 G, 변형별 지정 수 합계가 V이면 실제 생성 대상은 지정 변형 V개와 미지정 잔여 `max(0,G-V)`개다. 예를 들어 그룹2개와 그 안 변형A2개 요구는 같은2자리로 충족하며4개를 만들지 않는다. 반대로 지정 변형 합계가 그룹 요구보다 크면 그 지정 자리 모두를 만들고 그룹 조건에도 기여시킨다. 이는 동일 요구의 이중 소비 제거이며 사전 수학적 불가능 판정이 아니다. 최종 최대/전체 방 수 충돌은 정해진 탐색/검증 경로에서 보고한다.

시작방과 이미 필수 그룹에 배정한 방을 새 필수 자리로 중복 사용하지 않는다. 경로의 중간 미확정 방은 공유 경로/확장 기준으로 사용할 수 있다.

### 5.2. 경로 찾기

`TryPlaceRequired(requirement)`는 현재 트리에서 보호 외길이 아닌 확장 기준을 섞은 뒤 유한 DFS를 수행한다.

```text
TryPlaceRequired(req):
    mark = UndoStack 위치
    for anchor in Shuffle(허용 확장 기준):
        actions = 빈 상하좌우 방향을 섞은 탐색 스택
        while actions 남음:
            예산/취소 검사
            새 빈 좌표 추가 + 직전 경로와 간선 하나 연결
            현재 트리 거리/출입구와 req의 후보 도메인 검사

            후보 종점으로 사용할 수 있으면:
                필수 그룹/선택적 지정 변형 제약을 배정
                if req가 외길 금지 and 실제 차수==1:
                    뒤에 미확정 방 하나를 추가 연결할 수 있어야 함
                if 성공: return true
                이번 종점 변경 되돌림

            더 늘릴 수 있는 빈 방향을 섞어 계속 탐색
            막히면 이번 가지의 좌표/간선/배정을 역순으로 되돌림
    rollback(mark)
    return 실패 사유
```

종점으로 정지하는 선택과 경로를 더 늘리는 선택을 시드 순서로 탐색해 항상 최소 거리에서만 멈추는 편향을 피한다. 최대 거리 밖의 경로를 계속 늘리지 않는다. 방 수를 다 썼거나 유효 방향이 없으면 실제 탐색 실패로 기록한다.

새 좌표가 다른 방과 공간적으로 인접해도 자동 연결하지 않는다. 실제 간선은 경로의 부모 하나뿐이므로 트리다. 이전 필수방의 길을 공유하는 것은 기존 트리의 중간에서 새 경로를 시작하는 것으로 처리한다.

외길 필수 종점을 확정하면 보호 표시를 한다. 이후 경로가 그 방을 경유하거나 그 방에서 가지를 뻗지 않는다. 거리/입구가 맞는 방 DA 후보가 하나도 없는 종점은 채택하지 않는다.

### 5.3. 체크 항목

- 생성한 필수방/중간 방/외길 금지 보조 방 모두 전체 방 수에 포함.
- 뒤에 필요한 필수방 수를 계산해 수학적으로 미리 막지 않음. 실제 생성이 막히면 되돌리거나 다음 시도.
- 요구 하나의 실패로 이전 요구의 위치를 제한적으로 바꿀 수 있으며 전체 예산을 공유.
- 필수 지정 변형이 있으면 해당 후보 제약을 저장. 방 DA 최종 배정 시 누락하지 않음.

## 6. 나머지 좌표 추가

```text
while Slots.Count < TotalRoomCount:
    possible = set()
    for parent in 생성된 모든 비보호 방:
        for dir in 4방향:
            if parent+dir가 빈 좌표:
                possible[coord].허용부모목록에 parent 추가
    if possible 비어 있음: return NoExpansionCoordinate
    coord = RandomPick(Sort(possible.keys))
    parent = RandomPick(Sort(possible[coord].허용부모목록))
    AddSlot(coord, parent, creationOrdinal++)
    // Edges에는 아직 넣지 않음
```

이 단계의 새 좌표도 다음 확장 기준이 될 수 있다. 같은 빈 좌표는 중복 후보가 아니라 좌표 하나로 집계해 이웃이 많다는 이유로 선택 기회가 부풀지 않게 한다.

보호 외길방과의 공간적 인접은 허용한다. 비보호 부모가 있으므로 해당 외길방과 연결할 필요는 없다.

## 7. 기본 연결과 추가 간선

### 7.1. 부모 연결

필수 트리 간선은 그대로 유지한다. 추가 슬롯을 생성 순서대로 순회해 기록한 Parent와 간선을 만든다. Parent는 항상 먼저 생성된 슬롯이므로 최종적으로 기존 트리에 연결된다.

부모 좌표 없음/인접하지 않음/보호 외길 부모는 내부 오류다. 계속 임의 연결하지 않고 해당 추가 가지 복구 또는 시도 실패로 처리한다. 도달성 BFS로 단독 방뿐 아니라 고립 묶음도 검사한다.

정상 부모 연결이면 이 시점의 연결 그래프는 트리다. 고립 방 복구는 정상 흐름의 필수 작업이 아니라 연결 오류에 대한 예외 경로다.

### 7.2. 추가 간선

```text
pairs = 좌표상 상하좌우로 인접하지만 실제 미연결인 모든 무방향 쌍
pairs = Shuffle(SortAndDeduplicate(pairs))
for pair in pairs:
    if addedCount == MaxExtraEdges: break
    if 양 끝 중 보호 외길이 있음: continue
    if !Roll(ExtraConnectionChance): continue
    임시 간선 추가
    BFS 거리 + 차수/입구 계산
    if 모든 필수 그룹/변형 제약과 후보 도메인을 유지:
        채택; addedCount++
    else:
        임시 간선 제거
```

후보가 없으면 종료한다. 조건에서 거절된 간선을 다시 반복 추첨해 성공을 강제하지 않는다. 기본 연결 이후 간선 추가는 기존 방 거리의 단축을 만들 수 있으므로 모든 필수방을 검사한다.

## 8. 그룹 배정

필수 그룹 배정은 고정하고 나머지 슬롯 순서를 시드로 섞는다. 각 위치의 거리·출입구·외길 조건으로 그룹 도메인을 만든다.

`EligibleGroups(slot, partial)` 필터:

1. 그룹의 거리/연결 조건 만족.
2. 최대 수에 도달하지 않음.
3. 해당 그룹 안 실제 방 DA 후보 중 입구/거리/수량이 맞는 후보 존재.
4. 현재 배정된 실제 슬롯들에서 지정 변형/선택 최소를 수용할 가능성이 남아 있음.

4번은 이미 생성한 지도에서의 제한된 후보/수량 검사다. 생성 전 수학적 불가능 증명기가 아니다. 단순 여유 개수 검사는 완전한 조합 판정을 보장하지 않으므로 마지막 변형 배정 실패 시 이 선택점으로 되돌아올 수 있어야 한다.

```text
AssignNextGroup(slot):
    options = EligibleGroups(slot, partial)
    while options 남음:
        group = WeightedPick(options)
        if group == NoCandidate: return false  // 전부 가중치0인 경우도 처리
        ApplyGroup(slot, group)
        if 나머지 그룹/변형 배정을 이어갈 수 있음: return true
        UndoGroup(slot)
        options에서 이번 후보 제외
    return false
```

실제 방 유형은 이 단계에서 그룹 이름으로 결정하지 않는다. 다른 그룹이 같은 유형을 포함하는 것도 정상이다.

## 9. 방 DA 배정과 조건부 최소

그룹 배정 뒤 지정 변형 제약이 있는 슬롯부터 처리하고, 나머지는 무작위 순서로 진행한다. 후보는 그 슬롯의 그룹에 등록된 방 DA와 가중치를 사용한다.

```text
TryAssignVariant(slot, v):
    if 로컬 조건 불충족 or 전역 VariantCount가 최대: return false
    mark = UndoStack 위치
    Assign(slot, v)
    missing = max(0, v.MinimumWhenSelected - VariantCount[v])
    if missing > 0:
        peers = 아직 미배정이고 그룹/지정 변형/로컬 조건 모두 v를 허용하는 슬롯
        peers를 시드 순서로 탐색해 missing개를 추가 배정
        배정할 수 없으면 rollback(mark); return false
    나머지 슬롯 배정 계속
    실패하면 위 묶음/카운터를 모두 rollback
```

최소 2인 변형을 처음 선택하면 총 2자리를 확보한다. 나중에 같은 변형을 선택했다고 매번 2개씩 추가하지 않는다. 여러 그룹에 속한 슬롯도 같은 변형 전역 수량으로 합산한다. 추가 자리는 서로 인접할 필요가 없다.

후보가 없는 슬롯은 임의 기본 방으로 대체하지 않는다. 제한된 후보/그룹 되돌리기를 수행하고 한도 소진 시 해당 지도 시도를 실패 처리한다.

## 10. 최종 불변식

- 방 좌표 고유, 방 수 정확히 설정값, 시작방 하나.
- 모든 간선의 양 끝 존재, 상하좌우 인접, 중복/자기 연결 없음.
- 시작방에서 모든 방 도달 가능.
- 필수 그룹/지정 변형과 그룹 최대 조건 만족.
- 변형 수는 미선택 0 또는 최소 이상, 최대 이하.
- 모든 방이 최종 거리·연결·출입구 조건 만족.
- 그룹/방 후보 참조와 실제 선택이 일치.
- 세계 액터/DA를 계산 중 변경하지 않음.

마지막 검사는 부분 탐색의 검사와 별개로 결과에서 다시 계산한다. 실패 시 조건 완화/전체 방 수 증가/필수 제외를 하지 않는다.

## 11. 간선 검사 예제

좌표와 기본 간선:

```text
S(0,0)-A(1,0)-B(2,0)-C(2,1)-D(1,1)-Boss(0,1)
                                      |
                                    Q(1,2)-E(2,2)
```

문자 그림의 선은 논리 간선이며 실제 격자 배치는 좌표를 따른다. Boss는 외길, 최소 거리 5로 지정한다.

| 후보 연결 | 예상 결과 |
| --- | --- |
| A-D | 두 끝이 보스가 아니어도 보스 거리 5→3. 거절 |
| S-Boss | 보스 차수 1→2. 거절 |
| C-E | C-D-Q-E 사이 사이클 생성. 보스 거리/외길 유지하므로 채택 가능 |

이 예제는 [검증 명세](IMPLEMENTATION_AND_VALIDATION_KO.md)의 순수 그래프 시험 입력으로 사용한다.

## 12. 실패 결과와 비용

단계 코드는 `InputInvalid`, `RequiredPathBlocked`, `RoomBudgetReached`, `NoExpansionCoordinate`, `BrokenParent`, `RequiredTopologyMismatch`, `NoGroupCandidate`, `ConditionalMinimumUnfillable`, `VariantMaximumReached`, `SearchBudgetExceeded`, `Cancelled`로 구분한다. 한국어 원인과 실제 대상 ID를 함께 기록한다.

한 시도의 BFS는 O(방+간선), 후보 생성은 O(방×4)다. 배정은 조합 탐색이므로 최악 비용을 방 수만으로 보장하지 않고 단계 예산으로 제한한다. 비동기 실행과 별개로 예산/취소가 실제로 지켜지는지 성능 검사를 수행한다.
