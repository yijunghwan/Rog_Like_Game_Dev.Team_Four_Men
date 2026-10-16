# 플레이어 구르기 애니메이션 이벤트

[접이식 HTML 가이드](../../Guides/common/BASIC_CONTROLS_GUIDE_KO.html#roll-animation-events) · [액션 생명주기 HTML](../../Guides/precautions/ACTION_LIFECYCLE_GUIDE_KO.html#roll-animation-events) · [시작 이벤트 전체 노드 검색](../../Guides/common/BLUEPRINT_NODE_SEARCH_KO.html#node-AARPlayerCharacter-ReceiveRollStarted)

2026-10-16 사용자 요청으로 AARPlayerCharacter에 추가한 직접 Blueprint 이벤트다. 구르기 실행 요청은 기존 `Try Start Roll`을 그대로 사용한다. 아래 이벤트는 실제 실행을 관찰하는 연출용 알림이며, 별도 공격/액션/보호 판정을 만들지 않는다. 무기 모션용 BP 인터페이스는 이번에 만들지 않았다.

## 플레이어 BP에서 받기

AARPlayerCharacter를 상속하는 플레이어 BP의 이벤트 그래프에서 우클릭하여 `On Roll Started`, `On Roll Ended`, `On Roll Cancelled` 이벤트를 추가한다. 다른 액터에 보내는 인터페이스 메시지가 아니라 이 플레이어 인스턴스에서 직접 받는 이벤트다. C++ 내부 함수 이름은 각각 `ReceiveRollStarted`, `ReceiveRollEnded`, `ReceiveRollCancelled`다.

### On Roll Started

| 출력 핀 | 의미 |
| --- | --- |
| Direction | 실제 선택된 월드 XY 단위 방향 벡터. 기본은 WASD 이동 입력 우선, 입력이 없으면 조준 방향. MouseOnly/강제 마우스 구르기는 조준 방향 |
| Duration | 이번 실행 시작 시 확정된 구르기 지속시간. 단위는 Player 시간의 초 |
| Distance | 시작 시 적용된 요청 구르기 거리, Unreal 단위(cm). 벽에 막힌 뒤 실제 이동한 누적 거리가 아님 |
| Action Handle | 이 실행의 핸들. 종료·취소와 같은 모션인지 비교하기 위해 저장 |

시작 이벤트에서 Direction을 화면/카메라 기준 8방향으로 변환하고, 대응 플립북을 Duration에 맞춰 재생한다. 구르는 도중 마우스나 현재 스탯으로 방향/길이를 다시 결정하지 않는다. 속도가 필요한 연출은 Distance / Duration을 사용할 수 있지만 충돌을 반영한 순간 속도는 아니다. 방향 변환은 기존 게임의 카메라 축을 따르며 World +X를 무조건 화면 오른쪽으로 간주하지 않는다.

시각 모션은 실제 구르기와 같은 Player 시간으로 진행해야 한다. 기본 플립북의 자동 재생만으로 프로젝트의 모든 시간 배율/일시정지와 동기화됐다고 가정하지 않는다. 실제 연출 연결은 이번 범위가 아니다.

### On Roll Ended / On Roll Cancelled

- Ended: 정상 종료 후 Action Handle 하나를 받는다.
- Cancelled: 중도 취소 후 Action Handle과 Reason을 받는다. 기절/속박/경직의 실제 취소 사유를 보존하며 수동 중단/입력 차단 등은 기존 Manual 사유다.
- 두 이벤트 모두 해당 액션/이동 정리 뒤 호출된다. 저장된 현재 모션 핸들과 일치할 때만 모션을 끝낸다. 기절·경직 등의 상태 모션을 오래된 구르기 종료 알림으로 덮어쓰지 않는다.
- 시작을 알린 실행당 정상 종료 또는 취소 중 하나만 한 번 알린다. 다른 액션의 종료·취소는 이 이벤트로 전달하지 않는다.
- 시작 실패는 Started를 알리지 않는다. Started 처리 안에서 즉시 취소하면 Started → Cancelled가 같은 호출 안에서 일어날 수 있으며 요청은 이미 수락됐으므로 Try Start Roll 결과는 true다.
- 플레이어 EndPlay/파괴 중에는 새 시각 BP 이벤트를 호출하지 않는다. 연출 컴포넌트/외부 구독은 자체 EndPlay에서 정리한다.

## 기존 규칙 유지

기존 이동/마우스 우선순위, 거리/스태미나/쿨다운/확정 회피 판정은 유지한다. 구르기는 확정 회피이며 이벤트가 무적을 부여하지 않는다. 표준 CC가 실제 적용되면 기존 액션 취소/이동 정지 경로를 따른다. 면역으로 CC가 차단됐다면 해당 취소는 발생하지 않는다.

## 소스와 검사

정식 Development Editor 빌드 및 `AR.Foundation.Player` 6건(새 RollAnimationEvents 포함)은 최종 통과했다. 실제 BP 이벤트 배치/8방향 플립북 연결/화면·시간배율 시각검증과 게임/Shipping 빌드는 미수행이다. 기존 엔진 시작 로그의 Condition failed 15건은 별도 미해결 항목으로 유지한다.

- [이벤트 선언](../../../Source/Action_RogueLike/Public/Foundation/Characters/ARPlayerCharacter.h)
- [실행·정리 구현](../../../Source/Action_RogueLike/Private/Foundation/Characters/ARPlayerCharacter.cpp)
- [전용 자동 검사](../../../Source/Action_RogueLike/Private/Foundation/Tests/ARPlayerRollAnimationTests.cpp): 실제 반영 이벤트를 임시 테스트 수신기로 관찰하며 저장 BP 에셋은 변경하지 않는다.
- 검사 결과/빌드 여부는 [현재 작업 기록](../../History/작업_기록_검증.md)에 기록한다. 실제 8방향 플립북 연결/화면 재생은 별도다.
