# 성소 v5 품질 유지 · 접합부 보수

2026-11-15. 사용자가 첨부한 `Saved/ShrineTerrainFix_20261115/Shrine_FullRoom.png`를 기준으로 한다. 기존 돌의 색·명암·표면 묘사를 바꾸지 않고 바닥 줄눈과 벽 모서리 접합만 보수한다. 위쪽 나무뿌리와 오른쪽 위 넝쿨은 제거한다. 단순화된 v6 시안과 새 얼룩 재질 시안은 채택하지 않았고 게임에 적용하지 않았다.

## 픽셀과 배치

로컬 원본은 `ArtSource/Production/20261115/Shrine_V5_JoinRepair_v7`이다. `repair_shrine_v5_joins.py`가 v5의 Native 픽셀과 기존 방향/이끼 배치를 불러와 외곽4px 안의 줄눈만 연결한다. 타일 중앙24×24px는 v5와 완전히 같다. 각 타일 최소887/1024픽셀, 평균906.1픽셀을 유지한다. 색 감소·평활 필터·재질 얼룩·단색 바닥으로의 재제작을 하지 않았다. 끊긴 줄눈은 맞은편 접점으로 짧게 연결하고, 보수 과정에서 생긴 작은 루프와 불필요한 우회를 제거한다.

직선벽8종과 문 끝8종은 v5와 픽셀이 동일하다. 문제였던 모서리4종은 새로운 저해상도 그림으로 바꾸지 않고 기존 직선벽의 두 면을 맞물려 구성했다. 따라서 모서리로 이어지는 바위 윗면·옆면도 같은 원본 묘사를 사용한다. 전체 방을 새로 그린 뒤 분할하지 않는다.

바닥 판넬은 기존8×8 좌표 반복 규칙으로 배치한다. 임의로 회전/반전하거나 순서를 섞으면 보수된 줄눈 연결이 달라진다. 기존 방의 자동 배치 함수를 사용하면19×11m·23×13m·31×17m와 문16조합에서 같은 연결 규칙을 쓴다. 적용 크기는23×13m·1m벽·32px/m다.

## 장식 제거와 게임 반영

`AR_SHRINE_ART_ROOT`에 위 폴더를 지정해 기존 `rebuild_shrine_v3.py`로 게임 아틀라스를 준비한다. `AR_FACILITY_SPEC`은 위 폴더의 `Engine/integration.json`이다. 기존 임포터의 `terrain_textures` 단계가 `T_Main/T_Occlusion/T_Doors`만 갱신하고, `wall_props` 단계가 `BP_StagRoomFacility`에서 `Prop_RootsNW`, `Prop_IvyNE`를 숨기고 스프라이트 참조를 비운다. 뿌리 전용 `FacilityFootprint_4` 충돌도 끈다.

중앙 샘·석주·고사리·바위·사슴·대기8프레임·서비스/대사/F/UI·독립 NPC 배치 ID와 기존 충돌4개는 유지한다. BP 노드 연결/배치는 변경하지 않았다. 다른 방/상점·공통 Source/Config·시드·버전도 그대로다.

## 확인 자료

결과는 `Saved/ShrineConnections_20261115`에 보존한다. `repair_report.json`은 타일 안쪽 픽셀 보존·접합부에 새로 추가한 줄눈 끝 검사·기존 벽 면 사용을 기록한다. `scope.json`은 실제 게임 변경 파일과 이전 원본 보존 범위를 기록한다. 저장 검사는 장식2개와 충돌 제거도 확인하며, 실제 플레이 검사에서는 옛 뿌리 위치를 통과할 수 있는지와 기존 F/문 이동/재방문을 확인한다. 수치 검사와 실제 접합 확대 화면 확인은 구분한다.

최종 보수본 재임포트 후 새 프로세스 저장 검사477항목과 실제 LevelTestXY 플레이245항목이 통과했다. 네 모서리·네 방향 문 끝·전체 화면을 확대 확인했다. 장식 제거·옛 뿌리 자리의 실제 이동·중앙4소품/외벽 충돌·F/UI/ESC·문 이동/재방문도 확인했다. 관련 로그에서 Script Error/Runtime Error/Accessed None/Traceback은 발견되지 않았다.

실제 게임 변경은 성소 `T_Main/T_Occlusion/T_Doors`와 `BP_StagRoomFacility`4파일이다. 나머지 게임/Source/Config6,732파일과 기존 아트481파일은 SHA 기준으로 보존했다. 바닥64개 중앙24×24와 직선벽/문 끝16개도 픽셀 비교로 보존을 확인했다. ArtSource Git 제외·추적0이다.

실제 전체 화면은 `Saved/ShrineConnections_20261115/Shrine_FullRoom.png`, 접합 확대는 같은 폴더의 `Shrine_WallCorner_*.png`, `Shrine_DoorFinish_*.png`다. 픽셀 보존/기능 검사 통과와 미술 결과의 판단은 구분한다. 패키징·커밋·푸시는 수행하지 않았다.
