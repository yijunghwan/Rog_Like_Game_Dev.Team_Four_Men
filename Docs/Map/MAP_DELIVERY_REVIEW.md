# 맵 전달 검토 결과

기준일: 2026-10-10. 사용자 승인 범위는 맵에 필요한 파일과 두 인수인계 문서의 별도 브랜치 업로드이다. PR·병합·태그·릴리스 선언은 범위에 없다.

## 선별 범위

- 원본: RogueLike / UE 5.8.2.
- 팀 기준: origin/update, bdf153eeb6353dd5a77412f846b29a866d39c9f8.
- 기능 에셋 21개와 필요한 Content PNG 3개: 4,061,058 bytes.
- 선택적 테스트 레벨·외부 Actor/Object·HLOD 설정 81개: 5,153,404 bytes.
- 전체 게임 파일: 105개, 9,214,462 bytes. 문서와 검증 스크립트는 별도.
- 엔진/Paper2D 에셋은 복제하지 않는다. 제작 프로젝트의 C++ Source/모듈은 불필요하며 전달하지 않는다.
- 팀의 기존 Source·Config·uproject·캐릭터·에셋은 변경하지 않는다. VERSION은 0.2.1 유지.
- 원래 /Game/Map 및 /Game/PixelArt 참조 경로를 보존한다.

## 수행한 검증

1. Unreal AssetRegistry의 hard/soft package 의존성을 재귀 조회하여 파일 목록 생성.
2. 원본 프로젝트에서 필요한 Blueprint 11개를 저장 없이 로드·컴파일: 모두 BS_UP_TO_DATE.
3. 선별 파일만 복사한 독립 Blueprint 프로젝트에서 같은 11개 로드·컴파일: 모두 BS_UP_TO_DATE, 명령 실행 성공.
4. 독립 프로젝트에서 LevelTestXY 맵 로드 및 WorldPartitionBlueprintLibrary.LoadActors로 외부 Actor 명시 로드: RoomManager 존재 확인.
5. 전달 파일 105개에 대해 크기와 SHA256 원본 일치 확인: 오류 0.
6. 두 HTML/MD 문서는 원본 내용을 유지하여 함께 전달. HTML은 이미지 내장·상대 MD 링크 구조.

최초 테스트 맵 검사는 외부 Actor 로드 전 목록에 RoomManager가 없어 실패했다. World Partition 공식 LoadActors를 호출하도록 검사만 수정한 후 통과했다. 원본 맵이나 에셋은 수정·재저장하지 않았다.

맵 검사 종료 시 CrowdManager의 RecastNavMesh 인스턴스 조회 경고가 있었다. 이 화면 없는 검사는 실제 AI 이동이나 Navigation 런타임 준비를 검증하지 않는다. 실제 팀 플레이어·적·StageController로 PIE 및 사람의 입력·화면 검증이 필요하다.

## 남은 참조와 검증

방향별 문 BP에는 OLD_BP_Door_Up/Down/Left/Right의 soft package 참조 4개가 남아 있다. 실제 파일은 없고 hard dependency는 아니며 원본/독립 프로젝트 Blueprint 컴파일은 통과했다. 해당 내용을 ASSET_MANIFEST.json에 기록하고 에셋을 임의 수정하지 않았다.

최신 일반 문/3타일 출구 애니메이션은 사용자 첨부 노드로 연결 검토 완료 상태다. 실플레이 최종 결과, 실제 적의 강제 삭제/추가 소환, 전환 실패·최종 스테이지, 팀 캐릭터 연결은 미검증이다. 자동 스폰·실제 스테이지 진행을 구현 완료로 주장하지 않는다.

## 재검사

Python으로 Scripts/MapDelivery/verify_map_assets.py를 실행하면 105개 파일을 검사한다. 첫 기능 커밋만 적용했으면 --runtime-only를 사용한다.

UnrealEditor-Cmd에서 팀 프로젝트를 지정하고 -run=pythonscript -script=Scripts/MapDelivery/validate_map_blueprints.py로 Blueprint 로드·컴파일 검사를 실행할 수 있다. 에셋 저장은 하지 않고 결과는 Saved/MapDelivery에 기록한다.

배포용 새 릴리스 버전 및 main/update 반영은 담당자의 통합·검토 후 확정한다.

## Git 업로드 결과

- 별도 브랜치: map/map-system-handoff-2026-10-10.
- 기능·문서 커밋: f6cc691. 선택적 테스트 레벨 커밋: 7d988b0.
- LFS 105개 원본 객체, 약 9.2MB 전송 완료.
- 새 커밋 범위의 git lfs fsck --objects 통과.
- 부분 복제 저장소의 일반 --pointers 검사는 기존 기준본 blob 미수신으로 실패했다. 대신 변경 파일 105개 각각의 커밋 blob을 읽어 canonical LFS 포인터, SHA256, 원본 크기를 직접 검사해 모두 통과했다.
- main=c1aacc7dd1536da310279c0d510937ae4e6c6558, update=bdf153eeb6353dd5a77412f846b29a866d39c9f8을 업로드 전후 확인했다. 이번 작업에서 두 브랜치 변경 없음.
- PR 생성·병합·태그 생성 없음. 두 콘텐츠 커밋 다음의 검증 기록 커밋은 문서만 변경한다.
