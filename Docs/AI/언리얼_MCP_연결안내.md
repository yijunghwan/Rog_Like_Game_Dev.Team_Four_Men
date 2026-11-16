# 언리얼 MCP 연결 안내

2026-11-14, UE 5.8 공식 `ModelContextProtocol` 기준. 게임 규칙을 바꾸는 기능이 아니라 외부 도구가 실행 중인 에디터를 조회·조작하는 연결이다.

## 현재 구성

- `Action_RogueLike.uproject`: `ModelContextProtocol`, `EditorToolset`, `UMGToolSet`, `SlateInspectorToolset`, `AutomationTestToolset`을 Editor 대상으로 활성화한다.
- 모든 도구를 켜는 `AllToolsets` 대신 위 도구만 사용한다. 사용하지 않는 Game Features 등까지 켜서 프로젝트 설정 변경을 요구하는 일을 피한다.
- 주소: `http://127.0.0.1:8000/mcp`. 로컬 컴퓨터에서 사용한다.
- 자동 시작: 에디터 환경설정 → Model Context Protocol → Auto Start Server. 현재 PC의 설정은 `Saved/Config/WindowsEditor/EditorPerProjectUserSettings.ini`에 있다.
- Codex: 사용자 설정 `~/.codex/config.toml`에 다음 연결을 등록했다. 사용자 설정 전체나 인증 정보를 저장소에 복사하지 않는다.

```toml
[mcp_servers.unreal-editor]
url = "http://127.0.0.1:8000/mcp"
```

프로젝트 플러그인 설정만 팀 공유 대상이다. 에디터 환경설정과 Codex 연결 설정은 각 개발자 PC에서 설정한다. 버전·게임 에셋·C++ 게임플레이 구현은 이 연결 설치로 변경하지 않는다.

## 사용 순서

1. 프로젝트를 언리얼 에디터로 연다.
2. MCP 서버가 자동 시작됐는지 출력 로그의 `LogModelContextProtocol`에서 확인한다. 수동 시작 명령은 `ModelContextProtocol.StartServer`다.
3. MCP 연결을 추가한 뒤 이미 실행 중이던 Codex는 설정 → MCP 서버의 재시작/재연결을 사용하거나 앱을 다시 시작한다.
4. 현재 레벨 경로, 선택 액터, 지정 BP의 그래프 목록 등 읽기 조회부터 확인한다. 설정 파일 등록, 실제 서버 연결, 현재 대화의 직접 호출 가능 여부는 별도로 확인해야 한다.

언리얼을 닫으면 서버도 종료된다. 이때 연결 오류는 정상이며 에디터를 다시 연 뒤 재연결한다. 포트를 바꾸면 에디터와 Codex 주소를 함께 바꾼다.

## 도구 탐색과 작업

서버는 `list_toolsets`, `describe_toolset`, `call_tool` 세 도구를 제공한다. 전체 도구를 매번 한꺼번에 읽지 않고 필요한 도구 묶음의 입력 형식을 확인해 호출한다.

- 맵·배치: `editor_toolset.toolsets.scene.SceneTools`
- BP 그래프: `editor_toolset.toolsets.blueprint.BlueprintTools`
- 객체·프로퍼티: `editor_toolset.toolsets.object.ObjectTools`
- 에셋: `editor_toolset.toolsets.asset.AssetTools`
- 위젯: `UMGToolSet.UMGToolSet`
- UI 검사: `SlateInspectorToolset.SlateInspectorToolset`
- 자동 검사: `AutomationTestToolset.AutomationTestToolset`

도구 이름·필수 입력은 실행 중인 서버의 스키마가 기준이다. Python 함수에 기본값이 있어도 MCP 스키마에서는 필수 입력일 수 있다. 객체 입력은 보통 `{"refPath":"/Game/Game/..."}` 형식이다. 요청은 에디터 게임 스레드에서 처리되므로 서로 겹쳐 호출하지 않는다.

예시: `call_tool`의 `toolset_name`을 `editor_toolset.toolsets.scene.SceneTools`, `tool_name`을 `get_current_level`, `arguments`를 `{}`로 지정하면 현재 레벨 경로를 조회한다.

MCP를 사용해도 `AGENTS.md`의 작업 기록 읽기, 수정 범위, 기존 변경 보존 규칙은 유지한다. C++의 클래스·프로퍼티·함수 선언 변경은 에디터를 종료하고 정식 빌드한다. MCP 설치가 Live Coding의 제약을 없애지는 않는다.

## 설치 검증 기록

검증 결과와 임시 연결 검사기는 로컬 `Saved/MCPSetup_20261114`에 보관한다. 이것은 Codex의 직접 MCP 도구 등록을 대신하는 플러그인이 아니며, HTTP 연결과 실제 공식 도구 실행을 별도로 검사하는 자료다.

실제 조회한 항목:

- 현재 레벨 `/Game/Game/Maps/Main/LevelTestXY`
- `MAPS_RoomManager` 액터
- `BP_Player_Pixel`의 그래프 목록

에셋 편집·저장이나 플레이 검사는 설치 확인에 포함하지 않는다.

참고: [Epic 공식 UE 5.8 MCP 안내](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-mcp-in-unreal-editor?application_version=5.8), [Codex MCP 설정](https://developers.openai.com/codex/mcp).
