# 성소 벽·바닥 재제작 · v5

> 현재 적용본은 [v5 품질 유지·접합부 보수](SHRINE_V5_JOIN_REPAIR_KO.md)다. 이 문서의 바닥/벽 색·명암·표면을 유지하면서 모서리와 바닥 줄눈만 연결했다. 기존 뿌리/넝쿨과 뿌리 충돌은 제거했다. 아래는 최초 v5 제작 당시 기록이며 가장자리1px 일치 검사만으로 실제 줄눈 연결을 보장하지 못했다.

2026-11-15. 사용자 요청 '둘다 고쳐' 반영. v3의 계단식 바닥과 v4의 갈색 색띠 벽을 교체했다. 원래 성소의 회올리브/황갈색 불규칙 판석·깨진 경계·노란 연두 이끼와 베이지/갈색 잔해벽을 참고해 새 단위 원본을 제작했다. 외벽 한 칸·23×13m·32px/m를 유지한다.

## 제작 방식

내장 imagegen으로 바닥4종·벽/모서리/문 끝3종·이끼1종, 총8개 단위 원본을 만들었다. 입력은 Saved에 새로 작성한 개별32px 기하 가이드와 재질 설명이다. 기존 방이나 ArtSource 원본은 업로드하지 않았다. 첫 바닥 조립에서 대각선 격자 반복이 보여 채택하지 않고 바닥4종을 다시 생성했다. 최초 원본/프롬프트는 로컬 `Rejected_FirstFloor`에 보존한다.

원본 폴더는 `ArtSource/Production/20261115/Shrine_Terrain_Redraw_v5`다. `generation.json`의 `terrain_assets`가 최종8개 프롬프트와 생성 경로다. `RawTerrain`은 선택한 생성 원본, `NativeTerrain`은 개별32px 준비본이다. 이끼만 투명 소형 소품으로 준비한다. 전체 방을 그린 뒤 자르지 않았다.

`Scripts/MapDelivery/prepare_shrine_terrain.py`는 원본을 Native로 준비하고 바닥의 방향 변형·성긴 이끼 배치를 만든다. 타일 가장자리1px만 서로 맞추며 내부30×30픽셀은 바꾸지 않는다. 벽 하단13줄 덮기·고정6색·최빈 필터·바닥 계단식 생성은 이 경로에서 사용하지 않는다. 원본의 돌 윗면/옆면·명암을 유지한다. 바닥64개와 직선벽/모서리/문 끝 방향 변형20개를 각각32px 파일로 저장한다.

`AR_SHRINE_ART_ROOT`에 v5 폴더를 지정해 기존 `rebuild_shrine_v3.py`로 조립·아틀라스를 만든다. `native_terrain` 경로는 새 패널을 그대로 읽는다. 지형 샘플→Native/연결 후 비교→전체 조립 순서로 직접 확인했다. `Previews/Native_vs_Joined_5x.png`가 연결 처리 전후 비교본이다. 기존 중앙9소품·사슴과 배치/충돌/서비스는 그대로다.

## 게임 반영과 검증

`AR_FACILITY_SPEC`은 v5의 `Engine/integration.json`, `AR_SHOP_PHASE=terrain_textures`로 기존 임포터를 사용한다. 변경한 게임 파일은 성소 전용 `FacilityRooms/Shrine/Modular/T_Main`, `T_Occlusion`, `T_Doors`3개뿐이다. 문 텍스처는 기존8프레임의 바닥 부분을 새 그림에 맞춘다. 문 폭/출입구 위치·충돌·타일셋·방/NPC BP는 변경하지 않는다.

결과는 `Saved/ShrineTerrainFix_20261115`에 보존한다.

- `preservation.json`:연결 처리 시 모든 타일 내부900픽셀 보존. 바닥 변경 최대124픽셀/벽 최대64픽셀이며 전부 가장자리1px다. 양자화/필터/넓은 면 덮기 없음. 바닥128접점 일치.
- `verification.json`:3크기×문16조합, 총48조합과 벽 접점3,264쌍·불투명/검은 틈 검사 통과.
- `saved_verify.json`:새 프로세스 저장487항목 통과.299칸·32px/m·컴파일·노드 배치/주석·타일 충돌·소품 전체 표시 크기/UV·서비스/대사/배치 보존 확인.
- `pie_result.json`:실제 LevelTestXY243항목 통과. 문16조합·소품4곳/외벽4방향 이동 차단·F/UI·일시정지/닫기·문 이동·재방문 재확인.
- `Shrine_FullRoom.png`, `Shrine_Walls_AllClosed.png`, 네 방향 `Shrine_WallCorner_*`/`Shrine_DoorFinish_*`:실제 게임에서 원본 Native/조립본의 돌 형태·색·명암이 표시되는지, 벽 틈과 바닥 접합을 직접 확인했다. 플레이 검사가 미술상 만족도를 보증하지 않으므로 수치 검사와 화면 검수를 구분한다.
- 제작기 재실행 결과 게임에 임포트하고 플레이한3개 아틀라스PNG와 SHA256 일치. 이후 제작 재실행으로 표시 내용이 변하지 않았다.
- `scope.json`:게임6,736파일 중 지형 텍스처3개 변경·추가/삭제0. 나머지6,733파일 및 v3/v4 원본262파일 해시 일치. 중앙 소품·NPC·배치/충돌/서비스·다른 방/상점·공통 Source/Config·시드·버전 보존. ArtSource Git 제외/추적0.

패키징·커밋·푸시는 수행하지 않았다.
