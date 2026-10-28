# 적 BP 수정 지도 (하희찬)

> **용도:** "이걸 고치려면 어느 BP의 어느 함수를 열어야 하나"를 바로 찾기 위한 색인입니다.
> 만드는 순서·노드 연결은 [ENEMY_BASE_BUILD_STEPS_KO.html](ENEMY_BASE_BUILD_STEPS_KO.html), 기획은 [ENEMY_CONCEPT_DESIGN_KO.html](../../Content/Enemies/ENEMY_CONCEPT_DESIGN_KO.html)에 있습니다.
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
| `ShowCircleTelegraph(Attack, Location, Radius)` | 원 전조 |
| `ClearAttackTelegraph` | 전조 삭제 (발동 직전·Cleanup에서 자동) |

### 2-3. 판정·투사체
| 이름 | 입력 | 하는 일 / 수정 위치 |
|---|---|---|
| `SpawnMeleeHitbox` | Attack, Lifetime, **StunDuration** | BP_EnemyHitbox 생성. 기절은 히트박스 안 "맞음 → StunDuration>0 → Apply Crowd Control(Stun)" |
| `FireProjectile` | Attack, Speed, MaxDistance, Height, **BurnCoef** | BP_EnemyProjectile 생성. 화상은 투사체 안 "맞음 → BurnCoef>0 → Apply Damage Over Time" |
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

---

## 8. 노드 구조 문서 (`bp_structure/`)

[bp_structure/](bp_structure/) 폴더에 BP마다 **노드 하나하나의 입력값·연결**이 있습니다. 함수·이벤트마다 마지막으로 붙여넣은 T3D가 기준입니다.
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
