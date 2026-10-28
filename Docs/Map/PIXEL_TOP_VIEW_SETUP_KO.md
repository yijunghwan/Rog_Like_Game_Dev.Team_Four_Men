# 2D 도트 탑뷰 렌더 설정

> 2026-10-23 후속: 아래 픽셀 배율 미확정 표기는 당시 기록이다. 현재 맵은 [타일 한 칸1m×1m·32px/m](MAP_TILE100_KO.md)로 보정했다. 이 문서의 공통 렌더 설정을 이번 배율 작업에서 변경한 것은 아니다.

2026-10-14 · `feature/map-integration` · 버전0.3.1 유지. 이번 설정 변경은 로컬 작업이며 커밋·푸시하지 않았다.

## 적용 범위

`Config/DefaultEngine.ini`의 프로젝트 공통 렌더 설정이다. 기존 `Test_Level`과 `LevelTestXY`뿐 아니라 같은 프로젝트의 다른 맵에도 적용된다. Light Actor나 캐릭터·맵을 삭제/재저장하지 않았다. **에디터를 다시 열어 적용한다.**

- 엔진 생성 그림자: `r.ShadowQuality=0`, 접촉 그림자0, 캡슐 그림자0.
- 접촉부 음영: 기본 Ambient Occlusion 끄기, SSAO 레벨0, Distance Field AO0.
- 밝기 안정화: 자동 노출 끄기, Eye Adaptation 품질0. 조명 자체나 기존 무기 머티리얼의 노출 역보정 그래프를 제거한 것은 아니다.
- 기존 AA0, 시간 업샘플링 끄기, 모션 블러0, 심도0, Bloom 끄기, 화면 해상도100%, 동적 해상도0은 유지한다.
- 원본 도트에 그려진 명암·테두리, 기존 3D 표면의 텍스처와 조명에 따른 색은 남는다. 원본 PNG에서 어두운 픽셀을 지운 작업이 아니다.

`Config/DefaultEditor.ini`에는 Paper2D의 Pixels2D 텍스처 그룹, EditorIcon 압축 및 Unlit 기본 Sprite 머티리얼을 명시했다. 새 PNG를 가져온 뒤 **Apply Paper2D Texture Settings**를 적용하는 제작 흐름을 사용한다. 일반 PNG 임포트가 자동으로 모든 그림을 도트로 변환한다는 뜻은 아니다. Nearest와 밉맵 없는 설정은 [공식 Paper2D 가이드](https://dev.epicgames.com/documentation/en-us/unreal-engine/how-to-import-and-use-paper-2d-sprites-in-unreal-engine)를 참고한다.

## 기존 텍스처 보정

도트 관련 Texture694개를 읽었고 필터가 명시되지 않은 다음3개를 백업 후 `Nearest` / `No Mipmaps`로 맞췄다. TextureGroup·원본 PNG·Sprite PPU·컴포넌트 크기는 유지했다.

- `/Game/PixelArt/Tiles/dungeon_tileset_32px`
- `/Game/PixelArt/Tiles/Doors/dungeon_door_closedref_wallblend_v20_split_open_8frames_all_directions_32px`
- `/Game/Game/Art/Items/Relics/Active/test1_R_A/이계의반자동심판자_총알_스텍_아이콘`

## 확인 결과와 한계

새 프로세스에서 렌더 CVar15개가 정책과 일치함을 확인했다. 두 테스트 맵을 저장 없이 로드하고 실제 PIE의 GPU SceneCapture로 촬영했다. 그림자가 사라진 화면과 `ShadowQuality=0` / `EyeAdaptationQuality=0`을 확인했다. 캡처는 HUD가 없는 월드 장면이며 새 캐릭터 완성·UI·무기 전체 효과·정수배 화면 확대 검사가 아니다.

증거와 백업은 로컬 `Saved/PixelTopView_20261014`의 `settings.json`, `texture_patch.json`, `Render/report.json`, 캡처 PNG, `Backup`에 있다. Saved와 ArtSource는 Git 공유 대상이 아니다. 시작 단계의 기존 Condition failed15건 및 무기 Blueprint 로딩의 기존 delegate warning은 별도 기록하며 전체 프로젝트 무오류로 표현하지 않는다.

**픽셀 월드 배율은 아직 미확정이고 변경하지 않았다.** 맵·유물1cm/px와 무기 기본3.125cm/px 차이는 그대로다. 화면의 완전한 픽셀 정렬은 배율·기준 해상도·카메라 확대·회전 정책을 확정한 뒤 별도 작업한다.

## 다음 개발 체크 항목

사용자 계획인 캐릭터 아트·인벤토리/HUD·무기 사운드·상점·확률 스폰 외에도 다음 연결을 확인한다. 이미 있는 공통 기능은 재구현하지 않고 콘텐츠·화면에 연결한다.

- 게임 진행 루프: 방 전투 시작/종료, 보스 클리어, 보상, 다음 층, 사망·재시작과 초기화.
- 아이템 이용 흐름: 획득·장착·교체·버리기, 슬롯 가득 참, 툴팁·비교 표시, 상점 비용과 구매 실패 표시.
- 화면 정책: 기준 해상도, 확대/화면비 대응, 카메라 범위, 앞뒤 레이어와 벽 가림.
- 조작/설정: 일시정지, 음량, 필요한 키 변경, UI가 열렸을 때 게임 입력 차단.
- 통합 검사: 실제 맵에서 이동·전투·상점·드롭·사망, 성능, 새 PC 및 패키지 실행. 저장/이어하기는 요구될 때 별도 범위로 정한다.

적 자체 구현은 적 담당자 범위다. 맵 스포너와 적 사망 알림·보스 판정·방 클리어 계약은 담당자끼리 맞춘다. 적 수·등장 확률·보상 확률은 이 문서에서 임의로 정하지 않는다.
