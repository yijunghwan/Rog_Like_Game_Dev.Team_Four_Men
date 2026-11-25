# 플레이어 BP 제작·검사

새 객체는 `Content/Game/Objects/Characters/Player/BP_Player_Pixel.uasset`이다. [사용/인터페이스 계약](../../Docs/Content/YJH/Player/PLAYER_PIXEL_BP_KO.md)을 먼저 읽는다.

- `asset_scope_guard.cjs snapshot/check`: 기존 Content/런타임Source/Config/VERSION/uproject 보존 검사. 최초 스냅샷은 덮어쓰지 않는다.
- `create_player_pixel.py`: 최신 v04에서 새 아트/BPI/BP 생성. 완성본 재생성을 금지하며 기존 파일은 제작 마커를 확인한다.
- `blueprint_tools.py`: 편집기 그래프 작성만 담당. 생성 BP에 Python 실행 의존성은 없다.
- `validate_player_pixel.py`: 저장본 재로드·컴파일·UV/프레임·입력/참조 검사, 원본 시트 내보내기. 저장하지 않는다.
- `repair_player_pixel_movement.py`: 새 BP의 이동 평면 원점을 기존 테스트 환경과 동일하게 보정한다. 게임 파일4556개의 전후 해시를 확인하며 새 BP 하나만 저장한다. 이미 생성된 BP 전체를 재생성하지 않는다.
- `integrate_player_actions.py`: 완성된 새 BP/BPI를 백업하고 WASD 기본 방향·구르기 우선순위·무기 프로필/소스/요청 일련번호를 연결한다. 최초 BPI 확장 시 저장 후 종료하고 새 에디터 프로세스에서 다시 실행한다. 기존 아트/입력/이동 평면은 보존한다.
- `connect_excalibur_body.py`: 전체 무기 생성기가 아니라 Attack/Runtime/Visual의 지정된 진입점에만 몸체 메시지를 붙인다. 기존 모든 엑스칼리버 후속 패치를 보존하며, 전체 생성기를 재실행했다면 이 연결을 마지막에 다시 적용한다. 기존 테스트 플레이어는 BPI 미구현 시 원래 방식을 유지한다.
- `test_player_weapon_actions.py`: 실제 PlayerStart/빙의/Enhanced Input 이동·정지·구르기, 네이티브 무기 획득·12공격/스킬 경로, 프로필 교체·지연 Stop·취소·CC·무기 교체·기존 테스트 BP·사망 검사. 콤보/충전/쿨다운은 임시 fixture로 준비하며 저장하지 않는다.
- `validate_player_action_integration.py`: 새 저장본 컴파일과 원래 무기 노드/핀 값, 보호 파일 해시를 대조한다. 에셋을 저장하지 않는다.
- `capture_player_weapon_actions.py`: 실제 네이티브 입력으로 몸체+엑스칼리버 상태를 만든 후 별도 D3D12 SceneCapture로 확인한다. 사용자 맵 전체 화면 조작 검사는 아니다.
- `test_player_pixel_controls.py`: 저장하지 않는 실제 PIE에서 PlayerStart 자동 생성·컨트롤러 빙의·IMC 적용·Enhanced Input 액션 주입을 통한8방향 실제 이동/정지·구르기를 확인한다. 하드웨어 키보드 직접 조작이나 단순 velocity 대입 검사와 구분한다.
- `verify_import_pixels.cjs`: Unreal PNG 내보내기와 ArtSource 원본의 RGBA 비교.
- `test_player_pixel_pie.py`: 저장하지 않는 임시 맵/실행 검사. 기존 테스트 맵은 열어서 덮어쓰지 않는다.
- `capture_player_pixel.py`: 별도 GPU SceneCapture 확인. 실게임 전체 화면 캡처/조작 검증과 구분한다.
- `probe_player_authoring.py`: 초기 제작 API 탐색 기록. 임시 객체만 만들고 저장하지 않았다. 현재 제작에는 정식 생성 스크립트를 사용한다.

에디터의 PythonScript commandlet으로 생성/재로드 검사를 실행하고, 실행검사·GPU캡처는 `-ExecutePythonScript`로 실행한다. 프로젝트의 AGENTS 실행 전 기록 확인 규칙을 따른다. 기존 테스트 플레이어/맵/게임모드·공통 런타임 코드·피해/비용·아트 원형은 보존한다. 엑스칼리버 연결 작업은 위 전용 스크립트만 사용한다. ArtSource와 Saved 결과를 Git에 추가하지 않는다. 이번 작업은 기본 Pawn 교체나 푸시를 수행하지 않는다.
