# 벽·방 외곽의 공격 범위 표시 가림

> 2026-11-26 갱신. 방 바깥 검은 외곽을 `BP_RoomVisualOcclusion`의 별도 타일맵 `ExteriorTiles`로 분리해 바닥 위 50cm에 둔다. 바닥 위 약 10~25cm의 공격 예고와 지면 이펙트가 검은 외곽 위에 보이지 않는다. 벽·바닥·문을 그리는 `Tiles`는 0.5cm 그대로이며, 벽 위와 열린 문 통로 안의 예고는 계속 보인다. 게임 카메라는 정사영 수직(피치 -90°)이라 높이를 올려도 화면 위치는 같다. 사선 시점의 에디터 뷰포트에서는 외곽이 벽선에서 조금 떠 보일 수 있다. 50cm보다 높이 그려지는 캐릭터 몸체 등은 외곽 앞에 그려진다. 50cm 아래의 투사체와 지면 그림은 검은 외곽 위에서 가려진다. 생성은 `apply_room_occlusion.py`의 exterior 단계가 담당하며, PIE·픽셀 검증 기록은 `C:/rog_ai/ExteriorRaise_v1`에 있다.

> 2026-11-18 갱신. 사선 카메라의 이중 벽을 없애기 위해 표시 타일맵을 바닥 위 0.5cm로 내리고, 원본 타일맵의 렌더링을 껐다. 원본은 충돌과 문 로직에 사용하며, 표시 타일맵 하나가 바닥·벽·문과 검은 외곽을 그린다. 테마 문은 1.5cm에 표시한다. 아래 내용과 공격 예고 픽셀 결과는 가림층이 200cm 높이에 있던 시기의 기록이다. 현재 PIE 및 캡처는 `Saved/SingleWall_20261118`에 있다.

2026-11-05. 다섯 요청 중 1번 작업이다. 공격 판정은 유지하고 화면 표시만 가린다.

## 동작

기존 바닥과 벽 타일은 같은 평면에 있었다. 원형·직선 공격 예고는 그보다 높은 위치에 그려져 벽과 빈 검은 배경 위에도 보였다.

`BP_RoomBase_XY`에 자식 액터 `RoomOcclusion`을 추가했다. 이 액터의 클래스는 `/Game/Game/Maps/Rendering/BP_RoomVisualOcclusion`이다. 원래 타일맵에서 벽 부분만 복사한 가림층과 방 바깥의 검은 타일을 바닥보다 200cm 높게 그린다. 화면의 벽 모양과 위치는 그대로이며 원래 타일의 충돌 높이는 바꾸지 않는다.

- 타일은 기존 32×32px·100×100cm 규격이다.
- 외곽 검은 타일은 방 각 변에서 16칸, 즉 16m까지 채운다. 가림 타일맵의 크기는 원래 가로·세로에 각각 32칸을 더한 값이다.
- 가림층은 `MaskedUnlitSpriteMaterial`을 사용한다. 충돌은 `NoCollision`이며 그림자와 내비게이션에는 참여하지 않는다.
- 일반 벽, 문 애니메이션, 상점·진화소·성소의 원래 벽/막힌 입구/실행 중 문 타일을 대응하는 가림 타일셋으로 바꿔 복사한다. 타일 번호와 뒤집기 정보는 유지한다.
- 시설방에서는 외벽만 추출한다. 호수의 내부 물, 돌다리, 돌섬과 시설물은 이 가림층에 포함하지 않는다.
- 깊이 검사를 사용하는 현재 원형·직선 공격 표시가 벽과 외곽에 가려지고, 실내 바닥의 표시는 남는다. 열린 통로 안의 표시는 유지한다.

적·캐릭터·무기 BP, 공격 표시 BP/재질, C++·Config, 원본 충돌 타일셋·템플릿·DA는 수정하지 않았다. 벽 너머 공격의 명중 여부는 이번 작업 범위가 아니다.

## 저장한 에셋과 연결

새 에셋 25개는 `/Game/Game/Maps/Rendering` 아래에 있다.

- `BP_RoomVisualOcclusion`: 크기 변경 시 외곽 생성, 원래 방 타일의 벽 부분 갱신.
- `TS_ExteriorBlack` / `T_ExteriorBlack`: 불투명 검은 32px 타일.
- `TS_Occlusion_*` / `T_Occlusion_*`: 일반·문 2종, 시설방별 Terrain/Closed/Runtime 9종. 총 11쌍.

기존 에셋 수정은 방 BP 네 개다. `BP_RoomBase_XY`는 `UpdateRoomOcclusion` 함수와 자식 액터를 갖는다. 원래 방이 주 타일맵을 찾는 동작에 영향을 주지 않도록 가림용 타일맵은 자식 액터 안에 둔다.

기존 함수의 실행 끝에 갱신 호출을 추가했다. 기존 노드와 연결은 새 호출을 거쳐 계속 이어진다.

- 기본 방: `GenerateRoomTiles`, `SetDoorEnabled`, `ApplyDoorOpening`, `CloseDoorTile`, `ApplyDoorAnimationFrame`, `OpenStageExitTiles`, `ApplyStageExitAnimationFrame`.
- `BP_Room_Shop`, `BP_Room_Evolution`, `BP_Room_Shrine`: 각 `SetDoorEnabled`에서 시설방의 막힌 입구 벽 패치가 끝난 뒤 갱신한다.

`import_facility_room_panels.py`도 시설방의 입구 함수를 다시 만들 때 `UpdateRoomOcclusion`이 존재하면 갱신 호출을 남긴다. 새 종류의 타일셋을 추가하면 가림 타일셋과 `RemapTile` 대응도 추가해야 한다.

## 제작 파일

원본과 파생 이미지·명세는 Git 제외 경로 `ArtSource/Production/20261105/MapOcclusion`에 있다. Sources에 현재 타일셋의 내보낸 PNG, Atlases에 가림 전용 PNG, manifest.json에 대응 관계와 규격을 보관했다. ArtSource는 별도 전달한다.

`Scripts/MapDelivery/build_room_occlusion_textures.py`가 벽 가림 이미지를 만든다. 최초 조사 파일이 있으면 `Saved/MapOcclusion_20261105/sources.json`을 읽고, 없으면 ArtSource의 기존 manifest와 Sources를 사용한다. 시설방 벽 마스크에는 `FacilityRooms_ReviewFix_v2/Layout/manifest.json`의 충돌 사각형을 외벽 영역과 교차시켜 사용한다. 충돌 자료를 읽을 뿐 원본 충돌은 바꾸지 않는다.

`apply_room_occlusion.py`는 `AR_OCCLUSION_STAGE`를 `assets`, `exterior`, `refresh`, `hosts` 순서로 바꾸어 실행한다. **단계마다 새 Unreal 프로세스**를 사용한다. 현재 그래프 편집 플러그인은 한 프로세스에서 새 함수 여러 개를 연속 구성할 때 충돌하는 경우가 있어 단계를 분리했다. 기존 생성물을 다시 만드는 작업이므로 일반 플레이나 에디터 실행 때 이 스크립트를 실행할 필요는 없다.

## 검증

- 새 프로세스에서 저장한 에셋을 다시 읽었다. 컴파일 상태, 타일 크기·텍스처, 가림층 무충돌, 원래 주 타일맵 유지, 수정 함수의 기존 노드·연결 보존 검사 8,428개 통과.
- 실제 던전 PIE에서 일반방 네 방향의 원형·직선, 큰 보스방, 시설방 세 종류와 호수 내부 표시를 비교했다. 생성/높이/충돌/F/화면 열기·닫기 등 87개 검사 통과.
- 표시 없음 / 가림 해제 / 가림 적용의 실제 화면 13쌍을 픽셀 비교했다. 외곽 공격 표시 잔여 0, 검사한 실내 바닥 표시 유지, 검사한 고정 벽의 표시 제거를 확인했다. 고정 HUD의 체력 글자 애니메이션 영역은 월드 표시 비교에서 제외했다.
- 원본 Content·Source·Config 6,521개 해시 비교: 방 BP 네 개만 변경, 삭제 0. 새 에셋은 Rendering의 25개다. ArtSource 추적 파일 0, Git 제외 유지.

- 시설방 전체 문 조합·플레이어와 장착 무기의 앞뒤 표시·시설물 충돌·F 상호작용 회귀 검사 3,364개도 통과했다. 최종 비교와 회귀 PIE는 모두 정상 종료했다. 엔진 초기화 이전의 `LogAutomationTest: Condition failed` 15줄은 수정 전 `FacilityReviewDelivery.log`에도 존재하며, 최종 두 실행에서 추가 게임 실행 오류는 발견하지 않았다.

패키징·Shipping 빌드는 실행하지 않았다.

검증 기록은 `Saved/MapOcclusion_20261105`의 `saved_verify.json`, `pixel_verify.json`, `pie_verify.json`, `facility_regression.json`, `preservation.json`, `final_verify.json`과 실제 비교 PNG에 있다. 최종 실행은 `OcclusionSixth`, `OcclusionSavedVerify2`, `OcclusionFacilityRegression`이다. 검증 스크립트는 `verify_room_occlusion.py`, `verify_room_occlusion_pixels.py`, `test_room_occlusion_pie.py`다.
