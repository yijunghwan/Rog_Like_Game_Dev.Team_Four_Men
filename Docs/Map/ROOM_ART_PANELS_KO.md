# 판넬 방 그림 게임 적용 (2026-12-06, 0.9.0_Nsh)

사용자 지시: "1층 뿐만 아니라 지금 만든 걸로 3층까지 한꺼번에 적용해주고, 상점이나 성소같은 특수방들도 지금만든 걸로 교체해줘."
결정은 `C:\rog_ai\MapRework_v2\GUIDELINES_KO.md` 4-7 "게임 적용 결정"에 있다.

## 무엇이 바뀌나

| 구분 | 방 | 크기(가로×세로 칸) | 비고 |
|---|---|---|---|
| 전투방 7종 | 기본·창고·무너진 방·배수로·감옥·십자·늑대 굴 | 27×15 (늑대 굴 23×13) | 1~3층 전투 그룹(Intro·Normal·Straight·Corner·Cliff·Elite) 후보를 모두 이 7종으로 교체 |
| 시작·보물 | 시작방·보물방 | 19×11 | 배치 BP는 기존(`BP_Layout_Start`·`BP_Layout_Common`) |
| 보스 | 보스방(둥지·뼈·바닥 발톱 자국 제외) | 33×19 | 모든 층, 배치 BP는 기존(`BP_Layout_Boss`) |
| 시설 | 상점·성소·중간 점검방(진화소) | 17×9 (게임 16×9에서 가로 한 칸) | 벽·바닥·문만 새 판. NPC·포털·시설 액터와 그 충돌은 기존 그대로 |

- 함정(Trap)·오브젝트(Object) 그룹은 층 DA에서 뺐다. 기존 에셋은 지우지 않았다.
- 소환·보상: 층별 기존 전투 구성(`DA_Room_*_F0n`)의 SpawnRules·Waves·ClearReward를 그대로 복사했다. 같은 그룹 후보끼리는 설정이 같아(배치만 달랐음) 그룹마다 구성 1개 × 새 7방, 방마다 같은 비중이다.
- 시설방: 실제 PIE에서 상점·성소·점검방 호스트는 외벽 포함 16×9칸(문 1칸)이었다. 사용자 결정으로 가로 한 칸 늘린 17×9 그림을 호스트 크기 함수 없이 가운데에 맞춰 놓는다. 기존 타일맵 충돌은 바깥 벽 띠뿐이라 복사하지 않고 새 그림 벽 충돌을 쓴다.
- 연결 없는 문 자리는 이어진 벽으로 보인다. 남·북문은 3칸이다.
- 동·서문(2026-12-06 "북쪽 통로에 비해 서쪽 동쪽 통로가 너무 좁게 느껴져" → "구멍 5칸, 바닥 3칸", "문이 벽 중앙에 오도록"): 그림 구멍은 보이는 옆벽 가운데(게임 행 GR/2-1)를 중심으로 5칸이다. 위 2칸에는 통로 위쪽 벽 앞면이 오고, 아래 3칸이 바닥이다. 걷는 3칸은 게임 행 GR/2-1 .. GR/2+1(방 세로 가운데 = 기존 호스트 문 위치)이라 기존 문 부품을 옮기지 않는다.

## 구조

- C++ `UARMapRoomArt`(DA, `Public/Map/ARMapRoomArt.h`): 바탕(이어진 벽)·문 8프레임 ×4·몸 그림·횃불 불꽃·방 안 충돌·기존 타일맵 충돌 복사 범위(`HostWindows`, 지금은 쓰는 방 없음).
- `UARMapRoomDefinition::RoomArt`(새 항목 "방 그림(판넬)")가 있으면 `UARMapRoomHostComponent::Prepare`가 기존 타일 생성 뒤 `UARMapRoomArtComponent`를 붙인다. 비어 있으면 예전과 같다.
- `UARMapRoomArtComponent`가 맡는 일:
  - 기존 방 BP 함수 `ApplyWideRoomSize`·`ConfigureRoomEntrances`로 호스트 크기를 그림에 맞춘다(시설방은 그대로).
  - 동·서문 부품은 옮기지 않는다(`SideShiftCells` 0. 5칸 구멍 전 3칸 판은 한 칸 위로 옮겼다). 이동 트리거는 문 3칸 폭으로 넓히고, 안쪽 면을 방 끝(문 칸 바깥 끝)에 둔다. 플레이어가 문 칸 끝까지 걸어 들어가야 넘어간다(2026-12-06 "방 끝에 닿으면 넘어가게"). 기존 방 BP가 문 위치를 다시 정해도 매 프레임 되돌린다.
  - 문 바깥 막이(`ArtDoorBackstop`): 방 끝에서 6px 바깥에 늘 켜 둔다. 트리거는 닿게 두고, 이동이 거절돼도 검은 바깥으로 나가지 않는다.
  - 그림 부품을 Z 0.6~0.8에 두고, 바깥 검은 칸을 Z 50에 둔다.
  - 외벽·문 막이·방 안 충돌 상자를 만든다. 충돌 종류와 채널 응답은 기존 타일맵·문 막이에서 복사한다.
  - 기존 타일맵 충돌과 기존 표시(`RoomOcclusion`·`ThemedDoors`)를 끈다.
  - 문 그림과 문 막이는 기존 BP 변수(`Connected*`·`DoorAnimationFrame`·`StageExit*`)를 읽어 따라간다.
- 몸 그림(`AARMapRoomArtBody`)은 앞 모서리를 액터 위치로 두고 `UARYSortComponent`로 플레이어·적과 앞뒤를 정한다.

## 에셋

| 경로 | 내용 |
|---|---|
| `/Game/Game/Maps/RoomArt/<키>/` | 텍스처·스프라이트·불꽃 플립북·`DA_RoomArt_<키>` (키: Basic, Storage, Collapsed, Drain, Jail, Cross, Den, Start, Treasure, Boss, Facility) |
| `/Game/Game/Maps/RoomArt/Common/` | 바깥 검은 칸 |
| `/Game/Game/Maps/RoomArt/Rooms/F01~F03/` | 층별 전투방 DA 42개씩(구성 6 × 방 7) |
| `/Game/Game/Maps/RoomArt/Rooms/` | `DA_RoomArt_Start·Treasure·Boss·Shop·Shrine·Checkpoint` |
| `/Game/Game/Maps/Layouts/RoomArt/` | 전투방 배치 BP 7개(소환점 `Goblin_01~12`, 보상 표시 `보상`) |
| `/Game/Game/Maps/Data/Floors/` | 층 DA 3개 수정(백업 `Saved/MapRoomArt_20261206/Backup`) |

## 다시 만들기

1. 그림 자료: `C:\rog_ai\MapRework_v2\tools\game_art_v2.py <출력> [키,...]` → `GameApply_v1\Art\<키>`. `side_door5_v1.py`가 승인 방 스크립트를 고치지 않고 동·서문 칸을 5칸으로 넓혀 칠한다. 바탕은 v1과 같고, 문 프레임은 동·서 5칸 띠만 다르다(띠 밖 차이 0 검사). 3칸 판(`game_art_v1.py` 결과)은 `GameApply_v1\Art_v1_side3`에 보존했다.
2. 시설방 판: `tools\room_facility_v2.py`(17×9)를 `panel_room_v3.py`로 판넬화한다(`GameApply_v1\FacilityPanel_v2`). v1(31×17)은 실제 게임 크기와 달라 쓰지 않는다.
3. UE: `GameApply_v1\ue\install_room_art.py`를 커맨드렛으로 실행한다. 단계는 환경변수 `AR_ROOMART_STAGE`로 정한다: assets → layouts → rooms → floors → facility.
4. 검증: `GameApply_v1\ue\run_pie.py verify_rooms_pie.py <이름>`. 실제 PIE에서 1~3층 모든 방을 실제 방 이동 요청으로 방문하고 측정한다.

## 검증 결과 (2026-12-06)

저장 검증(커맨드렛)과 실제 PIE를 나눠 적는다.

- **빌드**: Editor Development 빌드 성공.
- **저장 검증**: 그림 자료 11종 바탕 + 문 8프레임이 승인 판넬 조립과 픽셀 차 0. 시설방 v2(17×9) 판넬 조립 차 0. 방 DA는 `validate_definition` 통과. 층 DA 3개의 후보: 전투 그룹 = 새 방 DA, Shop·Shrine·CheckpointRoom = `DA_RoomArt_*`.
- **실제 PIE** (`LevelTestXY`, `verify_rooms_pie.py`, 결과 `C:\rog_ai\MapRework_v2\GameApply_v1\out\verify_all3.json`·`shots_verify_all3`):
  - 1~3층의 모든 방을 실제 방 이동 요청으로 방문했다. 방 이동 135회와 중간 점검방·다음 층 이동 각 2회가 모두 받아들여졌다. 오류 없음.
  - 전투방 적 2~6마리(보스 포함) 소환, 방 정리 뒤 문 열림.
  - 문 그림은 모든 방에서 `Connected*` 값과 일치한다(연결 없는 쪽은 이어진 벽, 연결된 쪽은 열림 프레임).
  - 기존 타일맵 충돌과 `RoomOcclusion`은 모든 그림 방에서 꺼져 있다. 플레이어 이동 거리는 그림 벽에서 멈춘다. 예: 시설방 동·서 ±714, 남·북 ±314(17×9 벽 기준과 같음).
  - 화면: 북벽 횃불·바깥 검은 칸·NPC(상점 여우, 성소 사슴, 점검방 정령·포털)가 새 바닥 위에 보인다.
  - 보물방 길찾기 검사 실패는 측정 출발점(방 가운데)이 받침대 충돌 안에 있어서 생긴다. 보물방은 적을 소환하지 않으므로 그 소환점은 쓰이지 않는다.
- **문 이동 위치 (2026-12-06 수정 뒤, 실제 PIE 걷기 측정)**: `ue/probe_door_trigger_pie.py`로 플레이어를 문 3칸 안쪽에서 문 쪽으로 10씩 쓸어 옮겼다. 17번(시작·전투·상점·성소, 네 방향) 모두 플레이어 중심이 방 끝 30 안쪽(몸 앞이 방 끝에 닿을 때)에서 넘어갔다. 고치기 전 트리거는 방 끝에서 125 안쪽이라 벽 줄보다 1칸쯤 앞에서 넘어갔다. 보스방은 출구 문을 쓰지 않는다(처치 뒤 `StageExitDirection` = NONE).
- **동·서문 5칸 (2026-12-06, 실제 PIE)**: 문 걷기 측정(`doors_side5`) 17번 모두 몸 앞이 방 끝에 닿을 때 이동. 1~3층 전체 방문(`verify_all5.json`·`shots_verify_all5`) 방 이동 139회 모두 성공, 오류 없음. 구멍 위 2칸(벽 앞면) 줄을 따라 걸으면 모든 방에서 벽 앞에서 멈춘다(예: 일반방 ±1213, 시설방 ±714. 십자방은 팔 북쪽 벽에서 ±313). 서문이 연결된 방 화면에서 위 2칸 벽 앞면·아래 3칸 열린 통로를 확인했다.
- **확인하지 않은 것**: 사람이 직접 하는 플레이(실제 입력으로 문 통과, 상점 거래·성소·진화 UI 사용), 패키지 빌드.

## 4층 아서방·성배방 (2026-12-11)

- 사용자 지시: "게임 반영 시작". 결정은 `C:\rog_ai\MapRework_v2\GUIDELINES_KO.md` 4-11, 설계표 `DESIGN_F4_KO_v4.md`, 방 조립 v1 `Test_v92`(승인).
- 새 층이다. 1~3층 그림·공용 에셋·C++·아서 BP는 바꾸지 않았다.
  - 새 에셋: `/Game/Game/Maps/RoomArt/F04/<키>/`(그림 6종, 이름 끝 `_F04`), `RoomArt/Rooms/F04/DA_RoomArt_{Start,Corridor1,Corridor2,Corridor3,Arthur,Grail}_F04`, 배치 BP `Layouts/RoomArt/BP_Layout_RoomArt_Arthur_F04`, 층 DA `Data/Floors/DA_Floor_Final_04`.
  - 수정: `DA_Floor_Encounter_03`의 다음 층(전에는 3층 자기 자신) → `DA_Floor_Final_04`. 백업 `Saved/MapRoomArt_F4_20261211/Backup`.

| 방 | 크기(칸) | 종류·출입 | 비고 |
|---|---|---|---|
| 시작방 | 19×11 | 시작, 북(8) | 3층 시작방 DA 복사 |
| 회랑 1·2·3 | 15×27 | 일반·전투 없음, 남·북(12), 거리 1·2·3 | 3층 보물방 DA 복사(공용 배치 BP) |
| 아서방 | 33×31 | 보스, 남·북(12), 거리 4 | 소환 규칙은 `DA_Room_BossTest_Arthur` 복사(`BP_Boss_Arthur` 1, 소환점 `BossCenter`) |
| 성배방 | 17×9 | 일반·전투 없음, 남(4), 거리 5, 외길 | 엔딩 성배(아래 "4층 엔딩") |

- 층 생성(공통 생성기 그대로)
  - 6방. 그룹 5개는 거리를 하나로 고정하고, 필수 배정은 아서방·성배방만 둔다. 거리 1~3 빈 방은 생성기가 길을 만들 때 생기고 회랑 그룹이 거리로 채운다. 출입 비트가 남·북뿐이라 곧은 길만 통과한다.
  - 회랑까지 필수로 두면 필수 순서가 섞일 때(거리 3을 먼저 놓으면 거리 1을 새로 놓을 수 없음) 실패한다. 시도 횟수는 300.
  - 4층은 점검방·다음 층이 없다. 아서방에서 점검방 요청은 `MissingCheckpoint`로 거절된다.
- 충돌
  - C++는 둘레 칸만 벽으로 만든다. 둘레 안쪽의 걸을 수 없는 칸(회랑 두꺼운 벽·벽감, 아서방 봉인문 양옆)은 설치 때 manifest `grid`에서 사각형으로 합쳐 `Blocks`에 넣는다(`GameApply_F4_v1\ue\f4_blocks.py`).
  - 문이 없는 방향(회랑·아서방 동서, 성배방 동서북)은 문 배열 4칸 자리만 채운다. 출입 비트로 연결되지 않아 그림이 보이지 않고 문 막이가 닫힌다.
  - 성배 단: 승인 묶음은 칸에 맞춘 2줄(y 160~224px)이었다. 문으로 들어온 플레이어는 진입점보다 90cm 안쪽(9줄 방에서 y 약 211px)에 놓이는데 상자 안이라 방 이동이 `MissingWalkableFloor`로 실패했다. 단 그림 발자국에 맞춰 x 171~373·y 160~198px로 줄였다(그림은 그대로).
- 다시 만들기
  - 그림 자료: `tools\floor4_rooms_v1.py` → `GameApply_F4_v1\Art`
  - 설치: `GameApply_F4_v1\ue\install_f4_room_art.py`(assets → rooms → floors)
  - 검증: `GameApply_F4_v1\ue\run_pie.py verify_f4_pie.py <이름>`. `AR_VERIFY_FAST=1`이면 1~3층은 보스까지만 간다.

### 4층 엔딩 (2026-12-11)
- 사용자 지시: "그냥 성배 다가가서 f 누르면 성배가 위로 떠오르면서 환한 빛에 휩싸였다가 화면이 어두워지면서 저 엔딩 사진 나오고 끝나는 걸로 가자". 설계표 `C:\rog_ai\MapRework_v2\DESIGN_ENDING_KO_v2.md`.
- 방 그림 DA에 "놓을 액터"(`UARMapRoomArt::Actors`, `FARMapRoomArtActorSpot` = 액터 클래스 + 그림 px)를 추가했다. 방이 만들어질 때 그림 px 위치에 액터를 만들어 방에 붙이고, 몸 그림과 함께 숨기고 지운다.
- `DA_RoomArt_Grail_F04`: 단 몸 그림을 성배를 뺀 `S_PR4_grail_dais_empty_F04`로 바꾸고, 놓을 액터 `F04/Ending/BP_MapEndingGrail`(부모 `AARMapEndingGrail`)을 단 앞 모서리 가운데(그림 px 304,298)에 둔다. 상호작용 반지름 96, 안내 그림은 포털 것을 복사했다.
- 다시 만들기: 그림 `tools\ending_grail_parts_v1.py` → `GameApply_Ending_v1\Art`, 설치 `GameApply_Ending_v1\ue\install_ending.py`, 검증 `GameApply_Ending_v1\ue\run_pie.py verify_ending_pie.py <이름>`.

### 검증 (2026-12-11)
- 실제 PIE(`LevelTestXY`, 결과 `GameApply_F4_v1\out\verify_f4f.json`·`shots_verify_f4f`)
  - 1~4층 모든 방을 방문했다. 방 이동 146회와 점검방·다음 층 각 3회(1→2, 2→3, 3→4)가 성공했고 오류는 0이다.
  - 4층은 시작방 → 회랑 1·2·3 → 아서방 → 성배방이 북쪽으로 한 줄로 생성됐다. 모든 방이 `_F04` 그림이다.
- 아서방: 아서(`BP_Boss_Arthur_C`)가 앞마당 가운데(게임 칸 16,6)에 소환된다. 처치하면 북문이 열리고 성배방으로 간다. 봉인문 양옆·서쪽 기둥 줄은 충돌 앞에서 멈춘다.
- 회랑: 좌우는 걷는 길 5칸 끝(±214cm, 캡슐 포함)에서 멈춘다.
- 성배방: 남쪽에서 단으로 걸으면 단 앞(-204.8cm)에서 멈추고, 진입 위치(-210cm)는 상자 밖이다.
- 확인하지 않은 것: 사람이 직접 하는 플레이, 실제 아서 전투(검증은 즉사 처리), 넓은 방에서의 카메라 느낌, 여러 시드 생성.

### 4층 수정: 긴 회랑·문 연출·낮은 장애물 (2026-12-12)

- 4층 순서: 시작방 → 긴 방(`DA_RoomArt_Hall_F04`, 27×45칸, 성소 기둥 회랑, 옆 벽 횃불 7쌍) → 아서방 → 성배방. 회랑 1~3 에셋은 남아 있지만 층 DA에서 쓰지 않는다.
- 횃불: 그림 DA의 불꽃·빛 부품이 "다가가면 켜짐"이면 플레이어가 그 줄 높이에 오면 켜지고 계속 켜져 있다.
- 문 연출 BP(`F04/Cinematic`): `Approach` = 긴 방 북문, 다가가면 흔들리며 천천히 열림. `AfterClear` = 아서방 북쪽 봉인문, 아서 처치 뒤 카메라가 문으로 가서 봉인문 8프레임을 재생하고 돌아온다(그동안 입력 막음, 방에 들어온 뒤 처음 3초는 닫아 둠).
- 낮은 장애물: 그림 DA 막음 칸의 "낮음" 표시 = `ECC_PhysicsBody`, Pawn만 막음. 물길·벽돌·잔해·보물 더미·낮은 단·계단 판·쓰러진 기둥 조각. 다시 표시하는 스크립트 `C:/rog_ai/MapRework_v2/GameApply_LowBlock_v1/ue/mark_low_blocks.py`(옛 설치 스크립트로 그림 DA를 다시 만들면 표시가 사라짐).
- 성배: 단 그림이 Y 정렬로 높이가 올라가므로, 성배 그림을 같은 방 몸 그림 가운데 가장 높은 것보다 위에 둔다.
- 검증: `C:/rog_ai/MapRework_v2/GameApply_F4_v2/out/verify_hall9.json` 20/20 통과.
- 북문 두 짝 문·깃발 걸쇠 (2026-12-12): 긴 방 북문은 작은 아치(몸 그림, 승인본) 구멍 안에 두 짝 문과 북쪽 통로를 그린 문 띠 8프레임(100×80, 그림 px 414,68)으로 바꿨다. 문 띠는 아치 구멍 안쪽 화소만 다르다. 긴 방·아서방 깃발은 벽 앞면 걸쇠에 건다(아서방 바탕과 봉인문 8프레임도 다시 만듦). 그림 `C:/rog_ai/MapRework_v2/tools/floor4_hall_door_v2.py` → `GameApply_F4_v3/Art`, 설치 `GameApply_F4_v3/ue/install_f4_door_v3.py`, 백업 `Saved/MapF4Door_20261212/Backup`, PIE `verify_door1.json` 20/20 통과.

### 시작방 도착 마법진 (2026-12-12)

- 1~4층 시작방의 북벽 계단을 없애고 플레이어가 나타나는 한가운데(그림 px 336,272)에 지름 4m 도착 마법진을 그렸다(충돌 없음, 4층만 바랜 금 테).
- 도착 연출 `BP_MapArrivalCinematic`(`RoomArt/Common/Arrival`, 부모 `ARMapArrivalCinematic`)을 그림 DA의 놓을 액터로 둔다. 층에 들어오면 마법진 빛 → 승인 포털 열림 → 플레이어 등장 → 포털 닫힘, 약 1.7초, 1.5초까지 입력 막음. 문으로 다시 들어오면 재생하지 않는다.
- 시간 값은 BP 기본값(빛 판 간격·포털 시작·플레이어 등장·닫힘·입력 풀림)에서 조정한다.
- 검증: `C:/rog_ai/MapRework_v2/GameApply_Start_v1/out/arrive4.json` 24/24 통과.

### 3층 뒤 포털 방 (2026-12-11)
- 사용자가 정한 게임 흐름: 게임 시작 → 1층 → 진화소 → 2층 → 진화소 → 3층 → 4층(엔딩). 3층 보스 뒤에는 진화소가 없다. 지시: "포털 방으로 바꿔".
- 다음 층 요청(`RequestNextFloor`)은 방 종류가 아니라 점검방 자리인지만 본다. 그래서 3층 점검방에서 진화 NPC만 뺐다. C++는 바꾸지 않았다.
  - 새 배치 BP `Layouts/RoomArt/BP_Layout_RoomArt_Portal_F03`: `BP_Layout_EvolutionCheckpoint`의 자식이다. 제외한 객체 배치 ID는 `Facility_Evolution`(진화 정령 `BP_LakeRoomFacility`)이다. 포털 `TravelNPC`는 남긴다.
  - 새 방 DA `RoomArt/Rooms/F03/DA_RoomArt_Portal_F03`: `DA_RoomArt_Checkpoint_F03`을 복사했다. VariantId는 `Portal_F03`, 종류는 일반방(미니맵·지도에 진화소로 표시하지 않음), 그림은 3층 시설방 그대로다.
  - 수정: `DA_Floor_Encounter_03`의 중간 점검방을 새 DA로 바꿨다. 백업은 `Saved/MapF3Portal_20261211/Backup`에 있다. 1·2층 진화소와 기존 `DA_RoomArt_Checkpoint_F03`은 그대로다.
- 설치: `C:\rog_ai\MapRework_v2\GameApply_F3Portal_v1\ue\install_f3_portal.py`
- 검증: 실제 PIE 결과는 `GameApply_F3Portal_v1\out\verify_portal.json`·`shots_verify_portal`이다(빠른 모드: 1~3층 보스까지, 4층 전체).
  - 점검방 이동과 다음 층 이동이 각 3회 성공했고, 오류는 0이다.
  - 1·2층 점검방에는 진화 정령과 포털이 있다. 3층 점검방에는 포털(`BP_StagePortalNextFloor`, 다음 층)만 있고, 그 포털로 4층에 간다.
  - 사람이 직접 포털을 눌러 이동하는 것은 확인하지 않았다.

## 3층 전용 그림 (2026-12-11)

- 사용자 지시: "3층 게임 반영".
- 결정은 `C:\rog_ai\MapRework_v2\GUIDELINES_KO.md` 4-10에 있다.
  - 색: 강
  - 강조색: 푸른 마력 빛
  - 장식 v1: 쇠사슬, 부서진 기사 석상, 수정 무더기, 바닥 금 빛
  - 방 v1: `Test_v80`
  - 보스방: 코어 제단방 v1 `Test_v83`
- 2층과 같은 방식이다.
  - 3층 전용 에셋만 새로 만들고, 3층 층 DA(`DA_Floor_Encounter_03`)와 3층 전투방 DA 42개의 그림만 고쳤다.
  - 백업: `Saved/MapRoomArt_F3_20261211/Backup`
  - C++ 변경은 없다.

| 경로 | 내용 |
|---|---|
| `/Game/Game/Maps/RoomArt/F03/<키>/` | 3층 그림 11종(이름 끝 `_F03`). 그림 자료는 `C:\rog_ai\MapRework_v2\GameApply_F3_v1\Art`이고, 보스방만 `GameApply_F3_v2\Art\Boss`다 |
| `/Game/Game/Maps/RoomArt/Rooms/F03/` | 3층 전투방 DA 42개(그림만 교체), 새 복사본 `DA_RoomArt_{Start,Treasure,Boss,Shop,Shrine,Checkpoint}_F03` |

- 일반방 몸 그림: 부서진 석상(받침·상반신 2장), 큰·작은 수정 무더기. 쇠사슬과 바닥 금 빛은 바탕에 굽는다.
- 3층 보스방(33×19)
  - 바탕: 원형 제단(지름 9m, 쐐기 돌판·글자 문양 띠·대각선 빛 홈)과 기둥 발치에서 제단으로 모이는 금 줄기 4개. 걸을 수 있다.
  - 몸 그림: 문양 기둥 4개(`PR_f3_rune_pillar`, 1층 기둥과 같은 앞 모서리), 작은 수정 4개.
  - 충돌: 1층 기둥 네 자리 그대로(64×64), 작은 수정 받침.
  - 출입 방향: 공용과 같다.
  - 던전 코어 받침이 제단 가운데 원판 위에 올라앉는다.
- 다시 만들기
  - 그림 자료: `tools\floor3_src_v1.py` → `floor3_rooms_v1.py`, 보스방 `boss_f3_altar_v1.py`
  - 설치: `GameApply_F3_v2\ue\install_f3_room_art.py`(assets → rooms → floors)
  - 검증: `GameApply_F3_v2\ue\run_pie.py verify_f3_pie.py <이름>`. 검증 중에만 플레이어 피해를 끈다.

### 검증 (2026-12-11)
- 실제 PIE(`LevelTestXY`, 결과 `GameApply_F3_v2\out\verify_f3b.json`·`shots_verify_f3b`)
  - 1~3층 모든 방을 방문했다. 방 이동 135회와 점검방·다음 층 각 2회가 성공했고 오류는 0이다.
  - 3층 29방이 모두 `_F03` 그림이고, 1·2층은 예전 그림이다.
- 보스방
  - 북서 기둥 줄을 걸으면 충돌 앞(X 413.8cm)에서 멈춘다.
  - 기둥 뒤에 서면 기둥 머리가 플레이어를 가린다.
  - 제단 위를 걸을 수 있고, 남북 가운데 길은 북벽까지 간다.
- 소환점 길 찾기 실패 수는 2층 반영 때와 층마다 같다(기존 보상 표시점 등).
- 확인하지 않은 것: 사람이 직접 하는 플레이, 실제 던전 코어 전투와 붕괴 잔해가 제단 위에서 어떻게 보이는지, 3층 Cross 방(이번 시드에 없음).

## 2층 전용 그림 (2026-12-11)

사용자 지시: "2층 전체 정한대로 반영해줘". 결정은 `C:\rog_ai\MapRework_v2\GUIDELINES_KO.md` 4-9(색 B 중, 장식 v4, 늑대 흔적 제외, 방 v2 `Test_v67`, 보스방 B: 단상·거대한 왕좌·전투 북·화로·불꽃 8프레임, 북문 없음)에 있다.

- 1·3층과 공용 에셋(`RoomArt/<키>`, `Rooms/DA_RoomArt_<키>`)은 바꾸지 않았다. 2층 전용 에셋만 새로 만들고 2층 층 DA(`DA_Floor_Encounter_02`)만 고쳤다(백업 `Saved/MapRoomArt_F2_20261211/Backup`).

| 경로 | 내용 |
|---|---|
| `/Game/Game/Maps/RoomArt/F02/<키>/` | 2층 그림 11종(이름 끝 `_F02`). 그림 자료는 `C:\rog_ai\MapRework_v2\GameApply_F2_v2\Art`(승인 2층 방 v2), 보스방만 `GameApply_F2_v3\Art\Boss` |
| `/Game/Game/Maps/RoomArt/Rooms/F02/` | 2층 전투방 DA 42개(이미 2층 전용, 그림만 2층 그림으로). 새 2층 복사본 `DA_RoomArt_{Start,Treasure,Boss,Shop,Shrine,Checkpoint}_F02` |

- 전투방 배치 BP(소환점)는 1층과 같은 것을 쓴다. 2층 장식(방책·해골 장대)이 생긴 칸과 소환점·보상 칸은 겹치지 않는다(검사).
- 2층 보스방(33×19):
  - 바탕에 구운 것: 단상·거대한 왕좌·양옆 깃발, 북·화로 바닥 그림자, 화로 바닥 불빛. 옛 돌기둥 자리의 ㄴ자 그늘 줄을 지웠다. 벽 횃불은 없다(북벽은 왕좌).
  - 몸 그림(플레이어와 앞뒤 정렬): 전투 북 2개, 화로 2개. 화로는 화로 몸 + 불꽃 8프레임(90ms)을 합친 플립북이다. 불꽃과 화로가 한 부품이라 앞뒤가 어긋나지 않는다.
  - 충돌: 1층 돌기둥 네 자리 그대로(64×64) + 단상 발자국(게임 px 352,32 크기 352×160). 단상 앞 붉은 가죽 길 끝 16px는 바닥 그림이라 걸을 수 있다.
  - 북문 없음: 2층 보스방 DA의 기존 항목 "허용 출입 방향"(`AllowedEntrances`)을 7(상·하·좌, 그림 북 = 게임 Right 8 제외)로 했다. 생성기가 이미 이 값을 지켜 공통 코드는 고치지 않았다. 북문 8프레임은 이어진 벽 그대로다.
- C++: `FARMapRoomArtBodyInfo`에 "움직이는 그림(선택)" `Flipbook`, `AARMapRoomArtBody`에 플립북 부품을 더했다. 비어 있으면 예전과 같다(1·3층 변화 없음).
- 다시 만들기: 보스방 그림 자료 `C:\rog_ai\MapRework_v2\tools\game_art_f2_boss_v1.py`, 설치 `GameApply_F2_v3\ue\install_f2_room_art.py`(단계 `AR_ROOMART_STAGE` = assets → rooms → floors), 검증 `GameApply_F2_v3\ue\run_pie.py verify_f2_pie.py <이름>`.

### 검증 (2026-12-11)
- 저장 검증: 보스방 바탕 + 몸 그림(불꽃 0~7번)이 승인 합성(`Test_v75`, `Test_v76`)과 픽셀 차 0. 서·동·남 문 상자 안 바탕은 2층 방 v2와 같아(차 0) 그 문 8프레임을 그대로 썼다.
- 빌드: Editor Development 성공.
- 실제 PIE(`LevelTestXY`, 결과 `C:\rog_ai\MapRework_v2\GameApply_F2_v3\out\verify_f2.json`·`shots_verify_f2`):
  - 1~3층 모든 방을 방문했다. 방 이동 139회와 중간 점검방·다음 층 이동 각 2회가 모두 성공했고 오류는 없었다.
  - 2층 모든 방이 `_F02` 그림, 1·3층은 예전 그림이다.
  - 2층 보스방: 화로 플립북 2개 재생. 북쪽 걷기는 단상 앞(313.7cm)에서 멈추고, 단상 밖 북벽 길(Y ±700)은 북벽(813.8)까지 간다. 북문 연결 없음(`ConnectedRight` False). 플레이어가 화로·북 뒤(북쪽)에 서면 화로·불꽃·북이 앞에 그려진다.
  - 2층 점검방은 2층 시설 그림이고, 이동 범위는 1층과 같다.
- 확인하지 않은 것: 사람이 직접 하는 플레이, 실제 오크 로드 보스 전투(검증 맵은 시험 적), 2층 보스방이 북쪽으로만 붙을 수 있는 배치에서 생성이 실패하지 않는지 여러 시드 확인, 순간이동 기술로 단상 위에 올라가는 경우(그때는 플레이어가 왕좌 위에 그려진다).

## 보물방·NPC 방 장식 (2026-12-12)

사용자 지시: 보물방은 비어 있고 NPC 방은 NPC만 있으니 참고 사진처럼 장식 → A안 확정, 픽셀 v1.1 승인("승인, 반영해"). 결정은 `C:\rog_ai\MapRework_v2\GUIDELINES_KO.md` 4-15.

| 경로 | 내용 |
|---|---|
| `/Game/Game/Maps/RoomArt/{,F02/,F03/}Facility/{Shop,Shrine,Lake}/` | 방마다 나눈 시설방 그림 DA(`DA_RoomArt_Facility<방><_F0n>`), 바탕·몸 그림 텍스처·스프라이트. 진화소(Lake)는 1·2층만 |
| `/Game/Game/Maps/RoomArt/Rooms/{,F02/,F03/}DA_RoomArt_{Shop,Shrine}*`, `Rooms/{,F02/}DA_RoomArt_Checkpoint*` | 그림(`RoomArt`)만 위 DA로 교체 |
| `/Game/Game/Maps/RoomArt/{,F02/,F03/}Treasure/` | 보물방 바탕, 장식 몸 그림(`S_TreasureDecor_F0n_*`), 촛불 플립북(`FB_TreasureDecor_F0n_CandleFlame`) |

- 그대로 둔 것: 기존 시설방 그림 DA(`Facility/DA_RoomArt_Facility*`), 3층 점검방(포털방)·`DA_RoomArt_Checkpoint_F03`, NPC BP(여우 반지름 48cm 그대로), 상자 BP·추첨.
- 보물방: 받침대 그리기 기준 앞 y 255, 받침대 충돌 높이 32px, 촛대 발 충돌 2, 열린 함 낮은 장애물 1. 클리어 보상 `BP_RewardChest_Gold`(확률 1)를 그림 px (336,262) 받침대 윗면에 놓는다(안전 배치 여유 반경 0, 옮기기 없음).
- C++(맵 코드):
  - `UARMapRoomArt`에 "보상 위치 직접 지정"(`bUseRewardPixel`)과 "보상 위치(그림 px, 발)"(`RewardPixel`)를 더했다. 켜면 `SpawnClearReward`가 표식 대신 그 그림 px에 보상을 놓는다(높이는 그대로).
  - `UARMapRuntimeComponent`: 전투 없는 방(보물방)의 클리어 보상(확률>0)을 처음 들어올 때 한 번 추첨·생성한다. 클리어 알림(`OnRoomCleared`)·자원 회복은 하지 않는다. 다시 들어오면 기존 기록 경로로 다시 놓인다.
- 다시 만들기: 원화·픽셀 `C:\rog_ai\MapRework_v2\tools\npc_rooms_v1.py`(→ `Test_v102`), 게임 묶음 `tools\npc_rooms_game_v1.py`(→ `GameApply_NpcRooms_v1\Art`), 설치 `GameApply_NpcRooms_v1\ue\install_npc_rooms.py`(다시 실행해도 같은 결과), 백업 `C:\rog\Saved\MapNpcDecor_20261212\Backup`.

### 검증 (2026-12-12)
- 빌드: Editor Development 성공.
- 실제 PIE(`LevelTestXY`, `GameApply_NpcRooms_v1\out\npc7.json`, 41/41, 오류 0): 1~3층 상점·성소·보물방, 1·2층 진화소가 새 그림. 상점 좌판 앞에서 멈추고 여우가 F 후보. 보물방 금 상자 1개가 (336,262)에 생기고 받침대 앞에서 F 후보, 촛불 6개 재생, 3층에서 열어 보상 화면 확인. 재방문(`revisit1.json`)에 상자 1개 그대로.
- 확인하지 않은 것: 사람이 직접 하는 플레이, 상자를 연 뒤 재방문, 패키지 빌드.

## 실플레이 수정 (2026-12-12)

- 텍스처: 맵·도트 텍스처는 `C:/rog_ai/MapRework_v2/tools/ue_pixel_texture.py` apply(NEAREST·무압축 TC_EDITOR_ICON·밉맵 없음·CLAMP·스트리밍 안 함·PIXELS2D). 방 그림 설치 스크립트들이 이를 부르고, 기존 669개는 `GameApply_NpcRooms_v1/ue/fix_map_texture_quality.py`로 바꿈.
- 4층: 시작방 주변 상점(남)·진화소(서)·성소(동), 그림 `RoomArt/F04/Facility/*`, 방 DA `Rooms/F04/*`, 설치 `GameApply_F4_v4/ue/install_f4_v4.py`. 3층은 중간 점검방 없이 보스방에서 바로 4층.
- 문 앞 가림: 아서방·긴 방 그림 DA의 `*_F04_DoorFront` 몸 그림(통로 뺀 문 구조물, 앞 y = 통로 입구). 문 띠(Doors)는 바탕 층이라 늘 플레이어 뒤이므로, 통로 안에서 앞에 와야 할 구조물은 몸 그림으로 둔다.
- 자세한 결정 `C:/rog_ai/MapRework_v2/GUIDELINES_KO.md` 4-16, 결과 [작업 기록](../History/작업_기록_검증.md).

## 보스방 전용 문 (2026-12-12)

- 층 설정 `보스방 문 그림`(`UARMapBossDoorArt`, `RoomArt/BossGate/DA_BossDoorArt`)이 있으면 보스방과 이어진 문(이웃 방 쪽 + 보스방 안)을 일반 문 대신 두 짝 철문 그림으로 그린다. 위치는 방 그림 같은 방향 문 자리 기준 상대 px라 방 크기와 상관없이 한 벌. 1~3층 지정, 4층은 비움.
- 그림 다시 만들기: `C:/rog_ai/MapRework_v2/tools/boss_gate_v1.py` → `GameApply_BossGate_v1/ue/install_boss_gate.py`. 결정 `GUIDELINES_KO.md` 4-17.

## 1~3층 보스 배치 (2026-12-12)

- 보스방은 층 보스 한 마리만 소환(1층 늑대 우두머리·2층 오크 로드·3층 던전 코어, 처치 = 클리어). 소환점 BossCenter는 층별 배치 BP `Layouts/RoomArt/BP_Layout_RoomArt_Boss_F01~03`: 1층 북쪽 가운데, 2층 왕좌 단상 앞, 3층 제단 가운데. 다시 설치 `C:/rog_ai/MapRework_v2/GameApply_BossGate_v1/ue/install_bosses.py`.
