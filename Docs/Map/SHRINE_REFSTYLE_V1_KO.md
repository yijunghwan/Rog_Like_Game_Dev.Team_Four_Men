# 성소 RefStyle 게임 적용 · 숲이 삼킨 성소

2026-11-16. MOSS 제작 승인 자료 `Shrine_RefStyle_v4`를 실제 `/Game/Game/Maps/Main/LevelTestXY` 성소에 적용했다. 사용자 지시에 따라 `Cell_*.png`235개에 `Floor_`를 붙인 적용용 복사본 `ArtSource/Production/20261116/Shrine_RefStyle_v4_FloorNames`를 사용했다. 원본·이미지 픽셀·기존 임포터는 변경하지 않았다. 상점v10과 강화소v10은 이번 단계에서 적용하지 않았다.

## 적용 내용

- 방23×13m, 외벽1칸,1m=32px·PPU0.32·Nearest·밉맵 없음. 기존 문 위치, 고정 시드1,15방 배정, room_kind8을 유지했다.
- 타일319종+기존 호환32칸으로351칸 타일셋을 구성했다.299칸 지형과 문 패치12칸을 저장했다. 안쪽231칸은 통행 가능하고 외곽68칸은 충돌하며 연결된 방향만 문으로 열린다.
- 중앙 샘과 석주,고목,덤불,꽃,통나무 등 소품25개를 독립 스프라이트로 연결했다. 발밑 충돌13개이며 수관 전체를 막지 않는다.
- 옛 `Prop_RootsNW`·`Prop_IvyNE`는 숨김/스프라이트 없음, 옛 `FacilityFootprint_4`는 NoCollision이다. 새 NW 고목 충돌(명세 footprints[4])은 `DressingFootprint_TreeNW`로 분리해 옛 뿌리 충돌을 다시 켜지 않았다.
- 사슴의 기존 그림·8프레임 대기·화면상 위치·독립 배치 ID·서비스·대사·F/UI를 유지했다. 변경한 `BP_StagRoomFacility`는 방 소품·충돌·표시 설정을 담는 자식 BP다.
- 랜턴 빛2곳은 화면 px(275,180)/(459,180),2m 스프라이트,바닥/물 위·소품 아래 고정 표시다. 반딧불9곳은4프레임·6fps·반복·중앙 pivot(8,8)·충돌 없음·최상위 표시다. 목록 순서k%4에 맞춰 순환 순서를 달리한 플립북4개로 시작 위상을 유지한다.
- 윗벽 넝쿨2개는 원래 좌표·높이에서 기존 `M_FacilityOccluder`로 벽 위에 표시한다. 높은 렌더 평면에 올리는 시도는 채택하지 않았다. 다른 소품은 ground_y 접점 기준 앞뒤 정렬을 유지한다. 변경한 BP 그래프는 기존 배치 도구로 정돈·주석 처리했다.

## 적용 경로와 재실행

`AR_FACILITY_SPEC`은 위 복사본의 `Engine/integration.json`이다. 기존 `Scripts/MapDelivery/import_approved_shop.py`를 assets → room → wall_props → npc 순서로 단계마다 새 프로세스에서 실행했다.116칸 전용 terrain_textures/wall_textures와 메타데이터 길이를 늘리지 않는 tiles 단계는 사용하지 않았다. 금지한 rebuild_shrine_v3/wide 재구축도 실행하지 않았다.

신규 `Scripts/MapDelivery/apply_facility_lights.py`는 명세의 lights/effects를 읽어 승인된 PNG만 임포트한다. 이번 성소의 새 고목 충돌 이름 분리는 `Saved/ShrineRefStyle_20261116/finish_shrine.py`, 벽 넝쿨 표시 보정은 같은 폴더의 `fix_wall_overlay.py`다. npc 단계를 다시 실행했다면 이 성소 전용 후처리를 다시 실행해야 한다. 임포터 원본은 그대로다.

## 검증

- 적용 전29개 에셋을 백업하고7,902파일의 현재 해시를 기록했다. 각 적용 단계의 새 프로세스 종료와 `apply_*.json` 성공을 확인했다.
- 새 프로세스 저장 검사 **987항목 통과**: BP 컴파일·오류·노드 위치/주석,타일299칸·충돌,스프라이트 원본 전체 UV·크기,13개 발밑 충돌,옛 장식 제거,기존 서비스/대사/Idle/UI,빛/반딧불 설정.
- 실제 LevelTestXY PIE **325항목 통과**: 문16조합·네 모서리/문 마감 촬영,기존4개+신규9개 장애물의 캡슐 차단,4방향 입구 안쪽에서 연못까지 실제 WASD 이동,고목 뒤/앞 재질·화면,반딧불 재생/일시정지,사슴 F·UI·ESC,실제 문 이동·재방문·NPC 중복 없음.
- 추가 이동/충돌 검사는 성소를 벗어나지 않도록 임시 문 잠금을 사용하고, 방 ID가 유지되는지 매 구간 확인한 뒤 잠금을 해제했다. 게임 규칙이나 저장된 문 설정은 변경하지 않았다. 초기 두 검사 실패와 진단 자료는 Attempt1/2/3 및 CanopyDiagnosis에 보존했으며 최종 성공은 루트 pie_result.json이다.
- 19×11/23×13/31×17의 패널·모서리·중앙 문48조합은 **배치 데이터 검사**다. 실제 게임 방은23×13m이며 다른 두 크기의 런타임/미술 검증을 했다는 뜻은 아니다.
- 최종 PIE 로그에서 Script Error/Runtime Error/Accessed None/Traceback 없음. 패키징 검증은 수행하지 않았다.

## 화면 비교

실제 `Shrine_AllDoors.png`를 전달 `Previews/Shrine_AllDoors_1x.png`와 비교했다. 네 고목·중앙 샘/석주·초목·통나무·윗벽 넝쿨의 위치와 방향을 확인했다. 벽 가림층 뒤로 넝쿨이 숨던 연결 문제를 표시 재질로 고쳤으며 픽셀을 다듬거나 다시 생성하지 않았다. 기준 시작방 `Saved/TwoThirdRooms_20261113/After_DefaultCamera.png`와도 외곽선·명암 단계·직교 시점을 비교했다. 수치 검사 통과와 미술 판단은 구분하며 최종 캡처를 사용자 검토 자료로 제공한다.

최종 촬영 자료는 `Saved/ShrineRefStyle_20261116`의 Shrine_AllDoors.png, Shrine_DefaultCamera.png, Shrine_FullRoom.png, Shrine_WallCorner_*.png, Shrine_DoorFinish_*.png, Shrine_Canopy_Behind/Front.png, Shrine_Pool_Front.png, Shrine_UI.png다. AllDoors는 문 마감 확인을 위해 테스트 중 네 방향을 임시로 열어 촬영한 화면이다. 실제 연결 마스크는 검사 후 복원했다.

## 보존 범위

승인 PNG358장이 이름 외에 원본과 바이트 동일하다. 일반344+빛/반딧불5장 총349장 그림 검사는 기존 통과 결과를 유지한다. 기록한7,902파일 중7,879파일이 그대로이며,성소 게임 기존23개 변경·전용50개 추가다. 변경 파일 전체는 application_scope.json에 기록했다. 사슴 원본27개와 Stag 이름 게임 파일114개도 해시가 같고, Stag 이름 게임 파일에서 의도적으로 바뀐 것은 방 소품 컨테이너 BP_StagRoomFacility 하나다.

Source/Config·캐릭터/공통 시스템·기존 임포터·다른 방·상점/강화소·버전은 보존했다. ArtSource Git 제외·추적0이다. 커밋·푸시·패키징은 하지 않았다.

검증 근거: saved_verify.json, pie_result.json, pie_details.json, application_scope.json, native_after_apply.json, variable_panel_verify.json. 다음은 첨부 순서대로 사용자 검토 후 상점v10이다. 강화소v10은 자체 크기 변경 계획을 먼저 확인한다.
