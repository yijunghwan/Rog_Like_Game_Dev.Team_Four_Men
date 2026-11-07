# 현재 맵 제작 위치 — 기존 Game/Maps

현재 제작 루트는 **`Content/Game/Maps`**, 언리얼 패키지 경로는 **`/Game/Game/Maps`**다. 프로젝트의 Content 자체가 언리얼의 `/Game`이므로, 그 아래 Game 폴더까지 포함하면 `/Game/Game/Maps`가 된다.

## 2026-10-28 기존 맵과 분리

원본 `/Game/Map/BP_RoomManager`와 `/Game/Map/BP_RoomBase_XY`를 0.4.0 당시 상태로 복구했다. 기존 `/Game/LevelTestXY`는 기존 룸 매니저와 방 BP를 사용한다. 새 `/Game/Game/Maps/Main/LevelTestXY`는 `Game/Maps/System`·`Game/Maps/Rooms`의 복사본과 새 층/방 DA를 사용한다. 플레이어·공통 시스템 등 두 맵이 사용하는 공용 콘텐츠는 그대로 공유한다.

원본 맵에서 기존 방식의 15개 방 생성, 바닥 이동·문 이동 12검사를 통과했다. 새 맵도 진행 68·이동 9·임시 무기 획득 13검사를 다시 통과했다. 복구 전 348개 파일 백업은 `_Backups/MapIsolation_20261028_63b1e0ff`에 있다. 아래의 이전 작업 기록에서 원본 폴더를 보존했다는 검사는 당시 복구 이전의 상태에 대한 기록이다.

## 실행과 파일 위치

2026-11-04 NPC 배치는 방별로 분리했다. 상점·진화소·성소 방 DA의 내부 배치 BP는 각각 `BP_Layout_Shop`, `BP_Layout_Evolution`, `BP_Layout_Shrine`이다. 기존 시설 NPC와 서비스 기능은 유지하고 방 템플릿의 자동 부착만 제거했다. 실제 위치와 상태 보존은 방 제작 도구의 NPC 객체 배치에서 편집한다. 자세한 설정은 [NPC 제작 안내](../../Guides/맵환경/NPC_SERVICE_GUIDE_KO.md)를 따른다. 이번 배치 분리는 방 타일 외형·크기·문 위치를 바꾸지 않는다.

콘텐츠 브라우저에서 **콘텐츠 → Game → Maps → Main → LevelTestXY**를 열고 플레이한다.

```text
Content/Game/Maps/
├─ Authoring/                     방 시각 제작 레벨·예제 DA/BP·타일맵
├─ Main/LevelTestXY.umap              새 실행 레벨
├─ Rooms/BP_RoomBase_XY              실제 방 호스트
├─ Rooms/BP_RoomBase                 방 기본 BP
├─ Rooms/NewPaperTileMap             방 타일맵
├─ Rooms/Door/                      방향별 문 BP
├─ System/BP_RoomManager             맵 진행 관리자
├─ System/BP_MapGameMode             새 맵 게임모드
├─ System/BP_Travel_*                중간 점검방·다음 계층 이동 NPC
├─ System/E_Direction, E_RoomType    방향·방 유형 열거형
├─ Data/Floors/                     층 DA
├─ Data/Rooms/                      방 DA
├─ Layouts/                        실제 소환점·환경·NPC 배치 BP
└─ Facilities/                     시설 BP·그림·UI
```

방 제작 시 `Authoring/L_RoomAuthoring`의 방 제작 도구에서 방 DA를 지정해 방과 배치를 미리 볼 수 있다. 타일맵 사본을 DA에 연결하면 같은 크기와 레이어의 타일을 실제 생성에도 적용한다. 문 주변 중앙 세 칸은 지도 연결에 따라 기존 방에서 정한다. 템플릿에 새 장식을 추가하거나 배치 BP의 소환점·상시 객체를 놓은 뒤 각 저장 버튼을 사용한다. 저장은 Authoring 내부의 별도 BP·DA로 제한한다. 상세 사용법은 [방 시각 제작 가이드](../../Guides/맵환경/방을보면서_배치하는방법.html)를 참고한다. 예제 DA는 기존 층에 자동 등록되지 않는다.

현재 임시 시작 무기는 `Data/Rooms/DA_Room_Start_01`의 내부 배치 BP인 `Layouts/BP_Layout_Start`에 놓는다. `StartWeaponReward` 배치의 생성할 객체는 원래 무기 폴더의 `BP_Excalibur_Pickup`이고, 위치는 (150,0,40)이다. 항상1개 생성되며 다가가서 F로 획득한다. 재입장하면 다시 생성되는 임시 테스트 배치다. 배치를 제거하거나 시작방의 내부 배치 BP를 Common으로 돌리면 해제된다.

사용자 확정 방향상 **최초 진입 자동 보상 옵션은 추가 계획이 아니다.** 시작방 등에 미리 둘 보상은 환경객체처럼 보상 기능을 가진 BP를 내부 배치 BP에 놓는다. 해당 객체가 상호작용·지급 조건·실제 보상을 처리하고, 맵은 위치 배치와 방 귀속·수명을 관리한다. 소비 상태가 필요하면 기존 상태 보존 계약을 연결한다. 이 콘텐츠 제작 방식 때문에 맵 시스템의 미구현 필수 기능이 남는 것으로 취급하지 않는다.

## 경로 정정과 보존

사용자가 말한 위치는 이미 있던 Game/Maps 폴더다. 앞서 잘못 만든 최상위 `Content/MAPS`는 사용하지 않는다. 그곳에 만든125개 에셋은 기존 구조로 옮기고, 동명16개 DA/배치/이동 BP는 기존 Game/Maps 자산을 재사용한다. DA11개의 설정은 이동 전 참조 경로를 제외하고 동일한지 대조했다. 방 클래스·배치 참조는 새 위치로 연결한다.

Unreal 에셋 이동·참조 갱신·중복 통합·리다이렉터 정리 API를 사용한다. 실행 레벨은 Main으로 다른 이름 저장한 뒤 이번 작업에서 만든 잘못된 위치의 사본만 정리한다. `Content/Map`, 원래 `Content/LevelTestXY.umap` 및 그 외부 액터/객체 파일은 보존한다. 기존16개 자산의 소환·전투 설정을 새 예제로 덮어쓰지 않는다.

경로 정정 전196파일 백업은 프로젝트 바깥 `_Backups/MapRootCorrection_20261027_f5c54c49`에 있고 SHA256을 확인했다. 처음 이동 문제를 수정하기 전 백업309파일도 별도로 보존한다. ArtSource는 백업·Git 대상에 넣지 않았다.

## 이동 수정과 확인

앞서 재현한 문제는 고정 Z 평면에서 캐릭터가 Falling에 남아 공중 제어로만 이동하는 현상이었다. 맵 진입 시 실제 바닥과 캡슐 높이에 맞춰 위치·평면을 함께 보정하고 맵 소유 이동 잠금 해제 뒤 착지시킨다. 플레이어/Foundation·입력·스탯은 수정하지 않는다.

새 방 BP의 TileMap 상대 회전 -90도와 올바른 타일맵 덮어쓰기도 유지한다. 가이드·제작 도구·PIE 검사·에디터 검사 클래스의 경로를 위 위치에 맞췄다. 경로 정정 후 Editor/Development 게임 빌드, 맵 진행68·계약55·실제 WASD/구르기/방 이동9·AR 자동103을 통과했다. 최종6단계 종료 코드가 모두0이며 `Saved/MapImplementation_20261027/final-process-results.json`에 남겼다.

원래 Map 폴더·LevelTestXY·외부 액터/객체203파일의 SHA256이 초기 백업과 동일하다. 경로를 정정한141에셋에서 예전 `/Game/Map`과 잘못 만든 `/Game/MAPS` 의존성이 모두0이고, 잘못 만든 최상위 폴더의 에셋·리다이렉터·빈 디렉터리도 정리했다. 기존 이동 NPC의 Idle/PromptFrames도 그림·순서를 유지한 채 현재 Facilities 위치로만 참조를 연결했다.

최종 렌더 검사에서도 바닥·문·플레이어 표시, TileMap 회전 -90도 유지 및 실제 입력 이동9검사를 확인했다. HTML23/로컬 링크·자료2236과 검색·목차·전체 펼치기·인쇄 조작도 통과했다.

에셋 이동·보존·잔여 참조 검사 증거는 `Saved/MapMovement_20261027/root_correction.json`, 화면·이동 증거는 같은 폴더의 `maps-gpu.json`과 `maps_world.png`에 남긴다. 패키징 전수 검사는 별도다.
