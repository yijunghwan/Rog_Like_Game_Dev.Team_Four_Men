# 적 BP 수정 지도 (하희찬)

> **용도:** "이걸 고치려면 어느 BP의 어느 함수를 열어야 하나"를 바로 찾기 위한 색인입니다.
> 만드는 순서·노드 연결은 [기본적_고블린_제작순서.html](기본적_고블린_제작순서.html), 기획은 [ENEMY_CONCEPT_DESIGN_KO.html](../../Content/Enemies/ENEMY_CONCEPT_DESIGN_KO.html)에 있습니다.
> **갱신 규칙:** 기능이 플레이로 확인되거나 구조·이름·변수가 바뀌면 이 문서의 해당 표와 맨 아래 **변경 기록**을 같은 날 고칩니다. 실제 에셋과 다르면 에셋이 기준입니다.
>
> 최종 갱신: 2026-10-16 (주술사 4속성 완료 시점)

경로 기준: `Content/Game/Objects/Characters/Enemies/` (아래 표에서는 생략)

---

## 1. 에셋 목록

| 에셋 | 위치 | 부모 | 역할 |
|---|---|---|---|
| `BP_EnemyBase` | Blueprints/Base | ARBaseEnemy | **모든 공용 로직**: 판단 루프·공격 모듈·전조·판정·투사체·돌진·도약·콤보·장판·투척·토네이도·바라보기 |
| `BP_Melee_Base` | Blueprints/Base | BP_EnemyBase | 근접 공용: 선딜 부채꼴 전조 → 발동 `SpawnMeleeHitbox` |
| `BP_Archer_Base` | Blueprints/Base | BP_EnemyBase | 아처 공용: 조준선. **발사는 안 함**(자식이 직접) |
| `BP_Slime_Base` | Blueprints/Base | BP_EnemyBase | 슬라임 공용: 돌진 |
| `BP_EnemyHitbox` | Blueprints/Base | ARActionHitboxActor | 근접 판정(부채꼴/원). 기절 옵션 `StunDuration` |
| `BP_EnemyProjectile` | Blueprints/Base | Actor | 화살·파이어볼. 화상 옵션 `BurnCoef` |
| `BP_EnemyTelegraph` / `BP_EnemyTelegraphLine` | Blueprints/Base | Actor | 바닥 전조(부채꼴·원 / 직선) |
| `BP_GroundZone` | Blueprints/Base | Actor | 바닥 장판: 지속 피해, 독 게이지 보고, **둔화 옵션** |
| `BP_Tornado` | Blueprints/Base | **BP_GroundZone** | 장판 + 전진 + 끌어당김 |
| `BP_EnemyLobShot` | Blueprints/Base | Actor | 물 공 **외형만**(포물선 비행 후 삭제, 판정 없음) |
| `BP_PoisonGauge` | Blueprints/Base | Actor | 독 게이지(레벨에 1개, 모든 독 장판 공유) |
| `S_EnemyAttack` | Data | 구조체 | 공격 1개 데이터(AttackId, 사거리, 선딜/후딜, 쿨, 계수, DamageName, DamageAttribute, bShowTelegraph…) |
| `M_GroundZone` / `M_EnemyTelegraph(_Line)` | Data | 머티리얼 | 장판 데칼 / 전조 |
| `FB_Enemy_Temp` | Data | Flipbook | 그림 없는 적 임시 몸통 |
| Ch1 `BP_Goblin` | Ch1 | BP_Melee_Base | 값만 |
| Ch1 `BP_Goblin_Archer` | Ch1 | BP_Archer_Base | StartBurst(Shots 1) |
| Ch1 `BP_Blue_Slime` | Ch1 | BP_Slime_Base | 값만 |
| Ch1 `BP_Wolf` | Ch1 | BP_Melee_Base | Leap / Claw 분기 |
| Ch2 `BP_Ork` | Ch2 | BP_Melee_Base | 3연타 콤보 |
| Ch2 `BP_Ork_Archer` | Ch2 | BP_Archer_Base | 3방향 발사 |
| Ch2 `BP_Green_Slime` | Ch2 | BP_Slime_Base | 이동 자국 장판 |
| Ch2 `BP_Orc_Shaman` | Ch2 | BP_EnemyBase | 엘리트, 4속성 마법 |
| Ch3 `BP_purple_Slime` | Ch3 | (녹색 복제) | 독 장판 + 독 게이지 |
| Ch3 `BP_StoneGollam` | Ch3 | BP_Melee_Base | 3층 기본 근접 스톤 골렘(창 찌르기). 선딜 Parent 뒤 ApplyActionSuperArmor |
| Ch3 `BP_GiantStoneGolem` | Ch3 | (검 근접 베이스) | 3층 엘리트 거대 스톤 골렘. 가드(방패) 전용 함수 StartGuard / EndGuard / Evt_GuardBlocked / DoParry를 **이 BP 안에만** 둠
| Ch3 `BP_gun` | Ch3 | ? | **아직 이 문서에 정리 안 됨** |

⚠ `Blueprints/BP_Ork_Archer.uasset`(폴더 밖)과 `Ch2/BP_Ork_Archer.uasset`이 **둘 다 있음**. 어느 쪽이 실제 쓰이는지 확인 필요(리디렉터/중복 가능).

---

## 2. BP_EnemyBase 함수 색인

### 2-1. 공격 모듈 (뼈대 — 함부로 고치지 않음)
| 이름 | 종류 | 하는 일 |
|---|---|---|
| Event Tick | 이벤트 | **판단 루프(추격+공격 선택). 사용자 요청 전까지 수정 금지** |
| `StartAttack` | 함수 | Try Start Action → CurrentAttackHandle 저장 → 선딜 예약 |
| `OnAttackWindupStart(Attack)` | 오버라이드용 | 선딜 시작 시 호출 → 자식이 전조 표시 |
| `OnAttackRelease(Attack)` | 오버라이드용 | 발동 순간 → 자식이 실제 공격 |
| `OnAttackCleanup` | 오버라이드용 | 종료·취소 정리: ClearAttackTelegraph → bDashing ✘ → bLeaping이면 복구 |
| `AimAtTarget` | 함수 | AttackDirection을 TargetActor 쪽으로 재계산 |
| `GetFloorLocation(Offset)` | 함수 | 발밑 바닥 위치 |

### 2-2. 전조
| 이름 | 하는 일 |
|---|---|
| `ShowSectorTelegraph(Attack)` | 부채꼴 전조 (Attack.bShowTelegraph ✘면 생략) |
| `ShowLineTelegraph(Attack, Length, Width)` | 직선 전조 |
| `ShowFanLineTelegraph(Attack, Length, Width, Count, AngleStep)` | 여러 갈래 직선 전조 (2026-11-10 추가). AttackDirection 기준 AngleStep 간격으로 Count줄 좌우 대칭, 조준 추적 없음. 늑대 우두머리 참격 3갈래(3, 25)용, 다갈래 투사체 공용 |
| `ApplyAreaStatBuff(Radius, StatType, Percent, Duration)` | 범위 버프 공용 (2026-11-12 추가, 늑대 포효 첫 사용). 사용자 확정: **한 번 호출 = 스탯 하나**, 여러 스탯은 노드를 2~3개 이어 호출(배열·ApplyAreaSpeedBuff 안 폐기). GetAllActorsOfClass(BP_EnemyBase) → 거리2D ≤ Radius(자신 포함) → ApplyStatModifier(Make ARStatModifierSpec: StatType, AdditivePercent 고정, Value=Percent(30=+30%), Duration). 늑대 CastRoar: SummonAround → MoveSpeed 30% 6초 → AttackSpeed 30% 6초 |
| `TryGrab(Attack)` | **보류(2026-11-12 사용자: 안 쓸 수도 있음, 제작 전)**. 잡기 공격 공용 (2026-11-11 설계, 늑대 물기 첫 사용 예정). 거리 ≤ MaxRange → ApplyCombatDamage → Applied면 StartGrab |
| `StartGrab` / `HoldGrabTarget` / `Evt_GrabHit` / `ThrowGrab` / `ReleaseGrab` | 대상 Stun(GrabHitCount×GrabHitInterval+0.3) → **bSuccess AND 대상 StatusEffect.HasStatus(Status.Stun)일 때만 잡기**(2026-11-12 사용자) → 앞(GrabHoldOffset)으로 위치 고정 → 반복 행동 타이머로 GrabHitCount번 피해(매번 기절 유지 확인, 풀렸으면 ReleaseGrab) → AttackDirection×GrabThrowSpeed로 Launch Character. ReleaseGrab = 타이머 정리 + RemoveStatusEffect(GrabStunHandle) + 변수 초기화(OnAttackCleanup에서도 호출). 변수 Tuning\|Grab: GrabHitCount 3, GrabHitInterval 0.6, GrabHoldOffset 100, GrabThrowSpeed 900 |
| `ShowCircleTelegraph(Attack, Location, Radius)` | 원 전조 |
| `ClearAttackTelegraph` | 전조 삭제 (발동 직전·Cleanup에서 자동) |

### 2-3. 판정·투사체
| 이름 | 입력 | 하는 일 / 수정 위치 |
|---|---|---|
| `SpawnMeleeHitbox` | Attack, Lifetime, **StunDuration** | BP_EnemyHitbox 생성. 기절은 히트박스 안 "맞음 → StunDuration>0 → Apply Crowd Control(Stun)" |
| `FireProjectile` | Attack, Speed, MaxDistance, Height, **BurnCoef** | **ProjectileClass** 변수(BP_EnemyProjectile 클래스 참조, 기본 BP_EnemyProjectile) 생성 — 11-13부터 Spawn Class ← Get ProjectileClass. 적마다 기본값만 바꾸면 다른 투사체(고블린 궁수 = BP_GoblinArrow). 화상은 투사체 안 "맞음 → BurnCoef>0 → Apply Damage Over Time" |
| `FireAtAngle` | …, AngleOffset | AttackDirection을 잠시 돌려 FireProjectile |
| `StartBurst` / `FireBurstShot` / `Evt_BurstShot` | Shots, Interval, bReAim | 연사(반복 액션 타이머) |
| `DamageCircleAt(Attack, Location, Radius)` | | TargetActor가 원 안(Distance2D **<=** Radius)이면 Apply Combat Damage. 즉발 원형 피해 공용 |

### 2-4. 이동형 공격
| 기능 | 함수/이벤트 | 변수 그룹 |
|---|---|---|
| 돌진(슬라임) | `StartDash` / `Evt_DashStep` / `StopDash` / Event Hit | Dash* 11개 |
| 도약(늑대) | `PrepareLeap` / `StartLeap` / `Evt_LeapStep` / `LandLeap` | Tuning\|Leap, LeapTarget… |
| 콤보(오크) | `StartCombo` / `ComboHit` / `ComboLand` / `Evt_ComboStep` | Tuning\|Combo, Combo* |

### 2-5. 장판·투척·토네이도 (주술사, 녹색·보라 슬라임)
| 이름 | 입력 → 출력 | 하는 일 |
|---|---|---|
| `SpawnGroundZone` | Location, Radius, Lifetime, DamageCoef, DamageInterval, DamageName, DamageAttribute, ZoneColor, **SlowPercent** → Zone | BP_GroundZone 생성. BaseDamage = AttackPower × DamageCoef. Owner 없음 |
| `PrepareLob(Attack)` | | 선딜: LobAttack 저장 → LobTarget = 플레이어 XY + 바닥 Z → 원 전조 |
| `StartLob(Attack)` | | 발동: 원 전조 → BP_EnemyLobShot 생성 → 그룹 액션 타이머(LobFlightTime) → `Evt_LobLand` |
| `Evt_LobLand` (그래프 페이지 07_Lob) | | ClearAttackTelegraph → DamageCircleAt → SpawnGroundZone(피해 0, SlowPercent ← LobSlowPercent, 이름 `Shaman_WaterZone`) |
| `SpawnTornado` | SpawnGroundZone 입력 + MoveDir, MoveSpeed, PullSpeed, PullRadius → Tornado | **SpawnGroundZone 복사본**, 클래스만 BP_Tornado |
| `CastTornado` | (없음) | SpawnTornado에 Tornado 변수 채움. 위치 = 바닥 + AttackDirection × TornadoSpawnOffset, 이름 `Shaman_Wind`, Magic |

### 2-6. 바라보기
| 이름 | 하는 일 |
|---|---|
| BeginPlay → `Evt_UpdateFacing`(0.05 루프) | 공격 중이면 AttackDirection, 아니면 대상 방향 |
| `UpdateFacing(Dir)` | Scale X ±1 + 기울기(MaxSpriteTilt 90) |

### 2-7. Tuning 변수 (BP_EnemyBase, 자식에서 값만 변경)
| 그룹 | 변수 (기본값) |
|---|---|
| Lob | LobRadius 150, LobFlightTime 0.8, LobArcHeight 250, LobZoneLifetime 3, LobSlowPercent −40, LobZoneColor(하늘색) |
| Tornado | TornadoRadius 120(피해), TornadoLifetime 3, TornadoSpawnOffset 100, TornadoMoveSpeed 250, TornadoPullSpeed(~2000 권장), TornadoPullRadius 350(끌림), TornadoDamageCoef 0.1, TornadoColor(**A=1**) |
| Leap | LeapMaxDistance 400, LeapLandRadius 80, LeapDuration 0.5, LeapHeight 60, LeapStepInterval 0.01 |
| Combo | ComboLungeSpeed 0, ComboLungeTime 0.12 |
| 상태(수정 X) | CurrentAttackHandle, LobTarget, LobAttack, Combo*/Leap*/Dash* 상태값 |

---

## 3. 공용 Actor 내부

| Actor | 그래프 | 내용 |
|---|---|---|
| `BP_GroundZone` | BeginPlay | SpawnTime, 데칼 크기 = Radius÷50, 색 |
| | Tick | 수명 끝 → Destroy / 플레이어 유효 / Distance2D ≤ Radius ?<br>• **안**: [SlowPercent<0 AND NOT bSlowApplied → ApplyStatModifier(MoveSpeed, AdditivePercent, SlowPercent, Duration −1) → SlowHandle, bSlowApplied ✔] → BaseDamage>0이면 Apply Combat Damage(+bPoisonGauge면 게이지 보고)<br>• **밖**: bSlowApplied면 RemoveStatModifier → ✘ |
| | EndPlay | bSlowApplied면 RemoveStatModifier |
| `BP_Tornado` | Event Tick | Parent: Tick → 자기 위치 += MoveDir × MoveSpeed × Delta → 플레이어가 PullRadius 안이면 CharacterMovement **Add Impulse**(Normalize(XY(자기−플레이어)) × PullSpeed × Delta, Velocity Change ✔) |
| `BP_EnemyLobShot` | BeginPlay / Tick | StartTime 기록 / Alpha = 경과÷FlightTime → Lerp + 높이 ArcHeight×4×A×(1−A) → A≥1 Destroy. 충돌 없음 |
| `BP_EnemyProjectile` | 겹침 | 플레이어 맞으면 피해 → [BurnCoef>0 → DOT `Shaman_Burn`, BurnDuration 3, BurnInterval 0.5, RefreshSameName] → 경직 → 삭제. 벽만 막힘, 몬스터 통과 |
| `BP_EnemyHitbox` | 판정 | 맞음(Applied) → [StunDuration>0 → Apply Crowd Control Stun] |
| `BP_PoisonGauge` | Tick | 보고 있으면 채움, 없으면 감소, 가득 → ApplyPoison(DOT) |

---

## 4. 몬스터별 수정 위치

| 몬스터 | 덮어쓴 이벤트 | 공격 / 주요 값 |
|---|---|---|
| BP_Goblin | 없음 | Class Defaults의 Attacks만 |
| BP_Goblin_Archer | OnAttackRelease | StartBurst(Shots 1) |
| BP_Ork_Archer | OnAttackRelease | FireProjectile → FireAtAngle(+30) → FireAtAngle(−30) |
| BP_Wolf | OnAttackWindupStart / OnAttackRelease | AttackId Leap → PrepareLeap/StartLeap, 아니면 Parent(Claw) |
| BP_Ork | OnAttackRelease (Parent 호출 없음) | StartCombo(3, 0.4, ✔). 바닥 전조 없음 |
| BP_Green_Slime | Event Tick(Parent 호출 후) | 0.1초마다 발밑 SpawnGroundZone |
| BP_purple_Slime | Event Tick | 녹색 + Zone.bPoisonGauge ✔, 이름 `PurpleSlime_Zone` |
| **BP_Orc_Shaman** | OnAttackWindupStart (Switch AttackId) | Fire → ShowLineTelegraph(FireballMaxDistance, 40) / Water → PrepareLob / Wind → ShowLineTelegraph(1000, 150) / Lightning → ShowSectorTelegraph |
| | OnAttackRelease (Parent → Switch) | Fire → FireProjectile(BurnCoef ← FireballBurnCoef 0.2) / Water → StartLob / Wind → CastTornado / Lightning → SpawnMeleeHitbox(StunDuration ← LightningStun 0.3) |
| | Attacks 쿨타임 | Fire 3, Lightning 4, Water 6, Wind 8 (**테스트로 바꿨다면 복구**). Water RecoverySeconds ≥ 1.2 |
| BP_StoneGollam | OnAttackWindupStart (Parent → ApplyActionSuperArmor(CurrentAttackHandle, Duration −1)) | 부채꼴 판정을 가늘게(HalfAngle 작게, MaxRange 길게) 써서 찌르기. OnAttackRelease는 부모(SpawnMeleeHitbox). 슈퍼아머는 액션 종료 시 자동 해제 |

---

## 5. 증상 → 열어볼 곳

| 증상 | 확인 위치 |
|---|---|
| 장판 색이 안 보이고 그림자만 | **자식 BP Class Defaults**의 색 변수(LobZoneColor/TornadoColor)가 검정·A=0으로 덮어써짐 → ↺ 리셋 |
| 부모에 추가한 변수가 자식에서 0 | 자식 Class Defaults ↺ 확인 |
| 물 공 피해 없음 | `DamageCircleAt` 비교가 `<=`인지, StartLob 그룹 타이머 이벤트가 `Evt_LobLand`인지(이름 공백 주의), RecoverySeconds > LobFlightTime |
| 둔화가 깜빡이거나 안 풀림 | BP_GroundZone Tick의 둔화 Branch False → BaseDamage Branch로 가는지(해제 쪽 X), 거리 False → 해제 Branch |
| 슬라임 장판 피해 없어짐 | BP_GroundZone Tick 거리 True 이후 BaseDamage>0 Branch 연결 |
| 토네이도 밀어냄 | BP_Tornado Subtract 순서(자기 − 플레이어) |
| 끌림이 뚝뚝 끊김 | Set Actor Location 말고 Add Impulse(Velocity Change) |
| 안 끌려옴 | BP_Tornado 거리 Branch True 연결, PullSpeed 값(Impulse 방식은 ~2000) |
| 화상/기절 안 걸림 | Spawn 노드 Refresh 후 BurnCoef/StunDuration 핀 연결, 주술사 값 > 0 |
| 화살 안 사라짐 | BP_EnemyProjectile 겹침 → 삭제 경로 (BurnCoef 0일 때 False가 경직 Branch로 가는지) |
| 콤보 이상 | 2-4 콤보 규칙: Recovery > (Hits−1)×Interval + LungeTime, Interval ≥ 0.25 |
| 부모 바꾼 뒤 동작 멈춤 | 자식 BeginPlay/Tick에 Parent 호출, 레벨 개체 재배치 |

---

## 6. 작업 원칙

- 새 기능은 **기존 함수에 입력·예외 분기 추가 금지** → 복사해서 별도 함수(예: SpawnGroundZone → SpawnTornado). (2026-10-15)
  - 예외: `SpawnGroundZone`의 SlowPercent는 이 원칙 전에 추가됨. 별도 `SpawnSlowZone`으로 분리할지 **미정**.
- Event Tick 판단 루프는 요청 전까지 수정 금지.
- 수치는 나중에 한 번에 조정. 지금 값은 임시.
- 공통 C++·캐릭터 시스템·BP_TestEnemy 수정 금지.

## 7. 남은 일

- [ ] 주술사 쿨타임 복구, 테스트용 Print String 삭제
- [ ] Lob/Tornado 변수 자식 ↺ 확인
- [ ] (선택) Wind 전조 크기를 Tornado 변수로 계산: 길이 = Offset + MoveSpeed × Lifetime, 폭 = Radius × 2
- [ ] SpawnGroundZone SlowPercent 분리 여부 결정
- [ ] 남은 `Evt_ComboLungeStep` 삭제, 이벤트 그래프 정리
- [ ] BP_PoisonGauge 수정 확인, BP_Ork_Archer 중복 확인
- [ ] BP_gun 내용 이 문서에 추가 (BP_StoneGollam은 10-22 추가)
- [ ] 3·4스테이지 보스 스킬 재설계
- [ ] 3스테이지 (2026-10-16 구성 확정): 스톤 골렘(창 찌르기, ApplyActionSuperArmor), 골렘 궁수(이동형 연사 = BP_Archer_Base 자식 + StartBurst, 10-22 마법 포탑에서 이름 변경), 거대 스톤 골렘 엘리트(검 + 방패 패링 → 플레이어 기절; 구르기·레이저 안은 10-22 폐기). 마나 골렘 레이저 = 전조 중 고정 → 발사 시 회전 방향 1회 결정 후 그 방향으로 계속 회전 (2026-10-16 확정)
- [ ] **표시 높이 200cm 미만** (2026-11-08 사용자): 방 벽·외곽 가림층(`BP_RoomVisualOcclusion`)이 바닥 +200cm라서 적 투사체·전조·FX·떠 있는 그림은 그 아래에 있어야 벽에 가려짐. 현재 초과 = `LobArcHeight 250`(물 공 꼭대기 250cm + 공 반지름). 수치 일괄 조정 때 꼭대기+그림 반지름 < 200으로(예: 주술사 150, 로드 140). 확인할 것: 투사체 Height(ArrowHeight·BurstHeight), 아서 검의 비 떠 있는 검·이기어검 공전 높이, 큰 적의 캡슐 HalfHeight(Actor 위치 = 캡슐 중심)

---

## 8. 노드 구조 문서 (`bp_structure/`)

각 BP의 **함수·이벤트별 노드 입력값과 연결 기록**은 [블루프린트 구조 문서 목차](블루프린트구조/README.md)에서 확인합니다. 기존 문서18개의 이름과 내용은 유지했습니다.
- 읽는 법: `N3 Branch` / `Condition ← LessEqual(A=…, B=Radius)` / `true → N4`. 생략된 비교값은 0입니다.
- 다시 만들기: `C:\Users\jpg10\Documents\RogLike_Notes\tools\extract_bp.ps1 -TranscriptDir <Claude 대화 기록 폴더> -OutDir <출력 폴더>`. 대화 기록에 있는 모든 붙여넣기를 다시 읽고, BP_TestEnemy는 제외합니다.
- 아래 표의 내용은 자동 추출로 덮어써지지 않습니다. 이 문서에서만 관리합니다.

### 8-1. 붙여넣은 뒤에 바뀐 것 (구조 문서보다 이 표가 우선)
| BP / 그래프 | 붙여넣은 시각 | 그 뒤 바뀐 내용 |
|---|---|---|
| BP_GroundZone Tick | 10-15 22:48 | `Set bSlowApplied(true)`의 출력이 N10(bPoisonGauge)이 아니라 **N18 Branch(BaseDamage > 0)** 로 갑니다. 둔화 Branch False도 N18로 갑니다. EndPlay는 붙여넣은 것과 같습니다 |
| BP_Tornado Tick | 10-16 00:26 | 거리 Branch(N8)의 **true → AddImpulse**를 연결했습니다(구조 문서에는 미연결로 나옴). 옛 SetActorLocation 끌기 방식은 삭제 |
| SpawnGroundZone | 10-14 15:55 | **SlowPercent 입력 추가** → Spawn BP_GroundZone의 SlowPercent 핀에 연결 (SpawnTornado 10-16본에는 이미 반영됨) |
| FireProjectile | 10-12 00:14 | **BurnCoef 입력 추가** → Spawn BP_EnemyProjectile의 BurnCoef 핀에 연결 |
| SpawnMeleeHitbox | 10-11 22:13 | **StunDuration 입력 추가** → Spawn BP_EnemyHitbox의 StunDuration 핀에 연결 |
| BP_EnemyHitbox | 10-09 17:26 | 맞음(Applied) 뒤 `Branch(StunDuration > 0)` → Apply Crowd Control(Stun) 추가. 이 밖에 바뀐 것이 있을 수 있음 |
| StartLeap | 10-14 15:22 | 일부만 붙여넣은 것이라 이벤트에 연결 안 된 노드가 섞여 있음. 흐름은 2-4장과 빌드 가이드 10-13 note 기준 |
| Evt_ComboLungeStep | 10-15 01:14 | 쓰지 않는 옛 이벤트입니다. 삭제 예정 |
| BP_Goblin 함수들 / BP_Slime_Base | 10-09 / 10-11 | **옛 구조**입니다. 해당 로직은 BP_Melee_Base와 BP_EnemyBase로 옮겼습니다. 지금 고블린·푸른 슬라임은 값만 가집니다 |
| BP_Green_Slime OnAttackRelease | 10-14 | 지금은 Event Tick(Parent 후 TrailInterval마다 SpawnGroundZone)을 씁니다 |

### 8-2. 아직 붙여넣지 않아서 구조가 없는 것 (고칠 일이 생기면 먼저 T3D 요청)
- BP_EnemyBase: `AimAtTarget`, `ShowCircleTelegraph`, `ClearAttackTelegraph`, 최신 `StartAttack` / `Evt_WindupDone`(10-09본만 있음), `StartBurst` 이후 판단 함수 변경분
- BP_Orc_Shaman **OnAttackRelease**, BP_Wolf, BP_Ork, BP_Goblin_Archer, BP_purple_Slime, BP_Green_Slime Tick, BP_StoneGollam, BP_gun
- BP_PoisonGauge 10-14 17:16 이후 수정분

---

## 변경 기록

| 날짜 | 내용 |
|---|---|
| 2026-10-11 | 공용 전조·판정·투사체, 고블린·아처·푸른 슬라임 |
| 2026-10-13 | 연사·도약(늑대)·돌진 공용화, BP_Melee_Base |
| 2026-10-14 | BP_GroundZone, 녹색·보라 슬라임, BP_PoisonGauge |
| 2026-10-15 | 오크 콤보, 바라보기, 주술사 4속성 기획, 분리 원칙 |
| 2026-10-16 | 주술사 구현 완료: 불(BurnCoef) · 번개(StunDuration) · 물(Lob, LobShot, 장판 둔화) · 바람(BP_Tornado, SpawnTornado/CastTornado, Add Impulse 끌림, 끌림 범위 > 피해 범위). 이 문서 신설. `bp_structure/` 노드 구조 문서 16개 자동 추출 + 붙여넣은 뒤 바뀐 것 표. 3스테이지 구성 확정(근접·포탑·독 슬라임·엘리트 돌 골렘). 같은 날 가고일 제외 → 근접 = 석상 기사 |
| 2026-10-22 | 2스테이지 보스 이름 변경: 오크 장로 → **오크 로드** (기획 문서·캐릭터 요소 문서 반영). 몬스터 캐릭터 요소 문서(Docs/Content/Enemies/ENEMY_CHARACTER_ELEMENTS_KO.md) 신설 |
| 2026-10-22 | 1스테이지 늑대 보스 이름 확정: **고를라곤** (아서 전설 『아서와 고를라곤』의 늑대인간 왕) |
| 2026-10-22 | 보스 이름 확정(아서왕 전설): 1층 **카발**(아서의 사냥개, 고를라곤 대신), 2층 오크 로드 **리엔스**, 3층 보스는 마나 골렘 대신 던전 코어 **멀린 코어**(패턴 미정, 마나 골렘 기획은 대체됨 표시) |
| 2026-10-22 | 3스테이지 컨셉 변경: 근접 = 스톤 골렘(창 찌르기, 슈퍼아머), 엘리트 = 거대 스톤 골렘(검·방패, 패링 → 기절), 보스 = 던전 코어(고정형: 에너지 볼 랜덤 패턴, 회전 레이저, 몬스터 소환, 낙석 엄폐물, 반사 보호막, 그로기 없음, 사망 폭발). 석상 기사·돌 골렘(구르기)·마나 골렘 대체 |
| 2026-10-22 | 3스테이지 원거리 이름 변경: 마법 포탑 → **골렘 궁수** |
| 2026-10-22 | 던전 코어·거대 스톤 골렘 규칙 확정: 레이저 회전 방향 랜덤(시계/반시계), 사망 폭발 플레이어 피해, 남는 돌 = 벽(양쪽 투사체·레이저 차단, 돌 HP로 파괴), 패링 = 피해 차단 + 플레이어 고정 피해 + 기절, 보스 사망 시 소환수 사망 |
| 2026-10-22 | 골렘 궁수 = **이동형**(일단, 아처 베이스 사용) |
| 2026-10-22 | BP_StoneGollam(스톤 골렘) OnAttackWindupStart 확인: Parent → ApplyActionSuperArmor. 구조 문서 추가 |
| 2026-10-22 | 거대 스톤 골렘 패링 = 방패 치기 범위 판정(근접 부채꼴과 같은 범위, 직격 아님) |
| 2026-10-22 | 방패 패링 공용화 결정: BP_EnemyBase에 StartGuard / EndGuard / Evt_GuardBlocked / DoParry, Tuning|Guard. 구독(OnDamageBlocked)은 방패 든 동안만 Bind, EndGuard에서 Unbind. 거대 스톤 골렘은 AttackId Guard 분기만 |
| 2026-10-23 | 패링 공용화 취소: 가드·패링은 BP_GiantStoneGolem 전용(보스의 "가끔 패링"은 나중에 Evasion + On Damage Evaded 방식으로 따로). StartGuard 구조 문서 추가. 알려진 문제: 두 번째 노드가 슈퍼아머가 아닌 무적 중복, 막힘 알림 Bind 없음 |
| 2026-10-26 | 보스의 아서왕 전설 연결 취소(카발·리엔스·멀린 → 늑대 우두머리·오크 로드·던전 코어, 기본 설정). 기획 문서 표와 캐릭터 요소 문서 갱신 |
| 2026-10-26 | 몬스터 배경 설정을 '던전에 종속된 존재'로 정리(던전 코어 = 던전의 심장, 보스 = 층의 수호자, 아서 = 던전을 없애러 왔다 잠식된 영웅). 캐릭터 요소 문서 갱신 |
| 2026-10-28 | 사용자 설정 문서 `적.hwp`(10-26) 반영: 늑대 엘리트화, 늑대 우두머리 3연속 할퀴기·돌진·출혈 패시브, 오크 로드 4속성(주술사와 같음)·저주 장판(효과 미정)·실드 동안 공격력↑·쿨↓, 골렘 궁수 10연발, 아서 순보·반사 패시브(돌진·투명화 제외 여부 확인 필요)·성배·플레이어의 조상. 기획 문서 00장 note + 캐릭터 요소 문서 갱신 |
| 2026-10-28 | 추가 확정: 아서 돌진·투명화 제외(순보로 대체), 저주 장판 = 피해+상태 이상, 늑대 우두머리 돌진 = 슬라임 돌진(StartDash 재사용), 출혈 = 화상 방식 DOT, 반사 직접 구현(Evasion+OnDamageEvaded / OnDamageReceived), 아서 스킬 추가(끌어당기기·광역 기절·＋자 검의 비) |
| 2026-10-28 | 세부 확정: 저주 장판 = 스태미나 감소(TryConsumeStamina), 끌어당기기 = 한 번에, 광역 기절 = 아서 중심 원형, 검의 비 = 동시 낙하 + 공중 검 전조(바닥 표시 없음, 사용자 검 이미지) |
| 2026-10-28 | 아서 끌어당기기·광역 기절은 피해 없음(효과만) |
| 2026-10-28 | 아서 스킬 추가: 이기어검(주변에 검을 띄우고 플레이어가 가까우면 유도 미사일처럼 추적). 구현 후보 = BP_EnemyProjectile 복사본 + ProjectileMovement Homing. 세부 미정 |
| 2026-10-28 | 이기어검 세부: 일정 시간 유지, 감지 시 한 번에 발사, 느린 유도(옆으로 피하면 빗나감), 맞으면 사라짐·벽에 막힘 |
| 2026-10-28 | 거대 스톤 골렘 가드 재개. 설계 확정: 방패 = ApplyActionStatModifier(무적) 1개만(10-23 중복 2번째 노드 삭제) → ARCombatSubsystem.OnDamageBlocked(Subject=맞은 대상) Bind → Evt_GuardBlocked(Subject==Self AND bGuarding AND NOT bParried) → DoParry = 기존 SpawnMeleeHitbox(GuardAttack, 0.2, StunDuration ← ParryStunDuration) 호출 — 피해는 기본 공격처럼 공격 데이터(AttackPowerCoef) 그대로(10-28 사용자 확인, 별도 고정 피해 변수 없음) → EndGuard(무적 제거·Unbind). 공용 히트박스는 수정하지 않음 |
| 2026-11-01 | 적 픽셀 아트 가이드 신설(Docs/Content/Enemies/Art/ENEMY_PIXEL_ART_GUIDE_KO.md): 32px/m·PPU 0.32, 16종 크기표, 모션·FX 목록, 공용 상태 VFX 재사용, 폴더·이름 규칙, GPT 프롬프트 P0~P7. 미확정: 분위기·8fps·크기·기준점·이름·MaxSpriteTilt |
| 2026-11-01 | 적 픽셀 가이드 확정 반영: 분위기(귀여운 비율+어두운 판타지, 층이 오를수록 멋있게), 기본 8fps + 중요 모션 프레임 추가, 고블린·슬라임 = 플레이어 크기(나머지 재계산), 보고서 이름, **전 적 8방향**(5방향 그림+3방향 반전, 던전 코어 예외). 후속: UpdateFacing 8방향 Flipbook 전환·MaxSpriteTilt 0 |
| 2026-11-01 | 자이언트 골렘 기사 크기 축소: 칸 96×128 → 80×112(몸 68×96, 플레이어 키 3배), 검 28×72·방패 36×56, 패링 충격파 112×72·베기 80×80 |
| 2026-11-01 | 도트 다시 찍기 도구 Scripts/EnemyArt/Clean-PixelArt.ps1 추가(격자 자동 감지·칸마다 1색·색 병합·잡티 정리·발 기준 배치, 합성 시험 4종 틀린 칸 0). 아트 가이드 7-1장: 전 몬스터 모션 시간·공격 범위·FX 크기 1차 값(사용자 미세 조정용) |
| 2026-11-01 | 아트 가이드 7-2장 전조 4겹 규칙(자세·멈춤 0.2~0.3초·번쩍임·바닥 채움, 색 규칙, 공격별 전조표), 7-3장 FX 시간 변화(생성·유지·소멸, 반복 2종·무작위 시작·판정=가장 큰 프레임, 토네이도 끌림 범위 표시 등). 오크 로드 4속성은 주술사보다 약 1.4배 크기·강한 전용 FX(범위도 함께 확대 — 1차 값). 게임 쪽 후속: 데칼 채움 파라미터, 스프라이트 외곽 번쩍임 파라미터 |
| 2026-11-01 | 토네이도 피해 반지름: 주술사 1.2m → **2m**, 로드 1.7m → **3.5m**(사용자). FX 136×160 / 232×272. 게임 값 BP_EnemyBase TornadoRadius(현재 120)는 수치 일괄 조정 때 200으로, 로드는 별도 값 350 |
| 2026-11-01 | 토네이도 재조정(사용자): 피해 반지름 주술사 **1.5m** / 로드 **2.5m**, 끌림 주술사 **3.5m** / 로드 **5m**(피해와 차이 2m / 2.5m). FX 104×128 / 176×208. 게임 값 TornadoRadius 150 / 로드 250, PullRadius 350 / 500. 아트 가이드 7-1-1장 판정 모양 상세(부채꼴 현·호·몸 밖 사거리·화면 크기, 직선, 원) 추가, 늑대 할퀴기 1.8m·늑대 우두머리 3연타 3.0m로 늘림 |
| 2026-11-01 | 아트 가이드 7-0장: 스킬 유형별 종합표(A 근접 부채꼴 / B 직선·돌진·도약 / C 투사체 / D 바닥 즉발 / E 지속 장판·설치물 / F 지속 공격 / G 소환·버프·보호 / H 이동·CC / I 패시브·공통) |
| 2026-11-01 | 늑대 우두머리 3연타 타마다 전진 0.5m 추가, 오크 전사 3연타 → **2연타**(BP_Ork StartCombo Hits 3→2는 수치 조정 때). 아트 가이드·기획 00장 note ⑲·캐릭터 요소 반영. 적.hwp 보고서도 사용자가 수정 필요 |
| 2026-11-01 | 연타 전진 거리: 늑대 우두머리 0.8m/타(총 2.4m), 오크 전사 0.5m/타(총 1.0m). ComboLungeTime 0.12 기준 ComboLungeSpeed ≈ 667 / 417 (수치 조정 때) |
| 2026-11-01 | GPT 프롬프트(서기·이동) 작성: Docs/Content/Enemies/Art/GPT_PROMPTS_IDLE_MOVE_KO.md — 공통 틀([1] E 베이스, [1-B] 숨쉬기, [2] 방향 돌리기, [3] 이동 키포즈), 이동 유형 4종, 몬스터 16종 값, 던전 코어 레이어 프롬프트 |
| 2026-11-01 | 작업 목록 페이지 ENEMY_DRAW_LIST.html(서기·이동 412장, 장마다 프롬프트·첨부·파일명·체크). 규칙 변경: **8방향 모두 직접 그림**(왼쪽은 반전 아님, 대칭인 슬라임·늑대만 반전 선택), **배경 투명**(체크무늬 그림 금지, 안 되면 마젠타). Clean-PixelArt.ps1은 투명·마젠타 모두 배경으로 처리 |
| 2026-11-01 | 작업 목록에 피격 경직(1장)·사망(2장)·보스 그로기(1장) 키포즈 추가, 8방향, 몸 유형별(인간형·골렘·늑대·슬라임·아서) 자세. 던전 코어는 사망 2장(금 감 / 산산조각). 총 750장 |
| 2026-11-01 | 사망은 앞모습(S) 한 방향만 그림(게임에서 죽을 때 항상 S 방향 재생), 피격 경직은 8방향 유지. 작업 목록 568장 |
| 2026-11-01 | 사망 자세 변경: 뒤로 눕기 → **옆으로 쓰러짐**(화면 오른쪽으로, 한 방향). 사망 칸은 정사각형(긴 변 기준, 예: 오크 64×64). 슬라임은 제자리에서 녹음 |
| 2026-11-02 | **몬스터 방향 8 → 4방향(S·E·N·W) 확정**(사용자). 위 8방향 기록(11-01)은 대체됨. W는 직접 그림(슬라임·늑대만 반전 허용), 던전 코어 무방향, 사망 한 방향, 피격·그로기 4방향. 후속 UpdateFacing = 4방향 Flipbook 선택(|DX|·|DY| 큰 쪽) + MaxSpriteTilt 0. 투사체·검 FX 방향은 별도(아직 8방향 표기). 고블린 전사 8방향 걷기 시안(Move_BaseStyle_v02, Make-GoblinWalk8.ps1)은 대각선 미사용 |
| 2026-11-02 | 투사체·베기 FX는 **E 한 장 + 엔진 회전**(피벗 중심, Nearest). **무기 조준**: 전조 시작 때 무기 스프라이트를 AttackDirection으로 돌려 고정(몸 방향 ±45°, 전조 중 추적 없음). 바닥 전조 표시는 일반 몬스터 포함 전 공격. 베기 궤적은 픽셀로, 공격별 크기대로 각각 그림(재사용·확대 없음). 후속(그림 넣을 때): 무기 컴포넌트 회전을 StartAttack/Windup 시작 시 1회 설정·Recovery 끝에 0으로 복귀 — 적 판단 루프(Tick)는 건드리지 않음 |
| 2026-11-08 | 방 벽·외곽 가림 높이 200cm(맵 0.6.x `BP_RoomVisualOcclusion`, `Docs/Map/MAP_ATTACK_TELEGRAPH_OCCLUSION_KO.md`) → 적 투사체·전조·FX 표시는 **바닥 +200cm 미만**(사용자). 절벽은 바닥 높이라 위로 보임. 현재 초과: LobArcHeight 250 → 수치 조정 때 낮춤(7장 남은 일) |
| 2026-11-08 | 방 크기(일반 17×17, 회랑 17×9, 보스 25×25 등) 대비 공격 범위 검토 → **사용자: 일단 전부 만들고 범위·너비는 나중에 다시 정함**. 회랑 토네이도·3방향 화살, 절벽방 끌림 등 우려는 그때 같이 검토 |
| 2026-11-18 | 공격 그림 시간 맞춤(sync_enemy_attack_anims.py): 플립북 FPS = 100 × 그림 키 프레임 시간 ÷ 선딜(선딜 바뀌면 재실행). 주술사·거대 골렘 SkillAnimByAttack(Attack) = Break → AttackId별 Branch → SetAttackAnim(SkillAnim<Id>R/L), OnAttackWindupStart 맨 앞. 공격 이펙트 지연 = 키 시간 ÷ 속도 − 이펙트 접촉 시간. 일반 늑대 AttackFX=WolfClaw·LeapFX=WolfBite |
| 2026-11-18 | 투사체 그림·피격 구슬(setup_enemy_projectile_visuals.py): 방향 투사체 = BP_GoblinArrow 복제(ArrowSprite가 비행 방향으로 회전, 움직이는 그림은 그 아래 FlipbookVis) — Ch2/BP_OrcArrow·Ch3/BP_GolemBolt·Ch2/BP_ShamanFireball·Ch2/BP_LordFireball·Ch2/BP_LordEarthStone. 물 = BP_WaterBounceBall(FlipbookVis·OrbFlipbook) 자식 Ch2/BP_ShamanWaterOrb·BP_LordWaterOrb. 모두 HitRadius 변수 → 구성 스크립트 Collision.SetSphereRadius. 스프라이트 피벗 = 보이는 픽셀 중심(Saved/EnemyAnimRun/projectile_bbox.json), 반지름 = 그림 전체를 감싸는 값. 오크 로드: ProjectileClass=흙(CastEarth), FireballClass=화염구(SpawnFireball Class), 주술사·로드 WaterOrbClass(FireWaterFan SpawnActor Class) |
| 2026-11-17 | 피격 흰색 깜빡임(setup_enemy_hit_flash.py): 새 재질 Enemies/Data/M_EnemySpriteFlash(Paper2D DefaultSpriteMaterial과 같은 마스크·언릿·양면·클립 0.333, Emissive = Lerp(SpriteTexture×정점색, 흰색, Flash)). BP_EnemyBase 변수 bHitFlash(true)·HitFlashTime 0.08·HitFlashMaterial·FlashMID, 함수 HitFlash(): Branch(bHitFlash) → FlashMID 없으면 Sprite.CreateDynamicMaterialInstance(0, HitFlashMaterial) → Flash 1 → 타이머 → Evt_HitFlashEnd(Flash 0). Event On Damage Applied 맨 앞에 HitFlash 삽입(기존 흐름 그대로). 던전 코어 bHitFlash = false |
| 2026-11-16 | 늑대 보스 돌진 참격 = 돌진 중 하나씩(fix_wolf_dash_slash_timed.py): StartDash 끝 → DashSlashLeft = DashSlashCount(3) → 타이머 DashSlashInterval(0.15) → Evt_DashSlash: Branch(bDashing AND Left>0) → FireSlash(DashAttack, 0) → Left−1 → 남으면 다시 타이머. 그로기 취소 목록 + Evt_DashSlash |
| 2026-11-16 | 늑대 보스 내리찍기↔도약 효과 교환·발톱 난타 삭제(fix_wolf_swap_slam_leap.py): LandLeap 충격파 ForLoop 삭제 → RingCenter/RingAttack(LeapAttack)/RingIndex 1 → 1번 고리 전조 → Evt_LeapRing(고리 k = k×LeapLandRadius~(k+1)×, RingCount 3, RingInterval 0.4). Evt_GroundSlam = 원 표시 → DamageCircleAt(SlamCenter, SlamHitRadius 250) → ForLoop ShockwaveCount FireShockwave → SlamHits 2회 반복. ClawFrenzy는 Attacks·SkillIds에서 제거(함수 남음) |
| 2026-11-16 | 피격 범위·근접 사거리·공속(set_enemy_hit_radius.py, fix_arthur_melee_reach.py): 캡슐 반지름 = 그림 몸 크기(보스 88 상한). 근접 판정 구 = Attack.MaxRange라 몸이 커진 만큼 사거리 증가. 아서 MeleeReachAttack(Break→Make, MaxRange ← ArthurMeleeReach 300)을 SpawnMeleeHitbox 3곳 앞에 삽입. 모든 몬스터 공격속도 100(선딜·후딜 칸 = 실제 초) |
| 2026-11-16 | 2층·3층·최종 11종 대기·걷기 그림(build_enemy_anim_sheets.py 층별 경로 → import_enemy_anim_flipbooks.py → set_enemy_idle_move_art.py): AnimIdle/Move, 비어 있던 공격·피격 칸은 대기 그림. 코어 분열 구슬 반복(fix_core_orb_repeat.py): CastOrb 끝 → OrbRepeats 3 → Evt_OrbAgain(AimAtTarget → PrepOrb) → Evt_OrbFire(bOrbRepeat → CastOrb) |
| 2026-11-15 | 거대 늑대·페이즈 제거(setup_giant_wolf.py, set_wolf_boss_art.py): 4보스 CDO bPhase2 = true·Phase2HpRatio 0. 늑대 WolfSkillAnim(Attack)(OnAttackWindupStart 맨 앞) → SetAttackAnim(Bite→BiteCombo, GroundSlam→ClawCombo, Leap→LeapP2, Dash→Run, Roar→Roar), WolfLeader 플립북. Roar 공격 추가 + OnAttackRelease 맨 앞 Branch(Roar) → CastRoar(RoarBuffDuration 6). Evt_Bleed 조건 → RandomBoolWithWeight(BleedChance 0.2). 아서 CastSlash 앞 등 뒤 순간이동(fix_arthur_blink_slash.py), 선딜 전조 → PrepBackstab |
| 2026-11-15 | 사용자 제작 패턴(엑셀 `패턴`·`탄막` 시트): BP_BossBase 함수 GridStrike(Attack)→bUsed = GridSkills 중 AttackId 같은 것 무작위 하나 → 중심 GridCenter(첫 사용 때 GetFloorLocation) → ForLoop 81칸: 숫자 d>0이면 BP_BossTelegraph 상자(칸×0.96, 지속 = GridWarn + (d−1)×GridBeat) + BP_CoreBlast(반지름 칸×0.62, 그 스킬 Attack). 함수 BulletStrike(Attack)→bUsed = BulletPatSkills 중 같은 것 → 무작위 줄의 BulletPatIds 번호 → 같은 번호 줄마다 ForLoop(BulletPatRepeat) SpawnActor BP_BossBulletWave(Delay = Time + r×Gap, StartAngle = Start + r×Rotate, Count·Spread·Speed·bAim, MaxDistance = BulletPatRange). 새 액터 Base/BP_BossBulletWave: BeginPlay → 타이머(Delay) → Evt_Fire → ForLoop(Count) BP_EnemyProjectile(Source = 보스, 각도 = 원형이면 Start + k×360/Count, 아니면 부채꼴). 4보스 OnAttackRelease: ClearWindupTelegraph → GridStrike → BulletStrike → Branch(둘 중 하나라도 사용) → 참: 끝 / 거짓: 원래 스킬 동작. 변수 이름: 코어에 BulletSpeed가 있어 BulletPat* 접두사 사용. setup_boss_grid_strike.py, setup_boss_bullet_strike.py, 엑셀 = boss_pattern_sheets.py·boss_pattern_templates.py |
| 2026-11-15 | BP_BossBase 스킬 선택 = 오래 안 쓴 것 우선: OnAttackCleanup(Parent 뒤) → IsValidIndex(Attacks, CurrentAttackIndex) → Array_Set(UsedTimesByIndex, CurrentAttackIndex, GetGameTimeInSeconds, SizeToFit). FindUsableAttack 오버라이드 → PickBestIdx −1·PickBestTime 1e12 → ForEach Attacks: 사용 가능 AND 키(UsedTimesByIndex[i] 또는 −1) < PickBestTime → 갱신 → Return PickBestIdx. setup_boss_oldest_pick.py |
| 2026-11-15 | BP_BossBase FindUsableAttack 오버라이드(무작위): Array_Clear(UsableAttackIdx) → GetXYDistanceToTarget → ForEach Attacks: Min≤거리≤Max AND (Map_Find 실패 OR Now−Last≥Cooldown) → Array_Add(Index) → Return SelectInt(Array_Random.OutItem, −1, 길이>0). 오크 PrepEarth 부채꼴 = SpawnActor BP_EnemyTelegraph(Radius, HalfAngle, Facing EarthBaseDir, Duration) + SetLifeSpan. 오크 CastLightning 끝 Branch(LightningIndex+1 < LightningRepeats) → Evt_LightningAgain → 타이머 → Evt_LightningPrep(PrepLightning) → 타이머 → Evt_LightningStrike(CastLightning). 아서 Evt_SlashLine 끝 → 타이머 Evt_SlashRound(회차 증가 → SlashIndex 0 → Evt_SlashLine), Evt_Backstab 끝 → 타이머 Evt_BackstabAgain(원 전조 → CastBackstab). 늑대 DashMaxSeconds 1.05. |
| 2026-11-15 | 던전 코어 웨이브: Evt_NextWave → (WaveIndex > WaveCount면 고갈) → ForLoop(WaveLowCounts[W−1]) SpawnWaveKind(Random 0/1) → ForLoop(WaveHighCounts) SpawnWaveKind(2) → ForLoop(WaveEliteCounts) SpawnWaveKind(3) → bWaveActive. SpawnWaveKind = 풀 선택 → RandomArenaPoint → SpawnActor → 컨트롤러 → WaveAlive·RegisterSummon → Kind<2면 MaxHealth/AttackPower AdditivePercent(Floor1/2 Boost) → RestoreHealth. fix_core_waves.py |
| 2026-11-15 | 던전 코어 BeginPlay: Parent → Branch(Array_Contains(TestMapNames, Conv_StringToName(GetCurrentLevelName(RemovePrefix)))) → true: RandomArenaPoint만 / false: 무적 → Evt_CheckWave 반복 타이머 → Evt_NextWave(기존). fix_core_test_map.py |
| 2026-11-15 | 줄 패턴 변형(lane_patterns.py): 밀어붙이기·안전지대·좁혀오기가 각자 <Prefix>Variant = RandomInt(0,3) → int_dispatch로 4변형, 줄 생성 콜백 = 아서 SpawnLaneAt(Orientation, Index, Warn) / 코어 ZoneLineEx(Orient, Line, Delay0=Warn). 시간차 = Warn + 순서 × (RainSweepInterval / ZoneSweepStep). |
| 2026-11-15 | 모양 패턴(boss_shapes.py): <Prefix>ShapeRows/Cols(String[]) 같은 인덱스 = 한 모양, 함수 RainShapeWave/ZoneShapeWave = RandomInt(0, 길이−1) → ForLoop(줄 수) → GetSubstring(행[k], i, 1) == "1"이면 가로 줄, 열 문자열이면 세로 줄. 아서 SpawnLaneAt(Orientation, Index, Warn). 코어 BP_CoreBlast(Core, BlastAttack, Radius, Delay 노출 → BeginPlay 타이머 → Core.DamageCircleAt → DestroyActor), ZoneLineEx가 원마다 ShowBossTele(Duration = 지연) + BP_CoreBlast 생성. |
| 2026-11-15 | 보스 스킬 추가(setup_boss_addons.py, core_zone_lines.py): 아서 CastSwordSpike → Evt_SpikeStart(Evt_SpikeMark 호출 + SpikeWarn 뒤 Evt_SpikeHit 타이머), Evt_SpikeMark = 플레이어 위치 SpikePoints 추가 + ShowBossTele 원, Evt_SpikeHit = DamageCircleAt(SpikePoints[SpikeHitIndex]). 코어 CastZoneBlast → Evt_ZoneWave(ZonePoints 비움 → int_dispatch(ZonePattern) → ZoneLine(Orient, Line) = ZoneDots개 원 표시·저장 → 타이머 Evt_ZoneHit(ZoneWarn) → 반복), Evt_ZoneHit = ForEach ZonePoints DamageCircleAt. CastConverge → Evt_ConvergeWave = 플레이어 둘레 ConvergeCount 방향 SpawnLaser(바깥 → 안쪽, 속도 0). 분기는 각 보스 OnAttackRelease의 ClearWindupTelegraph 뒤 Branch(AttackId). |
| 2026-11-15 | 아서 검의 비 패턴 4종(setup_arthur.py): CastSwordRain에서 RainPattern(0~3)·RainOrient·bRainReverse 무작위 → Evt_RainWave가 int_dispatch(RainPattern)로 grid/sweep/safe/pinch, 각 패턴 끝에 RainWave 반복 타이머. 줄 생성 = SpawnLaneAt(Orientation, Index) → LaneOrigin → SpawnRainLane(BP_CoreLaser). |
| 2026-11-15 | 늑대 StopDash: AimAtTarget → ShowBossTele 상자(DashPause 동안) → Evt_ArmDashResume → K2_SetTimerDelegate(Evt_DashResume) → IsActionActive → StartDash(DashAttack). 오크 PrepEarth: AimAtTarget + RandomFloatInRange(±EarthSpread/2). BossBase OnAttackCleanup: SkillLocks[i] × SelectFloat(Phase2LockScale, 1, bPhase2). 스크립트 fix_wolf_dash_pause.py·fix_ork_earth_shotgun.py·fix_boss_phase2_lock.py |
| 2026-11-15 | **보스 효과 그로기 취소**(setup_boss_groggy_cancel.py): BP_BossBase CancelBossEffects = EffectEpoch+1 → ForEach GroggyCancelEvents → K2_ClearTimer(Self, Conv_NameToString). EnterPhase2·On Groggy Gauge Depleted의 ApplyCrowdControl.then 뒤에 삽입. 오크 로드 Evt_ComboCast: Set ComboEpoch ← EffectEpoch → Delay → Branch(ComboEpoch == EffectEpoch). 보스별 목록은 각 CDO GroggyCancelEvents. 몸통 스킬 후딜 증가(늑대 Dash 5.5·Leap 2.0, 아서 Backstab 1.5·Flurry 5.0). |
| 2026-11-14 | 보스 조정 묶음: 늑대 Evt_Frenzy 근접 히트박스 삭제(투사체만)·ClawFrenzy 사거리 800, BossBase ApplyFirstUseDelays(BeginPlay 즉시+발견 시) + ClearWindupTelegraph, 4보스 OnAttackRelease 시작에 ClearWindupTelegraph, ShowBossTele Hold 0, 오크 로드 ComboStep(1페 2·2페 3 시전)·SpawnFireball(FireScale). 스크립트: fix_wolf_frenzy_projectile.py, setup_boss_skill_gate.py, setup_ork_lord.py, fix_boss_tele_vanish.py |
| 2026-11-14 | **보스 스킬 사용 제한**(setup_boss_skill_gate.py, BP_BossBase만): SkillIds/SkillFirstDelays/SkillLocks 배열(보스별, ENEMY_BALANCE.xlsx 공격 시트 14~16열). PushAttackReady(Id, Cooldown, ReadyAt) = Map_Find(LastAttackTimes) 없거나 더 작으면 Map_Add(ReadyAt − Cooldown). BeginPlay의 Bind 뒤 → K2_SetTimerDelegate(Evt_WatchCombat 0.25 반복) → IsValid(TargetActor) → 타이머 해제 → ForEach Attacks(SkillIds에 있으면) PushAttackReady(Now + SkillFirstDelays[i]). OnAttackCleanup 오버라이드: Parent → 끝난 공격이 SkillIds에 있으면 LockUntil = Now + SkillLocks[i] → 모든 스킬 PushAttackReady(LockUntil). 공용 FindUsableAttack·Tick 미수정. |
| 2026-11-14 | **보스 그로기 게이지**(setup_boss_groggy.py, BP_BossBase만): Use Groggy Gauge 켬, GroggyStunTime(3.0, Boss)·GaugeGroggyTimer, On Groggy Gauge Depleted → IsDead면 무시 → IsTimerActive(GroggyTimer)면 ResetGroggyGauge(-1) → 아니면 ApplyCrowdControl(Self, Stun, GroggyStunTime, Tenacity 미적용) → K2_SetTimerDelegate(Evt_EndGaugeGroggy) → ResetGroggyGauge(-1). 게이지 값 = 보스별 BaseStats MaxGroggy·GroggyRecoveryDelay·GroggyRecoveryPerSecond(ENEMY_BALANCE.xlsx 기본스탯). 게이지는 실제 깎인 체력만큼 감소(C++). |
| 2026-11-14 | **아서 검의 비 = 가로 → 세로 → 가로+세로 여러 번**(사용자 정정: 격자 고정이 아님). CastSwordRain → RandomArenaPoint → RainWave 0 → Evt_RainWave: RainPick = RainWave % 3 → 새 함수 SpawnRainWave(0 X줄 / 1 Y줄 / 2 둘 다) → RainWave+1 < RainWaves(3)면 RainWaveInterval(1.5초) 뒤 반복. 아서 재생성 → apply_enemy_balance.py로 엑셀 값 재적용(백업 Saved/BalanceBackup_20261114_221555), 컴파일 오류 0. 엑셀 보스세부에 RainWaves·RainWaveInterval 추가. 광역 기절 반지름 1000 유지(사용자 '늘리고'). 공격 데이터 SwordRain 후딜은 엑셀 값 1.3 그대로라 3회(약 4.5초) 도중 다른 공격이 겹칠 수 있음. 실제 플레이 미검증 |
| 2026-11-14 | **엑셀 수치 반영 + 아서 검의 비 격자 고정**. 사용자가 ENEMY_BALANCE.xlsx(한셀 저장)의 기본스탯 17종·공격 33개 수정. 한셀 파일은 openpyxl로 안 열려 `Scripts/EnemyArt/xlsx_values.py`(셀 값만 XML에서 읽기) 추가. `balance_to_json.py`(일반 Python) = 엑셀 → Saved/EnemyAnimRun/balance_apply.json + **사거리 연동 변수**(늑대 LeapMaxDistance = Leap 최대 사거리, 늑대인간 LeapMaxDistance·DashDistance·SlamRadius, 주술사 FireballMaxDistance = Fire 사거리·TornadoLifetime = (Wind 사거리 − SpawnOffset)/MoveSpeed, 아서 PullRange·StunRadius·CrescentDistance·FeatherDistance·FlurryLungeMax). `apply_enemy_balance.py`(헤드리스) = StatsComponent BaseStats(MaxHealth·AttackPower·MoveSpeed·AttackSpeed·StaggerResistance) + Attacks 필드(사거리·쿨·선딜·후딜·계수·반각·속성) + 변수, 보스만 Attacks 쿨 긴 순 재정렬, 백업 Saved/BalanceBackup_20261114_220724. 재덤프 비교 657개 값 일치, 보스 4종·늑대·주술사 컴파일 오류 0. 엑셀은 게임 값으로 다시 생성(사용자 한셀 원본 백업 Saved/BalanceXlsxBackup/). 아서 검의 비: setup_arthur.py에서 RainPick = 2 고정(가로·세로 항상 같이) 후 재생성 → 엑셀 값 반영. 실제 플레이 미검증 |
| 2026-11-14 | **오크 로드 저주 장판(Curse) 추가**(사용자 확정: 지속 피해 + 스태미나 감소, 맵 무작위 여러 곳, 수치 임시). 공격 Curse(쿨 9·선딜 0.9·후딜 0.8·0~2500, 콤보 캐스트 대상 아님). PrepCurse = 무작위 CurseCount 3곳 + 보라 원 전조(CurseRadius 300, TeleTime). CastCurse = 각 지점 SpawnGroundZone(Lifetime CurseLifetime 6, DamageCoef CurseDamageCoef 0.2, DamageInterval CurseInterval 0.5, OrkLord_Curse, Magic, 보라, 둔화 0) → CurseActive = CursePoints, CurseEndTime = 지금 + 6 → 이전 CurseTimer 해제 → Evt_CurseTick 반복 타이머(0.5초). Evt_CurseTick: 지금 > CurseEndTime이면 타이머 해제, 아니면 TargetActor가 어느 장판이든 CurseRadius 안이면 ARResourceBlueprintLibrary.TryConsumeStamina(CurseStamina 10). 공격 목록은 bb.attacks_from(쿨 긴 순)으로 변경: Totem·Curse·Fire·Wind·Water·Lightning·Earth. 재로드 컴파일 오류·경고 0. 실제 플레이 미검증 |
| 2026-11-14 | **보스 Attacks 순서 = 쿨 긴 순**(사용자: '오크 로드 장판이랑 토템 안 되어 있나?'). 원인: BP_EnemyBase.FindUsableAttack = Attacks를 앞에서부터 ForEach해 사거리 안·쿨 끝난 **첫 번째**를 반환. 오크 로드 앞 5속성 한 바퀴(약 8초) 사이 화염구 쿨 7초가 먼저 돌아와 맨 뒤 토템(쿨 18)이 선택되지 않음 → 토템·토템 약화 장판 미출현. AI 판단 루프는 미수정, 데이터만 정렬(sort_boss_attacks.py, 백업 Saved/SortAttacksBackup_20261114_184200): 오크 Totem·Fire·Wind·Water·Lightning·Earth / 늑대 ClawFrenzy·GroundSlam·Leap·Dash·Bite / 코어 Lasers·Spiral·LineLasers·Concentric·DropLasers·SplitOrb·Radial / 아서 Flurry·SlashStorm·ShadowHand·StunWave·SwordRain·Feathers·Backstab·Crescent·Slash. bpbuild.attacks_from도 쿨 긴 순 정렬로 변경(재생성 시 유지). 전투 시작 직후에는 쿨이 가장 긴 스킬부터 나옴(오크는 토템부터) |
| 2026-11-14 | **보스 전조 깜빡임으로 변경**(사용자: '차오르는 거 말고 깜빡이는 거로'). M_BossTele_Circle/Ring/Box의 Custom HLSL만 수정(setup_boss_telegraph.py materials-only, BP 변경 없음): 차오름(fill) 제거 → blink = frac(Progress² × 6) < 0.5 → 판정이 가까워질수록 빨라지는 6번 깜빡임, 테두리는 항상 밝게, Progress 1(판정 순간) = 꽉 찬 색으로 Hold 동안 유지. 실제 화면 미확인 |
| 2026-11-14 | **보스 전용 전조 + 늑대인간·아서 추가 변경** (재로드 9개 BP 컴파일 오류·경고 0, verify_all2.log). **새 전조**: 머티리얼 `Data/M_BossTele_Circle`·`M_BossTele_Ring`·`M_BossTele_Box`(M_EnemyTelegraph_Line 복제 → Custom HLSL 1개 → Opacity, Color 파라미터 → Emissive. 준비 중 = 옅은 면 + 밝은 테두리, Progress만큼 차오름, Progress 1 = 꽉 찬 색) + `Base/BP_BossTelegraph`(부모 BP_EnemyTelegraph: Plane·MID·Elapsed/Duration→Progress 재사용. 노출 Shape 0원/1고리/2띠·InnerRadius·Length·Width·Hold·TeleColor. BeginPlay(Parent 뒤) 모양별 머티리얼로 MID 생성 → Color·Inner 비율 → 띠면 판 크기(Length/100, Width/100)·오프셋 Length/2·FaceTo(Facing) → SetLifeSpan(Duration+Hold) = **판정 시각에 꽉 차고 Hold만큼 유지 후 스스로 사라짐**, 행동 종료와 무관. FaceTo(Dir) 함수). 각 보스에 `ShowBossTele(Shape, Location, Radius, InnerRadius, Length, Width, Facing, Duration, Hold, TeleColor)` 함수(바닥 높이 TelegraphHeight). 선딜 전조 시간 = Scaled(공격 데이터 WindupSeconds)(공격속도 버프 반영). **적용**: 늑대 땅 내리치기(선딜 원 + 매 타 사이 SlamInterval 원), 오크 화염구 고리(반지름 400/안쪽 120)·물/번개/토네이도 지점 원(판정 반지름 그대로)·토 속성 발사 방향 띠(Prep에서 각도 EarthAngles 미리 정하고 Cast가 같은 각도로 발사), Prep 함수에 TeleTime 입력 추가(선딜 = Scaled windup, 콤보 캐스트 = ComboCastDelay), 코어 탄막 고리(320/100)·낙하 원·분열 구슬 띠, **BP_CoreLaser 표시 = BP_BossTelegraph 띠(Duration=WarnTime, Hold=ActiveTime → 경고 동안 차오르고 발동 내내 꽉 참, FaceTo로 회전)** → 코어 레이저 3종·아서 검의 비·난도질 모두 적용, 아서 순보 기습 원(선딜+BackstabDelay)·그림자 손길 띠·광역 기절 원·이기어검 조준선 띠·난무(매 묶음: 착지 지점 FlurryDest 원 FlurryTele 0.3초 → Evt_FlurryLunge 순간이동 → 연타, 선딜 자기 원 삭제). **늑대인간**(setup_werewolf_v2.py + fix_werewolf_windup.py): 기본 공격 ComboLand 오버라이드 삭제(일반 연타), 돌진 연속 = StopDash 오버라이드(Parent → DashRemaining>0 AND IsActionActive → AimAtTarget → StartDash(DashAttack)), DashChainCount 3·돌진 후딜 4.0, 새 공격 GroundSlam(0~300·쿨10·선딜0.8·후딜1.8, SlamHits 3 × SlamInterval 0.5, 반지름 300)·ClawFrenzy(0~200·쿨12·선딜0.6·후딜4.3·계수0.5, FrenzyHits 20 × 0.2초 히트박스 + FireSlash). 새 공격 ID는 Switch Default 핀 뒤 이름 Branch로 연결. **아서**: 초승달 = Evt_CrescentVolley(재조준 → CrescentCount 3발 부채꼴 40° → CrescentShots 6회, 0.4초 간격, 후딜 2.6). 띠 머티리얼의 차오르는 방향(UV.x)·실제 색감은 헤드리스로 확인 불가 — **실제 플레이 미검증** |
| 2026-11-14 | **아서 이기어검 수정**(사용자 참고 이미지: 코베스가 주변에 깃털을 원형으로 띄운 뒤 발사, '부채꼴 발사가 아님'). Evt_FeatherAim: IsValid(TargetActor) → FeatherPoints·FeatherDirs 비우기 → FeatherRingOffset 무작위 → FeatherCount 6개 위치 = GetFloorLocation(36) + RotateAngleAxis((FeatherRingRadius 150,0,0), Index×360/Count + 오프셋), 방향 = 그 위치에서 플레이어로 가는 XY 정규화 → 두 배열에 저장 + 그 위치에서 그 방향으로 BP_EnemyTelegraphLine(길이 FeatherDistance, 폭 40, FeatherWarn 0.6) → FeatherWarn 뒤 Evt_FeatherFire: ForEach FeatherPoints → 같은 Index의 FeatherDirs로 BP_ArthurSword 직접 SpawnActor(Attack=SwordAttack, Source=Self, speed FeatherSpeed, MaxDistance FeatherDistance) → FeatherVolleys 4회 반복(FeatherVolleyInterval 0.6). ProjectileClass 바꿔 쓰기 제거. 소환된 검이 떠 있는 그림은 아직 없어 조준선 시작점이 검 위치. 재로드 컴파일 오류·경고 0(verify_arthur3.log). 실제 플레이 미검증 |
| 2026-11-14 | **아서 난도질(SlashStorm) 추가** (사용자 참고 이미지: 화면 곳곳에 무작위 각도 베기 선이 그어지는 전조 → 한 번에 그 선들에 판정). CastSlashStorm → Evt_SlashLine 타이머(SlashStagger 0.06초마다 1줄, SlashLines 10줄): RandomArenaPoint + 무작위 각도(0~180) 선을 BP_CoreLaser로 생성(길이 SlashLength 3400·폭 SlashWidth 50·회전 0·피해 SlashActive 0.25초), WarnTime = (SlashLines−1−SlashIndex)×SlashStagger + SlashFinalWarn 0.6 → 늦게 그은 선일수록 경고가 짧아 **모든 선이 같은 순간 판정**. 공격 데이터 SlashStorm(선딜 0.5·후딜 1.8·쿨 14, 페이즈 무관). 재로드 컴파일 오류·경고 0(verify_arthur2.log). 실제 플레이 미검증 |
| 2026-11-14 | **아서 재구성(코베스·물새 난무 참고)** (setup_arthur.py 재실행, 재로드 컴파일 오류·경고 0, verify_arthur.log). 사용자 확정: 검의 비 = 코베스 평행 띠(세로/가로/격자 매번 무작위, 한 번에), 검기 = 코베스 큰 초승달 참격, 이기어검 = 코베스 깃털 발사(직선 전조 → 빠른 직선 검, 페이즈 무관 여러 번, 유도 삭제), 난무 = 말레니아 물새 난무 느낌(1페이즈부터, 3묶음). Attacks: Slash·Crescent·Backstab·ShadowHand·StunWave·Feathers·SwordRain·Flurry. Crescent = StartBurst(CrescentShots 3, 재조준), Arthur ProjectileClass 기본 = CrescentClass(BP_WolfSlash 임시). Feathers = Evt_FeatherAim(AimAtTarget → FeatherBase → FeatherCount개 BP_EnemyTelegraphLine 부채꼴 FeatherSpread, FeatherWarn) → Evt_FeatherFire(ProjectileClass=SwordClass → 각 각도 FireProjectile → CrescentClass로 복구) × FeatherVolleys 4. SwordRain = RandomArenaPoint(HomeLocation) → RainPick 0/1/2 → LaneOrigin(Orientation, Index)(방 가장자리에서 시작, 간격 2·ArenaHalf/RainLaneCount) → SpawnRainLane = BP_CoreLaser(경고 RainWarn → 피해 RainActive, 회전 0, 길이 2·ArenaHalf). Flurry = Evt_FlurryBurst(AimAtTarget → 플레이어 쪽 min(거리−FlurryStopDist, FlurryLungeMax)만큼 K2_TeleportTo) → Evt_FlurryHit(DamageCircleAt FlurryRadius × FlurryHits, FlurryHitInterval 0.2 = 같은 DamageName 0.2초 간격 제한 고려) × FlurryBursts 3, 후딜 4.2초로 묶음 동안 다른 공격 안 함. BP_ArthurSword = 유도 없는 직선 투사체(그림 자리). 날아드는 동작은 임시로 짧은 순간이동. **실제 플레이 미검증** |
| 2026-11-14 | **오크 로드·던전 코어·아서 신규 BP** (Claude 헤드리스, 공용 빌더 `Scripts/EnemyArt/bpbuild.py` + `setup_ork_lord.py`·`setup_dungeon_core.py`·`setup_arthur.py`, 새 프로세스 재로드 8개 BP 컴파일 오류·경고 0, 로그 Saved/EnemyAnimRun/verify_all_bosses.log). 확정 규칙 = `Docs/Plans/BOSS_SKILLSET_REDESIGN_KO.md`. **새 에셋만 추가**, C++·BP_EnemyBase·BP_BossBase·AI 판단 루프 미수정. 수치는 전부 임시값(각 BP의 OrkLord/Core/Arthur 카테고리 Instance Editable 변수). 그림은 FB_Enemy_Temp. 공통 구조: OnAttackWindupStart/OnAttackRelease 오버라이드에서 Break S_EnemyAttack.AttackId == 이름 Branch 체인 → Prep*/Cast* 함수, 나머지는 Parent. 무작위 지점 = 함수 RandomArenaPoint(첫 호출 때 HomeLocation 저장, 반지름 ArenaMinRadius~ArenaRadius, 바닥+18). **① Ch2/BP_Boss_OrkLord**(부모 BP_BossBase): Attacks Fire·Water·Wind·Lightning·Earth·Totem. Fire = Evt_FireVolley 타이머 루프, FireRingCount 12발 360/12 간격 × FireVolleys 4회, 회차마다 +15도, FireProjectile(화상 FireBurnCoef). Water/Lightning/Wind = Prep에서 무작위 N지점 + ShowCircleTelegraph, Cast에서 DamageCircleAt + SpawnGroundZone 둔화 / DamageCircleAt + 범위 안이면 ApplyCrowdControl(Stun) / SpawnTornado(무작위 방향 직진). Earth = FireAtAngle 무작위 각도 EarthCount발. Totem = CastTotem(Array_Resize TotemSlots 3) → 1페이즈 무작위 빈 칸 1개 / 2페이즈 빈 칸 전부 SpawnTotemSlot(정삼각형 배치, RegisterSummon). 콤보 캐스트 = Cast 뒤 StartComboCast(2페이즈만): 다른 속성 무작위 → Attacks에서 그 AttackId 공격 데이터 찾기 → Prep → Evt_ComboCast(Delay ComboCastDelay) → Cast. **② Ch2/BP_OrkTotem**(부모 C++ AARBaseEnemy, AI 없음, 체력 300): BeginPlay에서 플레이어에게 무작위 1개(쿨타임 감소 Flat −20 / 마나 회복 −50% / 공격속도 −30%, Duration −1) + 둘레 BP_GroundZone 표시(피해 0), Tick에서 범위 안이면 칸별 약화(0 AttackPower / 1 SpellPower / 2 MagicDefense −20%), EndPlay에서 모두 해제, 사망 시 Destroy. 침묵은 공용에 없어 사용자 선택으로 대체. **③ Ch3/BP_Boss_DungeonCore**(부모 BP_BossBase, BaseStats MoveSpeed 0): BeginPlay(Parent 뒤) ApplyStatModifier(OverallDamageReduction, bGuaranteeInvulnerability) → Evt_CheckWave 반복 타이머 → WaveStartDelay 뒤 Evt_NextWave. 웨이브 = WaveSize마리 직접 SpawnActor(짝수 칸 3층 WaveNativeClasses, 홀수 칸 1·2층 WaveBoostedClasses + AttackPower·MaxHealth +WaveBoostPercent), SpawnDefaultController, RegisterSummon, WaveAlive. 살아 있는(IsValid·IsDead 아님) 적 0 → WaveInterval 뒤 다음 웨이브, WaveCount 초과 → Evt_CoreDepleted(타이머 해제 → 무적 해제 → 자기 치명 피해 → 0.3초 뒤 살아 있으면 Destroy). 공격 Concentric(Evt_ConcRing)·Spiral(Evt_SpiralShot 두 갈래)·Radial·Lasers(LaserCount 회전, 시전마다 방향 무작위)·LineLasers(무작위 위치 가로지르는 줄)·DropLasers(무작위 원 낙하)·SplitOrb(ProjectileClass를 잠시 OrbClass로 바꿔 FireProjectile). **④ Ch3/BP_CoreLaser**(Actor): 경고(WarnTime) → 활성(ActiveTime, RotateSpeed 회전, Width 안이면 DamageInterval마다 ApplyCombatDamage) → 파괴. 표시는 BP_EnemyTelegraphLine을 FaceTo로 돌림. **⑤ Ch3/BP_CoreSplitOrb**(부모 BP_EnemyProjectile): Destroyed에서 상하좌우 BP_EnemyProjectile 4발. **⑥ Final/BP_Boss_Arthur**(부모 BP_BossBase): Slash(부채꼴 히트박스 + Evt_AfterImage 3회 같은 자리), SwordWave(StartBurst 5연사 재조준), Backstab(플레이어 너머로 K2_TeleportTo → AimAtTarget → Evt_Backstab 히트박스), ShadowHand(피해 없음, PullRange 안이면 플레이어를 아서 앞으로 K2_TeleportTo), StunWave(피해 없음, 원 안 기절), FlyingSwords(Evt_SwordVolley 부채꼴 SwordCount, 1페이즈 1회/2페이즈 3회). 반사 = On Damage Applied(Parent 뒤) RandomBoolWithWeight(0.2) → 받은 HealthDamage를 공격자에게 ApplyCombatDamage + 같은 양 RestoreHealth. 검의 비(코베스 패턴 대기)·난무(보류) 제외. **⑦ Final/BP_ArthurSword**(부모 BP_EnemyProjectile): BeginPlay에서 ProjectileMovement SetIsHomingProjectile·SetHomingTargetComponent(플레이어 루트)·SetHomingAccelerationMagnitude. 새 BP를 다시 만들 땐 에디터 밖에서 새 .uasset을 지운 뒤 실행(에디터 안 삭제 후 재생성은 충돌). **실제 플레이 미검증** |
| 2026-11-14 | **늑대 보스 → 늑대인간 스킬셋** (Scripts/EnemyArt/setup_werewolf_skillset.py, Claude 헤드리스·재로드 검증 컴파일 오류 0, 사용자 확정 규칙 `Docs/Plans/BOSS_SKILLSET_REDESIGN_KO.md` 2장). **BP_Boss_Wolf만 수정**, BP_EnemyBase·BP_BossBase·AI 판단 루프 미수정. ① Attacks = Bite·Dash·Leap(Slash·Roar 항목 삭제, OnAttackWindupStart/OnAttackRelease의 Switch 케이스와 ShowFanLineTelegraph·FireSlash×3·CastRoar 노드 삭제). ② 기본 공격(AttackId Bite = StartCombo): Hits ← SelectInt(A=ComboHitsP2 5, B=ComboHitsP1 3, bPickA=bPhase2). 새 변수 ComboHitsP1·ComboHitsP2·ShockwaveCount(Int, 카테고리 Wolf, Instance Editable). ③ **ComboLand 오버라이드**(늑대 안): Parent: ComboLand(히트박스·다음 전조) → FireSlash(Attack=Get ComboAttack, AngleOffset 0) = 타마다 발톱 참격 투사체. ④ 새 함수 **FireShockwave(Attack, AngleOffset)** = FireSlash 복사본(SpawnActor BP_WolfSlash 임시, GetFloorLocation Offset 36, Facing = RotateAngleAxis(AttackDirection, AngleOffset, Z), TrackEnemyEffect) — 충격파 그림이 생기면 이 함수의 Class만 교체. ⑤ LandLeap: 2페이즈 내리찍기(SlamDelay 타이머 → Evt_Slam → DamageCircleAt) 삭제 → Branch(bPhase2).then → ForLoop(0 ~ ShockwaveCount−1) → FireShockwave(LeapAttack, Index × SafeDivide(360, ShockwaveCount)) = 8발 45도 간격. 착지 원형 피해(Parent: LandLeap)는 1·2페이즈 모두 유지. ⑥ Evt_Bleed: RandomBoolWithWeight(BleedChance) → **Get bDashing**(공용 StartDash가 켜고 StopDash가 끄는 값) = 돌진 적중 시 확정 출혈. ⑦ CastRoar: 소환(SummonAround)·범위 버프 삭제, 입력 Attack 삭제 → ApplyStatModifier(Target=Self, Make ARStatModifierSpec(MoveSpeed, AdditivePercent, RoarMoveSpeedPercent, Duration=RoarBuffDuration)) → 같은 방식 AttackSpeed. RoarBuffDuration −1 = 영구(C++ 기준 −1은 무한). ⑧ **OnPhase2Start 오버라이드**(BP_BossBase가 그로기 끝(Evt_EndPhase2Groggy)에서 호출): Parent → CastRoar. ⑨ 삭제 변수: BleedChance·RoarSummonPattern·RoarSummonRadius·RoarBuffRadius·SlamLocation·SlamRadius·SlamDelay. DA_WolfRoarSummon 에셋은 남아 있으나 사용 안 함. 백업 Saved/WerewolfBackup_20261114_154404, 로그 Saved/EnemyAnimRun/werewolf2.log·verify_werewolf.log. 수치 미정(현재 값 유지): 포효 이동·공속 +100%, 발톱 참격·충격파 속도 1000/사거리 1500(BP_WolfSlash 기본값), 피해 계수. 늑대인간 그림 없음. **실제 플레이 미검증** |
| 2026-11-13 | setup_enemy_anim_bp.py **Claude 헤드리스 실행 완료·재로드 검증**(컴파일 오류 0). 실제 PlayAnim 구조 = Branch(bFacingRight) → Set AnimPending(Right/Left) → Branch(IsValid(AnimPending) AND (AnimPending≠Sprite.GetFlipbook OR Restart)) → SetFlipbook → SetLooping → PlayFromStart (SelectObject는 Flipbook 핀에 바로 못 이어 변수 방식). 변수 AnimPending 추가. Evt_UpdateFacing은 이벤트 그래프 페이지 06_Facing, On Action Cancelled는 01_AttackFlow |
| 2026-11-13 | **공격 이펙트 방향 회전 수정** (fix_attack_fx_direction.py, 사용자: '지금은 그냥 오른쪽 왼쪽 고정이더라고'): 기존 PlayAttackFX는 bFacingRight(몸 좌우 2방향)로 미리 골라 BP_EnemyFX에 단일 Flipbook만 넘겨 대각선 공격에도 좌우만 보였다. 지금은 Right·Left 둘 다와 실제 AttackDirection을 BP_EnemyFX에 넘기고, BP_EnemyFX가 직접 반구 선택+회전을 계산한다. BP_EnemyFX 변수 변경: Flipbook 제거 → FlipbookR·FlipbookL·Direction(Expose on Spawn), FXBaseRotation(Rotator, 기본 0,90,-90, 화살과 같은 기준), FXPitch(내부 스크래치). Construction Script: Branch(IsValid(FlipbookR)) → Branch(NotEqual(FlipbookR,FlipbookL)) — 서로 다르면(좌우 쌍 있음): angle = DegAtan2(Dot(Direction,GetUpVector(Base)), Dot(Direction,GetForwardVector(Base))) → Branch(angle≥0) 참=SetFlipbook(R)·FXPitch=angle−90 / 거짓=SetFlipbook(L)·FXPitch=angle+90 → SetRelativeRotation(ComposeRotators(MakeRotator(Pitch=FXPitch), Base)). 같으면(방향 없는 이펙트, 늑대 착지먼지): SetFlipbook(R)만, 회전 없음(기존과 동일). 이후 공통: SetLooping→SetRelativeLocation(Depth)→PlayFromStart→SetLifeSpan. BP_EnemyBase.PlayAttackFX(시그니처 동일 Right/Left/Depth/bAttach): Branch(IsValid(Right)) → SpawnActor BP_EnemyFX(Transform=Sprite 월드, FlipbookR=Right, FlipbookL=Left, Direction=Get AttackDirection, Depth=Depth) → Branch(bAttach) → AttachActorToComponent. 사용하지 않게 된 FXPending 변수 삭제. 재로드 검증(새 프로세스): BP_EnemyFX·BP_EnemyBase 컴파일 오류 0, 분기·연결 확인(verify_fx_dir.log). 수정 중 중간 컴파일 단계에서 로그에 찍힌 오류 2건은 그래프를 비우고 다시 쌓는 과정의 일시적 상태이며 최종 저장본에는 없음. 실제 플레이 미검증(대각선 공격 이펙트 각도 확인 필요) |
| 2026-11-13 | **공격 이펙트 + 일반 늑대 그림** (setup_enemy_attack_fx.py, Claude 헤드리스·재로드 검증, 컴파일 오류 0). 새 `BP_EnemyFX`(Base, Actor): 컴포넌트 FX(PaperFlipbook), 변수 Flipbook(PaperFlipbook)·Depth(Float) 둘 다 Expose on Spawn. Construction Script: Branch(IsValid(Flipbook)) → SetFlipbook → SetLooping(false) → FX.SetRelativeLocation(0, Depth, 0) → PlayFromStart → SetLifeSpan(GetTotalDuration + 0.05). BP_EnemyBase(카테고리 FX): 변수 AttackFXR/L·AttackFXDelay·AttackFXDepth(-0.4), AttackFX2R/L·AttackFX2Delay·AttackFX2Depth(-0.2), LeapFXR/L·LeapFXDelay·LeapFXDepth(+0.4), LandFX·LandFXDepth(-0.4), FXPending. 함수 `PlayAttackFX(Right, Left, Depth, bAttach)` = Branch(bFacingRight) → Set FXPending → Branch(IsValid) → SpawnActor BP_EnemyFX(Transform = Sprite.GetWorldTransform, AlwaysSpawn, Flipbook, Depth) → Branch(bAttach) → AttachActorToComponent(Sprite, KeepWorld×3). 커스텀 이벤트 Evt_AttackFX1/Evt_AttackFX2/Evt_LeapFX = Delay(xxDelay) → Branch(IsActionActive(ActionComp, CurrentAttackHandle)) → PlayAttackFX(xxR, xxL, xxDepth, 붙임). OnAttackWindupStart(기본 본문): IsValid(AttackFXR) → Evt_AttackFX1 → IsValid(AttackFX2R) → Evt_AttackFX2. PrepareLeap 맨 앞: IsValid(LeapFXR) → Evt_LeapFX. LandLeap 맨 앞: IsValid(LandFX) → PlayAttackFX(LandFX, 안 붙임). FX 피벗 = 몸 피벗을 FX 픽셀로 옮긴 값(아트 합성 위치 그대로, 물기는 프레임별). Depth는 스프라이트 법선(+ = 몸 앞). BP_Goblin: GoblinSlash 0.5초/-0.4, GoblinBladeTrail 0.5초/-0.2. BP_Wolf: Idle/Move/Attack(물기)/Hit 플립북, HitAnimSeconds 0.42, Slash 선딜 0.76/후딜 0.54(물기 접촉 12번), WolfBite 0.61초/-0.4, WolfClaw 도약 12번 0.93초/+0.4, WolfLand 착지. BP_Wolf OnAttackWindupStart: Leap → SetAttackAnim(FB_Wolf_Leap) → PrepareLeap, 그 외 → SetAttackAnim(FB_Wolf_Attack) → Parent. 늑대 사망 FB_Wolf_Death_R/L(R/L 두 방향, 700ms 원본 속도)은 임포트만. 실제 플레이 미검증 |
| 2026-11-13 | **바닥 그림 기준 높이 정정** (set_enemy_visual_heights.py, 사용자: 메인 레벨에서 조준선이 바닥 아래·'조준선이나 이미지 다 바닥보다 위'): 방 NavFloor(충돌) 윗면 Z -16, 바닥 TileMap 그림 Z 0, GetFloorLocation은 캡슐 바닥(=충돌 윗면) 기준 → 모든 Offset +16. TelegraphHeight 10→**26**(그림+10) / ArrowHeight(Archer_Base·고블린·오크·골렘 궁수)·FireballHeight(BP_Ork_Shaman) 20→**36**(그림+20) / BP_Boss_Wolf FireSlash 리터럴→**36** / 바닥 효과 0→**18**(그림+2): PrepareLob(LobTarget 착지점), CastTornado, BP_Green_Slime·BP_purple_Slime 장판. 순서: 바닥효과 18 < 조준선 26 < 투사체 36 < 적 그림(캡슐 중심 88). 재로드 값·컴파일 오류 0 확인. BP_Orc_Shaman_C는 Blueprint가 아닌 생성 클래스 파일이라 건너뜀(FireballHeight 미적용). 백업 Saved/VisualHeightBackup_20261113_114704(원본) |
| 2026-11-13 | **조준선·전조 높이 10cm** (setup_telegraph_height.py, Claude 헤드리스·재로드 검증, 컴파일 오류 0): BP_EnemyBase 변수 `TelegraphHeight`(Float, Attack, Instance Editable, 기본 10, 이전 리터럴 2.0). ShowLineTelegraph·ShowSectorTelegraph·ShowFanLineTelegraph의 GetFloorLocation.Offset ← Get TelegraphHeight. ShowCircleTelegraph는 SpawnTransform Location ← MakeVector(X·Y = BreakVector(입력 Location), Z = BreakVector(GetFloorLocation(Offset=TelegraphHeight)).Z) — 도약·물 투척·보스 원 전조 모두 적용, LobTarget(착지점)은 그대로. 높이 기준(사용자 확정): 조준선 10 < 투사체(ArrowHeight·FireballHeight 20) < 적 그림(캡슐 HalfHeight 88). 남은 확인: 늑대 FireSlash Offset 리터럴(문서상 0 → 조준선보다 아래), CastTornado·슬라임 장판 0. 화살 BP는 사용자가 직접 InverseTransformDirection 적용·ArrowSprite 스케일 1.2로 저장(11:32) |
| 2026-11-13 | **고블린 화살** (setup_goblin_arrow_bp.py, Claude 헤드리스 실행·재로드 검증, 컴파일 오류 0): ① BP_EnemyBase 변수 `ProjectileClass`(BP_EnemyProjectile 클래스 참조, 카테고리 Attack, 기본 BP_EnemyProjectile) → FireProjectile의 SpawnActor Class 핀에 Get 연결(기존 노출 핀 연결 유지 확인). ② 새 `BP_GoblinArrow`(Blueprints/Ch1, 부모 BP_EnemyProjectile): 컴포넌트 ArrowSprite(PaperSprite, Collision 아래, SPR_GoblinArrow, 회전 (0,90,-90), NoCollision, 스케일 5 → **사용자 플레이 후 너무 크다 하여 2.5**(조정은 ArrowSprite Details의 Scale)), 변수 ArrowBaseRotation(Rotator, 기본 0,90,-90). Construction Script: Parent → Visual.SetVisibility(false) → ArrowSprite.SetRelativeRotation(Combine Rotators(MakeRotator(Pitch = Atan2(Degrees)(Y=Dot(Facing, GetUpVector(ArrowBaseRotation)), X=Dot(Facing, GetForwardVector(ArrowBaseRotation)))), ArrowBaseRotation)). 8방향 계산 확인: 화살 끝 = Facing. ③ BP_Goblin_Archer.ProjectileClass = BP_GoblinArrow. **추가(사용자: 이미지가 조준 시작 방향으로 회전돼 있음)**: fix_goblin_arrow_tick_rotation.py로 BP_GoblinArrow EventGraph에 Event Tick → Branch(VSize(GetVelocity) > 1) → ArrowSprite.SetRelativeRotation(같은 공식, Facing 대신 **InverseTransformDirection(Get Actor Transform, GetVelocity)** = 액터 기준 속도) 추가. 이유: 부모 ProjectileMovement의 Rotation Follows Velocity = True라 액터 자체가 비행 방향으로 돌아감 → 월드 방향을 쓰면 각도가 두 번 적용됨(사용자: '항상 아래'). 5방향 계산 확인: 화살 끝 = 비행 방향. 부모 투사체엔 Tick 없음, 기존 Event BeginPlay → Parent: BeginPlay 유지 확인 |
| 2026-11-13 | 사망 그림: FB_GoblinWarrior_Death·FB_GoblinArcher_Death·FB_BlueSlime_Death 임포트(단방향 16장, 원본 1000/1000/1140ms). 사용자 요청으로 **1.5배속을 플립북에 넣음**(Frames Per Second 150) → 실제 길이 전사·궁수 0.667초, 슬라임 0.760초. BP에서 Play Rate 변경 불필요, 끝 자세 대기는 Get Total Duration 기준. **BP 사망 처리 미연결** — 사용자가 직접 (쓰러짐 0.5초 배속 → 끝 자세 잠깐 유지 → 깜빡임 → 삭제) 예정. 참고: 유물 N086 처치 후 연쇄는 즉시 삭제 시 실패 기록 있음(유물_제작_상세기록 292행, 해결 API = HitContext.TargetLocationSnapshot, 유물 쪽 연결 대기) |
| 2026-11-13 | 보스 여러 스킬 그림: 사용자 제안 채택 — 공격 들어갈 때 AnimAttackR/L 변수를 그 스킬 그림으로 바꾸고 바로 재생. 공용 함수 `SetAttackAnim(Right, Left)`(Set AnimAttackR/L → PlayAnim Restart ✔) 추가(setup_enemy_anim_bp.py). 보스는 OnAttackWindupStart의 Switch(AttackId) 각 핀에서 호출, 2페이즈 전용 그림은 bPhase2로 골라 넘김. S_EnemyAttack 구조체 변경 없음. 남은 것: 그로기 그림을 UpdateAnim이 덮어쓰지 않게(EnterPhase2에서 AnimLockUntil = 지금 + Phase2GroggyTime) |
| 2026-11-13 | 사용자: "이미지 관련은 Claude가, BP 노드는 연결 순서대로 깔끔하게" + "선딜 등은 이미지 수치대로". `Scripts/EnemyArt/setup_enemy_anim_bp.py`(에디터 py) 작성: BP_EnemyBase에 변수 AnimIdleR/L·AnimMoveR/L·AnimAttackR/L·AnimHitR/L(Flipbook)·AnimLockUntil·HitAnimSeconds, 함수 PlayAnim(Right, Left, Loop, Restart: bFacingRight로 선택, 현재 플립북과 다를 때만 SetFlipbook→SetLooping→PlayFromStart)·UpdateAnim(AnimIdleR 있음 → 잠금 시간 지남 → 공격 중 Attack / 속도>10 Move / 그 외 Idle)·PlayHit(Hit + AnimLockUntil), 노드는 실행 순서대로 왼쪽→오른쪽 배치. 기존 그래프: Evt_UpdateFacing bDeadHandled False 뒤 UpdateAnim 삽입, UpdateFacing 기울기 SetRelativeRotation 삭제(+남는 순수 노드 정리), 스케일 반전 bPickA ← OR(bFacingRight, IsValid(AnimIdleR)), On Damage Applied(공격 중 아님) → PlayHit, ReceiveActionCancelled 끝 → PlayHit. 자식 기본값: 플립북 8개 + HitAnimSeconds(0.38/0.38/0.42) + **공격 선딜·후딜을 그림 기준으로**: 전사 0.68/0.57(타격 프레임10), 궁수 1.18/0.55(발사 프레임20), 슬라임 0.54/0.52(돌진 시작 프레임6). 실행 전 수정 BP .uasset을 Saved/EnemyAnimBackup_<시각>/에 복사 |
| 2026-11-13 | 사용자: 플립북 임포트 완료. **고블린 화살** 추가: Scripts/EnemyArt/import_goblin_arrow.py → /Game/Game/Art/Characters/Enemies/Ch1/GoblinArcher/Projectiles/T_GoblinArrow·SPR_GoblinArrow(16×8, 오른쪽 향함, 피벗 중앙 8,4, 0.32). 투사체 `BP_GoblinArrow`(부모 BP_EnemyProjectile) + PaperSprite `ArrowSprite`, BeginPlay에서 Facing을 카메라 오른쪽·위 벡터에 투영한 각도(DegAtan2)만큼 화면 평면 회전(Pitch, 기본 회전과 Compose). BP_EnemyBase.FireProjectile의 Spawn Class를 변수 `ProjectileClass`(BP_EnemyProjectile Class, 기본 BP_EnemyProjectile)로 바꾸고 BP_Goblin_Archer만 BP_GoblinArrow 지정 — 다른 궁수 영향 없음. 아트 발사 프레임 20 = 1.18초(선딜 맞추기는 수치 조정 때) |
| 2026-11-12 | **고블린 전사·궁수·파랑 슬라임 그림 적용 착수**(사용자: 기본·이동·공격·피격, 파랑 슬라임만, 파이썬 임포트). Scripts/EnemyArt/build_enemy_anim_sheets.py(ArtSource R/L PNG → Saved/EnemyAnimImport 시트+시간 json) → import_enemy_anim_flipbooks.py(에디터 py, 사용자 지시로 플레이어·유물과 같은 그림 트리 **/Game/Game/Art/Characters/Enemies/Ch1/<적>/Textures·Sprites·Flipbooks**, 0.32 PPU, 피벗 16,30, 100fps·frame_run=ms/10). 플립북 FB_<적>_<Idle/Move/Attack/Hit>_<R/L>(슬라임 Attack=Charge). BP_EnemyBase 안: 변수 AnimFlipbooks(Map Name→Flipbook, 키 "Idle_R" 등)·CurrentAnimKey·AnimLockUntil·HitAnimSeconds, 함수 PlayAnim(Base, Loop, Restart)·UpdateAnim(Evt_UpdateFacing 타이머 0.05초에서 호출, Tick·AI 판단 루프 미수정)·PlayHit(On Damage Applied 비공격 중 / 공격 취소 시). 사용자: **플레이어 위치에 따른 기울기 회전 제거** → UpdateFacing N5(K2_SetRelativeRotation) 삭제. 그림 있는 적은 좌우 스케일 반전 끔(L 그림 사용), 그림 없는 적은 기존 반전 유지. 방향 판정은 기존 UpdateFacing의 bFacingRight(카메라 오른쪽 기준) 재사용 |
| 2026-11-12 | 늑대 출혈 패시브: 사용자 확정 **늑대 보스 전용**(공용은 나중에 필요할 때), 중첩 = **시간만 갱신**(RefreshSameName). 구현: 늑대 BeginPlay(Parent 뒤) → Get ARCombatSubsystem → Bind OnDamageHit(Subject=공격자, 적중 효과 발동 시만) → Evt_Bleed: Subject == Self AND Random Bool with Weight(BleedChance 0.2) → ApplyDamageOverTime(Attacker Self, Target=Result.HitContext.Target, ~~고정 피해~~ → 같은 날 사용자 "화상과 같게": **Base 0 + 늑대 공격력 × BleedCoef 0.2, 3초·0.5초 간격(6틱), Can Crit ✔**, **Apply on Hit Effects ✘**, Dot Name Wolf_Bleed, RefreshSameName). 주술사 화상: 사용자 재붙여넣기로 확인 결과 **이미 Dot Name=Burn·RefreshSameName(중첩 안 됨)** — 구조 문서(10-15 추출)가 옛 값이었음, 수정 불필요. 화상은 고정 피해 아님(Base 0 + 공격력×BurnCoef) |
| 2026-11-12 | 늑대 포효 사용자 테스트: **ApplyAreaStatBuff 버프 동작 확인**. SummonAround(맵 외부 소환)는 맵이 보스를 생성하는 방이 없어 **미테스트**. 포효 공격 데이터 Roar(선딜0.5·후딜1.7·쿨15·MaxRange2000·전조✘·계수0) + OnAttackRelease Switch Roar → CastRoar |
| 2026-11-12 | 공격속도 버프 영향 범위 확인(BP_EnemyBase 구조 문서): `Scaled(초) = 초 × 100 ÷ max(최종 AttackSpeed, 1)` 적용 = **선딜(WindupSeconds) 타이머·전조 표시 시간(Line/Circle/Sector)·후딜(RecoverySeconds)**. **쿨타임은 미적용**(공격 선택 시 Now − LastAttackTimes ≥ Cooldown 원값 비교). 돌진·도약 이동 시간, 콤보·연사 간격 등 다른 타이머도 Scaled 미사용. +30% → 시간 약 0.77배. 사용자 확정: **현재 범위(선딜·전조·후딜)로 충분, 쿨타임 적용 안 함** |
| 2026-11-12 | 공격력 버프 반영 여부 확인(코드): 피해 = BaseDamage + 공격자 **최종** AttackPower(GetFinalStat, 보정 포함) × AttackPowerCoef (ARDamageResolver.cpp:37, ARCombatSubsystem.cpp:558). 히트박스(Attacker=GetCombatSource)·투사체(Attacker=Source, 맞는 순간 값)·DamageCircleAt(Self)은 Base 0 + 계수라 **AttackPower 버프 자동 반영, 구조 수정 불필요**. 예외: BP_GroundZone(Attacker=장판 자신, Base Damage=고정 BaseDamage, 계수 0)·BP_PoisonGauge(Base=PoisonDamage, 계수 0)는 반영 안 됨 — 필요 시 별도 수정 |
| 2026-11-12 | 팀원(맵) 기존 기능 확인: 방 DA 소환 규칙(FARMapSpawnRule)의 **"소환자 사망 시 생성된 적 제거"**(bRemoveOnSourceDeath, 기본 false) — ARMapEncounterComponent Tick에서 소환자 사망 시 자식 MarkDead+Destroy. **맵 외부 소환 경로(외부 소환 예약 → 예약된 적 생성·등록 → 외부 소환 완료)로 만든 적에만 적용**. BP_BossBase.SummonAround는 SpawnActor 직접 생성이라 미적용(방 클리어 집계·퇴장 정리에도 미등록). → 사용자 **A(맵 외부 소환) 선택**. 구현 안: 소환 패턴 DA `DA_WolfRoarSummon`(UARMapSpawnPattern, 규칙 WolfRoar_P1 요청 2 / WolfRoar_P2 요청 4, 후보 BP_Wolf, 최소 성공 0, 클리어 집계 켬, 소환자 사망 시 생성된 적 제거 켬, 상한 없음) + SummonAround를 (Pattern, RuleId, Radius)로 교체: 객체의 원래 방 전투 관리자(Self) → IsValid → Make ARMapExternalSpawnSpec(Context=객체의 원래 맵 문맥(Self), Source=Self, PlanKey=Summon/이름/SummonActionCount) → 외부 소환 예약 → 성공 시 Plan.Enemies ForEach → 예약된 적 생성·등록(Index, 원형 위치) → 외부 소환 완료. RegisterSummon/KillSummons 불필요. **맵이 생성하지 않은 보스(테스트 레벨 직접 배치)는 전투 관리자가 없어 소환 안 됨** |
| 2026-11-12 | 늑대 물기(공용 잡기) **보류**(사용자). 포효 확정: 소환 2/4(2페이즈), 버프 = 범위 안 적 + 자신, 상한 없음. 구현 안: BP_BossBase `SummonAround(Class, Count, Radius)`(원형 배치 Spawn → RegisterSummon, 던전 코어도 사용 가능) + 늑대 `RoarBuff`(GetAllActorsOfClass BP_EnemyBase → 거리 ≤ RoarBuffRadius → ApplyStatModifier MoveSpeed·AttackSpeed AdditivePercent(값 30 = +30%, 계산식 (기본+Flat)×(1+합/100)), Duration) + `CastRoar`(bPhase2 → 수 선택 → 소환 → 버프 순서) |
| 2026-11-11 | 늑대 우두머리 도약 1회 + 2페이즈 내리찍기 **동작 확인**(사용자). LandLeap 오버라이드 타이머 ActionHandle ← CurrentAttackHandle |
| 2026-11-11 | 늑대 물기 규칙 확정(사용자): 씹기 3회, 탈출 없음, 던지기 = 늑대 앞쪽(AttackDirection), 붙잡기 = 기존 Stun. 구현 안: TryBite(거리 판정 → ApplyCombatDamage → Applied면 StartGrab) → StartGrab(Apply Crowd Control Stun + 입 앞으로 플레이어 위치 이동 + 반복 행동 타이머 Evt_Chew) → Evt_Chew(위치 다시 맞춤 + 피해, 3회 뒤 ThrowGrab) → ThrowGrab(Launch Character). Tick·AI 루프 수정 없음. 같은 날 사용자: **공용으로 빼기** → BP_EnemyBase에 TryGrab/StartGrab/HoldGrabTarget/Evt_GrabHit/ThrowGrab + OnAttackCleanup에 bGrabbing 정리, 늑대는 OnAttackRelease Bite → TryGrab만 |
| 2026-11-10 | 늑대 우두머리 돌진 거리 7m → **12m**(사용자). DashDistance 1200, 전조 길이 1200·폭 160. 돌진 시간/속도는 미정(속도 유지 시 약 1.03초) |
| 2026-11-10 | 늑대 우두머리 도약 **1회**로 변경(3연속 폐기, 사용자). 2페이즈 = 착지 피해 뒤 **내리찍기**(더 넓은 원형 피해 1회, 회전 할퀴기 대체). 구현: 공용 PrepareLeap/StartLeap 그대로 + 늑대에 LandLeap 오버라이드(bLeaping일 때 Parent → bPhase2면 SlamDelay 뒤 DamageCircleAt(LeapAttack, 착지 위치, SlamRadius)) |
| 2026-11-10 | 늑대 우두머리 참격 3갈래: 투사체 `BP_WolfSlash`(부모 BP_EnemyProjectile, 충돌 반지름 75) + 늑대 안 `FireSlash(Attack, AngleOffset)`(FireProjectile 복사). 공용 전조 `ShowFanLineTelegraph` 추가(BP_EnemyBase) + 따라가는 여러 갈래 전조 `BP_EnemyTelegraphLineFan`(부모 BP_EnemyTelegraphLine, AngleOffset 유지하며 AimTarget 추적). bAimOnRelease = 끄면 선딜 시작 때 한 번 조준·고정, 켜면 전조가 따라오고 발동 직전 재조준(재조준 시점 앞당기는 값은 없음). 거대 골렘 부채꼴 전조도 bAimOnRelease 켜면 따라옴(사용자 테스트) |
| 2026-11-10 | 늑대 우두머리 기본 = **할퀴기 3연타**(AttackId Claw, StartCombo). **물기** 새 스킬(사용자): 1회 물기 → 적중 시 플레이어를 문 채 들고 2~3회 씹기(추가 피해) → 던지기. 구현 방향(플레이어 BP 수정 없이): 적중 시 플레이어 Stun(잡기 시간) + 매 틱 입 위치로 플레이어 위치 이동 + 씹기 타이머마다 DamageCircleAt/ApplyCombatDamage + 끝에 Launch Character로 던짐. BP_BossBase 그로기 동작 확인(사용자 테스트) |
| 2026-11-10 | 실제 이름 **BP_BossBase**(Blueprints/Base) 제작 확인, 구조 문서 `블루프린트구조/BP_BossBase.md`. 수정 필요: EnterPhase2의 IsValid(GroggyFlipbook) **Is Not Valid → ApplyCrowdControl** 연결 누락(그로기 그림 없으면 2페이즈가 시작 안 됨) |
| 2026-11-10 | **BP_Boss_Base**(부모 BP_EnemyBase) 신설 결정: 보스 4종 공통 = HP 60% 이하 → 그로기(자기 Stun) → 2페이즈, 그로기 동안 보스별 그로기 그림(GroggyFlipbook)으로 교체 — 색 곱하기 방식 취소(사용자 11-10), 사망 시 소환수 제거. **던전 코어도 그로기 있음**(사용자, 기존 "그로기 없음" 폐기) → 페이즈 사용 여부 Bool 없음. 그로기 끝나면 원래 그림으로 복귀 |
| 2026-11-09 | 늑대 우두머리(BP_Boss_Wolf, 부모 BP_Melee_Base) 착수. 2페이즈 강화 확정(사용자): 도약 범위↑ + 착지 피해 뒤 회전 할퀴기 원형 피해 / 돌진 길이↑ + 끝나면 재조준 2회 추가(총 3회) / 참격 3갈래 2연속 / 소환 4마리. 1페이즈 할퀴기 = StartCombo(3, 0.35, 전진) |
| 2026-11-09 | 패링 기절 안 걸림 원인: 막힘 알림(OnDamageBlocked)은 플레이어 공격의 피해 처리 **도중**에 옴 → 그 안에서 바로 SpawnMeleeHitbox하면 히트박스의 ApplyCombatDamage가 **대기열(Outcome=Queued)** 로 들어가 피해는 나중에 들어가지만 히트박스의 `Outcome == Applied` 조건이 거짓 → 기절 건너뜀(ARCombatSubsystem::ApplyCombatDamage, bProcessingDamage). 해결(골렘만): Evt_GuardBlocked True → Set bParried(true) → **Delay Until Next Tick** → DoParry. 공용 히트박스·C++ 수정 없음 |
| 2026-11-09 | 거대 골렘 가드 테스트: 안 때려도 가드 중 피해 → 원인 = BP_Melee_Base.OnAttackRelease가 Guard에도 SpawnMeleeHitbox(기절 0) 실행. 골렘에 OnAttackRelease 오버라이드(Switch AttackId: Guard = 아무것도 안 함, Default = Parent) 필요. BP_Melee_Base에는 SpawnMeleeHitbox 오버라이드 없음(10-13 기록 폐기). Evt_GuardBlocked AND 3조건·True→DoParry 연결 확인 |
| 2026-11-09 | BP_GiantStoneGolem StartGuard 붙여넣기 확인: 중복 무적 노드(N7) 삭제됨, 무적 1개 → Set GuardModHandle에서 끝. 남은 것: StartGuard 끝 Bind(OnDamageBlocked) → Evt_GuardBlocked → DoParry → EndGuard, OnAttackWindupStart/OnAttackCleanup 연결 |
