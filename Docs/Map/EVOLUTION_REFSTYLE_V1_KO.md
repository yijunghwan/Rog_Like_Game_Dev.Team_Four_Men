# 강화소 RefStyle 게임 적용 · 달빛 호수

2026-11-16. Evolution_RefStyle_v10을 실제 /Game/Game/Maps/Main/LevelTestXY에 적용했다. 강화소 자식 BP만 31×17m에서 23×13m로 줄였다. 실내는 21×11m이며 외벽 한 칸, 1m=32px·PPU 0.32·Nearest·밉맵 없음이다. 오브젝트방 31×17m와 공통 wide 기본값은 유지한다.

## 구성

소품 28개, 물 사각형 51개와 나무 밑동 4개를 합한 55개 Box 충돌을 연결했다. 물은 이동 불가이고 폭 2m의 다리와 중앙 광장은 통행 가능하다. 광장은 다리와 높이가 같으며 별도 높은 돌섬을 쓰지 않는다. 옛 검과 미사용 Prop_*는 숨겼다. 요정 위치는 명세 (368,214)이며 기존 요정 그림과 대기를 유지한다.

빛은 돌 등불 아래 2곳이다. 물 위 MoonGlow는 4프레임·4fps이며 충돌이 없다. 수련·잠긴 바위·달빛은 고정된 낮은 순서로, 높이 있는 소품은 발 접점 기준으로 정렬한다. 비활성·일시정지 때 효과가 멈추고 재활성 때 이어진다.

기존 BP_Room_Evolution, TM_FacilityEvolution, BP_Layout_Evolution, BP_LakeRoomFacility 경로를 유지했다. 자식 BP의 ConfigureRoomSize/GetTileIndexByPosition/GenerateRoomTiles/SetDoorEnabled를 새 명세에 연결했다. WideSourceIndices와 옛 15×15 재배열 대신 cells_closed/door_patches를 쓰며, 물 차단은 타일 메타데이터 대신 명세의 Box가 담당한다. 새 아트는 /Game/Game/Maps/FacilityRooms/Evolution/Modular에 있다.

## 검증

- 타일 319개 해시·32px 검사와 그림 352장 검사를 통과했다.
- 새 프로세스 저장 검사 1,397항목을 통과했다. BP 컴파일·노드 오류/배치/주석, 23×13m·299칸·문, 타일 이름·벽 충돌, 원본 전체 UV·밀도, 55개 Box, NPC·서비스·대사·UI, 빛·효과를 확인했다.
- 실제 LevelTestXY PIE 374항목을 통과했다. 문 16조합, 네 모서리·문 끝, 실제 Box 55개의 Pawn 차단 설정, 물 차단 2곳·다리 통과 2곳·나무 밑동 4곳과 네 방향 실제 WASD 접근을 확인했다.
- 요정 F·진화 화면·일시정지·닫기·등불 앞뒤 가림·문 이동·재방문과 효과 정지/재개를 확인했다. 가로·세로 다리의 실제 내비게이션 경로는 각각 유효한 완전 경로이며, 미니맵 현재 방도 일치했다.

Saved/EvolutionRefStyle_20261116의 Evolution_AllDoors.png를 승인 Lake_AllDoors 미리보기 및 기준 시작방과 비교했다. 색·구도·수면·다리·나무·소품 위치를 유지하고 잘림·배경 조각 없이 표시되는지 검토했다. 모서리·문 끝·등불 가림·UI·기본 카메라 화면도 검토했다. 수치 검사와 미술 판단은 구분한다. AllDoors는 검사 중 네 방향을 임시로 연 촬영이며 실제 연결 마스크는 복원했다.

## 적용 방식과 보존

승인 ZIP은 ArtSource/Production/20261116에 그대로 복사했다. 이미지 생성·보정·픽셀 수정은 하지 않았다. 각 방은 319개 명명 타일과 기존 호환 32칸으로 구성하며, 엔진 타일맵은 13×23칸이다. 299칸 지형과 문 패치 12칸을 저장했다. 실제 타일셋 할당은 352칸이고 마지막 칸은 미사용이다.

기존 import_approved_shop.py는 수정하지 않았다. 상점은 이 임포터를 직접 사용하고, 강화소는 import_evolution_refstyle.py에서 시설 허용 조건과 한국어 이름만 실행 메모리에서 확장해 같은 경로를 사용한다. 각 assets → room → npc 단계는 새 Unreal 프로세스에서 실행했다. 금지한 terrain_textures/tiles/wide 재구축과 이미지 재제작 단계는 실행하지 않았다.

후처리는 다음 순서로 각각 새 프로세스에서 실행한다.

1. apply_facility_lights.py: 승인된 lights/effects PNG를 임포트한다.
2. postprocess_facility_refstyle.py: 명세의 고정 그리기 순서를 복원하고, 기존 자식 BP의 UpdateFacilityDepth에서 소품·불꽃 정렬과 효과 정지/재개를 처리한다. 기존 시설 활성·서비스·정리 인터페이스는 유지한다.
3. repair_facility_tile_metadata.py: 로드된 실제 352칸 할당에 타일 이름과 충돌을 다시 저장한다. 기존 타일셋 확장 시 엔진이 옛 AllocatedWidth/Height로 재할당하면서 후반 메타데이터가 사라지는 문제를 해결한다. 픽셀·배치 인덱스·호환 32칸은 바꾸지 않는다.

모든 스크립트는 Scripts/MapDelivery에 있다. 재적용할 때 AR_FACILITY_SPEC에 해당 방의 Engine/integration.json을 지정한다. 원래 NPC 그림·대기 애니메이션·서비스·대사·F·UI·거래 데이터와 배치 ID는 유지했다. 수정한 NPC 자식 BP는 방 소품·충돌·표시를 담는 컨테이너다. BP 노드는 기존 배치 도구로 정돈하고 주석을 달았다.

## 변경 범위와 검증 자료

적용 전 상점 39개, 강화소 16개 에셋을 백업했다. 전체 기준 8,595파일 중 8,576파일은 해시가 같으며, 두 방의 기존 게임 에셋 19개를 변경하고 전용 에셋 121개를 추가했다. 승인 상점 355파일·강화소 367파일도 바이트가 같다. 여우·호수 요정 원본 각 19파일과 기존 대기 게임 에셋, 성소·다른 방·공통 Source/Config·캐릭터·카메라·시드·기존 임포터·wide 기본값·VERSION을 보존했다.

원본·변경 목록은 Saved/FacilitiesRefStyle_20261116의 before_hashes.json과 scope.json에 있다. ArtSource는 Git 제외·추적 0이다. 패키징·커밋·푸시는 수행하지 않았다.

최종 PIE 로그에서 Script Error/Runtime Error/Accessed None/Traceback은 발견되지 않았다. 강화소 room 첫 실행은 저장 성공 후 종료 코드 1이었으므로, 새 프로세스 room_fresh_verify와 최종 저장·PIE 검사로 정상 상태를 별도 확인했다. 엔진 초기화의 기존 자체 시험·NodeGuid 경고와 이번 검사 성공을 구분한다.
