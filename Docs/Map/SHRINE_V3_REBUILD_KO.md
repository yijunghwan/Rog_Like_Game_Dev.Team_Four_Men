# 성소 전체 이미지 재제작 · v3

> 현재 적용본은 [v5 품질 유지·접합부 보수](SHRINE_V5_JOIN_REPAIR_KO.md)다. 첨부 v5 화면의 돌 묘사를 유지하고 모서리/바닥 줄눈 접합만 보수하며, 벽 아래로 나오던 뿌리/넝쿨과 뿌리 충돌을 제거했다. 아래는 이전 제작 기록이다.

> 현재는 [벽·바닥 v5 재제작](SHRINE_TERRAIN_V5_KO.md)을 사용한다. v3의 계단식 바닥과 v4의 색띠/필터로 손상된 벽을 새 개별 패널로 교체했다. 가장자리1px만 연결하고 Native 내부30×30픽셀은 유지한다. 아래는 이전 제작 기록이며 당시 기능 검사 통과가 원래 성소의 미술 표현 보존을 뜻하지 않는다.

## v4 · 연속 벽과 바닥 접합 수정

2026-11-15 사용자 화면 피드백 반영. 기존 벽은 타일 안에 돌 사이 검은 배경이 남아 있고 가장자리/받침 규칙이 없어 돌들을 따로 놓은 것처럼 보였다. 새 직선벽·모서리·문 끝 원본3종을 내장 imagegen으로 제작하고,32px 단위의 공통 윗면·짧은 벽면·받침·바닥 접촉선 규격을 적용했다. 작은 잔무늬를 정리하고 줄눈은 채워진 갈색으로 유지한다. 모서리 받침은 두 변을 따라 꺾이고 문 끝은 마감된다. 전체 방 그림을 생성하거나 잘라 쓰지 않았다.

로컬 원본은 `ArtSource/Production/20261115/Shrine_Walls_Connected_v4`이며, `generation.json`에 새 프롬프트·생성 경로를 보존한다. 제작기에 `AR_SHRINE_ART_ROOT`를 지정해 별도 폴더에 조립한다. 기존 바닥64타일·Native 소품·문 PNG와 배치/충돌 명세는 v3와 일치한다.23×13m·32px/m·한 칸 외벽을 유지한다.

`AR_FACILITY_SPEC`에 v4의 `Engine/integration.json`, `AR_SHOP_PHASE=wall_textures`로 기존 임포터를 사용한다. 실제 변경은 성소 전용 `T_Main`과 `T_Occlusion`2개뿐이다. 타일셋·문 그림·방/NPC BP·충돌/서비스·다른 방·공통 Source/Config·시드/버전은 변경하지 않았다.

결과는 `Saved/ShrineWallFix_20261115`다. 벽20패널 불투명/검은 틈 검사,3크기×문16조합의 벽 접점3,264쌍 픽셀 일치 확인. 저장487항목·실제 LevelTestXY243항목 통과. `Shrine_FullRoom.png`, `Shrine_Walls_AllClosed.png`, `Shrine_WallCorner_NW/NE/SW/SE.png`, `Shrine_DoorFinish_North/South/West/East.png`를 직접 검수했다. 충돌·가림·F/UI/일시정지·문 이동·재방문도 재확인했다. 게임6,736파일 중2개만 변경·추가/삭제0, 나머지6,734파일과 v3 원본131파일 해시 일치. ArtSource 제외/추적0, 패키징·커밋·푸시 미실시.

## v3 제작 기록

2026-11-15. 사용자 승인 순서에 따라 사슴 NPC를 제외한 모든 그림을 새로 제작한다. 기존 성소의 색과 디자인을 유지하는 것이 기준이다. 황갈색 불규칙 판석·베이지/갈색 잔해벽·굵은 나무뿌리·노란 연두 이끼·청록색 샘을 사용하며, 다른 방에서 도트 크기·윤곽·명암·시점만 참고했다. 상점과 같은23×13m·32px/m 규격이다.

## 새 원본과 조립

내장 ImageGen으로 독립 원본12종을 만들었다. 샘 뒤테두리·앞테두리·수면3종, 석주/등불·고사리/흰꽃·바위/흰꽃·뿌리·넝쿨5종, 벽/모서리/문 끝 단위 패널4종이다. 석주 등불과 고사리는 작은 크기에서 읽히도록 한 차례 더 수정/생성해 채택했다. 기존 방을 잘라 쓰거나 이전 중간본의 소품을 보정해 사용하지 않았다. 입력은 새 실루엣 설계 가이드와 색/형태 설명이며 ArtSource 원본은 도구에 업로드하지 않았다.

샘 세 부품은 같은 원형 설계에 맞춰 별도로 생성했다. 전체 샘을 그린 뒤 잘라 레이어를 만든 방식도 사용하지 않는다. 중앙에 조립했을 때 앞테두리의 중심이 투명하고 수면 중심이 불투명한 것을 검사해 사슴 발 위치를 확보했다. 석주는 좌우에 재사용하며 왼쪽 등불은 샘 바깥쪽으로 향한다. 큰 장식을1m에 맞추려고 축소하지 않고 필요한 native 크기로 사용한다.

지형은 개별32×32px 패널84종을 먼저 저장했다. 바닥64종은 공통 경계 규칙에 따라 그린 불규칙 판석이며, 벽·모서리·문 옆20종은 새 단위 패널의 방향 변형이다. 지형 샘플·중앙 시설·투명 여백·전체 방 순서로 직접 확인했다.19×11m·23×13m·31×17m와 문16조합, 총48조합을 검사했다. 게임 적용 크기는23×13m다.

원본은 로컬 `ArtSource/Production/20261115/Shrine_OriginalDesign_Rebuilt_v3`다. `generation.json`에 전체 프롬프트·생성 경로, `native_manifest.json`에 도트 크기/정규화, `tiles_manifest.json`에 개별 패널, `Layout/room_grids.json`에 조립 격자, `Engine/integration.json`에 게임 연결 명세를 보존한다. ArtSource는 Git에서 제외한다.

## 게임 연결

`Scripts/MapDelivery/rebuild_shrine_v3.py`가 새 원본에서 조립 결과와 게임용 아틀라스를 준비한다. 기존 `import_approved_shop.py`와 저장/PIE 검증기를 성소 명세로 재사용한다. `AR_FACILITY_SPEC`은 위 원본 폴더의 `Engine/integration.json`이며 결과 폴더는 `Saved/ShrineRebuild_20261115`다.

임포트는 새 프로세스마다 assets→tiles→sprites→room→npc 순서로 진행한다. 새로 가져온 타일 시트의 크기와 충돌 메타데이터를 맞추고, 소품의 표시형상/UV도 새 이미지 크기로 재생성한다. 이전 중간본의 잘림은 새 그림의 크기와 기존에 저장된 메시/UV가 달랐던 문제다. 그림 재제작과 별개로 이 표시 정보도 갱신한다.

실제 에셋 루트는 `/Game/Game/Maps`다. 기존 `Rooms/BP_Room_Shrine`, `Authoring/Tilemaps/TM_FacilityShrine`, `Facilities/BP_StagRoomFacility`, `Layouts/BP_Layout_Shrine` 경로를 유지한다. 전용 아트는 `FacilityRooms/Shrine/Modular`에 둔다. 사슴은 별도 배치 ID `Facility_Shrine`과 기존 대기8프레임·서비스·대사·F/UI를 유지한다. 렌더 소품9개, 발밑 충돌5개와 전용 벽/외부 가림을 연결한다.

게임 검증은 새 프로세스 저장 치수/299칸/충돌/PPU/BP 정리/서비스 보존에 더해, 소품 전체 native 폭·높이와 UV0~1을 확인한다. 실제 LevelTestXY에서 문16조합·소품4곳/외벽4방향 이동 차단·F/UI/일시정지/닫기·문 이동·재방문 및 화면을 확인한다. 완료 결과와 보존 범위는 해당 폴더의 JSON에 기록한다. 패키징·커밋·푸시는 별도 작업이다.

## 완료 결과

- `Saved/ShrineRebuild_20261115/saved_verify.json`:487항목 통과. 새 프로세스에서299칸·32px/m·타일 충돌·소품9개의 전체 표시 크기/UV·컴파일/노드 배치/주석·기존 NPC/서비스/대사/화면 보존을 확인했다.
- `pie_result.json`:실제 `Main/LevelTestXY`에서243항목 통과. 문16조합·소품4곳과 외벽4방향 통과 차단·F 표시/화면/일시정지/닫기·실제 문 이동·재방문을 확인했다. 검사 후 에디터 정상 종료.
- 전체 방·샘 앞·석주 뒤·무기4방향·F/화면 캡처를 직접 확인했다. 사슴·수면·앞뒤 샘 테두리와 소품이 잘리지 않고 표시되며, 앞뒤 가림도 적용된다. 대표 이미지는 `Shrine_FullRoom.png`, `Shrine_Pool_Front.png`, `Shrine_LeftPillar_Back.png`, `Shrine_Counter_Aim_*.png`, `Shrine_UI.png`다. Counter는 상점과 공유하는 검사기의 촬영 이름이며 실제 대상은 성소다.
- `scope.json`:작업 전 게임6,734파일 중 성소 관련24개 변경·전용2개 추가·삭제0. 관련 없는6,710파일과 과거 원본PNG963개 해시가 일치한다. 기존 상점·다른 방·사슴 애니메이션·공통 Source/Config·시드·버전을 보존했다. ArtSource Git 제외/추적0. 패키징·커밋·푸시는 수행하지 않았다.
