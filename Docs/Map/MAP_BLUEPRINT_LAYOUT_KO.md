# 맵·시설 Blueprint 노드 정리

작업일: 2026-11-05. 최근 제작한 맵·시설 BP의 노드와 배선을 정리했다. 게임 기능을 바꾸는 작업은 포함하지 않았다.

## 적용 대상

콘텐츠 브라우저의 `/Game/Game/Maps` 아래 다음 8개 에셋에 저장했다.

- `Rooms/BP_RoomBase_XY`
- `Rooms/BP_Room_Shop`
- `Rooms/BP_Room_Evolution`
- `Rooms/BP_Room_Shrine`
- `Facilities/BP_FoxRoomFacility`
- `Facilities/BP_LakeRoomFacility`
- `Facilities/BP_StagRoomFacility`
- `Rendering/BP_RoomVisualOcclusion`

총 81개 그래프, 기존 노드 1,958개를 조사했다. 단일 노드 그래프 하나는 유지하고 80개 그래프에 배치를 적용했다. 실제 좌표가 바뀐 기존 노드는 1,912개다.

## 읽는 순서와 배선

실행 노드는 왼쪽에서 오른쪽으로 읽도록 놓았다. 분기와 실행 묶음은 위아래로 나누고, 실행에 필요한 계산은 해당 노드 가까이의 아래쪽에 배치했다. 구역을 구분하는 주석 상자 133개를 추가했다.

세 시설방의 `SetDoorEnabled`에서는 `TileMap` 변수 하나가 114개 입력으로 연결돼 있었다. 이 공용선은 왼쪽의 세로선에서 각 실행 줄 위의 가로선으로 나눠 전달한다. 이를 위해 방마다 경유 노드 123개, 총 369개를 추가했다. 경유 노드는 값을 그대로 전달하며 실행·계산 기능을 추가하지 않는다.

시설의 앞뒤 표시를 확인하려면 `BP_FoxRoomFacility.UpdateFacilityDepth`, 문과 닫힌 벽의 구성을 확인하려면 시설방 BP의 `SetDoorEnabled`를 열면 된다. 방 크기와 출입구 처리는 `BP_RoomBase_XY`, 벽·외곽 가림은 `BP_RoomVisualOcclusion`에 있다.

## 보존 검사

저장 전 원본 에셋과 의미 비교용 자료를 백업했다. 저장 후 별도 Unreal 프로세스에서 8개 BP를 다시 불러와 다음 항목을 비교했다.

- 기존 노드의 종류·속성·호출 대상과 그래프 구성
- 핀 이름·방향·타입·기본값과 실제 연결 대상
- 클래스 기본값과 컴포넌트 속성
- 계획한 좌표·주석 수와 추가한 경유 노드의 위치·연결
- BP 컴파일 완료 상태와 그래프 오류 유무

추가 경유 노드를 통과해 원래 연결 끝점을 비교했으며, 기존 실행·계산 노드의 연결과 값은 모두 일치했다. 8개 BP 모두 컴파일과 새 프로세스 재검증을 통과했다.

`Content`, `Source`, `Config`의 기존 6,546개 파일을 해시로 비교한 결과 승인된 BP 8개만 변경됐다. 해당 폴더에 추가·삭제된 파일은 없으며 `Source`와 `Config`도 동일하다. 원화·캐릭터·유물·충돌·방 치수는 수정하지 않았다. `ArtSource`는 계속 Git 제외 상태이며 추적 파일은 0개다. VERSION은 유지하고 커밋·푸시는 하지 않았다.

## 화면 확인과 한계

실제 에디터에서 `BP_FoxRoomFacility.UpdateFacilityDepth`의 전체 흐름과 확대 화면을 확인했다. 큰 문·벽 그래프에서 공용선이 분기를 가로지르는 문제를 확인한 뒤 위의 경유 배선을 추가했다.

최종 경유 배선의 좌표·연결·컴파일·재로딩 비교는 통과했다. 다만 최종 상점 그래프를 다시 열려는 시도는 Computer Use의 사용자 입력 감지로 중단돼, 경유 배선 추가 후의 에디터 확대 화면은 재확인하지 못했다. 모든 그래프를 눈으로 검수했다고 주장하지 않는다. 이번 편집기 정리 이후 PIE 플레이와 패키징은 다시 실행하지 않았다.

## 로컬 증거와 작업 스크립트

`Saved/BlueprintLayout_20261105`에는 다음 자료를 보존했다. `Saved` 자료는 Git 공유 대상이 아니다.

- `Backup/Content`: 작업 전 BP 8개
- `audit.json`, `*_semantic.json`: 원본 노드·핀·속성 자료
- `plan.json`, `apply.json`: 배치 계획과 저장 결과
- `routing.json`, `*_reroutes.json`: 추가 경유 노드 목록
- `verify.json`: 최종 저장본 비교 결과
- `preservation.json`, `final_summary.json`: 파일 보존 검사와 최종 집계

`Saved/NpcRelic_20261104/LayoutVerifyFinal-execution.json`의 최종 프로세스 종료 코드는 0이다. 초기 API·미리보기 실패 로그와 최종 성공 결과는 구분한다.

작업 스크립트는 `Scripts/MapDelivery/layout_map_blueprints.py`, `apply_map_blueprint_layout.py`, `route_facility_tilemap_wires.py`다. 이 작업의 로컬 원본 자료와 계획에 의존하는 도구이며 범용 자동 정렬 플러그인이 아니다. 이미 적용된 상태에서 계획 생성이나 경유 추가 단계를 다시 실행하지 않는다. 재검증은 원본 자료를 보존한 상태에서 `AR_BP_LAYOUT_MODE=verify`로 실행한다.
