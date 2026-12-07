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
