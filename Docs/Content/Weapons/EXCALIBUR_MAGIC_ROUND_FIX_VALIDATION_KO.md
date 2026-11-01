# 엑스칼리버 후속 수정 검증 — 2026-10-12

> 2026-10-30 문서 구분: 아래는 당시 시안·설계·수정·검증 기록이다. 현재 규칙/공유 상태는 [무기 현재 기준](README.md)을 우선한다. 옛7초 계승/반동·30스택·칼리번 미제작·장판1초 검사·A1S 수정 대기는 현행 조건이 아니다. 최근 후속은 외부HTML과 모두 동기화되지 않았다.

최신 규칙은 [인계 문서](EXCALIBUR_AGENT_HANDOFF_KO.md)를 따른다. 생성 코드 수정/저장된 BP 컴파일/실제 PIE/렌더를 구분한다.

## 실제 통과

- 새 규칙65체크: 풀4 적중 사출 연장, 빗나감 사출, AAA 회전 시작 생성·회전 합류, 회전 온힛의 시계 미갱신, 수동 감소/외부 제거,4상한·슬롯, 구르기 콤보 즉시 초기화, Q 초기화/검술 A연계, 플레이어 중심 용·원,12검 도트 배율, 황금4보충, 원탁 종료·감시 액션 정리.
- 연타11체크: 조기 입력 재시작 방지, 종료 직전 예약1회,0.9초 쉬고3타, 만료 후1타.
- 원탁11체크:12검 각각의 타격+왕의 일격,75cm/반경250cm, 시간 복구/종료.
- 스킬33체크: 횃불 일반·완충/독립 격발, 마법검 자원 회복, 계승·시간·반동.
- 저장 무기/전용UI/시험설정10BP 컴파일·저장 및 아이템 카탈로그 통과. Texture325/Sprite325/Flipbook21/Material2.

위 기능145체크는 이번 실행 결과이며 과거129/140체크와 더해 중복 없는 총검증 수로 주장하지 않는다. 실제 저장 시험맵25체크도 통과했다(5키/입력/충전UI, 공격 종료, 감시 액션만 남고 이동·구르기 차단 없음).

## 연출과 로그의 범위

실제 Unreal SceneCapture14장 생성 및 원탁 소환/출격/대검 매립 화면 검토. [소환](Verification/20261012/Previews/round_ring.png), [출격](Verification/20261012/Previews/round_first.png), [매립](Verification/20261012/Previews/round_embedded.png). UMG는 SceneCapture에 포함되지 않으므로 전체 게임 UI 촬영이라고 주장하지 않는다.

선택한 최종 PIE 로그의 `Blueprint Runtime Error`와 `LogPython: Error`는0. 초기 시도에는 시험 설정/호출 이름 오류와 실제 초기 문양 덮어쓰기 실패가 있었으며 수정 후 재검증했다. 실패 로그는 로컬 Saved에 남겨 성공 기록으로 대체하지 않았다.

엔진 시작 시 스크립트 실행 전 `LogAutomationTest: Error: Condition failed`15개가 이번 수정 전 첫 실행에도 이미 존재했다. 실제 렌더 보고서는 성공/14장이나 RenderOffscreen 및 메모리 진단 함수 생성 로그를 포함하는 최신 규칙 검사 프로세스는 종료코드1이므로 **전체 엔진 무오류/전체 자동 테스트 통과라고 주장하지 않는다**. 이 엔진 시작 진단과 콘텐츠 PIE 판정은 별도로 기록하며 공통 C++/엔진 코드를 이번 작업에서 변경하지 않았다. Fatal 클래스 충돌 재발은 관측하지 않았다.

## 보존과 공유

Source/Config 및 기존 테스트 적·맵·플레이어188파일은 수정 전 SHA256과 일치한다. 로컬 테스트 플레이어/적/맵의 기존 사용자 변경은 커밋에서 제외하므로 이번 로컬 시험을 다른 PC의 수정 전 캐릭터 설정까지 검증한 것으로 확대하지 않는다. 다른 PC에서는 시험맵의 기존5입력 매핑을 먼저 확인한다. 현재 프로젝트 밖 제작 도구71개 입력/소스 SHA는 별도 `Excalibur_Production_Tools/tool_manifest.json`에 기록한다. 도구·ArtSource·Saved/빌드/캐시를 Git에 넣지 않는다.

원시 체크는 [새 규칙](Verification/20261012/rules.json), [연타](Verification/20261012/basic.json), [원탁](Verification/20261012/round.json), [스킬](Verification/20261012/skills.json), [저장 시험맵](Verification/20261012/trial.json), [저장 에셋](Verification/20261012/saved_assets.json), [요약](Verification/20261012/summary.json). 제작 도구와 갤러리는 별도 전달하며 결과 BP/DA/uasset과 문서는 feature 브랜치에 공유한다. Shipping/최종 사람 조작감·본편 캐릭터·SFX/진화/다중감속 연동은 미검증이다.
