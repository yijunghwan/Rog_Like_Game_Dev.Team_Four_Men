# M 전체 지도 (0.7.1.4)

2026-11-25 · 로컬 0.7.1.4 기준.

## 쓰는 법

| 조작 | 결과 |
|---|---|
| `M` | 전체 지도를 연다. 여는 동안 게임이 일시정지된다 |
| `M` 또는 `Esc` | 닫는다. 일시정지와 마우스 상태가 원래대로 돌아간다 |
| 왼쪽 버튼 끌기 | 지도를 움직인다(3px 넘게 움직여야 끌기로 본다) |
| 휠 | 1·2·3·4배로 확대·축소한다. 커서 아래 지점은 그대로 있다 |
| 방에 마우스 | 작은 설명창: 방 DA 이름 + 방 유형(현재 방은 `· 현재 위치`). 미발견 방은 `미발견 방`만 |
| 범례 줄에 마우스 | 그 항목의 설명 |

- 열 때마다 2배, 현재 방이 가운데에 온다. 끌어도 가장 가까운 방 하나는 항상 지도 영역 안에 보인다.
- 다른 화면(인벤토리·NPC·보상)이 열려 있거나, 방 이동 중이거나, 중간 점검방이거나, 사망 상태이면 열리지 않는다.
- 보이는 방·아이콘·연결선은 미니맵과 같은 규칙이다(방문한 방과 그 이웃).

## 범례 바꾸기

`/Game/Game/UI/Styles/DA_RunUIStyle` → **지도 범례 → 지도 범례** 배열.

| 칸 | 의미 |
|---|---|
| 견본 모양 | `이미지`: 그림만 / `현재 방 칸`: 지도의 현재 방과 같은 칸 / `방 칸 + 이미지`: 지도 방 칸 안에 그림 |
| 이미지 | 아무 텍스처. 보통 `T_map_*` |
| 이름 | 범례 줄 글자이자 설명창 제목 |
| 설명 | 마우스를 올리면 보이는 설명. 색·아이콘 문법 사용 가능. 비우면 이름만 |

순서대로 표시되며 추가·삭제·순서 변경이 가능하다. 배열이 비면 범례 판이 숨겨진다. 범례는 지도 그림과 따로 편집한다. 방 아이콘을 바꿔도 범례 그림은 자동으로 바뀌지 않는다.

**처음 값:** 11개 항목이 들어 있다. 일반방·보물방·보스방·함정방·오브젝트방·성소 6개는 설명 문구가 정해지지 않아 비어 있다.

## 화면 배치 바꾸기

Designer에서 직접 고친다. 실행 중 배치를 새로 만들지 않는다.

| WBP | 부품 키 | 이름 붙은 요소 |
|---|---|---|
| `UI/Designer/WBP_MapScreen` | `map.screen` | `MapShade`(추가 어둡게 하는 층, 기본 투명. 기본 배경 밝기는 인벤토리·NPC와 같은 `WBP_RunScreen`의 `ScreenShade`) · `PageTitle` · `MapViewport`/`MapNodes`(지도 영역) · `LegendFrame`/`Legend`(범례 판·줄 자리) · `Controls` · `MapKeyHint`/`CloseKeyHint` |
| `UI/Designer/WBP_MapLegendRow` | `map.legend.row` | `Swatch`(방 칸 자리) · `Icon` · `Name` |
| `UI/Designer/WBP_CompactTooltip` | `tooltip.compact` | 인벤토리 설명창과 같은 이름(`TooltipBounds` 최대 폭 180, 여백 6) |

방 칸·연결선 그림은 미니맵과 같은 `WBP_MapRoom`·`WBP_MapConnection`을 배율만큼 키워 쓴다.

## 입력

`IA_Map`(`Content/Game/Tests/Player/Basic_Input`) ↔ `IMC_Player`의 `M`. 플레이어 BP의 **런 UI 연결 → 지도 열기 입력**에 `IA_Map`이 들어 있어야 한다. 키를 바꾸려면 `IMC_Player`의 매핑만 바꾼다. BP 노드 **전체 지도 열기·닫기**로도 열 수 있다.

구현: `ARRunMapScreen.h`, `ARRunMapPage.cpp`, `ARRunUIComponent.h/.cpp`(`ToggleMap`·`CanOpenMap`), `ARRunTooltip`(`Attach`의 부품 인자). 실제 PIE 51개 통과(`Saved/Tools/20261125_0714_C_pie_full`).
