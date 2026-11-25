# 플레이어 연출용 Blueprint 신호 확인

2026-10-28 구현 후속: `BP_Player_Pixel`의 `PlayerStatusVisual`이 실제 활성 상태를 읽어 HTML 시안의 무적 황금 실루엣·확정 회피 반투명·CC 면역/슈퍼아머 오라·실드·기절·속박 레이어를 표시한다. 각 출처의 전체 상태가 종료될 때 해당 연출이 사라지며 상태 판정은 수정하지 않았다. 저지불가라는 별도 상태는 현재 확인되지 않아 임의로 연결하지 않았다. 아래의 기존 미구현 표기는 당시 기록이다.

2026-10-16 후속: 사용자 승인으로 플레이어의 직접 구르기 시작/정상 종료/취소 BP 이벤트를 추가했다. 시작에서 실제 방향·지속시간·거리·Action Handle을 받고 종료/취소는 같은 핸들을 식별한다. [새 이벤트 안내](PLAYER_ROLL_EVENTS_KO.md)를 따른다. 아래 2026-10-15 구르기 전용 신호 없음은 보강 전 진단이며, 별도 방향/진행률 getter는 여전히 추가하지 않았다. 무기 인터페이스/아트 연결은 미구현이다. 정식 빌드·전용 검사 결과는 현재 작업 기록으로 구분한다.

확인일: 2026-10-15. 현재 로컬 C++ 선언의 UFUNCTION/BlueprintAssignable과 관련 구현을 읽었다. 이번 작업은 노드 존재·신호 흐름 확인과 문서 갱신만 수행했다. 새 노드/캐릭터/BP/애니메이션/머티리얼은 만들지 않았으며, 에디터 노출·실제 저장 BP 연결·PIE 재생을 검증한 것은 아니다.

## 결론

계획한 시각 연출은 Blueprint에서 플립북·재질·효과 레이어를 제어하는 방식으로 구성할 수 있다. 상태 신호는 대부분 이미 공개되어 있다. 2026-10-16 보강 후 기본 구르기는 On Roll Started에서 실제 방향/지속시간/거리/핸들, On Roll Ended/Cancelled에서 종료·취소를 받을 수 있다. 별도 진행률 getter와 실제 플립북 연결은 없다. 기존 상태 노드를 아트 제작/자동 연출 완성으로 해석하지 않는다.

## 확인한 정보와 연결

| 항목 | 현재 공개 노드/이벤트 | 연결 시 주의 |
| --- | --- | --- |
| 대기/이동/8방향 | 엔진 기본 Get Velocity 및 BP 벡터/각도 계산. 캐릭터 Get Aim Direction도 공개 | 이동 방향과 조준 방향을 구분. 정지 때 마지막 방향 유지 등은 연출 BP가 담당 |
| 무적 유지 | Stats Component의 Has Guaranteed Invulnerability, On Stat Modifiers Changed | 시작 시 한 번 조회하고 보정 변경 때 재조회. On Final Stat Changed만으로는 보장 플래그 변화를 놓칠 수 있음 |
| 확정 회피 유지 | Stats Component의 Has Guaranteed Evasion, On Stat Modifiers Changed | 회피 확률 수치를 임의로100으로 비교하는 대신 보장 여부 조회 |
| CC 면역 | Status Effect Component의 Is CC Immunity Active, On CC Immunity Changed | 전체 활성 상태를 사용. 한 출처가 끝났다는 이유로 전체 오라 제거 금지 |
| 슈퍼아머 | Stagger Component의 Is Super Armor Active, On Super Armor Changed | 경직 후 일시 면역인 Is Stagger Immune과 다른 상태 |
| 실드 보유 | Health Component의 Get Current Shield, On Shield Changed | 전체 실드가0보다 큰 동안 회색 보호선 유지 |
| 기절/속박 | Status Effect Component의 Has Status / Get Status Remaining Time / On Status Added, Updated, Removed | 해당 상태 태그로 구분. 단순 이동 불가를 속박으로 간주하지 않음 |
| 피격 | 캐릭터 On Damage Applied 또는 Health Component의 동명 이벤트 | Damage Result의 Health Damage로 HP 피해/실드 피해를 구분. 치명타격에서는 사망 연출 우선 처리 검토 |
| 경직 | Stagger Component의 On Staggered / On Stagger State Changed / Is Staggered | 피해 이벤트만으로 경직을 추측하지 않음 |
| 사망 | 캐릭터 On Character Death 또는 Health Component의 On Death / Is Dead | 사망 애니메이션 완료 전 기존 BP가 즉시 삭제/숨김 처리하는지는 적용 때 별도 확인 |
| 회피 성공 | Combat Subsystem의 On Damage Evaded | 월드 공용 알림이므로 Subject가 이 플레이어인지 확인 후 잔상 재생 |

CC 면역과 슈퍼아머는 별도 조회와 이벤트라 두 오라를 동시에 켤 수 있다. 다른 상태도 단일 enum 하나로 서로 덮어쓰지 말고 실제 활성 여부를 각각 반영한다. 이벤트 바인딩 후 현재값을 최초 조회하여 이미 적용된 보호도 표시한다. 생명주기 종료에서 구독/효과를 정리한다.

## 구르기의 현재 공개 정보와 한계

- ARPlayerCharacter가 Blueprint에 제공하는 실행 요청은 Try Start Roll(bool 결과), 조회는 Get Roll Cooldown Remaining 등이다. Roll Duration 설정도 읽기 가능하다.
- 내부 RollDirection/ActiveRollHandle/루트모션 식별자는 private이며 직접 getter는 없다. 대신 2026-10-16 추가한 On Roll Started가 실제 방향/지속시간/거리/Action Handle을 출력하고 On Roll Ended/Cancelled가 해당 실행 종료를 알린다. [HTML 핀 안내](../../../Guides/공통/기본조작_키배치_참고서.html#roll-animation-events)를 참고한다.
- 시작에서 받은 구르기 핸들로 종료/취소를 식별할 수 있다. Action Component의 일반 알림을 쓸 경우에도 다른 액션과 구분해야 한다. 별도 진행률 getter는 추가하지 않았다.
- 기존 네이티브 입력과 BP의 Try Start Roll 모두 같은 실제 실행 경로에서 새 신호를 받는다. 실패 시 시작을 알리지 않고 EndPlay/파괴 중 새 시각 콜백은 생략한다. 실제 플립북 재생·Player 시간 동기화·긴 구르기 연결은 별도 작업이다.
- 확정 회피 유지시간은 구르기 동작 시간과 다를 수 있다. Has Guaranteed Evasion을 Is Rolling 대신 사용하지 않는다.
- 이번 신호 보강은 사용자 직접 승인 후 별도 수행되었다. 방향/진행률 getter 등 추가 API는 여전히 미구현이며, 이 문서 정리는 추가 C++ 수정 권한을 뜻하지 않는다.

## 현재 보호 판정과 시각 구분

기본 TryStartRoll은 Evasion 보정에 bGuaranteeEvasion=true를 적용한다. 즉 현재 구르기 보호는 보장 무적이 아니라 **확정 회피**다. 무적 황금 외곽선과 확정 회피 반투명 점멸을 동일 신호로 켜지 않는다.

기본 플레이어의 HandlePlayerDamageApplied는 설정된 조건의 실제 피격 후 무적을 적용한다. 회피 성공 처리 경로 자체는 OnDamageEvaded를 알리고 반환하므로, 모든 회피 성공에 무적을 자동 추가한다고 해석하지 않는다. 개별 콘텐츠가 별도 무적을 부여하는 경우는 그 실제 활성 여부를 조회한다. Get Post Hit Invulnerability Duration은 설정 시간이며 현재 활성 Bool이 아니다.

구르기 이동은 현재 C++에서 Distance / RollDuration의 속도로 수행한다. 거리 증가만으로 동작 시간이 자동 연장되는 구조는 아니다. 긴 시간 구르기 반복 가안은 실제 지속시간이 늘어나는 경우에 적용할 제작 방향이다. C++ 기본 RollDuration은0.20초지만 저장된 BP/맵 덮어쓰기는 이번에 확인하지 않았다. 동작 프레임 수와 재생 속도는 실제 지속시간에 맞춰야 한다.

## 시각 에셋은 별도 준비

황금 테두리·반투명·오라·실드선·기절/속박·잔상은 대응 플립북/레이어/재질이 필요하다. 공개 상태 노드가 이를 자동 생성하지 않는다. BP는 그 에셋의 표시·재생·알파·수명·중첩을 제어한다. 기본 불투명/마스킹 재질에서 알파를 낮춘다고 연속 반투명이 보장되는 것은 아니므로 실제 재질 방식은 제작 단계에서 확인한다.

## 시간 정보 후속 확인

사용자는 구르기의 보호가 확정 회피인 것이 의도라고 확인했다. 구르기를 제외한 연출 가능 여부와 별개로, 모든 상태에 남은 시간/전체 시간/진행률 조회까지 공개된 것은 아니다.

| 항목 | 현재 시간 정보 |
| --- | --- |
| 기절/속박 | Get Status Remaining Time으로 현재 남은 초 조회 가능. 상태 View의 Remaining Time도 읽기 가능. 적용 요청의 Applied Duration은 이번 요청의 적용 시간으로, 기존 갱신 상태의 남은 시간과 구분 |
| 무적/확정 회피 | 해당 스탯 보정 핸들을 아는 경우 Get Modifier Remaining Time으로 Remaining Seconds와 Is Permanent 조회 가능. 출처를 알면 Get Modifiers By Source의 Longest Remaining Time과 Has Permanent 사용 가능. 전체 무적/회피 출처를 자동 취합하는 전용 시간 조회는 없음 |
| CC 면역/슈퍼아머/실드 | 적용할 때 Duration을 지정할 수 있지만, 현재 공개 컴포넌트/라이브러리에는 전용 남은 시간 조회가 없음. 활성/변경/종료 신호로 표시 유지와 제거는 가능 |
| 경직 | Base Stagger Duration 설정을 읽을 수 있으나 현재 남은 시간 조회는 없음. Is Staggered / On Stagger State Changed로 끝을 따를 수 있음 |
| 피격/회피 성공/사망의 순간 반응 | 이벤트는 발동 신호. 재생 프레임/잔상 소멸 시간/쓰러지는 모션 길이는 연출에서 정하고 게임 상태를 새로 부여하지 않음 |

Get Modifier Remaining Time은 성공 여부를 확인하고 무기한은 Is Permanent/Remaining Seconds=-1로 구분한다. 출처별 Longest Remaining Time은 해당 출처의 보정 묶음 결과이지 무조건 해당 출처의 무적 보정만 필터링한 값은 아니다. 여러 출처가 겹치거나 무기한 보호가 있으면 단일 전체 시간/진행률을 가정하지 않는다.

현재의 지속 오라/보호선/테두리는 활성 중 반복하고 실제 종료 신호로 끌 수 있어 남은 초를 반드시 알 필요는 없다. 종료 임박 깜박임이나 남은 시간 비례 색/크기, 전체 시간 대비 진행률까지 원하면 부족한 시간 정보를 별도 공개하는 범위를 검토해야 한다. 적용 시 Duration을 복사해 별도 카운트다운하는 방식은 조기 제거/갱신/중첩/시간 배율에 어긋날 수 있다.

Get Time Group Seconds / Get Time Group Timer Remaining은 [ARTimeBlueprintLibrary.h](../../../../Source/Action_RogueLike/Public/Foundation/Blueprint/ARTimeBlueprintLibrary.h)에 있다. 후자는 알고 있는 타이머 핸들의 남은 시간이지 보호효과 핸들 전체를 조회하는 노드가 아니다. 이번 후속 확인도 소스 읽기이며 새 노드/게임 변경은 없다.

## 종료 이벤트의 실제 구분

별도 Ended라는 이름의 이벤트가 모두 있는 것은 아니다. 기절/속박은 On Status Removed, CC 면역은 On CC Immunity Changed(false), 슈퍼아머는 On Super Armor Changed(false), 경직은 On Stagger State Changed(false)로 끝을 받을 수 있다. 실드는 On Shield Changed에서 전체 Current Shield가0이 되는지를 본다. On Shield Broken은 만료를 포함한 모든 종료 이벤트가 아니므로 보유 보호선 정리를 이것에만 연결하지 않는다.

무적/확정 회피에는 현재 독립된 On Invulnerability Ended / On Evasion Ended가 없다. On Stat Modifiers Changed를 받은 뒤 Has Guaranteed Invulnerability / Has Guaranteed Evasion을 재조회해 전체 활성 상태의 true→false를 종료로 처리한다. 한 출처의 종료를 전체 종료로 오해하지 않는다. 시작 시 현재값을 읽고, 캐릭터 EndPlay/레벨 종료에서는 별도 구독과 시각 레이어도 정리한다.

## 확인한 소스

- [ARBaseCharacter.h](../../../../Source/Action_RogueLike/Public/Foundation/Characters/ARBaseCharacter.h), [ARPlayerCharacter.h](../../../../Source/Action_RogueLike/Public/Foundation/Characters/ARPlayerCharacter.h), [ARPlayerCharacter.cpp](../../../../Source/Action_RogueLike/Private/Foundation/Characters/ARPlayerCharacter.cpp)
- [ARStatsComponent.h](../../../../Source/Action_RogueLike/Public/Foundation/Components/ARStatsComponent.h), [ARStatsComponent.cpp](../../../../Source/Action_RogueLike/Private/Foundation/Components/ARStatsComponent.cpp)
- [ARStatusEffectComponent.h](../../../../Source/Action_RogueLike/Public/Foundation/Components/ARStatusEffectComponent.h), [ARStatusEffectComponent.cpp](../../../../Source/Action_RogueLike/Private/Foundation/Components/ARStatusEffectComponent.cpp)
- [ARStaggerComponent.h](../../../../Source/Action_RogueLike/Public/Foundation/Components/ARStaggerComponent.h), [ARStaggerComponent.cpp](../../../../Source/Action_RogueLike/Private/Foundation/Components/ARStaggerComponent.cpp)
- [ARHealthComponent.h](../../../../Source/Action_RogueLike/Public/Foundation/Components/ARHealthComponent.h), [ARHealthComponent.cpp](../../../../Source/Action_RogueLike/Private/Foundation/Components/ARHealthComponent.cpp)
- [ARActionComponent.h](../../../../Source/Action_RogueLike/Public/Foundation/Components/ARActionComponent.h), [ARCombatSubsystem.h](../../../../Source/Action_RogueLike/Public/Foundation/Combat/ARCombatSubsystem.h), [ARCombatSubsystem.cpp](../../../../Source/Action_RogueLike/Private/Foundation/Combat/ARCombatSubsystem.cpp), [ARDamageTypes.h](../../../../Source/Action_RogueLike/Public/Foundation/Combat/ARDamageTypes.h)

[제작 기준](PLAYER_ANIMATION_SPEC_KO.md)
