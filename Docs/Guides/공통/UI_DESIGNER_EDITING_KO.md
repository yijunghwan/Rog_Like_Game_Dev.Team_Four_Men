# UI를 언리얼 Designer에서 수정하기

이 문서는 기존 C++ 화면을 저장된 위젯 블루프린트로 옮기는 작업의 편집 안내다. 전환의 실제 검증 결과는 `Docs/History/작업_기록_검증.md`를 확인한다.

## 무엇을 어디에서 수정하나

| 수정할 화면 | 콘텐츠 브라우저 경로 |
|---|---|
| 상점 | `/Game/Game/UI/Designer/WBP_NPC_Shop` |
| 진화 | `/Game/Game/UI/Designer/WBP_NPC_Evolution` |
| 성소 | `/Game/Game/UI/Designer/WBP_NPC_Shrine` |
| 상점 상품 한 칸 | `/Game/Game/UI/Designer/WBP_ShopOffer` |
| NPC 보유 장비 한 칸 | `/Game/Game/UI/Designer/WBP_OwnedSlot` |
| 패시브 제거 화면/한 칸 | `WBP_PassiveRemoval` / `WBP_RemovalItem` — 같은 Designer 폴더 |
| 인벤토리 테두리/제목/좌우 영역 | `/Game/Game/UI/Designer/WBP_Inventory` |
| 플레이어 미리보기/스탯 목록 | `WBP_CharacterSummary` / `WBP_StatRow` |
| 스탯/아이템 상세 | `WBP_StatDetail` / `WBP_ItemDetail` |
| 무기·액티브·패시브 배치/한 칸 | `WBP_Equipment` / `WBP_InventorySlot` |
| 보상 선택/카드/리롤 | `WBP_RewardSelection` / `WBP_RewardCard` / `WBP_RewardReroll` |
| 기본 HUD 전체·자원바·미니맵 위치 | `/Game/Game/UI/Widgets/WBP_RunHUD` |
| 무기 스킬/전용 자원 스킬 | `/Game/Game/UI/Designer/WBP_HUDSkill` / `WBP_HUDResourceSkill` |
| 무기 고유 자원·상태 팝업 | `WBP_WeaponCounter` / `WBP_WeaponPopup` |
| 버프·디버프 | `WBP_BuffDebuff` |
| 미니맵 방/연결선 | `WBP_MapRoom` / `WBP_MapConnection` |
| 전투 나침반/보석 커서 | `WBP_Cursor_Aim` / `WBP_Cursor_Menu` |
| 마우스 설명창 | `WBP_ItemTooltip` |

기본 HUD는 기존 참조를 유지하기 위해 기존 위치의 에셋을 사용한다. 전체 화면을 연결하는 `WBP_RunScreen`은 공통 배율과 페이지 호스트다. 개별 화면의 디자인은 위 표의 에셋에서 수정한다.

## 처음 수정하는 순서

1. 콘텐츠 브라우저에서 해당 위젯 BP를 두 번 클릭하고 **Designer**를 연다.
2. 계층 목록에서 대상 글자·아이콘·테두리를 선택한다. 실행 중 값이 들어가는 요소도 Designer에서 위치·크기·폰트를 바꿀 수 있다.
3. 글자는 **Font / Size / Justification**, 아이콘은 바깥 **ScaleBox**의 크기, 여백은 **Padding** 또는 캔버스 슬롯을 조정한다. 테두리 안쪽 여백을 남긴다.
4. **Compile → Save** 후 `/Game/Game/Maps/Main/LevelTestXY`에서 실행한다. NPC라면 실제 F 열기와 버튼 선택까지 확인한다.
5. 반복 항목의 디자인을 바꾸려면 전체 화면 안의 빈 목록 호스트가 아니라 표의 “한 칸” 위젯 BP를 연다.

좌표·폰트·패딩을 수정할 때 C++를 다시 컴파일할 필요는 없다. 아이템 이름·설명·가격·보유 수치 같은 표시 데이터는 실행 중 갱신되므로 샘플 문구 자체를 바꾸는 것으로 실제 데이터를 바꾸지는 않는다.

## 연결을 유지하는 규칙

- 기존 요소의 **이름과 종류는 유지**한다. 예: 상점 `Buy`, 성소 `Heal`, 아이콘 `Icon`, 설명 `Copy`. 위치·색·폰트·패딩은 수정할 수 있다. 이름을 변경하거나 삭제하면 C++가 갱신 대상을 찾지 못한다.
- 목록 호스트에는 실행 중 상품·유물·스킬 개수에 맞춰 저장된 부품이 추가된다. 고정 최대 개수만큼 빈 아이콘을 남겨 두지 않는다.
- 이미지의 원본 해상도와 화면 표시 크기는 별개다. 32×32 원본을 그대로 유지하고 ScaleBox/슬롯으로 화면 크기를 정한다. 월드의 32도트=1m 규칙과 화면 픽셀 크기를 혼동하지 않는다.
- 무기 HUD에 표시할 스킬·고유 자원의 의미와 값은 무기 정의/기존 제공 경로가 담당한다. 이 전환은 무기의 공격·계수·쿨타임·자원을 변경하지 않는다.
- 미리보기 플레이어와 검의 자세 계산, 미니맵의 그래프 좌표 계산은 C++ 표시 기능이다. 바깥 영역은 Designer에서 조정하고, 미리보기는 영역 밖을 자른다.
- 리치 텍스트의 **Designer 글자 스타일 유지**를 켜 두면 본문 폰트를 값 갱신이 덮어쓰지 않는다. 색/아이콘/세트 조건 문법은 기존 아이템 설명과 공통 스타일 설정을 계속 사용한다.
- 커서는 두 위젯 BP에서 외형을 바꾼다. `CursorImage`의 기준점과 바깥 캔버스 크기를 함께 고려한다. 클래스 기본값의 **눌림 크기 / 복귀 반동 / 눌림 색 변화**로 강도를 바꾸고, BP 연출을 직접 만들 때는 **기본 눌림 연출 사용**을 끄고 **클릭 표시 갱신** 이벤트를 사용한다. 이 이벤트는 클릭 입력이나 구매를 실행하지 않는다.

## C++가 계속 담당하는 부분

구매·결제·보상 확정·진화·회복·유물 제거·중복 방지·재방문 저장·정지/시간·Esc 복귀·입력 복원·보유 유물 조회는 기존 C++ 기능을 재사용한다. 위젯을 편집한다고 거래나 게임 규칙이 바뀌지 않는다. 버튼에 별도로 같은 거래를 실행하는 BP 노드를 중복 연결하지 않는다.

## 제작 도구 재실행 주의

`Scripts/Acquisition/build_designer_views.py`는 초기 에셋 제작용이다. 평소 UI 수정에 실행하지 않는다. 기본 동작은 기존 에셋을 보존하며, 명시적인 교체 옵션은 Designer 편집을 덮어쓴다. 과거의 `ApplyApprovedLayouts` 같은 일괄 초기화 도구도 사용하지 않는다.

전환 전 백업은 `Saved/UIDesignerMigration_20261107/Before`에 보존한다. C++ 클래스/헤더를 수정할 때는 에디터를 종료하고 외부 Editor 빌드를 사용한다. Designer에서 위젯 BP만 편집하는 작업은 일반적인 Compile/Save로 처리한다.
