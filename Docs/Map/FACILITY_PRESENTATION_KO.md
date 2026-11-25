# NPC 근접 F와 시설 화면 — 2026-10-25

> 2026-11-18 현재 LevelTestXY에서는 보스 처치 후 F 포탈을 통해 달빛 호수 강화소에 들어간다. 요정은 기존 강화 서비스를 제공하고, 같은 방의 별도 F 포탈이 다음 층으로 이동시킨다. 강화소는 일반 층 방 배정에서 제외했다. 아래 내용은 2026-10-25 시설 초기 적용 기록이다.

상점·진화소의 **표시와 조작**을 기존 팀 플레이어 상호작용에 연결했다. 실제 구입·판매·골드·획득·무료 무기 진화·치유는 담당 친구가 연결한다. 기존 캐릭터·Foundation·입력 에셋은 수정하지 않았다. 사용자 요청으로 VERSION/공유 브랜치를0.3.4로 맞춰update 대상 PR로 전달한다. 아래 제작/검증은0.3.3·0.2.0에서 먼저 수행한 기록이다.

## 플레이에서 확인하기

1. 새 C++ 클래스가 포함되므로 에디터를 종료하고 `Action_RogueLikeEditor / Win64 / Development`로 빌드한 뒤 프로젝트를 연다. 이번 작업 PC의 빌드는 완료했다.
2. `/Game/LevelTestXY`에서 Play한다. 기본15방 중 상점·진화소·성소는 각각1개이며 생성된 해당 방 중앙에 시설/NPC가 함께 나타난다.
3. NPC에 가까워지면 머리 위 회백색 F 키캡이 눌림/풀림을 반복한다. 멀어지면 숨긴다. 기존 `ARInteractionComponent`가 고른 대상만 표시하며 기존 상호작용 반경160cm를 바꾸지 않았다.
4. 상점/진화소에서 기존 F를 누르면 화면이 열리고 게임이 일시정지된다. 버튼 hover/누름/포커스, 구입·판매 탭, 물품 선택과 스크롤을 조작할 수 있다. 나가기/Esc 또는 UIManager의 Back 요청으로 닫으면 게임으로 돌아온다.
5. 성소는 근접 F 표시까지만 연결했다. F를 눌러도 성소 UI·치유·일시정지는 실행하지 않는다.

현재 상품/가격/골드/진화 결과는 시스템에서 공급하지 않으므로 기본 상품 목록과 진화 후 정보는 빈칸, 골드는 `—`다. 보유 유물과 현재 무기는 기존 Loadout을 읽어 이름·아이콘·상세 설명·스킬 설명을 표시한다. 테스트 스크립트의 `표시 시험`, 동전 아이콘,999/120은 저장되지 않는 화면 검사용 데이터이며 실제 상품/가격/진화 규칙이 아니다.

시설 그림은 별도 물리 장애물/충돌을 추가하지 않았다. 상호작용용 기존 query 구체만 사용한다. 아직 빨간 사각형인 플레이어가 그림을 가릴 수 있으며 캐릭터 스킨이나 공통 렌더 설정을 바꾸지 않았다.

## 기존 F 경로

`IMC_Player → IA_Interact(F) → ARPlayerCharacter.HandleInteractPressed → ARInteractionComponent.TryInteract → ARInteractableInterface.Interact → MapFacilityNPC` 순서다. `IMC_Player_MouseDash`는 추가 매핑 컨텍스트로 F를 중복 등록하지 않는다. 새 F 이벤트나 키 바인딩은 만들지 않았다.

상점은 기존 `ARUIManagerComponent.OpenScreen(Shop, NPC)`, 진화소 표시 화면은 `OpenScreen(Custom, NPC)`를 사용한다. 진화소의 Custom은 기존 기능형 EvolutionSelection을 실행하지 않고 표시만 열기 위한 구분이다. UIManager가 이미 다른 화면을 열었으면 상호작용을 차단한다.

기존 GameAndUI/GameOnly 전환을 재사용한다. UI 자체는 일시정지 중에도 Slate tick으로 열기/닫기 연출과 조작을 진행한다. 열기 약0.16초·닫기 약0.125초의 페이드와16디자인px 이동을 사용한다. 닫기, 외부 화면 종료, NPC/방 제거 시 자신이 소유한 화면과 일시정지를 정리하며 원래 pause 상태를 복구한다.

## 친구가 기능을 붙일 곳

NPC Blueprint는 다음 세 개다.

- `/Game/Map/Facilities/BP_FoxFacility`: 여우 행상인. `ScreenClass=/Game/Map/Facilities/UI/WBP_MapShop`.
- `/Game/Map/Facilities/BP_LakeFacility`: 호수의 요정. `ScreenClass=/Game/Map/Facilities/UI/WBP_MapEvolution`.
- `/Game/Map/Facilities/BP_StagFacility`: 흰 사슴 성소. 현재는 표시만 한다.

상점/진화소 NPC의 **Event On Presentation Opened**에서 전달받는 `Screen`이 현재 화면이다. 다른 곳에서 위젯을 다시 생성할 필요가 없다. 이 이벤트에서 표시 데이터를 주고 화면의 **On Action Requested**에 시스템 처리 이벤트를 바인딩한다.

화면에 전달할 공통 구조체 `MapFacilityItemView`에는 다음 필드가 있다.

- `Key`: 시스템이 알아볼 물품/인스턴스 식별자. UI는 해석하거나 새로 발급하지 않는다. 기본 Loadout 표시에서는 기존 InstanceId를 쓴다.
- `Icon`: Texture2D.
- `Name`, `Description`, `SkillDescription`: 화면용 Text.
- `Price`: 상점용 가격 Text. 금액 계산/차감은 하지 않는다.

**상점 표시:** `Set Shop Presentation(Goods, Owned, Gold)`에 상품 목록·보유 유물 목록·보유 골드 Text를 넣는다. 물품 선택 시 오른쪽 정보가 갱신된다. 구입 탭에서 인벤토리 항목만 살펴보는 동안은 구입 버튼을 비활성화한다. 판매 탭의 목록은 Owned를 표시한다. 목록8줄·인벤토리6×6칸을 넘는 항목은 각 영역에서 독립 스크롤한다. 이는 최대 보유량 제한이 아니다.

**진화소 표시:** `Set Evolution Presentation(Before, After)`에 현재 무기와 보여줄 결과1종을 넣는다. 위쪽 좌우 무기 그림, 각 이름·무기 설명·스킬 설명, 가운데 강화 버튼, 아래 대사와 나가기를 표시한다. 골드/인벤토리는 없다. 후보 선택·진화 판정은 UI에서 만들지 않았다. 현재 기본 After는 미정 정보라 비워 두었다.

**버튼 이벤트:** `On Action Requested(Action, Item)`은 다음 요청만 전달한다.

- `Buy`: 선택한 상품의 Item/Key.
- `Sell`: 선택한 보유 유물의 Item/Key.
- `Evolution`: Before의 Item/Key.

담당 시스템이 이 이벤트를 받아 실제 유효성·소유/가격·진화 규칙을 판단하고 처리한다. 완료 후 같은 Set 함수로 표시를 갱신하거나 `Request Close`로 닫을 수 있다. 현재 바인딩된 거래/진화 실행자는 없고, 강화 버튼은 누름/짧은 청록 강조만 표시한다. 성공 메시지·아이템 교체를 임의로 연출하지 않는다.

## 화면과 아트 구조

전체 UI는1920×1080 디자인 좌표를 유지하고 화면 안에서 같은 비율로 확대/축소한다. 빈 여백은 남길 수 있으며 패널을 재배치하지 않는다. 모든 문구는 게임 Text이며 이미지에 굽지 않는다. 고정 글자 크기·줄바꿈·설명 내부 스크롤을 사용한다. 큰 프레임/장식은 묶고 버튼·탭·반복 행/슬롯·초상화·상태 테두리는 별도 이미지다. 상점 초상화는 정지 그림이다.

두 Widget BP의 레이아웃은 부모 `UMapFacilityWidget`의 Slate로 구성한다. 디자이너 트리가 빈 것은 누락이 아니다. 기능 담당자는 위 데이터/이벤트 API를 사용하면 된다. 배치 좌표를 바꾸려면 `MapFacilityWidget.cpp`의 승인된 좌표와 원본 `Specs/layout.json`을 함께 확인한다. UI에는 월드32px/m를 적용하지 않는다.

월드 아트는32px/m, Paper2D PPU0.32다. NPC별96×96px 프레임8개를8fps/1초 반복한다. 발 기준은 각 프레임 내부48,88px이며 스프라이트시트에서의 Custom Pivot은 SourceUV를 더한 **텍스처 좌표**다. 생성 초기에 이를 프레임 좌표로 잘못 넣어 일부 프레임이 옆으로 이동한 오류를 고쳤다. 시설 앞/뒤 그림은 고정하고 NPC만 움직인다. F는24×24px 원본8프레임·1초 반복이며 화면용 위젯에서2배로 표시한다. 화면 아래 기준과 발/시설 정렬은 기존 카메라 방향을 읽어 맞춘다.

원본은 다음 ArtSource 묶음을 그대로 보존했다. ArtSource는 Git 제외/추적0이며 외부 업로드하지 않는다. 게임에는 최종 PNG만 `/Game/Map/Facilities` 아래69Texture2D·30PaperSprite·3Flipbook·3NPC BP·2Widget BP, 총107에셋으로 만들었다.

- `ArtSource/UI/Production/20261024/shop-evolution-split-v1`.
- `ArtSource/Production/20261024/npc-idle-interaction-v1`.

기존 `/Game/Map/BP_RoomBase_XY:GenerateRoomTiles`의 마지막에 `MapFacilityNPC.AttachPresentation` 호출 한 개만 연결했다. 종류3/7/8에서 소유형 ChildActorComponent `FacilityPresentation`을 만들고 방 원점에 해당 NPC를 둔다. 다른 방에서는 생성하지 않으며 방 제거 시 함께 제거된다. 클래스3개가 BP 핀의 hard reference여서 별도 경로 문자열만 남겨 누락되지 않는다. 기존 방 크기/종류/배정·문 이동 로직은 유지했다.

신규 런타임 소스는 `Source/Action_RogueLike/Public/Map/MapFacilityPresentation.h`와 `Private/Map/MapFacilityNPC.cpp`, `MapFacilityWidget.cpp`다. 에디터 전용 `MapFacilityEditorTestLibrary`는 Slate 키/포인터 입력과 화면 캡처 검사용이며 게임 빌드에 포함되지 않는다. 기존 Editor Build.cs에는 이 검사에 필요한 UMG/Slate/SlateCore/InputCore 의존성을 추가했다.

## 검증과 한계

Development Editor 빌드, 새 프로세스107에셋 재로드/6BP 컴파일/피벗·필터 등144확인, 실제 GPU PIE61확인을 통과했다. F 매핑→실제 화면 열기, pause 중 세계시간 정지/탭·상품 선택·키보드 활성화·각 스크롤, Esc/나가기/Back/외부 Close/방 파괴 후 복귀, 성소 F 표시와 NPC 대기 진행을 검사했다. 시험 전후 Loadout·HP·MP·스태미나·보호막은 동일했다. GPU 캡처5장을 확인해 텍스트와 프레임 맞춤/긴 설명 클리핑을 검수했다.

실행 기록은 로컬 `Saved/FacilityPresentation_20261024`의 `build_font.log`, `pie_gpu_r4.log`, `pie_gpu.json`, `reload.log`, `reload.json`과 PNG다. 검사기는 `Scripts/MapDelivery/test_facility_presentation_pie.py`, `verify_facility_presentation.py`, 생성기는 `create_facility_presentation.py`다. F/Slate 입력 검사는 GPU가 있는 에디터 환경에서 실행한다. NullRHI에는 실제 게임 viewport 입력 경로가 없어 최초 자동 F 검사가 실패했으며 GPU 검사로 대체했다. 초기 스크립트의 캡처 재진입·구조체 주소 문자열 비교 오류도 수정했으며 최종 성공 보고서와 구분한다. 기존 프로젝트 시작 때 발생하는 AutomationTest의 Condition failed 로그는 이번 NPC 런타임 오류가 아니다.

기존 맵 회귀 검사도 새 프로세스 PIE291확인·무작위50/50회 배치에 성공했다.9종 크기/100cm 타일·문 이동/왕복·벽/잠금·보스 출구·Nav·잘못된 배정 복원을 검사했다. 결과는 `Saved/FacilityPresentation_20261024/MapRegression/pie.json`이며 이전 방 작업의 보고서는 덮어쓰지 않았다. 작업 전521파일 SHA 기준 중519개가 동일하고 기존 파일 변경은 RoomBase_XY와 Editor Build.cs뿐이다. 캐릭터/Foundation/입력/Config/기존 아트 원본은 동일하며 신규 파일은 별도다. Git diff 공백 검사·충돌0·스테이징0·ArtSource 추적0을 확인했다.

0.3.4 공유 준비에서 Win64 Development 게임 빌드도 성공했다(`Saved/Release_034_20261025/build_game.log`). Shipping/패키징·수동 장시간 플레이·거래/진화/치유 시스템은 이번 검증 범위가 아니다.
