# 적 담당 작업 정리 (하희찬)

기준일: 2026-10-08, 저장소 main `8124660`(0.2.0 반영) 기준. 아래 원문을 요약한 것이며, 원문과 코드가 다르면 **현재 코드·에셋을 확인**하고 차이를 보고한다.

- 공통 규칙: [AI전용.md](../../../AI전용.md) 7·8장, [TEAM_DEVELOPMENT_RULES.md](../../../TEAM_DEVELOPMENT_RULES.md)
- **수정 위치 색인(먼저 볼 것):** [ENEMY_BP_MAP_KO.md](ENEMY_BP_MAP_KO.md) — 에셋·함수·변수·증상별 수정 위치, 변경 기록
- hhc 가이드: [적 전체](ENEMY_BLUEPRINT_CREATION_GUIDE_KO.html) · [디테일 설정](ENEMY_DETAILS_GUIDE_KO.html) · [이동](ENEMY_MOVEMENT_GUIDE_KO.html) · [액션](ENEMY_ACTION_GUIDE_KO.html) · [테스트 적 안내](TEST_ENEMY_BLUEPRINT_KO.md)
- 관련: [이동 주의점](../precautions/ENEMY_MOVEMENT_CHECKLIST_KO.html) · [적 스폰](../environment/ENEMY_SPAWN_GUIDE_KO.html) · [CC·경직](../common/CC_STAGGER_GUIDE_KO.html) · [피해 공식](../common/DAMAGE_NODES_FORMULA_GUIDE_KO.html) · [액션 생명주기](../precautions/ACTION_LIFECYCLE_GUIDE_KO.html) · [시간 그룹](../precautions/TIME_GROUP_GUIDE_KO.html) · [전체 노드 검색](../common/BLUEPRINT_NODE_SEARCH_KO.html)
- 폴더 규칙: `Content/Game/Objects/Characters/Enemies/폴더 설명!.md`, `_Template/폴더 설명!.md`, `Content/Game/Art/Characters/Enemies/폴더 설명!.md`

---

## 1. 담당 범위와 금지 사항

- **적 콘텐츠는 Blueprint로 만든다.** 특정 적 전용 C++ 클래스·Foundation 분기를 추가하지 않는다. 공통 기능이 꼭 필요하면 기존 API로 안 되는 이유와 변경 범위를 먼저 설명하고 담당자와 합의한다.
- 공통 스탯·HP·실드·상태·액션의 내부 값을 직접 대입하거나 별도 변수로 중복 소유하지 않는다. **공개 AR 노드**로 읽고 바꾼다.
- **NavMesh 생성·관리는 맵 제작자 담당.** 경로가 없어 안 움직이면 맵 제작자에게 문의하고, 적 작업 중 맵 NavMesh를 임의로 바꾸지 않는다.
- 키(IA/IMC) 추가·변경은 **이정환**에게 문의한다.
- 기존 플레이어·GUN·맵·유물 에셋은 요청 없이 수정하지 않는다. 같은 BP·DA·맵을 여러 명이 동시에 수정하지 않도록 담당을 정한다.
- 노드·핀은 가이드나 기억이 아니라 **공개 헤더/구현에서 확인**한다(`Source/Action_RogueLike/Public/Foundation/...`, `AI/ARAIController.h`). 존재하지 않는 노드를 만들어 내지 않는다.
- Git: main 직접 푸시·강제 푸시 금지. 작업 브랜치 → `update` PR. 적 추가는 **MINOR**(예: 0.2.0 → 0.3.0), 공통 보강·버그 수정은 **PATCH**. `ArtSource`·`Saved`·`Intermediate`·`Binaries`·`DerivedDataCache`는 커밋하지 않고, 바이너리는 LFS를 따른다.

## 2. 폴더 배치

```text
Content/Game/Objects/Characters/Enemies/[적ID]/
├─ Art/Textures/ Sprites/ Flipbooks/ Materials/ FX/ Icons/
├─ Blueprints/
├─ Data/
└─ AI/            ← 실제 AI 에셋이 필요할 때만
```

- Sprite Sheet → `Art/Textures`, 추출 Sprite → `Art/Sprites`, Flipbook → `Art/Flipbooks`. 원본 PNG/Aseprite는 루트 `ArtSource`(Git 제외).
- 여러 적이 같이 쓰는 FX/머티리얼은 `Content/Game/Art/Shared`, 테스트 전용은 `Content/Game/Tests`.
- 에셋 이동은 **Unreal 이동 기능**(참조 갱신)으로 한다. `__ExternalActors__`에 직접 에셋을 만들지 않는다.
- 현재 예제: `Enemies/Test_1/BP_TestEnemy`, `Enemies/Test_1/Data/DA_TestEnemy_GroggyStun`.

## 3. 새 적 BP 디테일 설정 체크

| 선택 위치 | 항목 | 기준 |
| --- | --- | --- |
| 새 BP 부모 | — | `ARBaseEnemy` (일반 Actor + Enemy 태그로는 전투 기능 없음) |
| 클래스 디폴트 → Character | Combat Team | **Enemy** (EditDefaultsOnly — 맵 인스턴스가 아니라 BP에서) |
| 클래스 디폴트 → Pawn | AI Controller Class / Auto Possess AI | `ARAIController` / `Placed in World or Spawned` |
| 클래스 디폴트 → Pawn | Auto Possess Player | Disabled (켜면 AI 빙의 무시될 수 있음) |
| Stats Component → Base Stats | MaxHealth / MoveSpeed / AttackPower | 원형 기본 100 / 600 / **0(항목 없음)** → 직접 입력 |
| Stagger Component → Groggy | Use Groggy Gauge | 그로기 쓰는 적만 켬 (기본 false) |
| Stats Component → Base Stats | MaxGroggy / GroggyRecoveryDelay / GroggyRecoveryPerSecond / GroggyDamageResistance | 그로기 사용 시 MaxGroggy **양수** 필수, 나머지 기본 0 |
| Health Component | Start At Full Health / Damage System Enabled | 기본 true 유지 (끄면 체력 0 시작 / 피해 거절) |
| Character Movement → Planar Movement | Constrain to Plane / Snap to Plane at Start | 원형은 true. **바닥 보행 적은 끄는 것부터 확인** (테스트 적도 해제함) |
| Character Movement | Max Walk Speed | 직접 바꾸지 말고 Stats의 MoveSpeed로 |
| Capsule | Half Height / Radius / Collision | Pawn 프리셋, 바닥·벽 Block 유지, **No Collision 금지**. Actor 위치=캡슐 중심 |
| Sprite / 외형 Mesh | 리소스·스케일·충돌 | 외형 크기 ≠ 캡슐 크기. 순수 외형은 No Collision 검토, Simulate Physics 끔 |
| 클래스 디폴트 → Actor Tick | Start with Tick Enabled | Event Tick으로 판단하면 켜져 있는지 확인. 상속 컴포넌트 Tick은 끄지 않음 |
| Stagger / Status Effect | Can Be Staggered / Immune Status Tags | 경직만 제어 / Stun 면역 시 그로기 자기 기절도 실패할 수 있음 |

클래스 디폴트를 바꿔도 **맵에 배치된 인스턴스의 개별 덮어쓰기**가 우선할 수 있다.

## 4. 그래프 흐름 (기본 패턴)

```text
[상시 판단: Tick 또는 일반 Timer]
  대상 유효·생존 → Can Basic Move → 공격 중인지(Is Action Active) 검사
  ├─ 사거리 밖: Get Controller → Cast To ARAIController → AR AI Move To Actor (주기 제한)
  └─ 사거리 안: 정지 → Try Start Action → Success면 Handle 저장
[공격: 같은 Handle]
  Set Action Timer by Event (또는 Action Delay)
  → Event 콜백/Completed: 대상·거리 재검사 → Apply Combat Damage → (필요 시) Apply Stagger Damage From Result
  → 맞음·빗나감·실패 모든 출구에서 End Action
[취소] Event On Action Cancelled: 핸들 비교 → 자체 Bool·연출·일반 Timer 정리 (End Action 재호출 금지)
```

### 이동
- **경로 추적**: `AR AI Move To Actor / Location`. Target은 적 Actor가 아니라 **ARAIController**. 반환값(Failed / Already At Goal / Request Successful)은 **요청 수락**이지 도착이 아님. 매 Tick 재요청하지 말고 주기(테스트 적은 0.25초)를 둔다.
- **직선 입력**: `Request Basic Move`(Target=Movement Control Component). 매 프레임 반복 필요, 장애물 우회 없음.
- **돌진**: `Request Action Move / Velocity` + 활성 Action Handle.
- CC(경직·기절)가 생기면 ARAIController가 경로를 멈춘다. **풀려도 자동 재개되지 않으므로** 판단 루프가 다시 요청한다.
- AI 경로 중단은 Controller의 `Stop Movement`, 속도 정지는 `Stop Movement Immediately`. `Set Actor Location`·`Add Movement Input`으로 CC 규칙을 우회하지 않는다.
- 이동 실패 시 Output Log의 `LogARFoundation` `[AR 이동:원인]` (NoPawn / InvalidGoal / NoNavMesh / StartOffNavMesh / GoalOffNavMesh / MoveFailed) 확인.
- 거리 단위 cm(300 = 3m), 평면은 XY. Acceptance Radius ≠ 공격 거리.

### 액션·타이머
- 적은 아이템과 달리 **직접 `Try Start Action`**. 비용·쿨타임·패턴·타깃 선택은 자동이 아니라 적 콘텐츠 책임. 같은 적의 일반 공격 중복도 자동으로 막지 않으므로 `Is Action Active`로 검사.
- `Status.Result`를 enum `Success`와 비교(숫자 0 하드코딩 금지). 실패 핸들로 대기/효과 시작 금지.
- Request: `Block Basic Movement While Active`(정지형 선딜), Cancel Rules(`Cancel On Stagger/Stun` 기본 true), `Is Roll Action`=false. 아이템 ID 칸은 비워 둔다.
- 공격 예약은 **Set Action Timer by Event**(액션 종료·취소 시 자동 Clear). 흰 실행 출력은 "예약 직후"이므로 효과는 Event 콜백에. `Action Delay`는 **Completed**에 공격, Cancelled는 정리만. 일반 `Delay`/`Set Timer by Event`는 수명 귀속이 없어 수동 정리 필요.
- `Set Item Timer by Event`는 아이템 전용이라 적에 사용 불가. 상시 판단 루프를 공격 액션에 묶지 않는다(공격 취소 시 판단까지 멈춤). 일반 Timer는 EndPlay에서 Clear.
- 시간 그룹: 적의 이동·공격·쿨타임·타이머는 **World** 권장. Pause 시 World/Player 모두 정지.
- 행동 중에만 유지할 효과: `Apply Action Stat Modifier / Super Armor / CC Immunity`(액션 종료 시 회수).

### 피해·판정
- 피해는 반드시 `Apply Combat Damage`(엔진 Apply Damage 금지). 공격력 비례면 Base Damage=0, Attack Power Coefficient=배율. `Return Value`(Damage Result)로 실제 성공 확인.
- 단일 대상 XY 거리 검사는 그 대상만 맞힘. 다중 대상은 Overlap/Trace 후보 → 중복 제거 → 높이 정책 → `Can Damage Target` → 각각 피해.
- 같은 Damage Name 재피격 제한 기본 0.2초.
- 히트박스: `ARActionHitboxActor` 자식 + `Initialize Hitbox`(액션 등록 포함). 등록된 Actor는 End Action 때 같이 삭제되므로, 발사 후 남아야 하는 투사체는 등록하지 말고 독립 수명을 구현.
- `Draw Debug Circle`은 개발용 표시이지 판정·정식 연출 아님.

## 5. 그로기·CC·사망

- **최신 규칙(0.1.6 이후)**: 피해 Request의 `Apply Groggy Damage`(기본 true)가 실제 HP 감소량 기반으로 그로기를 **자동** 적용한다. 그로기 = floor(실제 HP 감소 × (1+GroggyDamageAmplification/100) × (1−GroggyDamageResistance/100)). 실드 피해는 제외.
- `Apply Stagger Damage From Result`는 이제 **경직만** 적용(구 BaseGroggyDamage 핀 제거). 예전 핀에 값/선이 있던 BP는 노드 갱신 후 정리·컴파일.
  - ⚠ [TEST_ENEMY_BLUEPRINT_KO.md](TEST_ENEMY_BLUEPRINT_KO.md)의 "양수 Base Groggy Damage를 연결해야 그로기가 깎인다"는 **구 규칙**이다.
- DOT의 `Apply Stagger Each Tick`은 경직만 제어. 그로기만 줄 DOT는 경직 체크를 끈다.
- `On Groggy Gauge Depleted`는 알림일 뿐 **자동 기절 아님**. 소진 후 자연 회복·추가 차감이 멈추므로 `Reset Groggy Gauge`(-1 = 최대치)로 복구해야 한다.
- 자기 기절: `Apply Crowd Control`(Target=Self, CC Type=Stun, Duration) → Success면 Return Value를 `GroggyStunHandle`에 저장. 정확한 고정 시간이면 Affected By Tenacity 해제. CC 면역으로 **실패했을 때의 복구 분기**도 만든다.
- 정확한 기절 종료 복구는 `Event On Status Removed`에서 `Status.Handle.Id == GroggyStunHandle.Id`일 때만 → 생존 확인 → `Reset Groggy Gauge(-1)` → 판단/경로 재요청. (테스트 적은 Delay 후 Reset이라 조기 해제 시 어긋날 수 있음)
- CC 이동 잠금은 자발 이동만 막고 외부 Add Force/Impulse·중력은 막지 않는다.
- 강인함·슈퍼아머·CC 면역은 서로 다른 기능.
- `On Character Death`는 알림이지 **자동 Destroy 아님**. 공통 처리(액션 취소·이동 잠금·상태 정리) 후 호출. 즉시 삭제면 `Destroy Actor(Self)`, 연출 후 삭제면 공격 불가 상태 유지.
- 직접 이벤트(On Character Death / On Groggy Gauge Depleted / On Shield Broken / On Damage Applied / On Action Cancelled / On Status Removed)와 Bind 디스패처에 **같은 처리를 중복 연결하지 않는다.**
- `On Shield Broken`은 총 실드 양수→0(피해/수동 제거)일 때만. 시간 만료는 제외.
- EndPlay에서 자체 Timer·자신이 Bind한 구독만 정리(Unbind All 금지). 정리는 중복 호출에 안전하게.

## 6. 스폰

- 적 BP = 한 개체의 행동, **스포너 Actor** = 언제·어디·몇 마리·최대 수·재시도.
- `Spawn Actor from Class`(Class=적 BP 클래스, DA 아님) → `Is Valid` → 성공한 것만 목록에 등록. Collision Handling Override와 실패 경로를 정한다. 캡슐이 바닥에 묻히지 않는 위치, 경로 적은 NavMesh 위.
- 확률은 시도당 한 번 `Random Float in Range(0,1)` → Branch(Tick마다 검사 금지). 여러 종 중 하나는 가중치 누적 추첨(후보별 Branch 금지).
- 스포너 주기는 일반 `Set Timer by Event` + EndPlay Clear. 살아 있는 수와 월드 Actor 수를 구분하고 사망·Destroy 중복 차감 금지.

## 7. 증상별 빠른 점검

| 증상 | 확인 |
| --- | --- |
| 안 보임/안 움직임 | 배치·스폰, 외형 리소스, Actor Tick, AI 소유·Cast 성공, MoveSpeed>0, Can Basic Move, NavMesh(맵 제작자), 캡슐·평면 스냅 |
| 벽에서 멈춤 | 직선 입력인지 → 경로 이동 필요 |
| CC 뒤 추적 안 돌아옴 | 경로 재요청, 남은 잠금, 고정 Bool |
| Tick마다 공격 중첩 | 시작 전 Is Action Active, 핸들 저장 |
| 선딜 없이 즉시 피해 | 예약 직후 출력에 연결했는지 / Completed 사용 |
| 취소됐는데 늦게 피해 | 일반 Timer → Set Action Timer by Event로 교체 |
| 공격 후 계속 못 움직임 | 빗나감·타깃 소멸 출구의 End Action 누락 |
| 그로기 안 줄음 | Use Groggy Gauge, MaxGroggy>0, 실제 HP 피해인지, Apply Groggy Damage 체크, 저항 |
| 기절 뒤 게이지 0 고정 | 성공 핸들 저장·Status Removed 비교·Reset |
| 플레이어 공격이 안 들어감 | Combat Team=Enemy, Damage System Enabled |
| 죽어도 남음 | On Character Death → Destroy 연결 |

## 8. 검증과 보고

- UCLASS/UFUNCTION 등 C++ 반영 변경은 저장·에디터 종료·정식 빌드(`Scripts/build_editor.ps1`)·재시작으로 확인. Live Coding/BP Compile만으로 반영됐다고 하지 않는다.
- 정상 공격뿐 아니라 빗나감·연타·도중 CC(경직/기절)·그로기 소진/기절 실패/조기 해제·사망·삭제·레벨 종료·Pause를 확인. 자동 테스트만으로 화면·장애물 우회·패키지까지 검증했다고 하지 않는다.
- 완료 보고: 수정한 BP·DA·위치 / 콘텐츠 vs 공통 시스템 범위 / 효과·예약의 소유자와 정리 책임 / 실행한·안 한 검증 / 알려진 문제·담당자 판단 필요 사항 / Git 변경 여부. 설명은 "어떤 BP의 어떤 노드의 어떤 핀"까지 구체적으로.
