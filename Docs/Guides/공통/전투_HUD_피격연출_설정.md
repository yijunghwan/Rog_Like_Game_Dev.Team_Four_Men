# 전투 HUD·피격 연출 설정

0.7.1.2 로컬 기준. [적용 결과·검증 범위](../../Plans/YJH/전투_HUD_피격연출_0_7_1_2_적용결과.md).

## 캐릭터 BP에서 설정

플레이어는 **플레이어 피격 연출**(`ARPlayerHitFeedbackComponent`), 적은 기존 **적 피해 숫자**(`ARDamageNumberComponent`)를 사용한다. 플레이어의 기존 전투·획득 효과음 컴포넌트는 유지한다. 공용 기반 클래스는 별도 부착 대상이 아니다.

캐릭터 BP의 Components에서 해당 컴포넌트를 선택하고 디테일 패널의 **피격 표시** 체크를 조절한다.

| 플레이어 | 적 |
| --- | --- |
| 피해 숫자 표시 | 피해 숫자 표시 |
| 흰색 피격 점멸 | 흰색 피격 점멸 |
| 피해 비네트 | MISS 표시 |
| 회복 비네트(흡혈 제외) | 무적 방패 표시 |

플레이어의 **보호막 피격**에는 숫자·점멸·비네트에 보호막 피해를 포함하는 체크가 따로 있다. 기본은 모두 꺼져 실제 HP 피해에 반응한다. 숫자 포함을 켜면 HP와 보호막에 실제 적용된 피해를 합쳐 표시한다. 세 옵션은 서로 독립이다.

회피 같은 지속 효과가 주 스프라이트 Material을 저장할 때는 C++ `UARHitVisualComponent::ResolveSpriteMaterial`로 실제 원본을 저장한다. 임시 점멸 MID를 저장·복원하지 않는다. 점멸 해제 시 슬롯에서 밀려난 MID도 FlashAmount0으로 정리한다.

일반적인 적은 컴포넌트를 붙이고 체크하면 주 Sprite를 찾아 점멸 Material을 준비·복구한다. 특수한 렌더러 구조는 `SpriteTarget`을 명시할 수 있다. 무기·그림자 등 모든 부착물을 일괄 점멸시키지 않는다. 별도 흰색 프레임은 필요 없다.

이미 공용 적 BP에서 상속한 경우 새 컴포넌트를 중복 추가하지 않는다. 허수아비는 기존 HitAnimation을 쓰므로 새 흰색 점멸을 꺼둔다. 새 방식으로 전환할 때는 기존 프레임 점멸과 배타 적용한다.

## 공용 아트와 표시 규칙

- 기본 아트 DA: `/Game/Game/Foundation/Data/DA_HitFeedback`.
- 기존 적 숫자·무기·소리는 기존 `DA_CombatPresentation`을 유지한다.
- 플레이어 숫자는 제공한 빨간 글리프와 마이너스. 적은 기존 속성·치명타 숫자를 유지한다.
- 실제 회피는 MISS, 무적·피해 감소100%는 청록 방패. 중복 피해 간격 제한(Cooldown)에는 방패를 표시하지 않는다.
- 비네트는 빨강 우선, 겹친 초록 생략. 흡혈 회복은 초록과 회복 효과음 P07 모두 제외. 피해/회복 비네트 체크를 끄면 해당 표시가 꺼진다.
- 기본 점멸0.08초는 컴포넌트에서 조정할 수 있다.
- 비네트가 사라지는 시간은 `DA_HitFeedback` → **비네트** 분류의 **피해 비네트 시간(실제 초)**(기본 0.3)과 **회복 비네트 시간(실제 초)**(기본 0.6)에서 조절한다(0.05~3초, 0.7.1.3 후속). 빨강이 남아 있는 동안 초록은 생략되므로 피해 시간을 늘리면 초록이 생략되는 구간도 늘어난다. 시작 강도(빨강 0.42·초록 0.3)·색·감쇠 곡선은 `ARHitFeedback.cpp`의 Pulse, 범위는 `M_UI_EdgeVignette`에 있다.
- 회복 효과음은 `DA_CombatPresentation`의 `P07`(`SFX_P07`)이다. HP가 실제로 회복되면 울리고 **흡혈 회복은 제외**한다(초록 비네트와 같은 규칙, 0.7.1.3 후속). 같은 ID를 0.045초(**최소 재생 간격(초)**) 안에 다시 요청하면 생략한다. 원인 구분은 `UARPlayerFeedbackComponent`가 `OnHealthRestored`의 `EARHealthRestoreCause`로 한다.
- 보호막은 HP와 같은 위치·높이에서 불투명 강철 청회색(sRGB `#687D8D`)으로 채워진 부분을 덮는다. 최대 HP 기준 비율로 채우되 폭만 제한한다. +수치는 실제 값으로 표시하며 HP 바 끝을 따른다. 0이면 둘 다 숨긴다.

흡혈을 표시에서 구분해야 하는 C++ 회복 경로는 `RestoreHealthWithCause(..., EARHealthRestoreCause::Absorption)`를 사용한다. 기존 `RestoreHealth`는 일반 회복으로 유지되므로 기존 BP 핀을 바꿀 필요가 없다. 최대 HP 증가 회복 정책은 이 기능과 별도다.

아이템 DA의 `Default Stat Modifiers`에서 `Max Health` 행의 **획득 시 증가분만큼 HP 회복**은 0.7.1.3 후속부터 기본 켬이다. 획득으로 실제 늘어난 최대 HP만큼 회복하고 초록 비네트·P07이 나온다. 버린 뒤 다시 획득하면 다시 회복한다. 최대 HP만 올리려면 그 행에서 끈다.

후속 검사 도구는 저장소 밖 `game_dev/제작툴/언리얼/패치/0.7.1.3_후속_회복표시/`의 `test_followup_pie.py`(본편 PIE, 저장 없음)와 `inspect_followup_assets.py`(읽기 전용)다.

## 제작 도구와 검사 도구

2026-11-24부터 로컬 패치용 Python 도구는 저장소 밖 `game_dev/제작툴/언리얼/`에 둔다. 아래 0.7.1.2·0.7.1.3 스크립트는 `game_dev/제작툴/언리얼/보관/0.7.1.x/`로 옮겼으며 Git에는 포함하지 않는다. 게임 실행·에셋 편집에는 필요 없다.

| 스크립트 | 동작 |
| --- | --- |
| `제작툴/언리얼/보관/0.7.1.x/Scripts/Acquisition/patch_hit_feedback_0712.py` | **에셋 반영·저장 있음.** 원본2아틀라스 임포트, Material·DA·필요 BP·HUD 반영. 기존 대상은 Saved에 백업 |
| `제작툴/언리얼/보관/0.7.1.x/Scripts/Acquisition/verify_hit_feedback_assets_0712.py` | 저장 에셋 참조·컴포넌트 중복/누락·보호막 레이어 읽기 검사. **컴파일·저장 없음** |
| `제작툴/언리얼/보관/0.7.1.x/Scripts/Acquisition/test_hit_feedback_overlap_0712.py` | 보호막 덮기·회피/점멸 겹침·연속 피격·복구27항목 실제 PIE 검사. **저장 없음**. 실행 전 `Saved/HUDHitFix_0712/mode.json`의 stage를 after로 지정하고 quit 파일 제거 |
| `제작툴/언리얼/보관/0.7.1.x/Scripts/Acquisition/test_hit_feedback_0712.py` | 실제 렌더링 PIE에서67항목 검사. 저장용 마이그레이션 호출 없음. 완료 후 반복 화면 검토 모드 |
| `제작툴/언리얼/보관/0.7.1.x/Scripts/Acquisition/review_hit_feedback_dungeon_0712.py` | 본편 `LevelTestXY` PIE의 실제 입력·피격·회복·크기별 화면 확인. 맵 저장 없음 |

Unreal Editor Python의 `-ExecutePythonScript`로 실행한다. 실제 화면 검사는 NullRHI를 사용하지 않는다. 읽기 에셋 검사만 commandlet·NullRHI로 실행할 수 있다. C++ 선언을 바꾸면 에디터를 종료하고 정식 빌드한 뒤 검사한다.

반복 검사 설정·결과·PNG는 `Saved/HUDHitPatch_0712`에 모인다. `review-scene.json`의 scene은 기본 arena, 본편 검토는 dungeon이다. arena의 `review-command.json` mode는 idle/damage/heal/absorption/miss/immune/shield/enemy. 본편 `dungeon-command.json`은 mode와 capture, width/height, walk를 받는다. 창 크기는 게임 카메라 영역의 픽셀 크기와 구분한다. PIE 종료는 에디터 Stop 버튼 또는 공식 MCP StopPIE를 사용한다.

검사에서 실행 중인 컴포넌트 체크를 조절할 때는 `PropertyAccessChangeNotifyMode.NEVER`로 설정한다. 기본 에디터 변경 알림은 Actor의 Construction Script 재실행을 유발할 수 있다. 캐릭터 기본 설정은 평소처럼 플레이 전 BP 디테일에서 저장한다.

실행값 검사와 육안 확인을 구분한다. 숫자·판정·횟수·HP·숨김은 자동 검사하고, 실제 외곽선·투명 픽셀·비네트 범위·가독성은 PIE 캡처로 확인한다. 전체 런·모든 보스 패턴·최종 패키징은 별도다.

## 자원 바 성장 표시 · 0.7.1.3 후속

HP/MP/ST 바는 **최대 수치500**에서 표시 길이 상한에 도달한다. 이는 표시 기준이며 실제 능력치 상한을 제한하지 않는다. 기본 스타일의 논리 UI 길이는 다음과 같다. 실제 화면 픽셀 수는 HUD 배율에 따라 달라진다.

| 최대 수치 | 바 길이 |
| --- | --- |
| 80 이하 | 48 |
| 100 | 60 |
| 200 | 85 |
| 300 | 110 |
| 400 | 135 |
| 500 이상 | 160 |

100 이하는 기존 비례식과 최소 길이를 유지하고, 100~500은 기준 길이60에서 최대 길이160까지 선형 증가한다. 최소/기준/최대 길이는 기존 `DA_RunUIStyle`의 HUD 자원 항목을 사용한다. 최대 길이에 도달하는 수치500은 `ARRunDesignerHUD.cpp`의 `MaximumAtFullWidth` 기준이다. 보호막과 +수치 위치는 바 폭 갱신을 그대로 따른다.

반복 확인은 `제작툴/언리얼/보관/0.7.1.x/Scripts/Acquisition/test_resource_bar_growth.py`로 본편 `LevelTestXY`의 실제 PIE에서 수행한다. 수치50~600, 세 자원의 서로 다른 최대치, 숫자 동기화와 보호막 범위를 검사하며 에셋은 저장하지 않는다.
