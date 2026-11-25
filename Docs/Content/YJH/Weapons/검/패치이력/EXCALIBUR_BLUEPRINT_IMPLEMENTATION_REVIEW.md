# 엑스칼리버 — 기존 노드 기반 Blueprint 제작 점검

> 2026-10-30 문서 구분: 아래는 당시 시안·설계·수정·검증 기록이다. 현재 규칙/공유 상태는 [무기 현재 기준](../../../../Weapons/검/README.md)을 우선한다. 옛7초 계승/반동·30스택·칼리번 미제작·장판1초 검사·A1S 수정 대기는 현행 조건이 아니다. 최근 후속은 외부HTML과 모두 동기화되지 않았다.

> **2026-10-12 후속 제작:** 이 문서의2026-10-11 조사/설계 기록 이후 실제 무기 BP·DA·아트·UI·시험 맵을 저장했다. 최신 에셋/함수/수명·후속 연동/시험 결과는 [Blueprint 사용 안내](../제작가이드/EXCALIBUR_BLUEPRINT_USAGE_KO.md)를 따른다. 원탁 기사검 폭75cm·왕의 일격 반경250cm는 사용자 승인 시험값으로 적용했다. 과거 ‘게임에셋 미수정/실제 플레이 후속’ 문구는 당시 수행 범위이며 현재 제작 상태로 해석하지 않는다.


기준일: 2026-10-11 · 작업 브랜치 feature/excalibur · 추가 C++ 없이 콘텐츠 BP/DA로 제작하는 계획.

[확정 기능 계획](EXCALIBUR_IMPLEMENTATION_PLAN.md) · [제작 기준 HTML](../../../../../../Weapon_Design_Gallery/ImplementationGuide/index.html#blueprint-review) · [문서·공개 노드 조사 목록](../../../../../../Weapon_Design_Gallery/ImplementationGuide/Sources/blueprint_system_review_audit.json)

## 1. 결론과 점검 범위

현재 합의한 무기는 기존 AR 노드와 엔진 Blueprint 노드로 제작할 수 있다. DA와 무기 런타임 BP가 대부분의 규칙을 담당한다. 스프라이트 이동, 발사된 검, 장판, 액션 종료 후 격발, 드롭 후에도 남는 추가 피해/시간 복구는 콘텐츠 보조 Actor가 담당한다. 캐릭터 부모 클래스나 Foundation C++를 수정하지 않는다.

2026-10-11 사용자 후속 결정:

- 2스킬 차징의 **최종 강인함100을 확정 CC 면역으로 교체**한다. 슈퍼아머는 유지한다. 최종 강인함을 강제로 바꾸는 노드를 새로 만들지 않는다. 격발 후10초 버프의 강인함 Flat+30은 유지한다.
- 3초에 확정한 완충 공격은 드롭·사망에도 격발하도록 독립 Actor로 만든다. 기존 사망은 액터를 즉시 Destroy하지 않으므로 기존 공격자 참조를 사용한다. 실제 플레이어 Actor 파괴 후까지 귀속 피해를 유지하는 대체 공격자/스탯 복제 예외는 추가하지 않는다.
- 복합 피해는 기존 계획대로 두 요청의 한계를 수용한다. 원자적 복합 피해·다중 감속 소유권·가변 비용 합산 시스템은 이번에 추가하지 않는다.

Docs 전체를 조사 대상으로 삼아 현재 가이드, Foundation 설계/카탈로그, 변경·인계 기록, 무기·아트 계획을 대조했다. 공개 Blueprint 함수/이벤트/델리게이트의 전체 목록은 헤더에서 추출했다. 실제 동작 판단에는 아이템 등록/해제, 액션, 피해/추가 피해 큐, DOT, 스탯, 자원, 이동/CC, 시간, 입력, HUD의 구현을 함께 사용했다. 과거 설계의 제안 API는 실제 구현 노드로 취급하지 않는다.

**검증 한계:** 저장된 BP_Excalibur_W/DA_Excalibur의 파일 존재는 확인했으나 에디터에서 바이너리 그래프/디폴트를 열어 검사한 것은 아니다. 이 문서는 구현·컴파일·실제 플레이 완료 보고가 아니다. 조사 JSON의 파일 해시는 조회 범위를 재현하는 자료이며 모든 조합의 정상 동작을 보증하는 테스트 결과가 아니다.

## 2. 만들 객체와 역할

기존 경로를 재사용한다. 아래 보조 BP 이름은 제작 제안이며 아직 생성된 에셋이 아니다.

```text
Content/Game/Objects/Items/Weapons/Excalibur/
  DA/DA_Excalibur                  기존 ARItemDefinition
  RunTime/BP_Excalibur_W           기존 무기 런타임; 부모/그래프는 제작 시작 때 확인
  Actors/BP_Excalibur_OwnerEffects 일반 Actor; 플레이어별 하나
  Actors/BP_Excalibur_Visual       일반 Actor; 손의 검/룬/열기/연출
  Actors/BP_Excalibur_Attack       일반 Actor; 실행별 판정/원탁/확정된 완충 공격
  Actors/BP_Excalibur_MagicSword   일반 Actor; 대기/회전/독립 비행
  Actors/BP_Excalibur_GroundField  일반 Actor; 발동 지점의 독립 불 장판
  UI/WBP_ExcaliburState           콘텐츠 전용 위젯
```

무기 런타임의 부모는 ARLoadoutItemInstance다. UObject이므로 Actor의 Event Tick·컴포넌트·Timeline을 가진 것처럼 그래프를 설계하지 않는다. 승인된 Execute Item Skill, 등록/해제, 입력 해제/취소, 전용 타이머와 BP 함수로 콘텐츠 규칙을 만든다. Actor 보조 BP가 매 프레임 외형과 이동을 갱신한다.

DA에는 기존 Identity/Display/Default Stat Modifiers/Skill Definitions/Runtime Behavior Class/UI State Display Definitions를 설정한다. 현재 DA에 충전·검 궤적·룬 마스크 자동 실행 필드는 없다. 연출 참조, 시험 치수, 시각 곡선은 런타임/보조 BP의 편집 변수에 둔다. 기본 무기 스탯은 미정 상태를 유지한다.

OwnerEffects는 플레이어의 공통 스탯·자원을 복제하지 않는다. 2스킬 버프의 P/F·추가 온힛 구독, 계승 상태·종료 시각·이전 World 배율·반동, 정확한 자기 효과 핸들만 관리한다. 등록 시 같은 클래스와 Get Owner가 같은 기존 Actor를 찾아 연결하고 없을 때만 생성한다. 플레이어 BP에 새 컴포넌트를 영구 추가할 필요는 없다. Actor Owner 지정만으로 사망·액션 취소가 자동 전달된다고 가정하지 않고 Health.OnDeath/Actor 종료를 구독한다.

아발론 카운터·능력치 자체는 플레이어 대상 일반 스탯 수정치로 남긴다. OwnerEffects의 정수 변수가 유일한 원본이 되어서는 안 된다. 드롭 시 보유 효과/손의 검은 정리하지만 OwnerEffects와 이미 독립 실행한 Attack/MagicSword/GroundField를 일괄 Destroy하지 않는다.

기사검은 공통 Attack Actor 안의12개 시각 컴포넌트와 검별 실행 데이터로 구현한다. 기사마다 별도 AI·공격 BP12개를 만들 필요가 없다. 필요할 때만 시각 인스턴스를 생성한다.

## 3. 실제 사용할 노드와 연결 대상

다음 AR 이름은 현재 공개 선언에 존재한다. 표의 콘텐츠 함수 이름은 이후 절에서 따로 제안한다.

| 기능 | 노드/이벤트 | Target·핵심 핀·결과 |
| --- | --- | --- |
| 소유자/정의 | Get Item Owner / Get Item Definition / Is Registered | 런타임 Self. Actor/DA/등록 Bool |
| 시작/해제 | On Item Registered / On Item Unregistered | 런타임 이벤트. 해제 Reason을 받고 자기 구독·보유 상태 정리 |
| 사용 사전 조회 | Can Execute Item Skill | 런타임 오버라이드. Skill Id → Bool/Failure Tag, 부작용 금지 |
| 승인 실행 | Execute Item Skill | Skill Id/Action Handle. 이미 승인된 액션을 다시 Try Start하지 않음 |
| 차징 해제 | On Item Skill Input Released / Input Cancelled | 원래 실행 Skill Id/Action Handle. 새 사용 요청이 아님 |
| 실제 취소 | On Item Skill Cancelled | 원래 실행 핸들/Reason. 정상 End 통지와 구분 |
| 액션 종료/조회 | End Action / Is Action Active | 소유자의 Action Component + 받은 Handle |
| 순차 대기 | Action Delay | 활성 Handle의 시간 그룹. Completed/Cancelled 구분 |
| 예약 | Set Action Timer by Event / Set Item Timer by Event | 각각 Action Component+Handle / 런타임 Self. Event/Time/Looping/Time Group/Success/Timer Handle |
| 행동 구간 | Set Action Other Skill Rules / Set Action Roll Blocked | 자신의 Handle, 허용/취소 Bool |
| 액션 보호 | Apply Action Super Armor / Apply Action CC Immunity / Apply Action Stat Modifier | Action Component+Handle+Spec. End/Cancel 자동 회수 |
| 일반 효과 | Apply Stat Modifier / Remove Stat Modifier / Remove Stat Modifiers By Source | 실제 대상 Player Actor. Spec 또는 정확한 Handle/Category+Source Id |
| 보유 효과 | Apply Item Stat Modifier / Remove Own Item Modifier | 런타임 Self. 드롭/해제 시 회수 |
| 스택 조회/소비 | Get Stat Modifiers By Source / Remove Stat Modifier Stacks | Player, Category, Source Id; Stack Count/Removed Count/Success |
| 최종 스탯 | Get Final Stat / Get Stat Breakdown | 실제 Actor, Stat Type. float 또는 계산 구성 |
| 쿨타임 계산 | Calculate Skill Cooldown | Player, Base/Minimum, 공속/쿨감 적용 Bool, Success |
| 현재 쿨타임 설정 | Set Item Skill Cooldown | 런타임 Self, 로컬 Skill Id, 정확한 초. 공속/쿨감 재적용 없음 |
| 쿨타임 조회 | Get Registered Skill UI Data / Get Skill Cooldown State | Loadout Component. Instance Id/Skill Id에 맞는 Registered Handle 선택 |
| 현재 자원 | Get Current Resource | Player, Health/Mana/Stamina → Bool/Current/Maximum/Ratio |
| 소비/회복 | Try Consume Mana / Restore Health / Mana / Stamina | Player+Amount+Source. 소비 Bool/New Mana, 회복 실제 Amount |
| 실드 | Apply Shield / Remove Shield | Player+Spec 또는 Handle. Success/New Total/Removed Amount |
| 적 실드 제거 | Clear Shields | 피격자의 Health Component. 성공한 실드무시 타격 후 사용 |
| 사전 대상 | Can Damage Target | Attacker=Player, Target=실제 적, Bool/Failure Reason |
| 피해 | Apply Combat Damage | Request → Damage Result. Outcome/Hit Context/실제 피해 읽기 |
| 화상 | Apply Damage Over Time | Spec → Dot Handle/Success/Failure Reason |
| 경직 | Apply Stagger Damage From Result | 성공 Damage Result, Base Stagger Damage=1, Multiplier=해당 계수 |
| 기절 | Apply Crowd Control | 적 Actor, Stun, Duration1/2, Affected By Tenacity=true, Success/Applied Duration |
| 전역 전투 알림 | Get World Subsystem(ARCombatSubsystem) → Bind On Damage Hit / Received | Hit.Subject=공격자, Received.Subject=피격자. Result.Hit Context도 검사 |
| 자기 돌진 | Request Action Velocity | Player.Movement Control Component, Player의 활성 Handle, XY Direction/Speed |
| 시간 | Get Time Group Seconds / Rate / Set Time Group Rate | World 또는 Player. Set 반환 Bool/실제 Rate 확인 |
| UI 상태 | Set Item UI State | 런타임 Self, DA에 정의한 State Id, Current/Maximum → Bool |
| UI 스냅샷 | Get HUD Snapshot / On HUD Snapshot Changed | Player.UIManager. 등록 스킬·스탯 효과·아이템 상태 자료 |

GetComponentByClass/SpawnActorFromClass/Bind Event/Unbind Event/Set Relative Transform/Set Visibility, Paper2D 스프라이트·플립북, Overlap/Trace/수학/Set·Array·Map/UMG는 엔진 노드를 조합한다. 현재 Source Info는 **Category/Source Id/Display Name** 세 필드다. Source Object 핀이 있는 것으로 설계하지 않는다.

전용 WBP는 HUD Snapshot/런타임 상태와 OwnerEffects 상태를 함께 읽는다. Item UI State는 등록 해제 때 제거되므로 드롭 후에도 유지되는 계승/반동/열기의 유일한 원본으로 쓰지 않는다. 콘텐츠 위젯이 OwnerEffects의 Player Deadline으로 남은시간을 계산하며, 무기 해제는 보유 스킬/충전 표시만 끄고 독립 상태 표시를 조기 종료하지 않는다.

## 4. 전체 실행 흐름과 수명

### 등록

On Item Registered → Player/컴포넌트 조회·유효성 확인 → OwnerEffects 연결 → 아발론 조회/집계 일치 확인 → 벼락0·검0·콤보0·충전0 → Player 충전 회복 시작 → 전투 알림 구독 → Visual 생성/연결.

On Item Registered는 스킬 등록 전이므로 여기서 Set Item Skill Cooldown을 호출해 초기 쿨타임을 만드는 구조를 쓰지 않는다. 등록 스킬 목록은 Loadout의 등록 완료 뒤 조회한다. 기존 계승이 남은 상태의 재획득은 기존 합의대로 계승 취소/시간 복구/반동 없음이다.

### 실행별 상태

Execute Item Skill에서 받은 Handle과 실행 식별자를 하나의 실행 구조체 또는 Attack Actor에 저장한다. Skill Id, 시작 Player 초, 시작 공속, 콤보 분기, Origin/Aim/Range, 단계별 대상 집합, 타격/종료/확정 플래그를 둔다. 동시 실행이 가능한 뒤에는 전역 CurrentAction 하나를 모든 콜백이 공유하지 않는다.

전용 타이머 Event는 인수 없는 델리게이트다. BP의 임의 지역변수가 지연 콜백에 캡처되는 것으로 가정하지 않는다. 실행 Actor의 필드를 읽는 Event를 사용하거나 저장된 실행 Map을 관리한다. 같은 소유자/같은 Event 재예약은 교체되므로 서로 다른 예약을 같은 Event 하나에 무조건 연결하지 않는다.

### 스킬별 함수 분리 — 2026-10-11 사용자 제작 방식 확정

각 스킬은 **Blueprint 함수**로 분리한다. 하나의 Event Graph에 스킬 전체 노드를 길게 연결하지 않는다. 아래 함수 이름은 앞으로 만들 콘텐츠 함수의 제안이며 현재 AR C++ 공개 노드가 아니다. 같은 무기 런타임 안에서 함수로 나누고, 스킬마다 별도 BP 클래스를 복제하지 않는다. 기존 보조 Actor는 검 이동/판정/독립 수명 때문에 유지한다.

#### BP_Excalibur_W의 스킬 진입 함수

```text
Execute Item Skill(Skill Id, Action Handle)
  → Skill Id 분기
    BasicAttack          → StartBasicAttack(Action Handle)
    KnightSwordsmanship  → StartKnightSwordsmanship(Action Handle)
    TorchLight           → StartTorchLight(Action Handle)
    SwordThrow           → ExecuteSwordThrow(Action Handle)
    Liberation           → 계승 상태에 따라
                           StartInheritance(Action Handle)
                           StartRoundTable(Action Handle)
```

Execute Item Skill에는 분기·호출만 둔다. 이 단계는 이미 승인된 사용이므로 함수 안에서 공통 비용/쿨타임을 다시 소비하거나 Try Start Action으로 같은 액션을 다시 만들지 않는다. Can Execute는 별도 조회 함수로 유지하며 실행 부작용을 넣지 않는다. 진입 함수가 반환하는 성공은 **실행 초기화/예약 성공**이고 선딜·격발·후딜까지 모두 끝났다는 의미가 아니다.

| 스킬 | 내부 함수 분리 | 시간과 실행 상태 |
| --- | --- | --- |
| 평타 | StartBasicAttack → StartBasicFirst / StartBasicSecond / StartBasicThird → 타격 함수 → FinishExecution | 콤보/시작 공속/Action Handle을 실행별로 저장. 실제 타격과 실제 종료 시점을 구분 |
| 기사왕의 검술 | StartKnightSwordsmanship → StartSkill1_1S / StartSkill1_A1S / StartSkill1_AA1S / StartSkill1_AAA1S | 부모에서 충전1/예산5/콤보 소비를 한 번 처리. 각 분기에서 다시 소비하지 않음 |
| 횃불빛 | StartTorchLight / HandleTorchRelease / FireTorchNormal / CommitTorchFullAttack | Release/최소1초/완충3초를 같은 실행으로 전달. 완충 독립 Actor 생성 후 End; 독립 .24초 타격은 그 Actor의 함수 |
| 마법검 투척 | ExecuteSwordThrow → TryLaunchHeldSword | 자동 투척도 같은 발사 함수를 사용. 수동 액션 생성/종료와 공유 발사 동작을 분리 |
| 계승 | StartInheritance / ActivateInheritance / EndInheritance | 시작 시전은 액션, 강화/감속 복구/반동 종료 함수는 OwnerEffects 소유 |
| 원탁 | StartRoundTable / PlayRoundStage(Stage Index) / FireKingsStrike / CompleteRoundTable | 기사12개는 공통 단계 함수와 검별 데이터로 처리. 기사마다 그래프를 복제하지 않음 |

타격의 세부는 실행 Actor의 PerformHit 같은 함수에서 **대상 조회 → 중복 확인 → 피해 요청 → 실제 결과 처리**로 나눈다. 공통 판정/피해·자원 회복·보유 검 발사·UI 갱신은 실제로 재사용되는 단위만 함수화한다. 작은 노드 하나마다 래퍼 함수를 만드는 방식은 피한다. 스킬별 Functions Category와 Comment로 구역을 나눈다(예: Basic Attack, Skill 1, Skill 2, Inheritance, Passives, Shared).

#### 함수와 이벤트/예약을 연결하는 원칙

일반 Blueprint 함수에는 Delay/Timeline 같은 잠복 실행을 넣지 않는다. 함수는 초기화·노드 실행·예약 설정 후 바로 반환하고, 지정 시각에 다른 타격/종료 함수를 호출한다.

- Set Action Timer by Event / Set Item Timer by Event는 즉시 예약하는 노드다. 시그니처가 맞는 **입력·출력이 없는 함수**를 Create Event에 연결해 콜백으로 사용할 수 있으므로 모든 타격을 Custom Event로 작성할 필요는 없다. 함수 콜백 역시 실행 Actor의 저장 상태를 읽는다.
- 입력 해제/취소·등록/해제·전투 알림은 기존 이벤트에서 짧은 처리 함수로 전달한다. Actor Tick은 AdvanceExecution/UpdateVisual 함수를 호출하는 입구로 사용한다. Action Delay 같은 비동기 흐름을 쓴다면 이벤트 그래프에서 완료/취소를 처리 함수에 연결한다.
- 함수 지역변수는 예약 이후에도 살아 있는 실행 상태가 아니다. ExecutionRef(해당 실행 Actor), Action Handle, 시작 시각/공속, 조준, 분기, 중복 집합, 완료/취소 플래그는 그 실행의 필드에 저장한다. 동일 UObject의 같은 무인수 콜백에 여러 실행이 공유 변수 하나를 읽게 하지 않는다.
- 후속 함수에는 해당 ExecutionRef를 전달하거나 실행 Actor의 Self를 사용한다. 액션 귀속 단계만 Is Action Active를 검사한다. 이미 확정해 독립된 완충/비행/장판을 원래 액션 비활성이라는 이유로 중단하지 않는다.
- FinishExecution은 해당 실행의 정상 끝에서 End Action을 한 번 호출한다. On Item Skill Cancelled에서 부르는 CleanupCancelledExecution은 이미 취소된 액션의 자기 연출/예약/이동만 정리하며 취소를 다시 요청하지 않는다. OwnerEffects/독립 공격을 전체 정리 함수로 삭제하지 않는다.

예: StartSkill1_A1S는 이번 실행 Actor를 준비하고 Player 타격 시각을 예약한 뒤 반환한다. 그 Actor의 첫 콜백 함수가 첫 베기, 둘째 콜백 함수가 둘째 베기, 종료 콜백 함수가 후딜 종료를 처리한다. 세 함수는 같은 실행 상태를 공유하며 다른 실행의 Action Handle을 참조하지 않는다. 기존 공속·시간·피해·취소 규칙은 바꾸지 않는다.

### 정상 종료/취소/드롭

- 액션 중 예약·자기 돌진·시전 보호는 Action 계열. End/Cancel이 처리한다. 콘텐츠 외형·공격 플래그와 자기 이동 정리는 해당 실행만 처리한다.
- 충전·벼락·콤보·자동 투척은 Item 계열. 해제 시 전용 타이머가 **On Item Unregistered 이전에** 회수된다. 이벤트에서 새 Item Timer로 잔여 효과를 예약하려 하지 않는다.
- 아발론, AA1S 회피, 실드, 격발 버프, 계승/반동은 Player 대상 일반 효과. 액션/아이템 해제와 수명을 분리한다.
- 비행 검·불 장판·확정 완충 공격은 독립 Actor. Action Hitbox로 등록하지 않는다. Register Action Hitbox는 일반 Actor도 액션 종료 때 Destroy하므로 독립 효과에는 맞지 않는다.
- ARActionHitboxActor.InitializeHitbox는 활성 액션과 전투 소유자를 요구한다. 액션 끝난 뒤의 독립 공격을 이 클래스로 초기화하려 하지 않는다. 이 클래스의 Lifetime/엔진 SetLifeSpan은 World 기준이다.
- 원탁은 재시전 액션에 귀속한다. Action 종료/취소 때 검12개·판정·문양을 정리하며 Q의 독립 비행과 혼동하지 않는다.

## 5. 아발론·벼락·검 보유 수

### 아발론: 일반 스탯 노드로 유지

Player에 Apply Stat Modifier, Category=Weapon, Source Id=Excalibur.Avalon.Count, Stack Only=true, Duration=-1을 적용한다. 매 처치 새 그룹1개, 최대100. Get Stat Modifiers By Source.Stack Count를 원본으로 사용한다. 보너스는 별도 Source Id=Excalibur.Avalon.Bonus의 집계값으로 관리하고 최대 보너스는 Excalibur.Avalon.Max로 분리한다.

카운터와 집계 보너스는 아이템 귀속으로 만들지 않는다. 보너스 AP/SP/MaxMana=N, MaxStamina=0.5N, 세 방어력=0.5N; N=100이면 OverallDamageReduction Flat15. 집계 재계산은 자기 보너스만 제거/교체하고 카운터를 지우지 않는다. 여러 보너스의 Stack Group Handle은 첫 적용 핸들을 공유해 UI 스택이 스탯 개수만큼 늘지 않게 한다. Hidden 보너스와 표시 카운터를 구분한다. 등록 때 재조회/복구해 이중 지급을 막는다. 기본 스탯을 바꾸는 Permanent Flat은 조회 가능한 카운터 대용이 아니다.

처치는 On Damage Received의 Result.Killed Target=true와 Hit Context.Attacker=Player로 집계한다. OnHit=false/DOT/원탁 처치도 이 경로에 포함된다. 현재 장착 무기를 확인한 뒤 기록한다. 즉시 삭제된 적을 다시 조회하지 않아도 타격 결과로 판별할 수 있다. 유효한 Player→Enemy 피해 경로였다는 정보와 결과를 사용하며 죽은 Target의 IsValid 실패만으로 보상을 버리지 않는다. 직접 Health.OnDeath와 전역 Received 양쪽에서 같은 보상을 중복 지급하지 않는다. 필요하면 처리 Hit Id로 중복을 막는다. 성장 최대치에 도달하면 불필요한 사망 기록을 계속 쌓지 않는다.

스탯 콜백이 발생할 수 있으므로 재계산 중 Bool 가드/변경 후 재조회로 반복 알림이 스택을 다시 주지 않게 한다. 여러 Apply 노드를 단일 원자적 스탯 거래라고 설명하지 않는다.

### 벼락: 보유 수정치와 전역 온힛

사용 승인된1스킬 Execute에서 Budget=5로 교체. On Damage Hit에서 공격자가 Player인지 확인하고 Budget가 있으면 대상별 유효 온힛마다1회 소비해 최대30으로 증가한다. 다른 아이템 온힛도 인정한다. 별도 Swing 결과 루프에서 벼락을 또 증가시키지 않는다.

카운터는 Item Stack Only/Buff 표시, 능력치 집계는 Hidden Item 수정치다. 공속·이속 배율1+0.01N, OverallDamageAmplification FlatN, DefensePenetration Flat0/20/30/40을 자신의 이전 값과 교체한다. 계승 때 자체 관통은50으로 교체하며40+50으로 합치지 않는다.

On Damage Received에서 Subject=Player, Hit Context.Health Damage Snapshot>0이면−5. Result.Health Damage 정수 표시값은 쓰지 않는다. 계승 고정 상태면 감소를 건너뛴다. Player10초 비활동 감소는 아이템 시계의 Deadline으로 다시 센다.

### 호숫가의 축복

보유 수의 원본은 대기/회전 MagicSword Actor 배열이다. Flying은 배열에서 뺀다. 검 생성 Bool은 1S/A1S/AA1S의 **Swing별** 최초 성공에만1개; A1S 두 Swing을 분리한다. 여러 대상 성공을 검 여러 개로 바꾸지 않는다. AAA1S/장판/화상에서는 생성하지 않는다.

추가 Magic/Void 피해는 On Damage Hit 수신 시 현재 보유 수와 현재 SP로 SP×0.25×N을 계산한다. 이 이벤트는 루트 피해 함수의 반환 전에 발생하므로 새로 생성될 검은 그 타격의 온힛 수신 이후 배열에 넣는다. 적중 순간의 실제 보유 수를 사용하며 BP 콜백 순서로 새 검을 먼저 끼워 넣지 않는다.

## 6. 피해 요청과 재진입 결과

### AP/SP 스냅샷

발사/원탁 단계 시작에서 Get Final Stat으로 저장한다. 나중 요청할 때 Base Damage=저장 AP×AP계수 + 저장 SP×SP계수, Attack Power Coefficient=0, Spell Power Coefficient=0으로 넣는다. F가 필요하면 여기서 한 번 곱한다. 요청의 기존 증폭/치명타/방어/그로기 계산은 유지한다. 현재 bUseOffensiveSnapshot/OffensiveSnapshot는 BP 요청 핀이 아니므로 연결하지 않는다.

이 방식은 현재 합의한 **AP/SP만 고정**하는 요구를 만족한다. 모든 공격자 스탯·피격자 방어·알림 순서를 완전히 고정하는 기능은 제공하지 않는다. 일반 온힛 추가 피해는 이벤트 때 현재값을 사용한다. DOT는 SP 계수0.25를 유지해 같은 정의로 갱신하고 실제 틱의 현재 스탯을 시스템이 읽게 한다.

### 결과 처리

일반 공격 실행에서 직접 Apply Combat Damage를 호출하면 반환 Outcome=Applied만 성공으로 처리한다. 경직/검 생성/투척 최초 회복/실드 제거는 자기 성공 결과로 한 번 처리한다. 피해 Request의 Apply Groggy Damage에서 그로기는 이미 처리하므로 경직 노드 뒤에 그로기 피해를 또 보내지 않는다.

**On Damage Hit/Received 콜백 안에서 Apply Combat Damage를 호출하면 Outcome=Queued를 반환할 수 있다.** 실제 추가 피해는 외부 요청 처리 뒤에 실행되며 이 반환값에는 최종 성공 결과가 없다. Queued 또는 Failure Reason=Success만 보고 적중 VFX/경직/회복을 실행하지 않는다.

추가 온힛 성분은 Guaranteed Hit=true, Apply On Hit Effects=false, Ignore Damage Name Interval=true로 요청한다. 추가 불/마법 피해에는 별도 경직/검 회복이 없으므로 큐 수락 뒤 별도 타격 후처리를 만들 필요가 없다. 특수 적중 VFX는 실제 On Damage Received에서 Attacker/고정 Source Id/Damage Name을 검사해 성공 결과로 표시한다. 이를 다시 추가 피해 발생 이벤트로 연결하지 않는다. 이벤트의 위치는 Has Target Spatial Snapshot/Target Location Snapshot을 사용한다. Actor 원점 스냅샷이며 접촉점/법선은 아니다.

동일 이름으로 여러 요청이 가능한 경우 VFX는 결과의 Hit Id로 중복 제거하고 타격 시각/대상으로 대응한다. 동적 FName을 매 프레임 생성하는 대신 고정 피해 이름과 실행별 BP 상태를 사용한다. 보유/화상/버프 결과를 다른 무기 효과로 오인하지 않게 출처를 검사한다.

### 완충 복합 피해

원탁은 Void 한 요청에 AP/SP 두 계수를 합칠 수 있으므로 두 속성 피해 요청이 필요 없다. 2026-10-16 사용자 변경으로 원탁13타 OnHit=true, 왕의 일격 AP6+SP6/Guaranteed Critical=true/Ignore Shield=true다. 기존13타 OnHit=false·왕5+5는 이전 규칙이다. [최초 X 완충/반동0 및 검증](EXCALIBUR_ROUND_ONHIT_CHARGES_KO.md).

2스킬 완충은 서로 다른 Fire/Physical이므로 기존8절대로 대표 성분에 OnHit=true, 성공 뒤 나머지 성분에 OnHit=false로 요청한다. 대표 Critical을 두 번째 요청의 확정 치명타에 공유한다. 두 성분 Ignore Shield=true, 의도된 두 요청은 이름 제한을 무시한다. AP 또는 SP가0이면 양수 성분을 대표로 선택한다. 첫 요청의 콜백/추가 피해가 대상 사망을 일으키면 후속 성분은 실패할 수 있다. 경직은 대표 성공 결과로 Base1×5 한 번, 그로기는 성분별 실제 HP 감소/내림이다. 실드 제거는 Applied 확인 뒤 유효 Target.Health에만 수행한다.

공통 Received가 두 번 발생하고 벼락 피격 감소가 성분별인 기존 합의는 유지한다. 정확히 하나의 피격/공통 이벤트로 만드는 것은 현재 API만으로 불가능하다. 이번 콘텐츠는 그 요구를 추가하지 않는다.

## 7. 평타·1스킬과 판정

평타 선후딜·3타 쿨타임 교체·콤보 유지창·후딜 다른 스킬 허용은 기능 계획6절을 따른다. 액션 취소/End 시 자신의 콤보 발동 단계는 유지하고 종료부터 유지창을 센다. 후딜 취소 뒤1스킬이 단계 캡처/소비한 것을 오래된 종료 콜백이 복원하지 않게 실행 세대를 검사한다.

1S/A1S/AA1S 시간은 시작 공속으로 계산한다. 1S 종전1.5초와 외형1.48초는 제작 때 최종 선택할 시험값으로 남긴다. A1S 두 타격의 Actor Set/검 생성 Bool을 분리한다. AA1S는 후퇴 이동과 한 베기를 분리하고 Apply Stat Modifier(Target=Player, Evasion, Duration=1.5, Guarantee Evasion=true)를 사용한다. Affected By Tenacity=false다. 액션 End/드롭으로 일찍 회피가 사라지는 Item/Action 수정치를 쓰지 않는다.

AAA1S는 .6 Player초에 Physical AP1+성공 대상 화상, 1.5초에 별도 Magic SP1+장판 생성+검 회전 시작, End Action이다. 꽂기 뒤 취소면 이미 적용한 물리/화상은 유지한다. 검 회수 .3초는 시각 보간이며 행동 잠금이 아니다. 새 액션이 검의 시각 소유권을 가져가면 회수 예약을 중단한다.

사거리 S와 치수는 Swing 시작 때 저장하고 검풍에도 같은 값으로 적용한다. 팬은 전체250도/좌우125도, 평타 베기200cm×S, AAA 원250cm×S, 2스킬350cm×S다. 준비/남은 잔광에는 판정하지 않는다.

**기존에 AR 부채꼴 판정 노드가 따로 있는 것은 아니다.** 엔진 Overlap으로 후보를 모으고 XY 반경·방향 Dot/각도·높이·벽 Trace를 검사하는 BP 함수로 만든다. 적 Capsule의 크기를 고려해 영역 가장자리에서 몸이 닿는 것도 검사한다. 단순 Actor 원점 거리/각도만 비교하면 큰 적의 가장자리를 누락하므로 별도의 테스트가 필요하다. 수평 긴 캡슐도 지면 선분+반지름/별도 높이로 판단하거나 정렬된 도형 쿼리를 조합한다. 엔진 Capsule Trace의 Half Height를 늘린다고 XY 방향의 검 판정으로 자동 회전하지 않는다.

고속 돌진/투척은 이전→현재 위치를 Sweep/구간 쿼리로 검사한다. 벽의 최초 충돌 거리보다 앞의 적만 처리하고 그 뒤는 제외한다. 적은 Actor 기준 Set으로 중복 제거한다. 순서는 비행 진행 거리로 정렬하며 Pawn의 Block 응답 때문에 첫 적에서 나머지 후보가 잘리는 설정인지 실제 Collision을 확인한다.

자기 돌진은 자신의 활성 Action Handle로 Request Action Velocity를 호출한다. 기절/경직 뒤 취소된 Handle로 속도를 다시 넣지 않는다. 적 넉백에 플레이어 Handle을 넣지 않는다. 경직 성공일 때 적 Character Movement의 Add Impulse/Add Force로 외부 힘을 준다. 기존 Voluntary Movement Only 잠금은 물리를 동결하지 않는다. 목표200/350cm는 마찰/벽에 따른 시험값이며 단순 Impulse만으로 정확한 거리까지 보장할 수 없다. 완충에는 넉백을 추가하지 않는다.

## 8. 마법검·장판·화상

MagicSword 상태는 HeldIdle/HeldOrbit/Flying로 나눈다. 대기 검은 서로 같은 조준 방향/각도를 유지하고, 공격 회전은 정확한 XY 원에서 칼끝을 바깥으로 향한다. 공전 각도는 Player 경과 초로 계산한다. AAA1S 회전5초는 공통 종료 시각을 갱신하고 새 검도 참여한다. 각 검/각 회전의 대상 Set을 분리해 적당 회전1회만 맞힌다.

Q는 보유 Actor 자체를 비행 상태로 바꾸고 배열에서 제거한다. 계승 때 실제로 발사하고 새 검을 보충한다. 발사 시 속성/AP/SP/그룹/시작 시각을 고정한다. 일반World, 황금Player. 속도1800cm/그룹초, 수명2그룹초. Flying은 아이템 등록 상태를 요구하는 업데이트/전용 타이머에서 분리한다. 독립 Actor가 이전·현재 그룹 시각 차로 이동/Sweep/수명을 처리한다. 계승 끝나도 그룹을 바꾸지 않는다.

접촉한 서로 다른 적3명을 처리하면 제거; 회피/무적도 접촉 횟수를 소비한다. 적이 아닌 벽 충돌은 즉시 종료한다. 첫 Applied에서만 Restore Mana10/Restore Stamina15. 검당 회복 완료 플래그를 먼저 설정해 중복 호출을 막고, 실제 회복 반환값이 양수인 자원에만 회복 입자를 붙인다. 자원이 가득 차면 회복량0이며 두 색 입자를 무조건 보여주지 않는다. 소유자가 죽었으면 회복하지 않되 비행은 유지한다.

자동 투척5초는 Item Player 예약, 실제 Q와 같은 등록 스킬 쿨타임을 조회하고 성공 뒤 Set Item Skill Cooldown(SwordThrow,1)을 호출한다. 가짜 입력/새 액션으로 기존 행동을 취소하지 않는다. 발사를 막는 CC는 Status Component의 Is Skill Group Blocked 등 현재 규칙으로 확인한다. Can Execute를 직접 호출해 공통 CC 검사까지 자동 통과했다고 가정하지 않는다. 막힌 회차는5초 뒤 다시 확인한다.

GroundField는 원래 지면 위치/범위에서 World1/2/3초마다 각각 직접 Fire SP0.5를 요청한다. 고정적에게3초 DOT를 거는 것과 달리 각 파동 시 그때 영역에 있는 적을 다시 검색한다. 마지막3초 타격 뒤 삭제하며 Tick이 늦으면 마지막 파동을 먼저 처리하고 만료한다. Action/Item 종료에서 삭제하지 않는다.

화상은 Apply Damage Over Time(Duration2, Tick Interval.25, Dot Name 고정, Refresh Same Name)이다. OnHit=false, Apply Stagger Each Tick=false, Apply Groggy Damage=true. 계수·기간·간격 정의를 고정해 갱신 조건을 만족시킨다. 성공/갱신 때만 VFX 종료 시각을 World+2로 갱신한다. **현재 공개 노드에는 DOT 핸들의 남은 시간 조회가 없다.** 등록 성공 시각과 콘텐츠 정의로 외형 시계를 기록하고, 대상 사망/삭제 및 필요한 Remove Damage Over Time 경로에서 정리한다. 다른 콘텐츠가 DOT만 별도로 제거했음을 매번 자동 감지하는 계약은 없다.

## 9. 2스킬·계승·원탁

### 2스킬

Execute에서 현재 마나를 다시 조회해 min(Current,Max×.5)를 Try Consume Mana로 소비한다. DA Mana는0, 고정 DA 비용은 공통 거래에 맡긴다. 성공 소비량으로 P/F를 기록한다. 자원0이면0비용/위력50%로 허용한다.

시작 즉시 자기 이전 실드 Handle만 Remove Shield → 새 실드 Duration3 적용 → Action Super Armor/Action CC Immunity 적용. 강인함100 보정은 넣지 않는다. 확정 CC 면역은 새 면역 허용 CC 적용을 막는 효과이며 이미 걸린 상태 해제나 강인함 영향을 받는 모든 스탯 디버프 면역으로 확대하지 않는다.

Released에서1초 미만이면 해제 예약 표시 후1초에 일반 격발,1~3초면 즉시 일반 격발. Input Cancelled는 격발 요청이 아닌 취소다. 계속 누르면3초에 bCommitted를 먼저 설정, 독립 Attack 생성/초기화, 차징 End Action. Attack이 원점/방향/Range/P/F를 보관해 .24 Player초 뒤 실행하고 자기 수명이 끝나면 정리한다. 후속 플레이어 액션·CC·드롭·사망은 이 Actor를 취소하지 않는다.

독립 Actor 생성/초기화 성공 여부를 확인하고 실패 출구도 차징 액션을 종료한다. 독립 예약이 확보되지 않았는데 확정 완료라고만 표시하지 않는다. 기존 자동 비용 환급은 없다. 사용자 선호에 따라 특수 사망 예외를 만들지 않고 현재 Player Actor가 남아 있는 기본 사망 경로를 사용한다.

10초 버프는 OwnerEffects에 P/F와 Player 만료시각을 기록하고 일반 Player 스탯 핸들/추가 온힛 구독으로 구현한다. 새 격발에 자기 이전 효과를 교체한다. 일반 스탯 Source Id가 같다고 자동 갱신/비중첩이 되지 않는다. 실드/차징 취소/격발 버프 갱신 시점을 구분한다. 격발 후 강인함+30·경직저항×2·방어력2P·이속1+P/100은 기존 계획 유지다.

### 계승

시전 .3초는 Action 보호/타이머. 성공 뒤 최대체력 회복, OwnerEffects가 이전 World Rate 저장→×.4 수락 확인→상태/일반 Player 버프를 적용하고 최초 액션 End. Rate는0.001~10만 수락되므로 곱한 값의 범위/반환 Bool/실제 Rate를 확인한다. 실패하면 미완성 상태와 자기 효과를 정리하고 실패를 표시한다. 승인 뒤 자동 사용권 환급을 새로 가정하지 않는다.

7초 만료는 OwnerEffects가 Player Deadline으로 처리한다. 감속 변경은 수정치 노드가 자동 되돌리지 않는다. 재시전 승인 시 자연 만료 판정을 무효화하고 원탁 완료5.7초까지 유지한다. 종료 세대를 먼저 무효화한 뒤 기존 Rate 복구/자기 강화 제거/정상 종료 반동을 한 번 처리한다. 사망/실제 취소/재획득 취소에는 반동을 만들지 않는다. 소유자 Actor 종료와 보조 Actor EndPlay에서도 중복 복구를 막는다.

반동 Mana0은 Get Current Resource(Mana)→현재값을 Try Consume Mana로 소비한다. 직접 Mana 변수를 대입하지 않는다. 감소 수정치 -100이 아닌 OverallDamageTakenIncrease Flat100/Duration7, 별도 Debuff 표시다. 용/금색 없는 붉은 위젯으로 남은 시간을 보여준다. 계승 강화와 추가 불 버프는 서로의 효과를 광범위하게 지우지 않는다.

### 원탁

한 재시전 Action Handle에서 검12개+왕의13타+보호를 관리한다. 목표 Actor는 최초 선택, 단계1.3/2.0/2.7에 현재 피격 중심·AP/SP를 조회해 궤적 고정. 왕의 목표는3.25, 피해 AP/SP는4.42. 빈 공간/대상 상실은 기존 마지막 위치 정책이다. 대형 적의 조준은 Capsule 중심을 기본으로 하고 필요할 때만 콘텐츠 Scene Component/태그 또는 BP Interface 기준점을 선택한다. 기존 공통 약점 노드가 있다고 가정하지 않는다.

검별 Actor Set과 공격 활성시각으로13개 논리 타격을 구분하고 시각 잔류 동작에는 추가 피해를 주지 않는다. 2026-10-16 이후 원탁 주 피해는 OnHit=true이므로 벼락/충전 감소/보유 검·불 버프 추가 피해 등은 기존 개별 조건을 따른다. 원탁 고유 회복을 별도로 추가하지 않는다. 정적 기사검12개의 차이는 궤적·색·속도 데이터로 유지한다. 검날 매립, 룬 맥동, 짧은 낙하 잔상, 파편 파장, UI와 분리한 화면 떨림은 콘텐츠 시각 BP에서 구현한다.

## 10. Player 시계와 외형 동기화

현재 Stats/Health/Stagger/Status의 대상 시간은 OwnerNow를 사용한다. 대상이 ARPlayerCharacter이면Player, 그 외Actor이면World다. 따라서 일반 Apply Stat Modifier의 Player 대상 회피/버프 Duration과 실드 Duration은 Player 시간으로 만료된다. 별도 Player 타이머를 만들어 동일 스탯을 무조건 한 번 더 지울 필요는 없다. 추가 피해 구독·열기 표시·시간 배율 복구 같은 **스탯 외 부작용**의 종료는 콘텐츠 책임이다.

새 일반 Actor의 Tick, Timeline, Projectile Movement, SetLifeSpan, PaperFlipbook 자동 재생은 Player 그룹으로 자동 등록되지 않는다. Player 소유라는 이유만으로 보상되지 않는다. 이번에는 보조 Actor가 Get Time Group Seconds(선택그룹)의 경과 시간으로 이동/프레임/만료를 갱신해 재사용한다.

PaperFlipbook은 자동 재생을 멈춘 뒤 경과시간 기반 프레임으로 Set Playback Position In Frames를 호출하거나 동일 시계에 맞춘 재생 구조로 만든다. 검의 위치·각도 곡선도 같은 정규화 진행도로 평가한다. 게임 Pause에서는 두 시계가 멈추므로 타격/회복/만료를 새로 진행시키지 않는다. World Delta Seconds를 Player 시간에 그대로 더하거나 이미 보상한 Player Delta에1/.4를 또 곱하지 않는다.

## 11. 에셋·애니메이션 준비 상태

원본206 PNG, 기록 SHA198건 대조와 크기 검사를 제작 기준 생성기에서 다시 실행한다. 원본·승인 목록은 변경하지 않는다. 기준은32×32 플레이어이며 모든 이미지가32×32라는 뜻은 아니다.

| 분류 | 준비된 자료 | Unreal 제작에 남은 작업 |
| --- | --- | --- |
| 본체 | 봉인v03/칼리번v19/엑스칼리버v18 32×64, 거대v19 128×256 확정 PNG/좌표 | Texture/PaperSprite 임포트, 피벗·1도트 월드 크기·필터/머티리얼 |
| 마법검 | 마나/황금v08 24×40, 대기·회전·비행 좌표/미리보기 | 공유 MagicSword BP, 충돌/Sweep/Player·World 진행도 |
| 기사검 | v03 12종32×64 확정 | 한 공통 연출의12개 참조/궤적·판정 활성 구간 |
| 문양/아이콘 | 문양/UI8종, 아이콘v02 11종32×32 확정 | UMG/바닥 스프라이트 레이어·스킬/상태 연결 |
| 평타/1스킬 검풍 | 네이티브192×192 프레임16+48, 동작 좌표/미리보기 | Sprite/Flipbook·기준 크기·액션 진행도/타격 연결 |
| 룬/검날 열기 | 좌표 마스크/브라우저 합성 및 맥동/입자 규칙 | 현재 검 픽셀 기준 룬3그룹·열기/가드 보호 마스크 Texture 또는 overlay, Material Instance 파라미터. 원본 전체를 붉게 Tint하지 않음 |
| 2스킬 | v06 승인 소닉붐/거대검 출현/넓은 화염 베기 동작·좌표, 현재특수효과v07 | **일부는 JS/Canvas 절차적 렌더링**. 게임용 VFX 프레임/마스크/곡선/머티리얼로 옮겨야 함 |
| 계승/원탁 | v06 승인 궤적/매립/귀환/파장/떨림, 현재특수효과v07 | 기사검 검풍/거대검 오오라·지면클립·파편 등의 엔진 연출. HTML/GIF 자체를 게임 애니메이션으로 송출하지 않음 |
| 특수 적중/회복/보호 | v01 96프레임+8스트립/좌표, 전체 연계 예시 | 외형 검토 상태 유지. 성공 이벤트 기반 Flipbook/BP 입자. 실제 회복량0/무효 피해면 회복·새적중 표시 금지 |
| 캐릭터/공통 상태 | 임시32×32 플레이어, 공통 상태 외형은 별도 담당 | 최종 보행/몸/팔/장착 앵커와 공통 실드/무적/CC면역/슈퍼아머 표현 |
| 음향/카메라 | 원탁 떨림 수치 제안/브라우저 시각 예시 | 공격/차징/격발/회복 SFX와 Camera Shake 에셋/옵션 연결. 현재 승인 게임용 음향 세트는 확인되지 않음 |
| 전용 HUD | DA/UI 상태 데이터 통로, 브라우저 화면 | 충전3칸, 실수 쿨타임, 계승 게이지, 붉은 반동 위젯 실제 구현. 기본 자원 HUD가 이를 자동 생성하는 기능은 없음 |

Content/Game/Objects/Items/Weapons/Excalibur에는 현재 BP_Excalibur_W와 DA_Excalibur 두 파일이 있다. Content/Game/Art에서 엑스칼리버 전용 임포트 세트는 이름/경로 조사상 확인되지 않았으며 자료실의 현재 명세도 unreal_imported=false다. 다른 이름의 바이너리 에셋에 관련 이미지가 들어 있는지까지 판별한 결과는 아니다. **자료실 PNG·동작 좌표 준비와 Unreal 임포트/연결 완료는 다르다.**

정적 검/아이콘을 다시 디자인할 필요는 없다. 마스크·곡선·Flipbook/VFX·피벗을 제작하는 것은 확정 디자인을 엔진에서 재현하는 작업이다. 부족한 그림 전부를 새 대형 PNG로 뽑기보다 기존 원본을 재사용하고 절차적 효과만 옮긴다. 최종 캐릭터가 없어도 임시32×32 몸으로 무기 시험을 시작할 수 있다.

## 12. 실제 제한과 제작 순서

| 항목 | 이번 처리 |
| --- | --- |
| 최종 강인함100 강제 | 현재 보장 옵션 없음 → 사용자 승인으로 차징 확정 CC 면역 사용. 격발 버프+30 유지 |
| 원자적 Fire+Physical | 현재 불가 → 합의된 두 요청, OnHit1회/Received 성분별 한계 유지 |
| 완전 Offensive Snapshot 입력 | BP 핀 없음 → 합의한 AP/SP만 Base Damage로 고정 가능 |
| 런타임 UObject의 Tick/컴포넌트 | Actor 보조 BP로 기존 엔진 기능 사용 |
| Player 독립 투사체/효과 | 그룹 시각으로 수동 진행·프레임·Sweep·만료. 기본 Actor가 자동 보상하지 않음 |
| 사망 후 독립 공격 | 기존 Player Actor가 남으면 유지. Actor Destroy 이후까지 같은 Player 귀속 피해를 보장하는 공통 API는 없음; 대체 공격자 예외 추가 안 함 |
| 고정 넉백 거리 | Impulse는 목표값의 정확한 이동 보장이 아님. 벽·마찰·질량 시험 후 편집 수치 조정 |
| DOT 남은시간/조기삭제 알림 | 공개 조회/제거 이벤트 없음. 성공 적용 시각/정의로 VFX 관리, 외부 제거까지 정확 동기화는 추가 계약 필요 |
| 다중 감속 합성/SaveGame/층 지급 | 현재 범위 밖. 단독 계승/같은 플레이어 Actor/외부 사용권 지급 연결로 진행 |
| 엔진 아트/입력/HUD | C++ 추가 없이 에셋·BP/UMG 설정 필요. 기존 입력 프로필은 바이너리 조회 전 완료로 간주하지 않음 |

1. 기존 BP/DA의 부모·내용·입력 프로필을 에디터에서 확인하고 새로운 보조 BP/테스트 픽업을 만든다. 기존 친구 콘텐츠를 변경하지 않는다.
2. 임시 외형으로 기본 피해 요청·경직·그로기·Actor 중복 제거·부채꼴/긴 판정·벽/Sweep를 먼저 검증한다.
3. 평타/콤보/취소/1스킬 충전·4형태를 연결한다. 검풍/검좌표는 같은 액션 시각에 동기화한다.
4. 아발론 일반 스택, 벼락, 전역 온힛 추가 피해 큐, 마법검3명 접촉/최초 회복/독립 수명, 화상/불 장판을 연결한다.
5. 2스킬 가변 소비/확정 CC 보호/입력 해제/독립 완충/10초 버프 교체를 연결한다.
6. 계승 시계/감속 복구/드롭·사망/원탁13타·재시전 연장·반동을 연결한다.
7. 기존 승인 PNG 임포트와 절차적 VFX/룬·열기 마스크/전용 위젯/음향을 연결한다. 단계마다 실제 플레이 검증을 한 뒤 다음 단계로 진행한다.

## 13. 제작 완료 판단에 필요한 시험

- 평타 선딜/후딜에 Roll/다른 스킬/CC, 콤보 유지창·늦은 종료 콜백, 공속50/100/200과Range0/1/2배.
- A1S 한 타격3적 성공=검1개, 두 타격=최대2개. 캡슐/메시 중복=한 적. AAA 꽂기 뒤 취소=물리/화상만 유지.
- AP/SP 발사 뒤 변경, 현재 보유수 변경, 온힛 추가 피해Queued 처리, 그로기 자동1회, 실드만 피격 시 벼락 감소0.
- 같은 화상 갱신8틱/다른 정의 실패, 장판 마지막3초 파동, 적 사망 즉시Destroy의 Avalon/위치 VFX.
- 투척 첫 실패→후속 성공 회복1회, 총3적 접촉/벽 차단, 회복량0, 드롭·사망 후 독립 비행.
- 2스킬 해제 .5/1/2.99/3초와 같은 프레임Release/완충, 차징보호 End회수, 3초 이후CC/드롭/사망에도 .24초 격발1회.
- 2스킬 저마나 재사용의 자기 버프/실드 교체, 다른 출처 보호막 보존, 10초 열기/추가 피해의 드롭 후 수명.
- World1/.4, Player1, Pause/복귀; 일반 검World2초와황금검Player2초, 독립 격발Player.24초, 기간 중속도변경.
- 계승7초 직전재시전→원탁 완료까지유지, 목표소멸/대형적/빈공간/벽/13타중복, 5.7초정상반동1회, 취소/사망/재획득복구반동0.
- UI: 충전≠사용쿨타임, 계승게이지≠자연만료 판정, 드롭 후 남는상태, 특수효과 실제 성공, UI를흔들지 않는카메라떨림.

이번 점검은 문서·공개 API·소스/아트 자료 대조다. 위 게임 시험은 아직 수행하지 않았다. 기존 공통 자동 검사93건 등 과거 문서의 성공 기록을 새 무기 검증 결과로 재사용하지 않는다. Git 커밋/푸시·게임 버전·Source/Content/Config는 변경하지 않는다.
