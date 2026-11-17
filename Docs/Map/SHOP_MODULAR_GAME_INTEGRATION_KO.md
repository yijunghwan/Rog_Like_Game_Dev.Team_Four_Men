# 상점 전용 타일·중앙 시설 게임 반영

2026-11-15. 사용자가 승인한 `Shop_CenteredGroup_v12`를 실제 던전 상점에 적용했다. 방은 외벽 포함23×13m, 실내21×11m이며1m당32px다. 벽 두께는 네 방향 모두1타일이고 연결된 방향의 중앙에1m 출입구를 둔다. 러그는10×4m, 중심은 방 중심과 같다. 여우·좌판·짐·깃발은 승인한 상대 배치를 유지한다. 추가 독립 진열가구는 없다.

## 게임에서 사용하는 에셋

기존 경로와 방 DA 참조를 유지했다.

- `Rooms/BP_Room_Shop`: 치수·타일 조립·문 연결. 기존 부모 기능을 호출하고 상점 전용 그림을 적용한다.
- `Authoring/Tilemaps/TM_FacilityShop`:23×13m 편집용 배치.
- `Layouts/BP_Layout_Shop`: 기존 고유 ID `Facility_Shop`으로 독립 NPC를 생성한다.
- `Facilities/BP_FoxRoomFacility`: 기존 여우 대기8프레임·서비스·대사·화면을 유지하고 새 소품과 발밑 충돌을 연결한다.
- `FacilityRooms/Shop/Modular`: 타일셋3쌍, 소품6쌍, 상점 전용 가림 BP를 포함한 새19에셋.

위 경로의 공통 루트는 `/Game/Game/Maps`다. 실제 실행 맵은 `Main/LevelTestXY`다. 새 런에서 확인한다.

## 타일과 소품 편집

바닥16종·벽8종·모서리4종·문 옆8종은 개별32×32px로 제작한 원본이다. 전체 방 그림을 잘라 타일로 만들지 않았다. 작은 벽 넝쿨은 벽과 합성한32px 변형2개를 사용한다. 게임 XY 방향에 맞춰 타일을 회전하고 가장자리2px 여백을 복제했으며 실제 타일 내부는32px를 유지한다. PPU는0.32px/Unreal Unit, 실제 칸 간격은100cm다.

저장된 엔진 치수는 MapWidth13·MapHeight23으로 화면의 가로23·세로13과 축이 바뀐다. 닫힌 방299칸을 먼저 칠한 뒤 연결 방향마다 중앙3칸을 교체한다. 연결이 없는 방향은 문기둥 없이 연속 벽으로 끝난다. 방 그림과 외부 공격 표시 가림은 상점 전용 `BP_ShopVisualOcclusion`에서 대응한다.

여우가 들어 있는 전체 조립 미리보기는 게임 배경으로 쓰지 않는다. 러그·뒤판·좌판 앞·상자·바구니·항아리는 독립 스프라이트이며 기존 여우 대기를 따로 표시한다. 바닥 접점 기준의5개 충돌 상자가 플레이어 이동을 막는다. 러그·공중 깃발 전체를 이동 불가로 막지는 않는다.

소품끼리의 그리기 순서는 고정하고 플레이어가 소품 뒤에 있을 때 가림 재질을 전환한다. 위치에 따라 뒤판이 여우를 덮던 정렬 문제를 함께 수정했다. 캐릭터·무기 에셋과 공통 가림 BP는 변경하지 않았다. 새 그래프는 실행 흐름에 맞춰 노드를 배치하고 한국어 주석을 달았다.

## 재적용과 검증

원본은 로컬 `ArtSource/Production/20261115/Shop_CenteredGroup_v12`에 둔다. 원본은 Git에 포함하지 않는다. 제작 순서는 `Scripts/MapDelivery/prepare_shop_modular.py`로 게임용 아틀라스·배치 데이터를 준비한 뒤 `import_approved_shop.py`의 assets/room/npc 단계를 각각 실행한다. 이미 만든 타일 텍스처를 다시 가져올 때는 tiles 단계를 사용한다. assets 단계는 최초 생성용이므로 기존 에셋을 먼저 백업한다.

텍스처 재임포트는 에디터 전체 초기화 대신 Python commandlet을 사용한다. 예: `AR_SHOP_PHASE=tiles` 환경 변수와 `UnrealEditor-Cmd.exe Action_RogueLike.uproject -run=pythonscript -script=Scripts/MapDelivery/import_approved_shop.py -unattended -nop4 -nosound -nosplash -NullRHI`. 초기 전체 에디터 방식은 저장 후 종료 과정에서 도구 컨텍스트 오류가 발생했으며, 최종 commandlet 재임포트는 오류·경고0으로 끝났다. 이후 새 에디터 프로세스 재로드와 실제 PIE도 정상 종료했다.

검증 결과는 로컬 `Saved/ShopIntegration_20261115`에 있다.

- `saved_verify.json`:399항목 통과. BP 컴파일·노드 오류/배치/주석, 저장 치수·299칸·타일 충돌·소품 밀도·5개 충돌·기존 서비스/대사/UI·고유 ID/위치 확인.
- `pie_result.json`:실제 LevelTestXY239항목 통과.100cm 타일 간격, 문16조합, 소품4방향 실제 캡슐 접근, F 표시·상점 화면·일시정지/닫기, 실제 출입문 이동과 재방문 확인.
- `Shop_FullRoom.png`, `Shop_Crates_Back.png`, `Shop_Counter_Aim_*.png`, `Shop_UI.png`:실제 게임 화면 검수. 전체 구도·벽 넝쿨·여우·상자 뒤 가림·좌판 앞 캐릭터/무기·상점 화면을 확인했다. 캡처용 카메라 위치/배율은 런타임에서만 바꾸고 복원했으며 카메라 에셋은 보존했다.
- `scope.json`:작업 직전 게임6,692파일 중 기존 상점4개만 변경·상점 전용19개 추가. 관련 없는6,688파일·기존 원본PNG56개 보존. Source/Config·다른 방·층/시드·상품/대사 데이터 보존. ArtSource 제외/추적0.

버전은0.6.2를 유지한다. 패키징·커밋·푸시는 이번에 수행하지 않았다.
