# MAPS 작업 폴더와 바닥 이동 수정

> **경로 정정:** 사용자가 원한 위치는 기존 `Content/Game/Maps`다. 아래는 최상위 MAPS를 잘못 만들었던 이전 단계 기록이다. 현재 실행·제작 경로는 [Game/Maps 구성](GAME_MAPS_LAYOUT_KO.md)을 따른다.

2026-10-27 바닥 이동 수정과 당시 임시 경로의 검사 기록.

## 실행과 제작 위치

언리얼 콘텐츠 브라우저에서 **콘텐츠 → MAPS → LevelTestXY**를 열고 플레이한다. 패키지 경로는 `/Game/MAPS/LevelTestXY`다.

```text
Content/MAPS/                         /Game/MAPS
├─ LevelTestXY.umap                  새 독립 실행 레벨
├─ BP_RoomManager                   새 맵의 진행 관리자
├─ BP_RoomBase / BP_RoomBase_XY      방 기본 구조
├─ Data/Floors                      층 DA
├─ Data/Rooms                       방 DA
├─ Layouts                          소환점·환경·NPC 배치 BP
├─ Door                             문·방향/유형 등 기존 맵 구성
├─ Facilities                       시설 BP·그림·UI
└─ System                           이동 NPC, BP_MapGameMode
```

140개 맵 관련 패키지를 원본 보존 방식으로 복제하고 내부 참조를 새 경로에 연결했다. 새 실행 레벨은 별도로 만들었다. 맵 전용 패키지에서 `/Game/Map` 또는 `/Game/Game/Maps`를 참조하는 의존성은 0개다. 공유 플레이어·적·공통 시스템은 기존 프로젝트 자산을 사용한다.

기존 `Content/Map`, `Content/Game/Maps`, 원본 `Content/LevelTestXY.umap`과 외부 액터/객체 파일은 보존한다. 새 레벨은 비파티션 레벨로 만들고 진행 관리자·PlayerStart·동적 NavMesh 영역·맵 전용 게임모드를 연결했다. 기존 레벨과 같은 이동식 DirectionalLight(강도2)·SkyLight(강도1)도 새 레벨에 구성했다. 프로젝트 기본 맵/입력/게임모드 전역 설정은 바꾸지 않았다.

## 이동 원인과 수정

기존 맵을 실제 WASD 입력으로 검사했을 때 입력/이동 잠금은 정상이지만 CharacterMovement가 **Falling**에 머물렀다. Z 평면이 고정된 상태에서 착지하지 못해 중력 속도가 누적되고 공중 제어로만 느리게 이동했다. 이전 방 전환/소환 검사는 이 실제 입력 이동을 확인하지 못했다.

맵 진행 컴포넌트의 방 진입 처리에서 실제 바닥 충돌과 걷기 가능 여부를 확인하고 캡슐 높이+바닥 여유 높이에 맞춰 위치와 평면을 함께 맞춘다. 맵 소유 이동 잠금을 반환한 뒤 다른 이동 잠금이 없으면 Walking 상태로 착지시킨다. 준비 실패 때는 기존 위치·평면·속도 복원 경로를 유지한다.

플레이어 스탯·공속·애니메이션·구르기 설정·Foundation 코드는 변경하지 않았다. 기존 레벨도 같은 맵 컴포넌트를 사용하는 경우 수정된 진입 계산을 사용하므로 실행 시 이동이 개선된다. 원본 에셋 파일을 덮어쓴 것은 아니다.

실제 렌더 검사에서는 복제된 방 BP의 상속 TileMap 설정이 부모 기본값으로 돌아가 바닥 그림이 수직으로 서는 문제도 발견했다. 새 `BP_RoomBase_XY`에만 원본의 상대 변환(roll -90도)과 `/Game/MAPS/NewPaperTileMap` 덮어쓰기를 복구했다. 원본 BP 그래프나 컴포넌트는 수정하지 않았다. 실내 레벨의 SkyLight는 하늘 객체가 필요 없는 정적 캡처로 설정했다.

## 검사

- 원본 진단: 입력/이동 잠금 허용, 높이74 고정, Falling·바닥 미인식 재현. 수정 후 Walking·바닥 거리 약2.15cm·수직 속도0 확인.
- 새 레벨의 실제 입력 검사: 시작방 WASD4방향, 구르기, 다음 방 진입 후 WASD4방향을 검사한다. 적 경직의 간섭을 피하는 이동 전용 검사에서는 전투 플래그만 임시 변경하고 저장하지 않는다.
- 최종 Editor·Development 게임 빌드, 새 레벨의 맵 진행68·외부 계약55·실제 이동9·AR 자동103(생성200시드 포함) 검사를 통과했다. 6단계 종료 코드는 모두0이며 `Saved/MapImplementation_20261027/final-process-results.json`와 각 JSON에 기록한다. 타일·조명 보완 후 실제 렌더링을 켠 이동9검사도 통과했고 바닥·문·플레이어 표시를 이미지로 확인했다.
- 새 경로·사용법을 HTML 가이드와 제작/검사 도구에 반영했다. HTML23/로컬 링크·자료2236 및 검색·목차·전체 펼치기·인쇄 조작 검사를 통과했다.

로컬 증거는 `Saved/MapMovement_20261027/`의 `original.json`, `original-fixed.json`, `maps.json`, `workspace_creation.json`이다. 렌더 검사 실행 시 `maps-gpu.json`와 `maps_world.png`도 남긴다. 최종 패키징과 모든 콘텐츠 조합의 전수 검사는 별도다.

## 원본 보존과 백업

작업 전 백업은 프로젝트 바깥 `_Backups/MapRootsAndMovement_20261027_00cce174`다. 309파일 복사 후 SHA256을 대조했다. ArtSource는 복사하지 않았다.

에셋 제작 뒤 원본 Content 파일을 백업 해시와 대조해 변경 없음을 확인했다. 사용 스크립트 `create_maps_workspace.py`는 같은 작업에서 복제한 패키지를 재사용할 때 덮어쓰지 않는다. 이미 제작 중인 폴더에 임의로 초기 설정을 다시 적용하지 않는다.
