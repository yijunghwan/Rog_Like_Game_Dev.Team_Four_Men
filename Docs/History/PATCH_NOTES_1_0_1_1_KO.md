# 1.0.1.1 패치노트 (로컬)

2026-12-16 · 브랜치 `1.0.1.1`(`1.0.1` `7c0666a9`에서) · UE 5.8 · **1.0.2로 푸시**(VERSION 1.0.2, `origin/1.0.2`)

> **1.0.2 푸시 범위**: .1 · .2 · .5 · .3. **.4(본편 시작방 무기·중간방 허수아비)는 빠졌다.** 그래서 1층 시작방 "무기 들어야 문 열림"은 1자 레벨 층(`DA_Floor_Linear_*`)에서만 건다(`ARMapRuntimeComponent.cpp` StageRoom, .4 때 본편도 켠다). 진화소 게이트는 본편·1자 모두 켜져 있다. 패키징·쿡 확인과 PIE는 아직 안 했다(사용자 패키징 예정).

계획서: `game_dev/제작툴/언리얼/패치/1.0.1.1_밸런스_패키징/계획서.md`(저장소 밖). 하위 패치 .1 패키징 → .2 유물·맵 C++ → .5 액티브 자리 바꾸기 버튼(추가 요청) → .3 에셋 수치·문구 → .4 본편 무기 진행 순서로 진행한다.

## 1.0.1.1.1 패키징 누락

패키징본에서 B 유물 연출(N135~N229, 껍질·패링·참격 등)과 피격 비네팅이 보이지 않던 문제. 코드가 문자열 경로로만 불러오는 에셋은 쿡이 따라가지 못해 빠졌다.

- **바꾼 것** — `Config/DefaultGame.ini` 4줄.
  - `[/Script/Engine.AssetManagerSettings]` — 유물 연출 DA를 PrimaryAsset 타입 `ARRelicFxDefinition`(AlwaysCook, `/Game/Game/Objects/Items/Relics` 아래)으로 등록. 새 유물의 연출 DA도 자동으로 쿡된다.
  - `[/Script/UnrealEd.ProjectPackagingSettings]` `DirectoriesToAlwaysCook` — `/Game/Game/Foundation/Data`(`DA_HitFeedback`·`DA_CombatPresentation` 2개뿐), 유물 아이콘 스프라이트 `Art/Items/Relics/Active/Sprites`·`Passive/Sprites`(228개, 이전 쿡에서 35개 빠짐).
- **함께 확인한 것** — 적 캐릭터 BP(`Objects/Characters`, 72개) 안에 쿡에서 빠진 에셋 이름을 문자열로 부르는 곳은 없다. 쿡된 BP가 참조하는데 빠진 2개(`FB_WolfLeader_SlamRing` ← `BP_Boss_Wolf`, `T_avalon_icon_v02_32x32` ← `BP_Excalibur_W`)는 이벤트에 이어지지 않은 노드에만 있어 컴파일에서 빠진다 — 에디터와 패키징본의 동작이 같으므로 이번 범위가 아니다(작업표 #116).
- **검증** — ① 파일만(ini). ② 에셋 저장 없음. ③ 빌드 없음(C++ 변경 없음). ④ PIE 없음. 창 없는 실행 5회 뒤에도 ini 4줄 유지, 에셋 매니저가 `ARRelicFxDefinition` 66개를 등록(`ARItem` 236개 그대로). **쿡·패키징은 하지 않았다** — 사용자가 다시 패키징한 뒤 아래로 확인한다.

  ```powershell
  cd C:\Users\ghksd\Desktop\game_dev\제작툴\언리얼\패치\1.0.1.1_밸런스_패키징\도구
  python -B inspect_cook_coverage.py --strict
  ```

  종료 코드 0이고 결과 `Saved/Tools/<날짜>_cook_coverage/report.md`에서 `DA_RelicFx` 66/66, `DA_HitFeedback` 쿡 1, 유물 아이콘 228/228이면 통과. 이어서 패키징본에서 B 유물(N206 패링·N143 껍질·N180 참격)과 피격 비네팅이 보이는지 사용자 확인.

## 1.0.1.1.2 유물·맵 C++

계획서 2절 D·E·F·G·H 중 C++ 부분. 유물 문구·세트 DA·BP 핀은 1.0.1.1.3, 본편 시작방 무기·허수아비는 1.0.1.1.4에서 한다.

| 항목 | 지금 → 바꾼 값 | 위치 |
| --- | --- | --- |
| N206 되받이칼 패링 | 0.3초 확정 회피·50% 감소 동시, 쿨 0.6초 → **0.4초 확정 회피 → 이어서 0.3초 받는 피해 50% 감소**, 쿨 **0.7초**. 성공(쿨 초기화·스태미나 20·스택 +1)은 앞 0.4초에 피했을 때만 | `ARRelicBehaviorsB.cpp` `UARRelicB_N206::Parry` |
| N206 10스택 돌진 | AP 1000% → **1500%**(지속 피해 0.5초마다 AP 10% 10초 그대로) | `UARRelicB_N206::Dash` |
| 껍질 입장 스택 | 유물마다 2를 더함 → 가진 껍질 유물 중 **최댓값(2)** + 세트 보너스 | `ARRelicRules.cpp` `HandleRoomEnteredState` |
| 껍질 표시 | 1스택 `orbit1`, 2+ `orbit2` → 스택 수만큼 `orbit1`(최대 5개), 재생 위치를 1/N씩 어긋나게 | `ARRelicFx.cpp` `RefreshShell`, `AARRelicFxPlayer::SetPlaybackPhase` |
| N178 돈자루 | 골드 × 8 → **× 10** | `UARRelicB_N178::OnSkill` |
| N196 결계 | 0.5초마다 SP 12.5% → **15.6%** | `UARRelicB_N196::OnTickBehavior` |
| N197 불사르기 | 매초 SP 30% → **37.5%** | `UARRelicB_N197::OnTickBehavior` |
| N219 루인 랜스 | AP 300% → **375%** | `UARRelicB_N219::HitAlong` |
| N222 마력포 | 쓴 마나 × 0.15(상한 SP 6배) → **× 0.1875(상한 7.5배)** | `UARRelicB_N222::OnSkill` |
| N181 유리칼 | 500 × 층 → 층별 **500 · 2,000 · 4,000 · 4,000**(5층 이상 4,000) | `UARRelicB_N181::DamageForFloor` |
| N204 스펙트럼 | 0.25초마다 SP 125% → **150%** | `UARRelicB_N204::OnTickBehavior` |
| N205 난무 | 초당 스태미나 20 · 적중 AP 100% → **25 · 150%** | `UARRelicB_N205` |
| N208 무적버튼 | 무적 15초 · warn 12초 · off 15초 → **7초 · 4초 · 7초** | `UARRelicB_N208::OnSkill` |
| 1층 시작방 문 | 없음 → 1층 시작방에 무기 없이 들어오면 문 잠금, 무기를 들면 풀림(다시 들어와도 같은 판정). 안내 문구 없음 | `ARMapRuntimeComponent.cpp` `UpdateStartWeaponLock`(기존 `AcquireRoomDoorLock`) |
| 진화소 다음 층 이동 | 조건 없음 → 중간 점검방의 다음 층 이동(`bNextFloor`)은 지금 무기가 진화 가능하면 막고 "진화 정령에게 무기를 진화해야 다음 층으로 갈 수 있다"(상호작용 표시 자리). 진화할 것이 없으면(최종 단계·무기 없음) 열림 | `ARMapTravelNPC.cpp` |

- N201 종언은 C++ 변경 없음(1.0.1.1.3에서 DA 능력치만).
- 주의 — 껍질 세트 보너스(2·3·4개 +1/+2/+3)는 세트 DA `DA_RelicPresentation` S19 값이다. 1.0.1.1.3에서 바꾸기 전까지 실제 게임은 1~4개 = 2·3·3·4(지금 S19: 2개 +1 · 4개 +1).
- 주의 — 본편 1층 시작방에 무기가 놓이는 것은 1.0.1.1.4다. 그 전에 본편을 무기 없이 시작하면 1층 시작방 문이 열리지 않는다.
- 새 자동 테스트 `Private/Relics/ARPatch10112Tests.cpp` 4개: `AR.Relic.Patch10112.ShellMaxPlusSet`(임시 세트를 설정 DA 메모리에만 넣고 되돌림, 껍질 1~4개 → 2·3·4·5) · `ShellMaxNoStacking`(2·3 → 3) · `GlassBladeAndParryValues` · `AR.Map.Patch10112.StartLockAndEvolutionGate`(시작방 잠금 판정, 진화 가능 → 막힘, 최종 단계·무기 없음·점검방 밖 → 열림).
- **검증** — ① 파일(C++ 10개 + 새 테스트 1개). ② 에셋 저장 없음. ③ 에디터를 닫고 Editor 빌드 성공(`Saved/Logs/BuildEditor.log`, 바꾼 파일 경고 없음). 자동검사 `AR.Relic+AR.Map` 41개: 통과 38 · 경고 포함 통과 3 · 실패 0(12-15 기준과 같음, 새 4개 통과) — `Saved/Tools/20261216_0805_automation/p10112_relic_map-result.json`. ④ **PIE 하지 않음** — 패링 타이밍·껍질 N개 공전 모양·문 잠금 표시·게이트 안내 표시는 화면으로 확인하지 않았다.

## 1.0.1.1.3 에셋 수치·문구

계획서 4절 3행(1절 사용자 답 Q1 14·22, Q8 종언 능력치, 나머지 ★). 문구 숫자는 1.0.1.1.2 C++ 값에 맞췄다. 도구(저장소 밖) `1.0.1.1_밸런스_패키징/도구/1.0.1.1.3/`(`spec_10113.py` 값 표 · `apply_10113.py` · `verify_10113.py`).

| 항목 | 지금 → 바꾼 것 | 위치 |
| --- | --- | --- |
| 던전코어 기절 방어력 감소 | 그로기 기절 때 물리·마법 방어 −40 노드 2개 삭제(실행선 이어 붙임, 기절은 그대로) | `BP_Boss_DungeonCore` EventGraph |
| 상자 Active 가중치 | 나무철 16 → **14**, 실버·골드·프리즘 25 → **22** | `BP_RewardChest_Wood`·`_Silver`·`_Gold`·`_Prism_Placeholder` |
| 껍질 세트 S19 | 2개 +1 · 4개 +1 → **2개 · 3개 · 4개 각 +1**(누적 +1/+2/+3, 껍질 2·3·4·5) | `DA_RelicPresentation` |
| 껍질 문구 | N143·N144·N145·N166 세트 줄 3개(+1·+2·+3), N143 "여러 개 가져도 입장 시 2스택, 세트 효과로만 늘어난다" | 유물 DA |
| 종언 N201 | 능력치 공속 +44 → **+4**, 회피 4 · 이속 4% 그대로, **최대 체력 +4** 추가(발동 44회·4,444 그대로) | `DA_Relic_N201` |
| 딜링 액티브 BP 핀 ×1.25 | N004 30→37.5%·깨짐 150→187.5% · N009 120→150% · N023 200→250% · N037 60→75% · N077 35→44% · N083 120→150% · N101 100→125% · N102 시작 60→75%(튈 때마다 18.75%씩) · N103 15→19% · N119 90→112.5% · N120 ×4→×5·상한 2000→2500% · N121 400→500%·60→75% · N127 틱 80→100%·3단계 100→125% · N151 80→100% · N152 50→62.5% · N180 300→375% | 런타임 BP 16개 핀 + DA 문구 |
| C++ 값 문구 | N206 구르기 키(스페이스) 패링·0.4초 확정 회피 → 0.3초 50% 감소·성공은 앞 0.4초·쿨 0.7초·돌진 1500% · N178 골드 ×10 · N181 층별 500·2,000·4,000·4,000 · N196 15.6% · N197 37.5% · N204 150% · N205 초당 스태미나 25·150% · N208 7초 · N219 375% · N222 ×0.1875·최대 750% | 유물 DA |

- 문구가 원래 BP 값과 달랐던 것(N119 문구 60% / 핀 0.9, N127 문구 65%·80% / 핀 0.8·1.0)은 새 핀 값(112.5% · 100%·125%)으로 맞췄다.
- **하지 않음(작업표 #120)** — N015 맹독 향로(독안개는 독 스택 1씩, 피해 계수 핀 없음)·N131 피 흘리는 성창(피해가 C++ `ARRelicVfx.cpp` N131Throw·N131OnHit) ×1.25는 C++ 변경 또는 결정 필요라 이번에 안 했다.
- **검증** — ① 파일 없음(저장소). ② 에셋 53개 저장(safety 백업 `Saved/Tools/20261216_apply_10113/backup`, 허용 목록 밖 변경 0, BP 17개 컴파일 UP_TO_DATE) → 새 프로세스 재조회 `verify_10113` 불일치 0(문구·핀·상자·S19·N201·던전코어). ③ 빌드 안 함(C++ 변경 없음). ④ PIE·6부 문구 검사·자동검사 안 함(사용자 지시: 가벼운 검증). 문구 화면 표시(`<제공스탯/>` 최대 체력 줄 포함)는 패키징본에서 확인.

## 1.0.1.1.5 액티브 유물 E·R 자리 바꾸기 버튼

계획서 2절 I(12-16 사용자 추가 요청). 번호는 뒤지만 C++이라 .2 빌드 흐름에 이어 .3보다 먼저 했다.

| 항목 | 지금 → 바꾼 것 | 위치 |
| --- | --- | --- |
| 자리 바꾸기 | 없음 → `UARLoadoutComponent::SwapActiveRelicSlots()`. 두 개면 `ActiveRelics` 두 칸만 맞바꾸고, 하나뿐이면 빈 칸으로 옮긴다(E↔R). **유물을 빼고 다시 넣지 않는다** — `OnRemoved`·`OnRegistered`·획득 효과·스택·소환물(N179 우왕좌왕 등)·스킬 기록(쿨타임·충전·핸들)이 그대로다. `OnLoadoutChanged`로 화면만 다시 그리고, 소지 구성은 그대로라 `LoadoutRevision`은 올리지 않는다(진행 중인 획득·진화 요청이 낡은 요청이 되지 않게) | `ARLoadoutComponent.cpp/.h` |
| 칸 찾기 | 배열 위치 = 칸 → `GetActiveRelicInSlot(1=E, 2=R)` · `GetActiveRelicSlotOf()`. 하나뿐인 유물을 R로 옮기면 배열은 빈칸 없이 두고 그 인스턴스만 기억한다(`LoneActiveRelicInSecondSlot`). 그 상태에서 새 유물을 얻으면 비어 있는 E로 들어간다. 유물을 잃으면 지금처럼 남은 유물이 E로 당겨진다(기존 동작 유지) | 같은 파일 |
| 입력·HUD | E·R 입력(`HandleActiveRelicSlotInput`)과 HUD·`OnAnySkillUsed`의 칸 번호(`GetRegisteredSkillUIData`의 `ActiveRelicSlot`)가 위 함수로 칸을 찾는다 → 바꾼 뒤 E 키가 원래 R 유물을 쓰고, 쿨 표시도 유물을 따라 칸을 옮긴다(남은 시간 그대로) | 같은 파일 |
| 인벤토리 버튼 | 없음 → R 칸 오른쪽, 같은 줄·같은 간격(14px)에 칸과 같은 크기(32)·같은 테두리 버튼 1개, 가운데 `⇄`, 툴팁 "E·R 자리 바꾸기". 액티브 유물이 없으면 비활성. 새 `EARRunUIAction::SwapActiveRelics` | `ARRunUIWidget.cpp/.h` |
| Designer 화면(실제 게임 경로, `DA_RunUIStyle` Designer 화면 사용 = 켜짐) | `WBP_Equipment`는 고치지 않았다. 코드가 `Active1` 칸 위치 + (`Active1` − `Active0`) 간격 = (98, 94), 크기 32×32에 같은 인벤토리 칸 부품(`inventory.slot` = `WBP_InventorySlot`, 빈 칸)을 배경으로 놓고 그 위에 버튼을 얹는다. 칸 배치가 장비 부품 다시 만들기 열쇠에 들어가 하나뿐인 유물 이동도 바로 그려진다. 시설 상점의 보유 액티브 칸(`OwnedActive0/1`)도 같은 칸 배치를 따른다 | `ARRunDesignerScreen.cpp` |
| 글자 | `⇄`(U+21C4)는 Galmuri11·Galmuri9에 있고 Galmuri14(제목 글꼴)에는 없다 → 이름 크기(11) 글꼴 = Galmuri11 | — |

- 새 자동 테스트 `AR.Relic.Patch10115.ActiveSlotSwap`(`Private/Foundation/Tests/ARFoundationComponentTests.cpp`, 기존 `ActiveRelicSlotInput` 바로 뒤): 유물 2개 → E 유물 쿨 돌리는 중 맞바꿈 → 같은 인스턴스·등록 유지 · 제거/등록 알림 0 · 스킬 핸들과 남은 쿨 그대로 · UI 칸 번호가 유물을 따라감 · E가 원래 R 유물의 비용을 씀 · R은 쿨 중이라 막힘. 이어서 하나뿐일 때 E↔R 이동 · 빈 E 입력 거부 · 새 유물이 빈 E로.
- **검증** — ① 파일: `ARLoadoutComponent.cpp/.h`, `ARRunUIWidget.cpp/.h`, `ARRunDesignerScreen.cpp`, `ARFoundationComponentTests.cpp`. ② 에셋 저장 없음(`WBP_Equipment`·`DA_RunUIStyle`은 읽기만 — 창 없는 읽기 도구 `game_dev/제작툴/언리얼/패치/1.0.1.1_밸런스_패키징/도구/1.0.1.1.5/read_equipment_ui_10115.py`). ③ 에디터를 닫고 Editor 빌드 성공(첫 빌드는 지역 변수 `Slot`이 `UWidget::Slot`을 가려 C4458 → 이름을 바꿔 다시 빌드 성공, `Saved/Tools/20261216_build_10115/build2.log`). 전체 자동검사 `AR.` 181개: 통과 175 · 경고 포함 통과 4 · 실패 2(기존 #55 `AR.Camera.Bounds.Lifecycle` · #64 `AR.Foundation.Items.AcquisitionMemory`, 12-15 전체 검사와 같음). 새 `AR.Relic.Patch10115.ActiveSlotSwap`·기존 `AR.Foundation.Items.ActiveRelicSlotInput` 통과, 12-15에서 상태가 바뀐 검사 없음(`Saved/Tools/20261216_0805_automation/p10115_all-result.json`). ④ PIE 없음 — 버튼 위치·모양·hover, 실제 유물(N179 우왕좌왕 소환물 등)로 바꾼 뒤 유지, HUD E·R 쿨 표시 이동은 화면 확인 안 함.
