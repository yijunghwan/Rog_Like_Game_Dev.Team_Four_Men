# 석조 기둥방 · 2026-11-26 갱신

## 2026-11-26 · 2×2 기둥, 적 표시, 투사체 차단

- **크기:** 바닥 점유를 3×3m에서 2×2m로 줄였다. 보이는 높이는 6칸(192px) 그대로다. 그림은 승인된 `SquarePillar_TileFirst_v6` 타일로 몸통 3행을 조립했다(`tile_plan(2,2,3)`, 화면 2×6칸, 캔버스 4×8칸). 런타임 아틀라스는 v2와 픽셀이 같아 텍스처를 다시 임포트하지 않았다. 배치 자료는 `ArtSource/Production/20261113/SquarePillar_Runtime_v3`, 템플릿은 `TM_SquarePillar_2x2`다. 이전 `TM_SquarePillar_3x3`는 쓰지 않는다.
- **배치:** 각 기둥의 바깥 모서리를 유지했다. 화면 기준 기둥 좌상단은 열 4·11·20·27, 행 4·13이다. 벽 쪽 간격은 3m, 기둥 사이는 5m, 중앙 십자 통로는 7m다. 방 크기·문·소환점·보상 위치와 바닥 데이터는 그대로다.
- **기둥 뒤의 적:** `ARMapSquarePillar`가 플레이어와 같은 기준(발 위치가 기둥 뒤 + 화면에서 그림이 겹침)으로 `ARBaseEnemy`를 검사한다. 겹치는 적은 기둥보다 카메라 쪽 층에 그리고, 기둥 뒤에 있으면 몸체 색을 `기둥 뒤 적 색`(기본 1, 0.4, 0.4)으로 바꾼다. 벗어나면 원래 색과 위치로 되돌린다. 여러 기둥이 같은 적을 한 번만 바꾸며, 방 비활성·종료 때도 복원한다. 적 BP·에셋·충돌·AI는 바꾸지 않는다. 맞을 때 번쩍임은 재질 교체 방식이라 색과 겹치지 않는다. 플레이어가 기둥 뒤로 갈 때의 45% 반투명은 그대로다.
- **투사체:** `BP_Layout_Cliff_0`의 기둥 충돌 박스 8개를 `ARWorldObstacle` 종류로 바꾸고 `WorldDynamic`을 막게 했다. 적 투사체 충돌 구(WorldDynamic, WorldStatic·ARWorldObstacle 차단)가 기둥에서 멈춘다. 플레이어·유물·멀린 투사체의 장애물 검사(WorldStatic·WorldDynamic·ARWorldObstacle)도 기둥에 막힌다. 벽을 무시하도록 만든 아서의 거대 초승달은 기둥도 통과한다. 바깥 벽 박스 8개와 마우스 조준(Visibility)은 바꾸지 않았다.
- 생성은 `room_variant_layouts.py`(배치), `prepare_pillar_tiles.py`(v3), `apply_square_pillars.py`(2×2 템플릿·그림 오프셋 -150cm), `create_room_variants.py`(기둥 박스 충돌) 순서로 다시 만들 수 있다. 이번 적용은 배치 BP의 충돌 박스만 다시 만드는 전용 스크립트로 했고, 방 BP와 DA는 다시 저장하지 않았다.
- 실제 `LevelTestXY` 기둥방 PIE 검사 108개를 통과했다. 검증 내용은 다음과 같다. 기둥 8개 위치와 그림 정렬, 네 방향 캡슐 차단과 우회 경로, 7m 통로 이동, 장애물 스윕이 기둥 면에서 멈춤, 고블린 화살이 기둥 앞에서 사라지고 같은 조건의 열린 통로 화살은 통과, 기둥 뒤 적의 붉은 표시와 앞쪽 표시, 벗어날 때 색·위치 복원, 플레이어 반투명 유지. 검증 스크립트·캡처·백업은 `C:/rog_ai/Pillar2x2_v1`에 있다.
- `validate_square_pillars_saved.py`와 `test_square_pillars_pie.py`는 크기를 `room_variant_layouts.py`와 런타임 `layout.json`의 `footprint`에서 읽도록 고쳤다. 저장 검사는 템플릿 이름, 타일 격자, 그림 오프셋, 박스 크기와 함께 투사체 차단 설정(ARWorldObstacle, Pawn·WorldDynamic 차단, Visibility 무시)을 확인한다. PIE 검사는 중심을 기둥 칸들의 평균으로 계산한다. 결과 폴더는 `AR_PILLAR_VALIDATION_OUT`으로 바꿀 수 있고, 기본값은 `Saved/PillarPlacement_20261113`이다. 새 프로세스 저장 검사 722개와 실제 기둥방 PIE 623개를 통과했다.

## 현재 기둥 표시

기둥은 플레이어와 기둥의 발 위치를 카메라 화면 기준으로 비교한다. 플레이어가 뒤에 있고 스프라이트가 겹치는 기둥의 불투명도는 45%다. 화면에서 겹침이 사라지거나 플레이어가 앞으로 나오면 원래 색으로 돌아온다. 기둥 타일맵의 렌더 깊이만 바꾸며 기존 3×3m 받침 충돌을 사용한다.

`BP_SquarePillar`의 부모 `ARMapSquarePillar`에서 이 동작을 처리한다. 기존 기둥 BP만 갱신할 때는 `apply_square_pillars.py -PillarSortOnly`를 사용한다.

## 2026-11-17 · 기둥방 전용 발 보정 제거 기록

사용자의 '일단 기둥방 보정은 삭제해줘' 지시에 따라 충돌 박스의 월드X +75cm 보정과 기둥방 전용 캐릭터/무기 재질·순서 관리자를 제거했다. `BP_Layout_Cliff_0`와 `BP_SquarePillar`는 검증된 보정 전 상태로 복원했다. 기둥8개·3×3m 바닥 충돌·이미지·타일·33×19m 방·문은 그대로다. 기둥 자체의 기존 앞뒤 가림 처리는 복원했으며 캐릭터를 수정하지 않는다.

`BP_PillarDepthManager`와 해당 생성 배치, `apply_pillar_feet.py` 및 이전 보정 전용 검사는 제거했다. `create_room_variants.py`의 충돌 오프셋과 `apply_square_pillars.py`의 관리자 자동 연결도 제거하여 방을 다시 생성해도 붙지 않는다. 현재 생성·저장 검사는 원래 기둥 중심을 기준으로 한다. 공통 발 기준 충돌 수정은 아직 적용하지 않았다.

실제 저장된 `LevelTestXY`의 제거 회귀92항목과 새 프로세스 저장 검사705항목을 통과했다. 기둥8개 네 방향 차단·보정 없는 중심 정렬·전용 관리자 미생성·캐릭터 원래 재질/순서 유지·퇴장/재입장을 확인했다. `test_pillar_correction_removed_pie.py`와 `validate_square_pillars_saved.py`가 현재 검사다. 결과/백업/7123파일 해시 대조는 `Saved/PillarCorrectionRemoval_20261117`에 있다. 기존 Content 수정은 위 BP2개, 삭제는 전용 관리자1개뿐이며 나머지 이미지·캐릭터·공통 Source/Config·다른 방·문·VERSION은 보존했다. 패키징·커밋·푸시는 하지 않았다.

## 아래 내용은 보정 제거 전의 실험 기록

아래의 전용 발 정렬·관리자·복원 캐시 및 `apply_pillar_feet.py` 실행 안내는 당시 기록이다. 현재 구현에는 적용하지 않으며 재실행하지 않는다.

최신 발 충돌·표시 수정은 새 프로세스 저장 검사721개, 기존 기둥방 회귀621개, 최종 실제 `LevelTestXY` 추가 검사97개를 통과했다. 기둥8개 네 방향·고블린 네 방향 차단, 실제 W 이동의 발 접점10.4cm, 적 내비 우회, 앞뒤 캐릭터의 동시 가림·무기 표시·지면 경고 가림, 적 파괴 참조 제거, 비활성·퇴장·재입장 복원, 확정 회피의 출입과 종료 후 원래 재질 복원을 확인했다. 검수용 고블린의 기존 SpriteColor는 검정이며 해당 색이나 적 에셋은 수정하지 않았다.

검사 결과와 화면은 `Saved/PillarFeet_20261117`에, 기존 회귀 결과는 `Saved/PillarPlacement_20261113/FeetRegression-execution.json`에 보존한다. 시작 시점6994파일 해시 대조에서 기존 Content는 BP2개 수정·BP1개 추가 외에 변화가 없었다. 공통 Source/Config·캐릭터/무기·다른 방·VERSION 보존, ArtSource Git 추적0개·제외 유지도 확인했다. 최종 BP3개의 주석 GUID를 재로드·재저장하여 해당 에셋의 GUID 경고가 없음을 확인했다. 경로 검사 API의 NavigationSystem CDO ensure는 이전 검사 로그에도 존재하며 이번 BP 런타임 접근 오류는 없었다. 패키징·커밋·푸시는 수행하지 않았다.

## 방 구조와 그림

33×19m 방에 바닥 점유3×3m 기둥8개를 가로4개·세로2줄로 배치했다. 방 치수·네 방향 중앙문·15개 방 배정과 시드는 기존 설정을 유지한다.

화면 기준 기둥 바닥의 좌상단은 (4,4), (11,4), (19,4), (26,4), (4,12), (11,12), (19,12), (26,12)칸이다. 중앙 가로·세로 통로는5m, 기둥과 외벽 사이는3m, 나머지 기둥 사이 간격은4m다. 화면 오른쪽은 월드+Y, 아래는-X다. 기존 소환점 두 곳이 새 기둥과 겹쳐 네 소환점을 통로의 안전한 바닥 위치로 정렬했다.

## 그림과 실제 점유

승인한 외형을 유지한 `SquarePillar_TileFirst_v6`의32×32px 원본 타일을 조합했다. 윗면의 L 모양 흠집과 구분선은 없다. 완성 그림을 잘라 만들거나 늘리지 않는다. 3×3m 받침에 몸통 반복2행을 사용해 위쪽 벽과 그림이 겹치지 않게 조립했다. 원본1m당32px, Unreal PPU0.32, 최근접 필터·밉맵 없음 기준이다.

양옆 받침의 맨 위 끝이 윗판 아래에 닿는 부분은 원본6px 간격을 두도록 수정했다. 몸통과 윗판은 그대로이며 변경은 받침 양끝126픽셀뿐이다. 기존 타일 번호를 유지하여 런타임 텍스처 한 개만 재임포트했다. 배치·충돌·BP를 다시 저장하지 않았다. 원본v5/런타임v1과 수정본v6/런타임v2를 구분해 보존한다. 이미지 변경 후 실제 기둥방619항목과 앞뒤 가림 화면을 재확인했다.

이전의 바닥 구멍과 벽 타일 고리는 일반 바닥으로 바꿨다. `BP_Layout_Cliff_0`의3×3m 박스8개가 플레이어와 내비메시를 막는다. 위로 그려진 몸통·윗면은 바닥 충돌 범위에 포함하지 않는다. 방 ID와 기존 후보 경로 `Cliff_0`는 호환성을 위해 유지한다.

`BP_SquarePillar`는 기존 맵 배치 컴포넌트가 생성하는 환경 액터다. 높이200cm의 전용 타일맵으로 표시하며 그림 컴포넌트 자체에는 충돌이 없다. 2026-11-17 수정에서는 기둥 타일맵을 고정 깊이 기준으로 표시하고, 플레이어 한 명의 위치로 기둥 전체의 앞뒤를 전환하던 타이머를 제거했다.

`BP_Layout_Cliff_0`의 충돌 박스8개는 크기3×3m를 유지하면서 월드X +75cm로 옮겼다. 현재 중앙 피벗 캐릭터의 화면상 발 위치에 맞춘 기둥방 전용 보정이다. 화면 아래에서 접근한 플레이어의 발끝과 받침 사이 간격은 실제 캡슐 스윕에서 약10.4cm다. 몸통·무기의 그림은 받침 앞에 겹쳐 보이며 캡슐과 내비메시의 통과 차단은 유지한다. 캐릭터 공용 캡슐·전투 판정은 바꾸지 않는다.

같은 배치 BP가 `BP_PillarDepthManager`를 하나 생성한다. 이 액터는 방 활성 중 PostUpdateWork에서 캐릭터·현행 무기를 각자의 발 위치로 정렬한다. 서로 반대편에 있는 플레이어와 적도 독립적으로 가려진다. 현재 일반 MaskedUnlitSprite 재질만 방 안에서 TranslucentUnlitSprite로 전환하고 원래 재질과 로컬 표시 순서를 보관한다. 적 파괴 시 유효하지 않은 컴포넌트 참조를 제거하며, 비활성·퇴장·레벨 종료 시 복원하고 참조를 비운다. 지면 공격 표시는 기둥 아래에 둔다.

발 정렬은 현재 중앙 피벗 PaperFlipbook 본체의 경계와 기존 무기 Visual의 Player 참조를 사용한다. 새 비중앙 피벗 캐릭터·별도 무기 클래스·전용 Masked 재질을 추가하면 이 계약도 검토해야 한다. 캐릭터·무기 에셋과 공통 Source/Config는 수정하지 않았다.

확정 회피의 반투명 표시가 방 이동과 겹치는 경우도 구분한다. 이 방이 Masked를 잠시 바꾼 본체에 한해, 기존 `ARPlayerStatusVisualComponent`의 반투명 표시가 진행 중이면 즉시 불투명 재질을 덮지 않는다. 엔진의 `SetObjectPropertyByName`으로 그 표시 컴포넌트의 `SavedMaterial` 복원 캐시만 원래 Masked 재질로 정정하여 회피 종료 시 원상 복구되게 한다. 공통 클래스 파일은 변경하지 않으며, 해당 캐시 이름·회피 표시 구현이 바뀌면 이 호환 처리와 출입 테스트도 함께 갱신해야 한다. 회피 중 입장한 뒤 방 안에서 회피가 끝나는 경우에는 Masked 복원을 감지하여 발 정렬용 표시를 다시 적용한다.

## 저장 에셋

- `/Game/Game/Maps/Variants/BP_Room_Cliff_0`: 새 일반 바닥 데이터.
- `/Game/Game/Maps/Variants/BP_Layout_Cliff_0`: 기둥 배치8개, 발밑 충돌·내비 차단, 소환점.
- `/Game/Game/Maps/Authoring/Tilemaps/TM_Variant_Cliff_0`: 갱신된 편집용 바닥 타일맵.
- `/Game/Game/Maps/Variants/Art/Pillars/`: 기둥 텍스처·전용 타일셋·조립 타일맵·환경 BP.
- `/Game/Game/Maps/Variants/Art/Pillars/BP_PillarDepthManager`: 기둥방에서만 작동하는 발 정렬·퇴장 복원 BP.

## 재제작과 검수

원본 아트는 별도 전달하며 Git에는 추가하지 않는다. `prepare_pillar_tiles.py`는 승인된 개별 원본을 월드XY 방향으로 묶는다. `apply_square_pillars.py`가 전용 아트/BP를 저장한다. `create_room_variants.py -RoomVariantsRooms -PillarsOnly`는 기둥방만 갱신하고, `apply_square_pillars.py -PillarPlacement`가8개 환경 배치를 연결한다. `prepare_room_variants_stage.py -RoomVariantsTilesOnly -CliffArtOnly`로 편집용 바닥을 갱신한다. 실행 전 현재 작업·검증 기록을 읽고 에셋을 백업한다.

발 충돌·표시 BP의 재작성은 `apply_pillar_feet.py -PillarFeetStage=<단계>`를 사용한다. 단계는 declare → register → sort → actors → room → restore → prune → events → pillar → layout → finalize 순서이며 각각 새 Unreal Python 명령 프로세스에서 실행한다. 마지막 finalize는 엔진 PostLoad가 보완한 주석 노드 GUID를 재저장한다. 아트 재임포트 없이 해당 BP3개만 저장한다. `room_variant_layouts.py`의 보정값은 방 생성기·기둥 생성기·검증기가 함께 사용한다.

저장 후 새 Unreal 프로세스의 `validate_square_pillars_saved.py`로703항목을 확인했다. 원본 타일 배치·밀도·8개 배치/충돌·바닥·BP 컴파일·노드 겹침 검사다. 실제 `LevelTestXY` 플레이619항목은8개 모두의 네 방향 캡슐 차단·적 우회·중앙 통로·미니맵·재입장·캐릭터/무기 가림을 확인했다. 적 공격범위를 띄운 가림 전후 화면도 직접 비교했다. 별도 검증층에서 일자·ㄴ자·기둥·가시4종 방문,9개 방향의 충돌·문·미니맵·가시 주기/피해453항목을 통과했다. 검사 JSON과 실제 화면은 `Saved/PillarPlacement_20261113`에 보존한다.

전체 방이 보이는 사진은 검수 중에만 카메라를 넓혀 촬영했다. 저장 카메라는 변경하지 않았다. 에디터 그래프 주석의 기존 생성 도구는 일부 NodeGuid 경고를 남길 수 있으며, 플레이 검증과 패키징 검증은 구분한다. 패키징·커밋·푸시는 이번 작업에 포함하지 않는다.
