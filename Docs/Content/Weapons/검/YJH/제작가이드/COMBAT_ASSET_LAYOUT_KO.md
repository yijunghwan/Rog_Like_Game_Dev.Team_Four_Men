# 전투 연출 에셋의 저장 위치

콘텐츠 브라우저의 별도 최상위 `Presentation` 폴더를 기존 제작 폴더로 통합한다. 무기 전용 그림·애니메이션·효과음은 그 무기에 소속시킨다. 파일 이름과 그림·소리·피해 규칙은 유지한다.

| 용도 | 현재 콘텐츠 브라우저 경로 |
| --- | --- |
| 엑스칼리버 계열 검풍·피격·시전 이펙트 | `/Game/Game/Objects/Items/Weapons/Excalibur/Effects` |
| 계승·원탁 연출 | 위 폴더의 `RoyalX` |
| 엑스칼리버 계열 효과음 | `/Game/Game/Objects/Items/Weapons/Excalibur/Audio` |
| 공용 연출 설정 DA | `/Game/Game/Foundation/Data/DA_CombatPresentation` |
| 공용 피해 숫자·치명타 아이콘 | `/Game/Game/Art/Shared/UI/DamageNumbers` |
| 공용 소리·골드·상자·버튼 소리 | `/Game/Game/Art/Shared/Audio` |
| 플레이어 피격·회복·회피 등 소리 | `/Game/Game/Art/Characters/Player/Audio` |
| 공용 점 입자 원본 | `/Game/Game/Art/Shared/FX/Common` |
| 허수아비 BP·시험 게임모드 | `/Game/Game/Tests/Blueprints` |
| 허수아비 기본·피격 아트 | `/Game/Game/Tests/Assets/Scarecrow` |
| 시험 맵 | `/Game/Game/Tests/Maps/L_CombatPresentation` |

에셋 이동과 참조 수정은 언리얼의 에셋 이동 기능을 사용한다. 탐색기에서 `.uasset` 파일만 옮기는 절차가 아니다. 옛 경로를 가리키는 패키지가 없음을 확인한 다음, 이동용 참조 연결 객체를 정리한다. 코드에 적힌 기본 DA 경로와 현재 가이드·에셋 목록·재임포트 도구도 새 경로로 맞춘다.

`Scripts/Weapons/combat_asset_paths.py`는 공용·플레이어·무기 자료를 함께 임포트하는 도구의 목적지 기준이다. 무기 전용 임포터는 엑스칼리버의 `Effects` 하위로 직접 임포트한다. 새 무기를 제작할 때는 해당 무기 폴더를 사용하고 이 무기의 폴더나 최상위 `Presentation`을 새 무기의 공용 저장소로 사용하지 않는다.

이번 정리는 `Content`의 에셋 경로 정리다. `Source/Action_RogueLike/.../Presentation`은 C++ 구현 분류이며 그대로 유지한다. 이 이름이 콘텐츠 브라우저에 최상위 폴더를 만드는 것은 아니다.

예전 작업 기록·백업의 옛 경로는 당시 위치를 설명하는 이력이다. 현재 위치는 이 문서와 최신 가이드 및 `Docs/History/작업_기록_검증.md`의 완료 결과를 확인한다.
