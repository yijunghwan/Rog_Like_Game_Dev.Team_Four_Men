# 특수방 연결 문 · Doors_v4 적용

2026-11-17 사용자 승인 범위: 기존 에셋의 문 표시 연결을 수정하여 일반방에서 성소·상점·강화소·보스로 향하는 문과 해당 특수방 안쪽 문에 제공된 Doors_v4 그림을 사용한다. 다른 일반 문과 연결되지 않은 벽은 유지한다.

## 연결 구조

기존 `BP_RoomBase_XY`에 `ThemedDoors` ChildActorComponent 하나를 추가했다. 자식은 `/Game/PixelArt/Tiles/Doors/Themed/BP_ThemedDoorPresenter`이며, 일반방·변형방·시설방이 이를 상속한다. 기존 방의 함수·핀 연결·타임라인·충돌 처리는 변경하지 않았다.

표시 BP는 현재 방 종류를 읽어 시설방 내부 그림을 선택하고, 일반방에서는 `StageExitManager`의 `ARMapRuntimeComponent.GetRoomDefinitionAt`으로 이웃 방 종류를 조회한다. 성소·상점·강화소는 내부 3칸 그림(B), 일반방 쪽과 보스방은 던전 벽용 한 칸 그림(A)을 쓴다. 연결도 다음 층 출구도 없는 방향에는 새 그림을 표시하지 않는다.

기존 `DoorAnimationFrame`과 `StageExitAnimationFrame`을 각각 읽는다. 개폐 시간0.56초·0~7프레임·닫힘 역재생을 그대로 따르며 별도 타이머는 없다. 상태가 바뀔 때만 타일·플립북·표시 위치를 갱신한다. 신규 그림 컴포넌트의 충돌과 내비 영향은 껐다. 실제 차단과 이동은 기존 `DoorBlocker_*`, `StageExitBlocker`, 방 이동 트리거가 담당한다.

문 위치는 기존 문 차단 박스의 중심을 원래 TileMap 로컬 칸으로 변환해 구한다. ㄴ자방의 실제 벽 구간 중앙도 이 위치를 그대로 사용한다. 원본32px/m, Unreal PPU0.32이며 기존 문 텍스처의 필터·압축·밉맵·sRGB·LOD 설정을 복사했다. 원본 PNG의 픽셀이나 방향은 편집하지 않았다.

## 좌우 방향 수정

게임의 방향 enum Up/Down/Left/Right는 실제 카메라 화면에서 W/E/S/N에 해당한다. 시설 내부 B 시트를 E/W/S/N으로 연결했던 탓에 양쪽 문과 이웃 벽 두 칸이180도 뒤집혀 보였다. `RoomFlipbooks` 배열을 테마별 **W/E/S/N**으로 수정했다. A 시트는 기존 타일 방향 오프셋0/16/24/8을 유지한다.

검사에서는 같은 매핑을 정답으로 복사하지 않고, 실제 카메라의 WorldToScreen 결과로 문 중심의 화면 방향을 따로 구해 선택된 그림 이름을 비교했다. 세 시설의 양쪽 문을 닫힘0·중간3·열림7 상태로 촬영하여 문틀과 이웃 벽 연결을 직접 확인했다.

## 저장 에셋과 재현 스크립트

신규 에셋123개는 모두 `/Game/PixelArt/Tiles/Doors/Themed/` 아래에 있다. 텍스처10개, A타일셋4개, B스프라이트96개, B플립북12개, 표시 BP1개다. 기존 Content 변경은 `BP_RoomBase_XY.uasset` 한 개뿐이다.

- 제작: `Scripts/MapDelivery/apply_themed_doors.py`. `-ThemedDoorStage=assets`, `declare`, `cell`, `theme`, `present`, `events`, `attach`, `finalize`를 순서대로 실행한다. 마지막 단계는 새 프로세스로 재로드·컴파일·저장하여 주석 노드 GUID를 보존한다.
- 저장 검사: `Scripts/MapDelivery/validate_themed_doors_saved.py`.
- 실제 게임 검사: `Scripts/MapDelivery/test_themed_doors_pie.py`. 저장된 `LevelTestXY`의 시드1·15개 방을 사용한다. 네 방향 강제 연결 등 검사 조건은 PIE 안에서만 만들고 저장하지 않는다.

## 검증 결과와 한계

최종 실제 PIE973항목과 새 프로세스 저장 검사617항목을 통과했다. 성소·상점·강화소·보스의 양쪽 문, 기본 문 보존, 무연결 벽, 원래 개폐 진행과 끝 프레임, 닫힌 문 캡슐 차단·열린 문 통과, 세 시설4방향×8프레임, 재입장 중복 생성 방지, BP 오류와 노드 간격을 확인했다. 시작방은 첫 월드 틱이 지난 뒤 정상 갱신되는지 확인했으며 검사에서 표시 함수를 강제로 호출하지 않았다.

화면37장과 `pie-result.json`, `saved-validation.json`, `apply-preservation.json`은 `Saved/DoorsV4_20261117`에 있다. `Shop/Lake/Shrine_Side_W/E_Closed/Half/Open.png`에서 좌우 수정 상태를 볼 수 있다. 파일6997개 기준 해시 대조에서 기존 파일 변경은 위 방 BP 하나, 삭제0개이며 Source/Config·기둥·시설 그림·캐릭터·VERSION은 보존됐다. 입력 PNG10장과 ZIP도 원래 해시와 같다. ArtSource는 Git 추적0개·제외 상태다.

기존 `BP_RoomVisualOcclusion`의 주석 NodeGuid 경고는 별도 미수정 에셋에서 남아 있다. 신규 문 BP의 컴파일 오류와 실제 검사 중 Blueprint 런타임 접근 오류는 없었다. 패키징·커밋·푸시는 수행하지 않았다.
