# 유물 콘텐츠 구현·검증

2026-11-30 현재 카탈로그는 N133 잿불 부채를 포함해 133종이다. N133의 BP·DA·제작 검증은 [별도 편집 안내](../../Docs/Content/Relics/N133_잿불부채_BP_DA_편집안내.md)를 참고한다. 아래 132종 HTML과 스냅샷은 기존 묶음의 기록이며 132종에 고정된 일괄 생성기를 현행 카탈로그 위에 실행하지 않는다.

## N002 사망 대상 참조 수정 — 2026-11-14

저장된 N002 BP와 `create_effect_relic_batch.py`에서 처치 후 Actor 위치 조회를 사망 전 스냅샷으로 전환했다. 반경·벽 판정·연출 중심이 같은 저장 위치를 사용하며 효과 수치는 유지한다. 패치/재로딩 도구는 `fix_relic_n002_snapshot.py`(`--apply`만 저장), 실제 회귀 시험은 `test_relic_n002_snapshot_pie.py`다. 새 프로세스 컴파일·카탈로그 및 임시 PIE96개 성공, N002 외6685개 게임/Source/Config 파일 보존. [진단·검증 상세](../../Docs/Content/Relics/N002_DEAD_TARGET_DIAGNOSIS_KO.md).


상세 참고서: [구현 유물 132종 HTML](../../Docs/Guides/아이템제작/구현유물_132종_상세설명.html). 132종 효과·예외·비용·쿨다운·연결 연출·에셋 경로·직접 시험과12세트24단계를 설명한다. 기존 가이드 메인 페이지의 아이템 목록에서도 연다. 번호/이름/내용 검색·티어/타입/세트 필터·전체 펼치기·인쇄를 지원한다.

문서 생성은 `generate_relic_content_guide.py`, 저장 DA/BP에서 읽은 문서용 데이터는 `relic_guide_snapshot.json`이다. 변경 뒤 Unreal Python commandlet로 생성기의 `--snapshot`을 실행하고 일반 Python으로 HTML을 생성한다. `--check`는 포함 수·구조·현행 파일 SHA·생성 결과를 검증한다. snapshot은 에셋을 저장/컴파일하지 않는다. ArtSource 원본 이미지/프레임은 문서에 넣지 않는다.

현재 작업 표기: `0.2.0-relics-sets-1`(로컬 묶음 표기, 팀 VERSION 변경 아님). 개별 핵심 효과 132/132종. 실행 전에 기존 [유물 작업 검증](../../유물_작업검증.md)과 [프로젝트 작업·검증](../../Docs/History/작업_기록_검증.md)을 읽는다. [유물 콘텐츠 문서](../../Docs/Content/Relics/README.md)는 보조 참고 자료다.

## 폴더 구조

현재 구현한 132종 모두 기존 가이드의 액티브/패시브·개별 유물 구조를 사용한다. `Active|Passive`는 실제 한 폴더를 선택한다는 뜻이다.

```text
Content/Game/Objects/Items/Relics/
  Active 또는 Passive/N###/
    BP_Pickup_N###
    Data/DA_Relic_N###
    Runtime/BP_Relic_N###
Content/Game/Art/Items/Relics/
  Active 또는 Passive/
    Icons/T_Relic_N###
    Sprites/S_Relic_N### 또는 SPR_Relic_N###
```

맵에 배치할 에셋은 각 N번호 폴더의 `BP_Pickup_N###`다. 기본 스탯형 10종 중 N016/N034에는 세트 연결용 Runtime BP가 있고, 나머지 8종은 기본 런타임을 사용하며, 첫 9종의 스프라이트 이름은 `S_Relic_`, 이후 123종은 `SPR_Relic_`를 유지한다. 기존 생성기와 PIE 검증기는 `create_relic_batch.relic_paths`/`definition_path`를 공통으로 사용한다. 이후에도 루트의 Definitions·Runtime·Pickups·Sprites 폴더를 다시 만들지 않는다.

2026-10-05 폴더 통일: Unreal 기본 이동으로 에셋 241개를 옮기고 DA·BP·스프라이트·세트 참조를 함께 갱신했다. 사용자가 승인한 `Test_Level`의 N004/N005/N010 시험 픽업 3개를 제거·저장했다. 나머지 18개 액터의 클래스·라벨·위치·회전·크기가 보존됐으며, 옛 경로의 참조가 없어 연결 파일 3개와 빈 폴더 4개를 정리했다. 전체 67종 재로딩·BP·ID·티어·카탈로그 검사는 오류 0·경고 0, 실물 에셋 391개·남은 redirector 0개다. 이동 전 에셋과 맵은 Git 제외 경로 `Saved/Relics/folder_migration_backup`에 보관한다. 상세 근거는 `folder_migration.json`, `folder_map_cleanup.json`, `folder_migration_check.json`이다. 이동 후 세트·범위·액티브 PIE 96개, 자원·버프·카운터 PIE 687개, 합계 783개 체크가 모두 성공했고 두 프로세스 종료 코드 0이다. 임시 월드를 사용했으며 승인 후 Test_Level 해시를 보존했다. 로그는 `RelicFolderSetsPIE.log`, `RelicFolderResourcesPIE.log`, 최종 범위 근거는 `Saved/Relics/folder_final_scope.json`이다. 화면·입력·전체 조합·패키지 검증은 별도다.

## 최신 팀 코드 호환 확인 — 2026-10-05

`nsh`에 최신 `origin/main`의 `dc41ff0`을 fast-forward했다. 팀 코드 버전은 `0.1.3-alpha.1`, 로컬 유물 묶음은 `0.2.0-relics-batch-6`이며 유물 효과 구현 수는 67/132종 그대로다. 업데이트 전 로컬 파일 410개를 `Saved/Relics/upstream_update_20261005/local_files`에 백업했고, 새 코드 반영 직후 해시가 모두 일치했다. ArtSource는 백업·Git에 포함하지 않았다.

새 가이드와 실제 API에서 기존 DA/Loadout 런타임/픽업/아이템 귀속 정리/개별 유물 폴더 구조의 호환성을 확인했다. 현재 액티브 7종은 기존 정책인 `Apply Cooldown Reduction=true`, `Scale With Attack Speed=false`를 유지한다. 공유 제작기 `create_effect_relic_batch.definition`에서 두 옵션을 명시하고 저장된 DA도 검사하도록 보강했다. 새 기능을 이유로 고정 쿨다운·비용·게임 규칙을 바꾸지 않으며, 자체 추가 쿨다운 계산으로 공통 계산을 중복 적용하지 않는다.

신규 DirectDamageReduction/DamageOverTimeReduction 및 받는 직접/DOT 증가 스탯, Calculate Skill Cooldown/Set Item Skill Cooldown의 실제 노출을 새 DLL에서 확인했다. 업데이트 당시 N071의 공통 DOT 감소 기능 대기가 해소됐고, 이후 아래 일곱 번째 묶음에서 유물 구현·검증도 완료했다.

이번 PC의 UE 5.8.0 Development Editor 빌드 성공, 전체 67종 재로딩·BP·ID·티어·카탈로그 검사 통과, 공통 AR 자동 테스트 **81개**, 기존 유물 PIE 6회 **1753개 체크 성공·실패 0**을 확인했다. 새 스탯 가이드 52종의 일치 검사와 Python AST·git diff --check도 통과했다. 새 유물 에셋·맵·아이콘·캐릭터·Source/Config를 추가 수정하지 않았고, 기존 생성 에셋 391개의 바이트를 보존했다. 원격 친구 코드 수신과 AI의 공통 시스템 수정은 구분한다. 신규 로컬 커밋·푸시·PR은 없다. 이번 PC의 게임 빌드·Shipping·최종 패키지·사람의 조작/화면·전체 조합은 이 검사에 포함하지 않는다.

근거: `Saved/Relics/upstream_update_20261005/{before,compatibility,regression,scope}.json`, `Saved/Automation/RelicUpstream20261005/index.json`, `Saved/Logs/BuildEditor.log`, `RelicUpstreamCompatibility.log`, `RelicUpstreamAutomation.log`, `RelicUpstream_test_*_pie.log`.

## 식별과 티어

- 사용자가 팀에 예약한 Item Id는 1~132다. N001은 1, N132는 132로 대응한다.
- DA의 Identity → Additional Tags에 `T1`, `T2`, `T3`, `T4`를 기록한다. 별도 Tier 필드는 없다.
- Additional Tags는 문자열 배열이다. Gameplay Tag 등록이 필요하지 않으며 검색 비교는 대소문자와 앞뒤 공백을 무시한다.
- 예: N043의 추가 라벨은 `Relic.Catalogue.132`, `Relic.N043`, `T1`이다. `Find Items By Additional Tag`의 검색어에 `T1`을 넣는다.
- Item Type Tag는 티어와 별개다. 패시브는 `Item.Type.PassiveRelic`, 액티브는 `Item.Type.ActiveRelic`을 사용한다.
- 카탈로그의 고유 키는 Item Type Tag + Item Id다. 이름·티어 문자열로 고유 식별하지 않는다.

근거: [아이템 제작 가이드](../../Docs/Guides/아이템제작/아이템_데이터에셋_제작가이드.html), [아이템 검색 가이드](../../Docs/Guides/맵환경/아이템_검색_필터_추첨.html).

## 생성한 콘텐츠

132개 승인 아이콘을 Texture2D로 임포트했다. 아래 9개 T1 패시브에 DA·픽업 BP·Paper Sprite를 만들었다.

- N016 철제 쐐기: 경직력 +3. S07 세트 효과는 이후 구현한다.
- N034 낡은 악보통: 최대 마나 +15. S11 세트 효과는 이후 구현한다.
- N043 거친 숫돌: 공격력 +4.
- N044 마른 먹 덩이: 주문력 +4.
- N045 겹가죽 주머니: 최대 체력 +15. 추가 즉시 회복은 넣지 않았다.
- N046 바람길 덧신: 이동 속도 합연산 +6%.
- N047 구름 실 고리: 구르기 스태미나 비용 -3.
- N048 깨진 돋보기: 치명타 확률 +4%p.
- N073 단단한 이마띠: 최대 그로기 +15.

스탯은 Default Stat Modifiers로 설정하고 기존 `ARLoadoutItemInstance`를 사용한다. 비어 있는 효과용 런타임 BP를 따로 만들지 않았다. 아이템 보유 중 적용과 해제 정리는 기존 공통 경로가 담당한다. 캐릭터·공통 시스템·C++는 수정하지 않았다.

Content Browser에서 N043을 예로 찾는 위치:

- DA: `Content/Game/Objects/Items/Relics/Passive/N043/Data/DA_Relic_N043`
- 월드 픽업: `Content/Game/Objects/Items/Relics/Passive/N043/BP_Pickup_N043`
- 아이콘/스프라이트: `Content/Game/Art/Items/Relics/Passive/Icons/T_Relic_N043`, `Content/Game/Art/Items/Relics/Passive/Sprites/S_Relic_N043`

다른 8개도 N번호만 바꾸면 같은 구조다. 132개 아이콘 임포트가 132개 효과 구현을 의미하지는 않는다.

## 실제 플레이 확인

1. 테스트할 맵에 위 **BP_Pickup**을 드래그한다. 런타임 UObject나 DA는 맵 배치 대상이 아니다. 보상 스포너에서 생성한다면 그쪽 연결로 대체한다.
2. 기존 상호작용 입력으로 획득한다. 획득 성공 시 픽업 제거와 인벤토리 등록을 확인한다.
3. 획득 전후 스탯을 비교한다. 이동 속도 %는 기본값과 다른 합연산 효과를 포함한 공식으로 계산한다.
4. N047은 실제 구르기 소비량, N048은 확률 스탯 값을 확인한다. 몇 번의 공격으로 치명타 확률을 확정하지 않는다.
5. N073은 실제 사용하는 캐릭터의 그로기 기능과 게이지 변화를 확인한다. `BP_test_Player`의 Use Groggy Gauge는 읽기 점검 당시 false였으며 이 콘텐츠 작업에서 변경하지 않았다.
6. PIE를 종료하고 새로 시작했을 때 이전 플레이의 효과가 남지 않는지 확인한다. N016·N034의 세트 보너스는 이번 묶음의 확인 대상에 포함하지 않는다.

2026-10-04 사용자가 배치와 실제 획득을 확인했다. 시험한 N번호·캐릭터·맵과 전후 스탯 수치는 아직 기록되지 않았다. 나머지 확인 단계는 대기 중이다. 재로딩·설정·카탈로그 검사와 BP Compile만으로 실제 수치·표시·조작 검증이 완료됐다고 판단하지 않는다.

스탯 수치가 필요하면 기존 `Get Final Stat` 노드의 Target에 플레이어를 넣고 Stat Type을 지정해 획득 전후 출력한다. 원인 분석에는 `Get Stat Breakdown`을 사용한다. N043은 Attack Power에 Flat +4를 더한다. 다른 배율·제한이 없는 경우 최종값도 +4이며, 배율이 있는 경우 최종 차이는 공식을 따른다. 기본 스탯 자산/CDO 값과 실행 중 최종값을 혼동하지 않는다.

## 스크립트 실행

프로젝트 루트의 PowerShell에서 실행한다. 기존 에셋은 덮어쓰지 않고 명세와 맞는지 검사한다. 생성하려면 아래 명령의 `--check`만 제거한다.

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" -run=pythonscript "-script=$taskProject/Scripts/Relics/create_relic_batch.py --check" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

검사 범위: 원본 PNG 32×32 RGBA/해시, 132개 아이콘 설정, 첫 9개 DA의 ID·티어·수정치·참조, 픽업 BP Compile·부모·DA·스프라이트 참조, 전체 카탈로그 오류. 보고서는 `Saved/Relics/batch1_check.json`에 기록한다.

원본 PNG는 별도 공유받아 `ArtSource/Items/Relics/Icons_132/png32/`에 둔다. 원본이 없으면 이 스크립트의 해시 검사를 실행할 수 없다. **ArtSource를 Git에 추가하거나 GitHub에 올리지 않는다.** 게임에 임포트한 `.uasset` 콘텐츠와 제작 원본은 구분한다.

## 두 번째 묶음 — 대표 효과 7종

N001~N006 및 N010의 개별 효과와 S01/S02/S03의 2세트 기본 효과를 구현했다. N004는 `Active/N004/BP_Pickup_N004`, 나머지는 `Passive/N번호/BP_Pickup_N번호`에 있다. 경로 루트는 `Content/Game/Objects/Items/Relics`이며 첫 스탯 묶음과 같은 기준을 사용한다.

- DA: `Content/Game/Objects/Items/Relics/Active|Passive/Nxxx/Data/DA_Relic_Nxxx`
- 실행 BP: `Content/Game/Objects/Items/Relics/Active|Passive/Nxxx/Runtime/BP_Relic_Nxxx`(맵 배치 대상 아님)
- 픽업 스프라이트: `Content/Game/Art/Items/Relics/Active|Passive/Sprites/SPR_Relic_Nxxx`
- N001: 일반 적중 시 3초 화상, 1초마다 큰 공격력/주문력의 12%, 발동 간격 4초. 같은 화상 갱신, 추가 피해 연쇄 차단.
- N002: 일반 공격으로 처치 시 반경 150cm의 다른 적에게 큰 공격력/주문력 50% 화염 피해, 간격 4초, 벽 차단.
- N003: 일반 적중 시 2초 동안 10% 둔화, 간격 5초. 같은 효과는 중첩하지 않고 시간 갱신.
- N004: 실제 액티브 장착 후 기존 E/R 슬롯으로 사용. 전방 450cm·전체 60도 원뿔, 큰 공격력/주문력 90% 마법 피해와 1초 속박. 마나 8, 쿨다운 18초. 빈 범위에서도 전달받은 액션을 종료하며 비용을 이중 차감하지 않는다.
- N005: 일반 공격으로 처치 시 스태미나 6, 간격 2초.
- N006: 8초마다 600cm 안에 보이는 살아 있는 적이 있으면 마나·스태미나 각 6. 여러 적이 있어도 1회, 적이 없으면 건너뛰며 다음 회복을 비축하지 않는다.
- N010: 획득 시 현재 최대 체력의 10% 보호막을 1회 지급. 소모 후 자동 재지급하지 않는다.

범위 효과는 XY 평면과 기존 월드 장애물 충돌을 사용한다. 세트는 실제 보유·장착한 인스턴스를 확인한다.

- S01(N001+N002): 일반 처치 시 반경 180cm에 100% 화염 피해, 간격 5초. N002의 개별 폭발과 독립적으로 적용한다. 실행 그래프는 N002에 있다.
- S02(N003+실제 장착 N004): 일반 적중 시 60% 마법 추가 피해와 3초·15% 둔화, 간격 4초. N003과 합산하면 25%, 각 효과의 시간이 끝나면 해당 부분만 제거한다. 실행 그래프는 N003에 있다.
- S03(N005+N006): 일반 처치 시 최대 체력 3%·마나 8 회복, 간격 4초. N005의 개별 스태미나 회복과 독립적으로 적용한다. 실행 그래프는 N005에 있다. **회복력은 스테이지 클리어 회복용 스탯이므로 유물·세트 회복에 배율을 적용하지 않는다.** 클리어 회복 시스템과 구체 공식은 친구 담당이다.

유물 해제·소유자 종료 시 자신이 등록한 구독·타이머·DOT·둔화·보호막만 정리한다. 캐릭터·공통 시스템·C++·입력 설정은 변경하지 않았다. 고유 VFX는 아직 제작하지 않았다.

## 두 번째 묶음 검증 결과

2026-10-04 저장 후 별도 프로세스의 `--check`에서 오류 0·경고 0으로 BP 컴파일·참조·전체 카탈로그 검사가 통과했다. 두 임시 PIE 검사는 총 **128개 체크 성공·실패 0**, 정상 종료했다.

- `Saved/Relics/batch2_pie.json`: 32개 체크. 처치 회복·화상 틱·Pause·만료·보호막 소모·소유자 종료 정리.
- `Saved/Relics/batch2_sets_ranges_pie.json`: 96개 체크. 범위 경계·벽 차단·세트 실제 장착 조건·둔화 합산/만료·추가 피해 연쇄 차단·액티브 비용/쿨다운/종료·주기 회복·S03 기본 회복.
- 예: 큰 공격력/주문력이 30이면 N001은 실제 피해 정수 내림으로 틱당 3(총 9), N004는 27이다. 스탯·저항이 바뀌면 기존 피해 공식을 따른다.
- 생성기 JSON의 `gameplay_tested=false`는 생성기 자체가 실제 플레이를 수행하지 않음을 뜻한다. 별도 PIE 보고서와 구분한다. 친구 담당인 회복력의 스테이지 클리어 연결과 VFX·사람의 화면/입력·최종 패키지는 이번 검사에 포함하지 않았다.

검사에서는 저장하지 않는 임시 맵과 공개 API로 만든 시험 액터만 사용한다. 일반 PIE 검증에서는 사용자가 변경한 `Test_Level.umap`과 캐릭터 에셋을 저장하거나 되돌리지 않는다. 위 폴더 통일에서 사용자가 승인한 시험 픽업 제거만 예외다. 총 신규 에셋은 187개, 개별 핵심 효과는 16종까지 구현했으며 전체 132종 완료를 의미하지 않는다.

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" -run=pythonscript "-script=$taskProject/Scripts/Relics/create_effect_relic_batch.py --check" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

실제 효과 재검증은 아래 스크립트를 각각 `-ExecutePythonScript`로 실행한다. 통과 후에는 새로운 동작 변경이나 실패가 있을 때 필요한 검사만 반복한다.

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" "-ExecutePythonScript=$taskProject/Scripts/Relics/test_effect_relics_pie.py" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" "-ExecutePythonScript=$taskProject/Scripts/Relics/test_relic_sets_ranges_pie.py" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

편집기를 이미 열어 둔 상태라면 외부에서 저장한 BP를 다시 읽고 PIE를 새로 시작한 뒤 픽업을 배치해 확인한다. N004는 액티브 슬롯 획득·장착을 확인하고, 세트는 위 구성품을 모두 갖춘 뒤 시험한다. 화면 연출과 조작 확인은 별도 수동 확인 사항으로 남긴다.

## 세 번째 묶음 — 전투 효과 6종

N007·N008·N011·N012·N013·N014의 개별 효과를 기존 공개 노드로 구현했다. 모두 패시브이며 N007/N013은 T1, N008/N011/N014는 T2, N012는 T3다. 맵에 배치하는 대상은 `Content/Game/Objects/Items/Relics/Active|Passive/Nxxx/BP_Pickup_Nxxx`이며 DA·런타임 BP·스프라이트는 두 번째 묶음과 같은 폴더 구조를 사용한다.

- N007 구리 접지못: 일반 적중 시 추가 그로기 피해 3, 간격 3초. HP 추가 피해는 주지 않는다. 기존 경직/그로기 공식을 사용하므로 공격자·대상 스탯의 영향을 받는다.
- N008 전하 포크: 일반 적중 시 적중 대상의 250cm 안에서 가장 가까운 다른 살아 있는 적 1명에게 큰 공격력/주문력 45% 마법 피해, 간격 5초. 벽에 막힌 적은 제외한다. 대상이 없으면 간격을 소비하지 않는다.
- N011 경면 갑판: 받은 피해로 보호막 총합이 양수에서 0이 되면 살아 있는 공격자에게 큰 공격력/주문력 80% 마법 반격, 간격 8초. 일부 보호막만 깨지거나 시간 만료·명시적 제거·소유자 사망이면 발동하지 않는다. 벽 차단을 확인한다.
- N012 수호 말뚝: 12초마다 600cm 안에 보이는 살아 있는 적이 있으면 현재 최대 체력 15% 보호막을 8초 부여한다. 획득 즉시 발동하지 않고 여러 적이 있어도 1회다. 자신의 이전 보호막 핸들만 교체·정리한다.
- N013 독초 표본: 일반 적중 시 4초 동안 1초마다 큰 공격력/주문력 10% 물리 DOT, 간격 5초. 적용 시 피해 기준을 기록하며 소유자 종료 시 자신의 DOT만 정리한다.
- N014 뿌리 압착기: 일반 적중 시 0.6초 속박, 간격 8초. 강인함을 적용한다. 속박은 대상의 공통 CC 만료 경로가 정리한다. 공통 CC는 다른 출처와 합쳐질 수 있으므로 소유자 종료 때 대상의 공용 속박을 강제로 제거하지 않는다.

추가 피해는 치명타·흡혈·다른 유물 적중 효과를 다시 발동하지 않는다. 아이템이 소유한 구독·타이머·보호막·DOT는 해제/소유자 종료 경로에서 정리한다. **S04/S05/S06 세트 효과와 고유 VFX는 아직 구현하지 않았다.** 캐릭터·공통 시스템·C++·HUD·입력 설정은 변경하지 않았다.

## 세 번째 묶음 검증 결과

저장 후 별도 Unreal 프로세스의 `--check`에서 BP 컴파일·참조·티어·ID·전체 카탈로그 검사가 통과했다. 2026-10-05 임시 PIE 검사에서 **142개 체크 성공·실패 0**, 프로세스 종료 코드 0을 확인했다.

- 에셋 재로딩: `Saved/Relics/batch3_check.json`, `Saved/Logs/RelicBatch3Check.log`.
- 실행 검증: `Saved/Relics/batch3_pie.json`, `Saved/Logs/RelicBatch3PIE.log`.
- 발동 간격, 추가 그로기, 연쇄 공격의 최근접/거리/벽 판정, 보호막 파괴 원인과 반격, 주기 보호막·만료·타이머 정리, 물리 DOT·Pause·4틱·정리, 속박·만료를 검사했다. 큰 공격력/주문력 30인 시험에서 N008은 정수 내림으로 13, N011은 24, N013은 틱당 3이었다.
- 보호막 종료 정리는 소유자 파괴 중 `On Shield Changed`의 현재량 5·변화량 -15로 확인했다. 파괴가 끝난 컴포넌트의 값은 검사 근거로 삼지 않는다.

시험 액터 설정 검사도 체크 수에 포함한다. 저장하지 않는 임시 맵과 공개 API를 사용했으며 사용자 `Test_Level.umap`을 덮어쓰지 않았다. 두 번째·세 번째 묶음 합계는 270개 체크다. 신규 유물 에셋은 **211개**(텍스처 132·DA 22·픽업 22·스프라이트 22·런타임 BP 13), 개별 핵심 효과 구현은 **22/132종**이다. 실제 캐릭터 조작·화면 연출·전체 세트·패키지 검증은 별도다.

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" -run=pythonscript "-script=$taskProject/Scripts/Relics/create_relic_combat_batch.py --check" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" "-ExecutePythonScript=$taskProject/Scripts/Relics/test_relic_combat_pie.py" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

## 네 번째 묶음 — 확정 패턴 확장 15종

패시브 13개와 액티브 2개를 기존 제작 함수와 공개 노드로 구현했다. N018/N035/N040은 T2, 나머지는 T1이다. DA·런타임 BP·픽업·스프라이트 경로는 두 번째 묶음과 같다. 맵에는 `Content/Game/Objects/Items/Relics/Active|Passive/Nxxx/BP_Pickup_Nxxx`를 배치한다.

- N017: 일반 적중 시 추가 그로기 4, 간격 4초.
- N018: 일반 치명타 적중 시 추가 그로기 8, 간격 4초. 그로기는 기존 경직/그로기 공식을 따른다.
- N033: 일반 치명타 적중 시 마나 3 회복, 간격 2초.
- N035: 일반 직접 피해로 처치 시 최대 체력 2% 회복, 간격 4초.
- N040: 체력 50% 이하에서 일반 적중 시 최대 체력 2% 회복, 간격 5초.
- N049: 일반 적중 시 체력 1 회복, 간격 6초.
- N050: 일반 직접 피해로 처치 시 스태미나 8 회복, 간격 3초.
- N053: 일반 적중 시 큰 공격력/주문력 25% 물리 추가 피해, 간격 5초.
- N056: 일반 치명타 적중 시 4초 동안 매초 큰 공격력/주문력 15% 물리 DOT, 간격 6초. 적용 시 피해 기준을 기록한다.
- N063: **체력 50% 이하에서 일반 직접 피해로 처치 시 최대 체력 2% 회복, 간격 8초.** 승인한 변경을 구현했으며 자동 체력 재생은 없다.
- N065: 일반 치명타 적중 시 큰 공격력/주문력 20% 물리 추가 피해, 간격 2초.
- N067: 일반 치명타 적중 시 보호막 6을 4초 부여, 간격 6초. 자신의 보호막 핸들만 종료 시 정리한다.
- N074: 마나 75% 이상에서 일반 적중 시 스태미나 3 회복, 간격 3초.
- N080(액티브): 사용 시 최대 체력 10% 즉시 회복. 마나 10·쿨다운 28초.
- N081(액티브): 사용 시 스태미나 30 즉시 회복. 마나 6·쿨다운 22초.

추가 피해는 치명타·흡혈·다른 유물 적중 효과를 다시 발동하지 않는다. 전투 중 회복에 회복력 배율을 적용하지 않는다. 액티브는 기존 슬롯의 비용·쿨다운 처리를 사용하고 전달받은 액션을 종료한다. **이번 묶음의 세트 단계와 고유 VFX는 미구현이다.** 캐릭터·공통 시스템·C++·HUD·입력 설정은 변경하지 않았다.

## 네 번째 묶음 검증 결과

2026-10-05 저장 후 별도 Unreal 프로세스에서 재로딩·BP 컴파일·참조·ID·티어·전체 카탈로그 검사에 통과했다. 재사용 함수를 바꾼 두 번째·세 번째 묶음도 재로딩 검사에 통과했다. 기존 에셋을 재생성하지 않았다.

- 생성/재로딩: `Saved/Relics/batch4_create.json`, `Saved/Relics/batch4_check.json`.
- PIE 실행: `Saved/Relics/batch4_pie.json`, `Saved/Logs/RelicBatch4PIE.log`. **359개 체크 성공·실패 0**, 프로세스 종료 코드 0.
- 15개 유물 획득·치명타/처치 조건·체력 50%/마나 75% 경계·발동 간격·그로기·추가 피해 연쇄 차단·DOT 4틱/Pause/만료·소유자 종료 정리·액티브 비용 1회/재사용 차단/액션 종료를 확인했다. 큰 공격력/주문력 30인 시험에서 N053은 7, N065는 6, N056은 틱당 4였다.
- N067은 소유자 파괴 중 공개 보호막 이벤트의 `현재 5, 변화 -6`으로 외부 보호막 5 보존을 확인했다. N063은 기다리는 동안 회복하지 않고 8초 간격이 지난 뒤 일반 처치에만 회복했다.

시험 액터 설정 검사도 체크 수에 포함한다. 저장하지 않는 임시 맵을 사용해 사용자 `Test_Level.umap`을 덮어쓰지 않았다. 신규 유물 에셋은 **271개**(텍스처 132·DA 37·픽업 37·스프라이트 37·런타임 BP 28), 개별 핵심 효과는 **37/132종**이다. 실제 캐릭터 조작·화면 연출·전체 세트·패키지 검증은 별도다. ArtSource 추적 없음·ignore 유지, 커밋·푸시·PR 없음.

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" -run=pythonscript "-script=$taskProject/Scripts/Relics/create_relic_expansion_batch.py --check" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" "-ExecutePythonScript=$taskProject/Scripts/Relics/test_relic_expansion_pie.py" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

다음 작업은 S04/S05/S06/S07/S11/S12의 세트 단계·구성품과 나머지 확정 유물 확장이다. N037의 유료 액티브 5회 회복은 유지한다. N009의 투사체 폭·다른 둔화 변경 등 미확정 항목은 임의로 정하지 않는다.

## 다섯 번째 묶음 — 피격·회복 반응과 액티브 15종

패시브 12개와 액티브 3개를 구현했다. N042는 T3, N089/N092/N095/N097/N099/N107은 T2, 나머지는 T1이다. DA·런타임 BP·픽업·스프라이트는 두 번째 묶음과 같은 경로를 사용한다. 맵에는 `Content/Game/Objects/Items/Relics/Active|Passive/Nxxx/BP_Pickup_Nxxx`를 배치한다.

- N039: 직접 체력 피해를 받으면 스태미나 8 회복, 간격 5초.
- N042: 체력 35% 이하에서 일반 적중 시 큰 공격력/주문력 100% 물리 추가 피해와 스태미나 10 회복, 간격 5초.
- N052: 직접 체력 피해를 받으면 보호막 8을 5초 부여, 간격 12초.
- N060: 확률 회피 성공 시 스태미나 10 회복, 간격 5초. 확정 회피는 제외한다.
- N069: 실제 체력 회복량이 양수이면 마나 3 회복, 간격 5초. 최대 체력 동기화·피해·회복량 0인 초과 회복은 제외한다.
- N070: 직접 체력 피해를 받으면 공격자에게 큰 공격력/주문력 45% 물리 반격, 간격 5초. 벽에 막히거나 공격 가능한 대상이 없으면 간격을 소비하지 않는다.
- N075: 물리 직접 체력 피해를 받으면 마나 7 회복, 간격 6초.
- N078(액티브): 반경 150cm의 적에게 0.7초 속박, 자신에게 보호막 10을 4초 부여. 마나 8·쿨다운 20초.
- N084(액티브): 반경 180cm에 큰 공격력/주문력 65% 마법 피해, 마나 10 회복. 스태미나 12·쿨다운 22초.
- N089: 직접 피해로 실제 잃은 체력의 20% 즉시 회복, 간격 6초. 보호막으로 흡수한 양은 제외하며 사망 피해를 되돌리지 않는다.
- N092: 스태미나 75% 이상에서 일반 적중 시 추가 그로기 6, 간격 2초.
- N095: 일반 직접 피해로 처치 시 최대 체력 4% 회복, 간격 4초.
- N097: 일반 적중 시 3초 동안 매초 큰 공격력/주문력 25% 화염 DOT, 간격 6초. 적용 시 피해 기준을 기록한다.
- N099: 일반 적중 시 0.8초 속박, 간격 8초. 기존 강인함 공식을 적용한다.
- N107(액티브): 마나 35 회복, 현재 최대 체력 8% 보호막을 5초 부여. 스태미나 25·쿨다운 24초.

피격 반응은 지속 피해·보호막만 받은 피해·사망을 제외한다. 추가 피해는 치명타·흡혈·다른 유물 적중 효과를 다시 발동하지 않는다. 전투 중 회복에 회복력 배율을 적용하지 않는다. 범위 액티브는 XY 거리와 기존 월드 장애물 충돌을 사용한다. 빈 범위에서도 비용을 한 번 지불하고 액션을 종료한다. 속박은 기존 공통 CC의 만료 경로에 맡기며 다른 출처의 속박을 강제로 제거하지 않는다. **이번 묶음의 세트 단계와 고유 VFX는 미구현이다.**

## 다섯 번째 묶음 검증 결과

2026-10-05 저장 후 별도 Unreal 프로세스의 재로딩·BP 컴파일·참조·ID·티어·전체 카탈로그 검사에 통과했다. 재사용 회복 함수의 출력 핀 선택을 추가한 뒤 네 번째 묶음도 재로딩 검사에 통과했다. 기존 저장 에셋을 재생성하지 않았다.

- 생성/재로딩: `Saved/Relics/batch5_create.json`, `Saved/Relics/batch5_check.json`, `Saved/Relics/batch4_check.json`.
- PIE 실행: `Saved/Relics/batch5_pie.json`, `Saved/Logs/RelicBatch5PIE.log`. **437개 체크 성공·실패 0**.
- 15종 획득·피격 종류·확률/확정 회피·실제/초과 회복·체력 35%/스태미나 75% 경계·발동 간격·그로기·DOT 3틱/Pause/만료·속박/강인함·범위 경계/벽·빈 범위 액티브·비용 1회/재사용 차단/액션 종료·18개 소유자 등록 해제를 확인했다.
- 큰 공격력/주문력 30인 시험에서 N042 추가 피해는 30, N070은 정수 내림으로 13, N084는 19, N097은 틱당 7이었다. N089는 피해 15에 회복 3, 피해 10에 회복 2였다. 생성 시 정수 입력으로 곱셈 노드가 정수 계산을 선택하는 문제를 발견해 소수 변환을 명시했다. 첫 실패 보고서는 `batch5_pie_initial_failure.json`에 보존했다.
- N052/N078/N107은 소유자 파괴 중 공개 보호막 이벤트의 `현재 5, 변화 -8/-10/-8`로 외부 보호막 5 보존을 확인했다.

시험 액터 설정 검사도 체크 수에 포함한다. 저장하지 않는 임시 맵을 사용했다. 사용자 `Test_Level.umap`의 SHA256은 작업 시작과 같으며 캐릭터·Source·Config·공통 시스템을 수정하지 않았다. 신규 유물 에셋은 **331개**(텍스처 132·DA 52·픽업 52·스프라이트 52·런타임 BP 43), 개별 핵심 효과는 **52/132종**이다. 첫 스탯 묶음 스프라이트 9개는 `S_Relic_Nxxx`, 이후 43개는 `SPR_Relic_Nxxx`다. ArtSource 추적 없음·ignore 유지, 커밋·푸시·PR 없음. 실제 캐릭터 조작·화면 연출·전체 세트·패키지 검증은 별도다.

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" -run=pythonscript "-script=$taskProject/Scripts/Relics/create_relic_reaction_batch.py --check" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" "-ExecutePythonScript=$taskProject/Scripts/Relics/test_relic_reaction_pie.py" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

## 여섯 번째 묶음 — 자원 반응·조건부 버프 11종

패시브 10개와 액티브 1개를 구현했다. N026/N031/N090/N091/N108은 T2, 나머지는 T1이다. DA·런타임 BP·픽업·스프라이트는 두 번째 묶음과 같은 경로다. 맵에는 `Content/Game/Objects/Items/Relics/Active|Passive/Nxxx/BP_Pickup_Nxxx`를 배치한다.

- N024: 마나 25% 이하이면 스태미나 회복 속도 +20%.
- N025: 스태미나 25% 이하이면 마나 회복 속도 +20%.
- N026: 마나/스태미나를 실제 소비하면 반대 자원 5 회복. 두 방향이 4초 간격을 공유한다. 회복·소비량 0·실패·최대치 동기화는 제외한다.
- N029: 직접 피해를 받으면 이동 속도 +15%를 3초 적용, 간격 6초. 보호막에 흡수된 직접 피해도 포함하며 DOT는 제외한다.
- N031: 회피 확률 +5%p. 확률 회피 성공 시 마나 8 회복, 간격 5초. 확정 회피는 제외한다.
- N038: 체력 50% 이하이면 직접 피해 증폭 +10%p. DOT 증폭은 바꾸지 않는다.
- N062: 체력 50% 이하이면 이동 속도 +12%.
- N068: 스태미나 25% 이하이면 스태미나 회복 속도 +35%.
- N090: 피해로 보호막이 전부 깨지면 스태미나 25 회복과 이동 속도 +15%를 3초 적용, 간격 10초. 부분 소모·만료·수동 제거·사망 피해는 제외한다.
- N091: 마나 75% 이상이면 직접 피해 증폭 +15%p. DOT 증폭은 바꾸지 않는다.
- N108(액티브): 공격 속도 +30%·확률 회피 +10%p를 5초 적용. 마나 18·쿨다운 30초. 확정 회피를 부여하지 않는다.

조건부 효과는 획득 즉시와 해당 자원 변화 이벤트에서 갱신한다. 경계는 포함하며 최대치가 달라질 때도 현재 비율을 다시 확인한다. 같은 상태에서는 수정치를 추가하지 않고, 조건이 끝나면 저장한 자신의 핸들만 제거한다. 버프는 Apply Item Stat Modifier로 아이템에 귀속한다. 이동·공속·자원 회복 속도에는 AdditivePercent 12/15/20/30/35를, 회피·직접 피해 증폭에는 Flat 5/10/15를 사용한다. 기존 공식상 다른 합산 수정치가 있으면 합연산을 따른다. N108은 즉시 액션을 끝내되 버프는 아이템 소유로 5초간 유지한다. **이번 묶음의 세트 추가 단계와 고유 VFX는 미구현이다.**

## 여섯 번째 묶음 검증 결과

2026-10-05 생성과 별도 PIE 프로세스 종료 코드 0을 확인했다. 저장 후 재로딩·BP 컴파일·참조·ID·티어·카탈로그 검사에 통과했고, 재사용 함수에 선택 인자를 추가한 다섯 번째 묶음도 재로딩 검사에 통과했다. 기존 유물 에셋을 재생성하지 않았다.

- 보고서: `Saved/Relics/batch6_create.json`, `batch6_check.json`, `batch6_pie.json`, `batch6_final_scope.json`.
- 최초 11종 PIE: **368개 체크 성공·실패 0**, 보고서 `Saved/Relics/batch6_11_pie.json`, 로그 `Saved/Logs/RelicBatch6PIE.log`. 아래 추가 4종 검증과 구분한다.
- 조건부 효과 6종의 경계·획득 즉시 적용·최대치 변경·반복 조건 전환·중첩 방지, N038/N091의 직접 피해/DOT 구분, N026의 실제 소비·공유 간격·회복 연쇄 방지, N031의 확률/확정 회피 구분, N029/N090의 발동·만료·간격·보호막 파괴 원인, N108의 비용 1회·쿨다운·액션 종료·5초 만료·Pause를 확인했다.
- 아이템 소유 버프의 회수와 외부 스탯 보존은 살아 있는 시험 액터에서 장비 컴포넌트를 종료해 확인했다. 소유자 파괴 중 공용 스탯 알림은 생략되므로 그 알림이나 파괴 후 캐시값을 증거로 삼지 않는다. N108은 버프가 남아 있을 때 소유자를 직접 파괴하여 등록 해제를 별도로 확인했다. 총 13개 시험 인스턴스를 종료했다.
- 최초 두 실패는 시험의 정수 내림 경계와 파괴 중 스탯 알림 기대를 고쳐 해소했다. 효과값·공통 피해 계산·캐릭터를 바꾸지 않았다. 시험 보고서는 `batch6_pie_float_fixture.json`, `batch6_pie_cleanup_fixture.json`에 보존했다.

신규 유물 에셋은 **375개**(텍스처 132·DA 63·픽업 63·스프라이트 63·런타임 BP 54), 개별 핵심 효과는 **63/132종**이다. 캐릭터·Source·Config·공통 시스템 변경 없이 사용자 `Test_Level.umap`의 SHA256을 보존했다. ArtSource 추적 없음·ignore 유지, 커밋·푸시·PR 없음. C++를 바꾸지 않아 추가 C++ 빌드는 수행하지 않았다. 사람의 조작·화면 연출·전체 세트·전체 조합·최종 패키지는 미검증이다.

N051/N058/N085/N110의 발동 간격 중 적중 누적 여부는 사용자가 2026-10-05에 미누적으로 확정했고, 아래 추가 구현·검증을 마쳤다.

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" -run=pythonscript "-script=$taskProject/Scripts/Relics/create_relic_resource_batch.py --check" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

```powershell
Get-Content -LiteralPath .\Docs\History\작업_기록_검증.md -Encoding UTF8
$taskProject = (Resolve-Path .).Path
& 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$taskProject/Action_RogueLike.uproject" "-ExecutePythonScript=$taskProject/Scripts/Relics/test_relic_resource_pie.py" -unattended -nop4 -NullRHI -nosound -nosplash -NoLoadStartupPackages
```

## 여섯 번째 묶음 추가 — 적중 카운터 4종

N051/N058은 T1, N085는 T2, N110은 T3이며 모두 패시브다. 기존 제작기와 PIE 검증기에 추가했다. 맵에는 각 `Passive/N번호` 폴더의 `BP_Pickup_N051`, `BP_Pickup_N058`, `BP_Pickup_N085`, `BP_Pickup_N110`을 배치한다.

- N051: 일반 직접 적중 3회마다 마나 5 회복, 발동 간격 3초.
- N058: 일반 직접 적중 3회마다 해당 대상에게 추가 그로기 7, 발동 간격 3초.
- N085: 일반 직접 적중 3회마다 해당 대상에게 위력 70% 물리 추가 피해, 발동 간격 4초.
- N110: 일반 직접 치명타 적중 3회마다 해당 대상에게 위력 160% 마법 추가 피해, 발동 간격 4초. 비치명타는 횟수를 늘리지 않는다.

소유자 전체의 적중 횟수를 기록하며 서로 다른 적 사이에서도 이어진다. **발동 즉시 횟수를 0으로 비우고, 발동 간격 중에는 횟수를 쌓지 않는다. 간격 종료 뒤 새로 3회 적중해야 발동한다.** 간격은 기존 World 시간 노드를 사용한다. DOT·적중 효과를 차단한 추가 피해는 세지 않는다. N085/N110의 추가 피해는 치명타·흡혈·다른 유물 적중 효과를 다시 발동하지 않는다. 등록 해제 시 자신의 전투 이벤트 구독과 카운터를 정리한다. N116 등 별도 누적 유물의 규칙은 이 결정으로 바꾸지 않는다.

15종으로 확장한 여섯 번째 묶음의 저장 후 재로딩·BP 컴파일·ID·티어·참조·카탈로그 검사에 통과했다. 실제 PIE **687개 체크 성공·실패 0**, 생성·PIE 프로세스 종료 코드 0을 확인했다. 보고서는 `Saved/Relics/batch6_create.json`, `batch6_check.json`, `batch6_pie.json`, `batch6_final_scope.json`; 로그는 `RelicBatch6CounterCreate.log`, `RelicBatch6CounterPIE.log`다. 체크 수에는 시험 액터 설정이 포함된다.

새 카운터 검사는 DOT·추가 피해·비치명타 제외, 다른 대상 사이의 카운터, 첫 2회 미발동/세 번째 발동, 발동 간격 중 9회 미누적, 간격 종료 후 다시 3회 필요, 발동 후 초기화와 등록 해제를 확인했다. 위력 30인 시험에서 N085 추가 피해는 21, N110은 48이었으며 N051 마나 5와 N058 그로기 7도 확인했다. 기존 11종의 조건부 버프·자원 전환·액티브 검증을 함께 통과했다.

확정한 규칙은 기획 JS·manifest·DA 설명·엑셀의 유물 목록/연출 제작 목록 12개 셀에 동기화했다. 다른 셀·서식·ZIP 항목은 보존했고 변경 셀의 표시를 확인했다. 이전 11종만 검사한 보고서는 `batch6_11_pie.json`, `batch6_11_final_scope.json`에 보존했다. 현재 신규 유물 에셋은 **391개**(텍스처 132·DA 67·픽업 67·스프라이트 67·런타임 BP 58), 개별 핵심 효과는 **67/132종**이다. 캐릭터·공통 시스템·Source·Config와 사용자 맵 SHA256을 보존했고 ArtSource 추적 없음·ignore 유지, 커밋·푸시·PR 없음을 확인했다. 세트 추가 단계·고유 VFX·사람의 조작·전체 조합·최종 패키지는 별도다.
## 일곱 번째 묶음 — 주기 공격·방어와 액티브 15종

패시브 11종·액티브 4종을 기존 제작 함수와 공개 API로 구현했다. 제작기는 `create_relic_guard_batch.py`, 검증기는 `test_relic_guard_pie.py`다. 맵에는 기존 구조 `Active|Passive/N번호/BP_Pickup_N번호`를 배치한다. N071은 기본 스탯 DA만 사용하고 빈 Runtime BP를 만들지 않는다. 위력은 공격력과 주문력 중 큰 값이다.

- N027: 마나·스태미나 각각 80% 이상이면 10초마다 최대 체력 12% 보호막 6초. 주변 적 조건 없음.
- N028: 10초마다 벽에 막히지 않은 최근접 적 600cm에 위력 35% 마법 피해.
- N037(액티브): 사용 후 1~5초에 총 5회 최대 체력 3% 회복·반경 220cm 위력 60% 마법 피해. 마나 22·쿨다운 32초. 액션은 즉시 종료하고 이동·다른 공격 가능.
- N055: 10초마다 최근접 적 600cm에 3초간 매초 위력 15% 화염 DOT. 벽으로 막힌 적 제외.
- N061: 피해로 보호막이 전부 깨지면 반경 120cm 위력 45% 마법 피해, 간격 10초.
- N071: DamageOverTimeReduction Flat 15. 표시 “받는 지속 피해가 15% 감소한다.” 유지, 공허는 공통 특성에 따라 감소 우회.
- N082(액티브): 이동 속도 +20%·새 기절/속박 면역 3초. 스태미나 10·쿨다운 20초. 기존 CC 해제 없음.
- N086: 일반 직접 적중 시 맞은 적 중심 250cm의 가장 가까운 다른 적 1명에게 위력 55% 마법 피해, 간격 4초. 처치한 공격에서도 연쇄. N008 생존 조건은 변경하지 않음.
- N088: 8초마다 반경 250cm에 살아 있고 벽에 막히지 않은 적 2명 이상이면 위력 85% 마법 범위 피해.
- N100: 12초마다 600cm 안에 적이 있으면 새 기절/속박 면역 2초. 기존 CC 해제 없음.
- N104(액티브): 최대 체력 25% 보호막 8초·슈퍼아머 3초. 마나 14·쿨다운 28초. 경직 면역이며 기절/속박 면역과 구분.
- N109(액티브): 최대 체력 20% 즉시 회복·새 기절/속박 면역 2초. 마나 20·쿨다운 32초.
- N111: 확률 회피 시 위력 150% 마법 반격·최대 체력 15% 보호막 6초, 간격 6초. 살아 있고 벽에 막히지 않은 공격자에게 반격할 수 있을 때만 보호막/간격 적용.
- N112: 피해로 보호막이 전부 깨지면 반경 230cm 위력 230% 마법 피해·기절 1초, 간격 14초. 피격 처리 뒤 아이템 소유 0.001초 타이머에서 실행하고 Applied 결과에만 기절 적용.
- N115: 7초마다 최근접 적 600cm의 위치를 고정하고 0.6초 뒤 반경 180cm 위력 180% 화염 피해. 고유 경고 표식 VFX는 아직 연결하지 않음.

추가 피해의 적중 효과·치명타·흡혈 연쇄를 차단한다. 회복력 배율을 전투 중 회복에 적용하지 않는다. 액티브 비용은 공통 경로에서 한 번만 지불하고 전달받은 액션을 종료한다. 지속 효과는 아이템 소유 타이머/효과로 유지하며 해제·소유자 종료 시 자체 구독과 효과를 정리하고 외부 출처를 보존한다. 세트 추가 단계·고유 VFX는 이번 핵심 효과 구현과 구분한다.

## 일곱 번째 묶음 검증 결과

2026-10-05 전체 82종·450개 에셋의 저장 후 재로딩·BP 컴파일·참조·ID·티어·카탈로그 검사 성공. 구성은 텍스처 132·DA 82·픽업 82·스프라이트 82·런타임 BP 72다. 데이터형 10종, 패시브 71종·액티브 11종이다.

- 최종 PIE `Saved/Relics/batch7_pie.json`: **677개 체크 성공·실패 0**. 로그 `RelicBatch7PIEFinal.log`. 체크 수에는 시험 액터 설정이 포함된다.
- 기존 세트/범위 `batch2_sets_ranges_pie.json` 96개·전투 `batch3_pie.json` 142개 회귀 검사 모두 성공. 로그 `RelicBatch7PreviousSetsPIE.log`, `RelicBatch7PreviousCombatPIE.log`. 프로세스 종료 코드 0 확인.
- N037의 1~5초 5회·이동하는 효과 중심·즉시 액션 종료, N071 실제 DOT/공허, N086 처치 연쇄·최근접 단일 대상, N111 벽/사망 조건, N112 실제 적용 뒤 기절, N115 고정 위치·지연을 확인했다. 범위·벽·자원 경계·비용 1회·쿨다운·Pause·만료·해제/소유자 종료와 외부 효과 보존을 검사했다.
- 전용 타이머 첫 지연은 `Time + InitialStartDelay`다. 기존 N006/N012와 새 제작기의 중복 첫 지연을 `InitialStartDelay=0`으로 수정했다. 시작부터 적이 있는 장면에서 N006 첫 8초·N012 첫 12초를 확인했다. 기존 에셋 중 두 Runtime BP만 수정했으며 원본은 `Saved/Relics/batch7_before`에 보존했다.
- 시험 시작 프레임 문제는 월드 2초 워밍업 뒤 획득하는 방식으로 고쳤다. N112의 없는 출력 핀과 재진입 문제를 수정하고 임시 진단 노드를 제거한 최종 재로딩도 성공했다. 효과 수치와 공통 시스템은 변경하지 않았다.

근거: `Saved/Relics/batch7_create.json`, `batch7_check.json`, `batch7_reload_all.json`, `batch7_final_scope.json`; 최종 로그 `Saved/Logs/RelicBatch7FinalReload.log`. 기획 JS와 엑셀 승인 보충 설명 15개 셀을 동기화했다. 게임 표시 효과·영어 외형/연출 프롬프트·다른 셀·서식·ZIP 항목을 보존하고 미리보기를 확인했다(`batch7_plan_check.json`).

개별 핵심 효과 **82/132종**, 로컬 표기 **0.2.0-relics-batch-7**. 캐릭터·공통 시스템·C++·Source·Config·사용자 맵과 나머지 기존 에셋을 보존했다. ArtSource 추적 0·ignore 유지, nsh에서 커밋·푸시·PR 없음. C++ 변경이 없어 추가 빌드를 반복하지 않았다. 사람의 화면/입력·전체 세트/조합·고유 VFX·최종 패키지는 별도다.

검사 실행: 루트 검증 파일을 먼저 읽고, 기존 README 명령의 생성기에 `create_relic_guard_batch.py --check`, PIE 스크립트에 `test_relic_guard_pie.py`를 사용한다. `--check`는 저장된 에셋을 검사하며 재생성하지 않는다.

## 여덟 번째 묶음 — 첫 적중·충전·저체력 반응 13종

2026-10-05 패시브 13종을 기존 제작 함수와 공개 AR API로 구현했다. 제작기는 `create_relic_response_batch.py`, 검증기는 `test_relic_response_pie.py`다. 맵에는 각 `Passive/N번호/BP_Pickup_N번호`를 배치한다. 위력은 공격력과 주문력 중 큰 값이다.

- N019: 소유자 전체 일반 직접 적중 4회마다 대상 위치 반경 220cm 위력 90% 물리 피해·추가 그로기 10. 간격 6초 중 미누적, 종료 후 새 4회 필요. 아이템 소유 0.001초 예약에서 피해를 처리하고 실제 적용 결과에 그로기를 적용한다.
- N020: 살아 있는 적이 150cm 안에 있으면 이동 속도 +10%. 벽 너머도 포함. 획득 즉시와 아이템 소유 0.1초 타이머에서 확인하고 반복 중첩 없이 자기 수정치만 제거한다.
- N021: 적당 첫 일반 직접 적중에 위력 25% 물리 추가 피해. 소프트 참조로 대상을 기록하고 해제 시 비운다.
- N036: 한 번의 실제 마나 소비 10 이상이면 6초 안의 다음 일반 직접 적중에 위력 60% 마법 피해. 충전 1개·조건 재충족 시 시간 갱신. 발동 후 5초 동안 새 충전 금지.
- N041: 체력 35% 이하 진입 시 최대 체력 15% 보호막 6초, 간격 20초. 획득 당시 저체력이면 발동. 이후 기준 위로 회복한 뒤 재진입해야 하며 저체력 유지나 간격 종료만으로 반복하지 않는다. 살아 있을 때만 발동한다.
- N054: 적중 전 체력이 최대이면 위력 35% 마법 추가 피해, 대상당 1회. 적중 후 체력에 실제 체력 피해를 더해 판정하며 보호막과 무관하다. 보너스가 발동한 대상만 기록하므로 처음 체력이 줄어 있어도 나중에 전부 회복하면 가능하다.
- N064: 600cm 안에 살아 있는 적이 있고 직접 피해를 4초간 받지 않았으면 10초마다 마나 10 회복. 벽 너머도 포함. 보호막에 흡수된 직접 피해는 무피격 조건을 초기화하고 DOT는 제외한다.
- N066: N054와 같은 체력 판정/대상 기록으로 스태미나 5 회복, 대상당 1회. 전부 회복한 뒤 처음 조건을 만족하는 경우도 허용한다.
- N076: 600cm 안에 살아 있는 적이 있으면 10초마다 강화 1개 준비. 다음 일반 직접 적중에 위력 40% 마법 피해. 충전은 10초 유지하며 누적하지 않는다.
- N094: 600cm 안에 살아 있는 적이 있고 직접 피해를 6초간 받지 않았으면 8초마다 보호막 15를 6초 부여. 벽 너머도 포함. 보호막에 흡수된 직접 피해는 무피격 조건을 초기화하고 DOT는 제외한다.
- N096: 직접 체력 피해의 속성을 6초간 저장하고 다음 일반 직접 적중에 위력 90% 추가 피해. 충전은 1개, 새 피격이면 최신 속성·6초로 갱신. 발동 후 6초 동안 새 충전 금지.
- N113: 적중 대상 중심 300cm의 최근접 다른 적 최대 2명에게 위력 100% 물리 피해, 간격 4초. 처치한 공격도 연쇄. 벽에 막힌 대상은 제외하고 적격 대상이 없으면 간격을 소비하지 않는다.
- N114: 체력 30% 이하 진입 시 최대 체력 30% 보호막 8초·체력 10% 회복, 간격 30초. N041과 같은 최초 획득/재진입 정책이며 살아 있을 때만 발동한다. 회복력 배율을 적용하지 않는다.

아이템 귀속 타이머·수정치와 자체 이벤트 구독·보호막·대상 기록은 해제/소유자 종료에서 정리한다. 추가 피해의 적중 효과·치명타·흡혈 연쇄는 차단한다. 기존 도우미에 선택적인 속성·제외 대상·최근접 변수 이름·벽 검사·그로기 입력을 추가하고 기본값은 유지했다. 기존 에셋·캐릭터·공통 시스템·C++는 수정하지 않았다.

## 여덟 번째 묶음 검증 결과

- `Saved/Relics/batch8_create.json`, `batch8_check.json`: 신규 DA/BP/픽업/스프라이트 52개 저장·컴파일·카탈로그 성공.
- `batch8_pie.json`: **135개 체크 성공·실패 0**, 로그 `Saved/Logs/RelicBatch8PIEVerified.log`, 프로세스 종료 코드 0. 반복 fixture 스탯 설정을 체크 수에 넣지 않았다.
- 첫 대상/다른 대상·적중 전 최대 체력 복원·보호막·전부 회복한 이후 기회, 충전 소비 조건/갱신/소모/만료/간격 중 미충전·저장 속성의 실제 피해, 저체력 최초 획득/경계/재진입/간격/사망/회복력 제외, 거리 150/151 및 600cm·벽 너머 조건, DOT와 보호막 직접 피해의 무피격 판정, N019 새 4회/범위/그로기/예약 취소, N113 처치 공격/최근접 2명/벽/간격을 확인했다.
- 초기 시험 함수 인자와 임시 정적 벽을 옮기려던 시험을 수정했다. 유물 에셋은 최초 생성 상태를 유지했다. 실패 근거는 `batch8_pie_initial_fixture.json`, `batch8_pie_static_wall_fixture.json`에 보존했다.
- `batch8_reload_all.json`: 전체 **95종·502개 에셋**의 재로딩·BP 컴파일·ID·티어·참조·카탈로그 성공. 텍스처 132·DA 95·픽업 95·스프라이트 95·런타임 BP 85, 데이터형 10종. 전체 패시브 84·액티브 11이다. 로그 `RelicBatch8ReloadAll.log`.
- 기획 JS와 엑셀의 승인 보충 설명 33개 셀을 동기화했다. 효과 본문·영어 외형/연출 프롬프트·다른 값·서식·ZIP 항목은 보존하고 변경 표시를 확인했다. 근거 `batch8_plan_check.json`, 백업 `batch8_plan_before.xlsx`.
- `batch8_final_scope.json`: 기존 콘텐츠/맵 495개 해시 보존, Source/Config 로컬 diff 없음, ArtSource 추적 0·ignore 유지, nsh·Python AST·git diff --check 성공. 커밋·푸시·PR 없음. C++를 바꾸지 않아 빌드와 이미 통과한 전체 PIE를 반복하지 않았다.

8번째 묶음 완료 당시 핵심 효과 **95/132종**, 잔여 37종. 로컬 표기 `0.2.0-relics-batch-8`이며 팀 VERSION은 그대로다. 세트 추가 단계·고유 VFX·사람의 화면/입력·전체 조합·최종 패키지는 별도다. 다음은 정지 조건·대상별 카운터·누적 자원 효과이며 미확정 규칙을 먼저 확인한다.

검사 실행: 루트 검증 파일을 먼저 읽고 기존 README 명령의 생성기를 `create_relic_response_batch.py --check`, PIE 스크립트를 `test_relic_response_pie.py`로 지정한다. `--check`는 저장된 에셋을 검사하며 재생성하지 않는다.


## 9~13번째 묶음 일괄 기록

9번째 N093/N116/N117/N118/N122/N124/N130: 대상별 카운터, 1회 충전 보관과 자동 발동, 처치 공속·보호막, 실제 회복 누적 등 7종. PIE 110개 체크 성공. N022/N072는 이동 입력 대신 새 조건으로 재기획해 10번째 묶음에서 무피격 3초 강화·마나 50% 이하 회복으로 구현했고 PIE 40개 체크가 성공했다.

11번째 N123/N125/N126/N128/N129/N132: T4 패시브 6종, 반격 가능 조건·새 피격 재준비·전체 실드 피해 파괴·간격 중 미누적·처치 위치 파동. PIE 128개 체크 성공. 12번째 N057/N098/N119: 둔화 10%/15%·합산, 이동 가능한 취소형 폭풍 1~5초. PIE 104개 체크 성공.

13번째 N083/N106/N127: 평면 최대 사거리 뒤 첫 벽 충돌점에 배치. 범위 중심은 충돌점, LOS 시작은 시전자 방향 0.5cm 뒤. 액션을 즉시 끝내며 아이템 귀속 장판만 유지한다. PIE 223개 체크 성공. 각 묶음의 저장·재로딩·범위 보호 근거와 확정 수치는 `Saved/Relics/batch9~13_*.json` 및 상세 기록에 있다.

## 14번째 묶음 — 마지막 16종 완료

2026-10-06 신규 16종의 핵심 효과를 구현해 총 132/132종이다. 제작기는 `create_relic_projectile_batch.py`, PIE 검증기는 `test_relic_response_pie.py --batch14`다. 픽업은 위 개별 Active/Passive 폴더 구조로 배치하고, 투사체/독안개 Actor는 유물 사용 시 자동 생성하므로 맵에 직접 배치하지 않는다.

- N009 폭풍 코일: 조준 방향 650cm에 폭 60cm의 벼락을 즉시 쏘아 경로의 적에게 위력의 180% 마법 피해와 추가 그로기 피해 12를 준다. 벽에 막힌다.
- N015 맹독 향로: 조준 위치 450cm 안에 4초간 반경 200cm의 독안개를 만든다. 1~4초에 매초 위력의 40% 물리 지속 피해를 준다. 안에 있는 적은 이동 속도가 15% 감소하며 나가거나 장판이 끝나면 해제된다. 이동·공격 가능, 벽에 막히면 벽 충돌점에 생성된다.
- N023 포획 쇠뇌: 전방 650cm에 관통하지 않는 포획 화살을 발사한다. 처음 맞은 적에게 위력의 200% 물리 피해를 주고 2초 동안 속박한다.
- N030 작은 납골함: 직접 피해로 적을 처치하면 유령탄 한 발이 주변 350cm 안의 가장 가까운 다른 적에게 날아가 위력의 65% 마법 피해를 준다. 발동 간격 4초.
- N032 혼불 랜턴: 주변 600cm 안에 적이 있을 때 6초마다 유령탄 2발을 발사한다. 가까운 서로 다른 적을 우선하며 각 탄환은 위력의 75% 마법 피해를 준다.
- N059 길 잃은 추: 주변 600cm 안에 적이 있을 때 9초마다 가장 가까운 적에게 느린 돌탄을 발사해 위력의 45% 물리 피해를 준다.
- N077 주머니 투석구: 전방 부채꼴 300cm에 돌 조각 3개를 던진다. 각 조각은 처음 맞은 적에게 위력의 35% 물리 피해를 준다.
- N079 얼음 먹물병: 전방 400cm에 잉크탄을 발사한다. 처음 맞은 적에게 위력의 100% 마법 피해를 주고 이동 속도를 3초 동안 10% 낮춘다.
- N087 갈라진 수정 렌즈: 치명타 적중 시 대상 방향의 좌우 15도로 파편탄 2발을 동시에 발사한다. 최대 450cm까지 날아가며 각 탄환은 처음 맞은 적에게 위력의 45% 마법 피해를 준다. 발동 간격 5초.
- N101 접이식 연발 쇠뇌: 전방 600cm에 관통 화살 3발을 부채꼴로 발사한다. 각 화살은 적 한 명당 한 번, 위력의 80% 물리 피해를 준다.
- N102 번갯불 약병: 조준 방향 600cm의 첫 적에게 즉시 벼락을 쏜다. 직전 적중 위치 250cm 안의 최근접 미방문 적으로 최대 3회 전해지며 각 적에게 위력의 90% 마법 피해를 준다. 처치한 공격도 연쇄하고 벽에 막힌다.
- N103 부식의 잉크주사기: 전방 450cm에 잉크탄을 발사해 처음 맞은 적에게 위력의 60% 물리 피해를 준다. 이어 5초 동안 매초 위력의 40% 물리 지속 피해를 준다.
- N105 삼면 별나침반: 주변 500cm 안의 가까운 적 최대 3명에게 별빛 탄환을 발사한다. 각 탄환은 위력의 140% 마법 피해를 준다.
- N120 심판의 저울: 조준 방향 700cm의 첫 적에게 즉시 위력의 320% 공허 피해를 준다. 이 공격의 직접 결과로 처치하면 마나 15와 스태미나 20을 회복한다. 지형 벽에 막힌다.
- N121 롱고미니아드: 조준 방향 900cm를 관통하는 성창을 쏜다. 적마다 위력의 360% 물리 피해와 추가 그로기 피해 25를 주며, 1초 동안 속박한다.
- N131 피 흘리는 성창: 조준 방향 700cm에 성창을 던진다. 경로의 적에게 위력의 250% 물리 피해를 주고 4초간 매초 위력의 70% 물리 지속 피해를 준다. 자신은 최대 체력의 15%를 즉시 회복한다.

확정 판정은 N009 폭 60cm, 나머지 탄/화살/창 지름 20cm다. 일반 900cm/s·유령/별빛 700·N059 돌 350. N009/N102/N120은 즉시 판정. N077 -20/0/+20°, N101 -15/0/+15°, N087 -15/+15° 동시 발사. 추적 탄은 대상 사망/삭제 때 소멸하고 N059는 발사 방향을 유지한다. 공허 포함 모든 공격은 지형 벽에 막힌다. N015는 독 속성을 추가하지 않고 기존 물리 DOT·스탯 둔화를 사용한다. 자체 추가 피해의 적중 효과·치명타·흡혈 연쇄를 차단한다.

신규 77개 에셋은 Runtime BP/DA/픽업/스프라이트 각16개, 투사체 Actor BP 12개·독안개 Actor BP 1개다. 총 663개: 텍스처132·DA132·픽업132·스프라이트132·Runtime BP122·Actor BP13. 스탯형 10종은 기본 런타임을 유지한다. Actor BP는 개별 유물 Runtime 폴더에 있으며 공통 캐릭터/C++/시스템은 수정하지 않았다.

- 전체 132종 저장 후 재로딩·BP 컴파일·아이콘/스프라이트/픽업/런타임 참조·ID/티어·카탈로그 성공. `batch14_reload_all.json`, `RelicBatch14ReloadAll2.log`: 오류0·경고0.
- unsaved·화면 없는 PIE 321개 체크 성공. 비용 1회·쿨다운·즉시 액션 종료, 실제 이동 속도/거리·팬·관통·그로기/속박/DOT, 벽, 연쇄 처치·공허 환급, 독안개 출입/종료, 추적 대상 이동/삭제, Pause, 유물 해제·비행 중 소유자 종료를 확인했다. `batch14_pie.json`, `RelicBatch14PIEFinal2.log`.
- 기존 보호 파일813개(콘텐츠/맵631·Source/Config182) SHA-256 동일, 신규 유물 에셋77개만 추가. Source/Config 로컬 변경 없음, ArtSource ignore·추적0, nsh·Python AST·Node 문법·Git whitespace 검사 성공. `batch14_final_scope.json`.
- 기획표 승인 효과/보충/관련 연출 재생 설명99개 셀을 일괄 동기화했다. 영어 외형·연출 프롬프트, 다른 값·서식·ZIP 항목을 보존했다. 기존 파일이 열려 있어 원본 v1.0은 유지하고 `유물_재기획_v1.1_132종.xlsx`로 저장했다. `batch14_plan_check.json`.

현재 완료는 개별 핵심 효과다. S01/S02/S03의 기존 2개 단계 외 세트 추가 단계, 고유 시각 연출, 사람의 입력/화면, 전체 유물 조합과 최종 패키지는 다음 작업이다. 커밋·푸시·PR은 없으며 팀 VERSION은 `0.1.3-alpha.1` 그대로다.

반복 범위 검사는 `check_relic_scope.py --baseline Saved/Relics/batchNN_before/protected_files.json --expected-new COUNT`로 실행한다. 현재 묶음은 NN=14·COUNT=77이며 실행 전 루트 검증 파일을 먼저 읽는다. 개인 `$rog-relic-batch` 스킬에는 기존 제작·검증·실패 조사·기록 경로를 묶었다.


## 작은 세트 전체 단계 완료 — 2026-10-06

S04~S12의 21개 단계를 추가해 기존 S01~S03와 함께 **12세트·24단계**의 핵심 효과를 연결했다. 생성기는 `create_relic_sets.py`, 검증기는 `test_relic_sets_pie.py`, 정의는 `relic_set_manifest.json`이다. 기존 픽업 배치·획득으로 세트가 적용되며 보조 Actor를 맵에 배치할 필요는 없다.

현재 등록된 패시브와 실제 장착 액티브의 서로 다른 DA를 센다. 같은 세트 구성품 중 보유 순서상 첫 패시브의 보조 Actor 하나만 효과를 처리하므로 2개 단계는 어느 조합으로 모아도 작동하고 여러 보조 Actor가 중복 보너스를 주지 않는다. 공개 OnLoadoutChanged에서 개수·단계 변경을 갱신하며 매 프레임 보유 목록을 스캔하지 않는다. N009/N015의 자체 확장에서는 등록된 구성품 수를 직접 조회한다.

- S04: 최근접250cm·처치 후 연쇄, 3개 완성 N009의 추가 마법100%·그로기15.
- S05: 피해로 전체 실드 파괴 시 2개 보호막12%·3개220cm 마법180%와0.8초 기절. 만료·수동 제거 제외, 단계별12초 간격.
- S06: 별도4회20% 물리 DOT, 완성 N015 사용 시70%·최초 진입1회 속박1초를 고정. 장판 둔화15%와 종료·출입 정리는 유지.
- S07: 간격2초의 그로기5, 완성 직접4회마다180% 물리·그로기18. 간격5초 중 미누적.
- S08: 대상별2회 스태미나10, 완성 대상별3회180% 물리·1초 속박. 마지막 적중5초 갱신, 간격4초/6초 중 미누적. N023 실제 장착 필요.
- S09: 실제 단일10 이상 소비의 반대 자원10·양방향 간격5초 공유. 완성 실제 합계50 소비마다 보호막15%·200cm 마법150%, 간격8초 중1회분 보관·자동 발동.
- S10: 2개 완성부터8초 뒤80% 유령탄1발, 3개2발로 교체, 5개140%로 교체·파동당 성공 적중 마나6 한 번. 단계 상승에서도 주기 유지, 2개 미만이면 탄·주기 종료. 탄은20cm·700cm/s, 선택 대상 추적·벽/대상 소멸 시 종료.
- S11: 치명타 파동65%·간격4초, 실제 마나10 이상 소비의100% 강화1개·6초 갱신·간격5초 중 미충전. N037을 장착한5개 완성은 파동130%로 교체하며 성공 적중 시 체력4% 회복 한 번.
- S12: 체력50% 이하 직접 강화15%, 3개 적중 회복3%·간격5초, 5개35% 이하 진입의 보호막30%·면역4초·간격25초. 저체력 상태로 완성해도 최초 발동하며 회복 후 재진입해야 재발동. 조건은 각 효과 실행 시 현재 체력을 조회한다.

추가13개 에셋은 세트 판정 보조 기반BP1·세트별Actor9·혼불탄Actor1·N016/N034 Runtime BP2다. N016/N034의 기존 스탯 DA 수정치는 그대로이며 세트 연결로 빈 런타임을 만들지 않았다. 총676개(아이콘/DA/픽업/스프라이트 각132·Runtime124·Actor 보조24), 기본 런타임 전용8종이다.

검증: 세트 PIE225개 체크와 영향받은 이전16종 PIE321개 체크가 성공했다. 낮은 단계/완성·대체2개 조합·단일 처리자·개별 효과와 공존·치명타/소비/현재 체력·미누적/만료·자동 보관·추적/단계 교체·N015 시전 스냅샷·N009 추가 피해/그로기·면역 만료·Pause·액티브 제거·소유자 종료를 포함한다. 전체132종·676개 저장 참조/컴파일/ID/티어/카탈로그도 오류0·경고0이다. 범위 밖853개 해시가 같으며 세트 관련 기존37개와 신규13개만 변경했다. 캐릭터·공통 시스템·Source/Config·HUD·사용자 맵을 보존했고 ArtSource ignore·추적0, nsh·커밋/푸시 없음이다.

근거: `Saved/Relics/sets_{create,check,pie,reload_all,scope,plan_check}.json`, `Saved/Logs/RelicSetsPIEFinal.log`, `RelicSetsPreviousBatch14.log`, `RelicSetsReloadAll.log`. 세트 보충10개 셀을 v1.1 엑셀에 반영하고 다른 셀·영어 외형/연출 프롬프트·서식·ZIP 항목을 보존했다. 고유 VFX·사람의 입력/화면·모든 조합·최종 패키지는 별도다.

범위 검사에는 `check_relic_scope.py --baseline Saved/Relics/sets_before/all_files.json --allow-changes Saved/Relics/sets_before/allowed_paths.json --expected-new 13`을 사용한다. 허용 변경 목록은 사전에 지정한 유물 uasset만 담는다. 실행 전 루트 검증 파일을 실제로 읽는다.

## 2026-10-07 · main 0.1.5 동기화와 그로기 재기획

- dc41ff0 → b2d7b70 fast-forward, nsh 유지. 최신 팀 공통 코드 수신 후 Win64 Editor 빌드 성공·AR 자동 테스트 85/85. 자체 C++ 수정 없음.
- 기존 로컬705파일은 동기화 시 그대로 보존했다. Test_Level의 incoming 버전은 Saved/Relics/upstream_update_20261007/incoming_map에 저장했고 현재 사용자 맵을 유지했다. 사전 맵 stash도 보존했다. Git LFS 파일은 실제 원본 SHA로 검사한다.
- 사용자 확정: 순수 추가 그로기 5종+S07 2개는 2초 증폭(10/15/30/25/25/20%). N009/N019/N121/N130/S04.3/S07.4 피해 계수는 150/75/300/240/80/140%. 조건·간격·범위·비용 유지. 상세 규칙은 그로기_재기획_검토안.md.
- N130은 이벤트 안의 추가 피해가 Queued로 반환되는 원인을 확인하고 기존 귀속 타이머로 다음 처리 시점에 실행한다. 새 추가 피해 결과만 그로기로 계산한다. 최초 실패와 진단 로그는 보존했다.
- Native DOT 기본값 True 상속을 확인해 기존 유물 DOT 8개 노드의 False를 명시했다. N001/N013/N055/N056/N097 및 N103/N131 투사체 에셋을 수정했다. S06은 별도 세트 에셋에서 보존했다. 팀 테스트 유물은 정확한 원본 LFS 객체로 복구·보존하고 감사 범위를 ID1~132로 한정했다.
- 현재 기획 기준 headless PIE 169개 성공. 버프 발동·소급 없음·중첩·만료·간격·해제·세트 해제·HP 기반 그로기·보호막·저항·범위·비용·N130 대기 취소/사망 검증. 전체132종/676에셋 저장 참조·ID·T1~T4·컴파일·세트/카탈로그 검사 성공.
- 유물 콘텐츠28개만 변경·새 에셋0, 나머지937파일 SHA 보존. Source/Config·HUD·사용자 맵 보존, ArtSource ignore·추적0. 커밋/푸시/PR 없음.
- 기획 엑셀v1.1·MJS·유물/세트 manifest·연출 재생 위치/시점 갱신. XLSX 세트/유물/연출 시트의 셀만 변경하고 나머지 ZIP 구성·셀·서식은 보존했다. 번들 artifact-tool 부재로 기존 표준 라이브러리 XML 패치 흐름을 재사용했다.
- 이전 묶음의 PIE는 당시 고정 그로기 기획 기록이다. 현재 재기획의 기준 실행 검사는 test_relic_groggy_015_pie.py이며 구 기획의 고정 그로기 기대값을 현재 검증으로 사용하지 않는다.
- 다음: 완성된121종 VFX 원본 임포트와 실제 발동/종료 연결. 사람 입력·화면·전체 조합·패키지 미검증.


## 2026-10-07 · 유물 VFX 연결 완료

- 버전 `0.2.0-relics-vfx-1`, 팀 VERSION 0.1.5·nsh 유지. 임포트121종(텍스처121·스프라이트965·플립북121) + 유물 전용 BP_RelicVisual1 = 신규1208에셋. 원본 ArtSource는 읽기만 했다.
- 실제 사용하는 연출115종·저장 호출258개, 누락0. N123/N125/N128의 고유 보호막 유지·파괴6종은 사용자 확정 공용 테두리/파괴로 대체하고 원본/임포트 에셋을 보존했다. 생성 섬광은 유물별로 유지한다.
- 추가 공격은 Applied/Queued 요청 접수 시 연출을 재생한다. 광선·연쇄는 실제 시작/끝 위치·거리로 배치하고, 파동/장판은 효과 범위로 맞춘다. 탄환은 이동·충돌 수명, CC는 정확한 상태 핸들, 둔화는 수정치 핸들, DOT는 실제 적용 성공·기간을 따른다.
- 보호막은 전체 양에 대한 테두리1개. 피해로 전체0이면 파괴1회, 만료/수동 제거는 조용히 종료. 최초 생성 유물을 해제해도 다른 보호막이 남으면 유지한다. 새 공통 API/C++·캐릭터/HUD/맵 변경 없음.
- N037의 현재 구현은 매초 직접 마법 피해다. 기존 공용 물리 입자는 성공한 박동의 짧은 적중 잔상으로 재사용하고 가짜 DOT 상태를 표시하지 않는다. N077 돌탄은 N059 돌탄 이미지를 재사용한다.
- 실행65개·기존 피해/그로기169개 통과. 프레임 진행/충돌 없음/Pause·정상 회복·대기열 타격/다중 연쇄·중점/길이·충전 소모·장판/행동 취소·독/속박 종료·해제·보호막 겹침/소진/만료/수동 제거/독립 수명을 검증했다. headless PIE이므로 사람의 화면·입력·모든 조합·최종 패키지는 별도다.
- 전체132종/676핵심에셋 참조·ID/T1~T4·카탈로그, BP286개 컴파일,121종/965프레임·재질·Nearest/NoMip/충돌/원본SHA 검사 통과. 근거 Saved/Relics/vfx_link_20261007의 art_check/saved_bindings/pilot_pie/groggy_regression/all_relics/scope.json.
- 발견/수정: 투사체 종료가 부착 연출까지 삭제하던 귀속 오류, 생성 API가 기존 함수 대신 _0 사본을 만들던 수명 오류, 벡터 배율 중점0 오류(VLerp로 수정), 다중 연쇄의 앞 연출 삭제 오류. 실패 로그·진단은 Saved에 보존했다. 함수 갱신은 기존 그래프를 편집하고 미사용 사본3개를 제거했다.
- 재실행: create_relic_vfx.py --check / bind_relic_vfx.py --bind --geometry --complete / check_relic_vfx.py --all / test_relic_vfx_pie.py. 모든 실행 호출 전에 루트 검증 파일을 실제로 읽는다. 게임에서 별도 연출 Actor를 맵에 배치할 필요가 없다.


## 2026-10-07 · VFX 표시/대상 참조 수정

- 저장 회전242개와 Target 유효성 게이트222개 교정,129BP 그래프 수정·메타데이터 포함147BP 저장. bind_relic_vfx.py에 올바른 MakeRotator 연결, fix_relic_visual_render.py에 저장 에셋 이행과 재실행 보호를 반영했다. 피해/비용/스탯/캐릭터/친구 총/맵은 변경하지 않았다.
- GPU N001 직접 적중·장전한 실제 총 발사·불꽃 픽셀·DOT·만료 + N131 실제 적 처치/삭제11개 통과. 기존 VFX65개, BP286개 컴파일/참조258개, 보호1946파일·신규0·ArtSource 추적0 검사 통과. 근거 Saved/Relics/vfx_n001_diagnosis_20261007.
- 재실행: fix_relic_visual_render.py(commandlet), check_relic_vfx.py(commandlet), test_relic_n001_render_pie.py(GPU PIE), test_relic_vfx_pie.py(PIE). GPU 실행은 RenderOffscreen으로 원본 에디터와 사용자 맵을 건드리지 않는다. 정상 보고서가 성공하고 direct.png/gun.png에 불꽃이 있는지 확인한다. 실행 전마다 루트 검증 파일을 읽는다.
- 별도 대기: 즉시 삭제되는 적의 처치 후 N086 연쇄 누락. ROG_RELIC_TEST_KILLED_CHAIN=1로 실패 재현, killed_chain_pie.json 보존. 사용자는 이번에는 연출 오류만 마무리하기로 했으며, 필요한 공통 위치 스냅샷 요청 문구는 상세 기록에 있다. 공통 코드 변경/친구 메시지 전송 없음. 전 조합·사람의 원래 맵 플레이 검증은 별도다.


## 2026-10-07 · 전체 유물 쿨다운 그룹·Short Description 정리

- 사용자 사진의 Cooldown Time Group 필드를 기준으로 전체 유물134DA(제작132종·테스트2종)를 적용했다. 등록 스킬30개 중World27개를Player로 바꿨고 기존Player3개는 유지했다. 스킬이 없는 패시브에는 빈 스킬을 만들지 않았다. Action Request의 TimeGroup 및 효과/장판/패시브 발동 간격의 시계는 이 요청으로 변경하지 않았다.
- Short Description은 플레이어가 읽는 조건·효과량·시간을 짧게 정리했다. 제작132종 평균39.4자·최대81자. N004 예시: 전방 450cm에 위력의90% 마법 피해·속박1초. 세부 예외/재발동 규칙은 기존 Detailed Description에 보존했다. 테스트 패시브의 미정 체력 증가 수치를 임의 추가하지 않았다.
- relic_manifest.json에 각 유물 short_description 및 테스트2개 short text를 기록했다. create_relic_batch.py/create_effect_relic_batch.py의 생성·검사, migrate_relic_groggy_015.py의 설명 갱신이 짧은 설명을 유지하도록 수정했다. 액티브 제작기는 Player를 명시한다.
- update_relic_ui.py의 --apply로 DA134개 저장, 별도 프로세스 --check로 전부 재로드해 비교했다. 나머지12개 DA 필드와 CooldownTimeGroup을 제외한 스킬 구조체 전체를 전/후 비교했다. 상세 설명·아이콘/런타임 클래스·ID/AdditionalTags·스탯·UI 상태·진화 정보·비용·쿨다운 수치·입력·스킬 설명·취소/행동 시간 그룹 모두 보존했다. 최초 적용은 Unreal Array의 구조체 반복 수정이 원래 배열에 반영되지 않아N004 그룹 검사에 실패했다. 수정한 구조체를 새 목록으로 만들어 전체 배열에 다시 지정하여 해결했고 실패 로그를 보존했다.
- 보호 기준2173파일 중 유물DA134개만 변경, 나머지2039파일 SHA 보존. 신규에셋0, Source/Config 청결·ArtSource ignore/추적0·nsh·Git whitespace 통과. 작업 시작 전에 이미 수정돼 있던 사용자 BP_TestEnemy/총 투사체/플레이어/맵/폴더 설명을 보존했다. C++·런타임 BP 변경 없음, 추가 PIE/패키징은 실행하지 않았다. 커밋·푸시 없음, 팀 VERSION0.1.5 유지.
- 근거 Saved/Relics/ui_cooldown_20261007/{protected_files,before,apply,reload,scope}.json 및 Saved/Logs/RelicUiApplyRetry.log·RelicUiReloadCheckFinal.log. 재실행은 update_relic_ui.py --check(commandlet), 실행 전 루트 검증 파일을 읽는다.


## 2026-10-07 · main0.1.6 동기화·호환 검사

- nsh를 b2d7b70에서 origin/main39fbeee로 fast-forward, 팀 VERSION0.1.6. 사전 로컬1930파일 백업/해시와 원격 변경29개 경로의 교집합0. Git 병합 충돌0, 사용자 맵·캐릭터·적·총 BP 및 유물 DA/아트/아이콘 보존. ArtSource를 백업·Git에 넣지 않았다. 커밋/푸시/PR 없음.
- 새 Damage Request의 Apply Groggy Damage 기본true로 인해 기존 DOT 미적용 설정이 달라지는 호환 차이를 발견했다. 기존 동작을 보존하도록10노드/10BP에 false 명시: N001/N013/N055/N056/N097, N015/N083 장판, N103/N131 투사체 DOT, S06. 경직 틱false는 유지한다. migrate_relic_groggy_016.py에서 적용·저장 재로드 검사를 제공한다. 직접 피해는 새 공통 자동 그로기를 사용한다.
- 제작기에서 제거된 BaseGroggyDamage 입력 쓰기/검색을 정리했다. secondary_damage는 Direct의 자동 그로기를 켜고 DamageOverTime에서는 false를 명시한다. 경직 결과 함수는 내부 이름이 유지되며, 중복 호출해도 그로기가 다시 적용되지 않음을 시험했다. 피해 계수·범위·비용·발동 조건·Player 쿨다운·Short/Detailed 텍스트 변경 없음. Source/Config 자체 수정 없이 수신 main과 일치한다.
- Development Editor 빌드 성공·AR 자동 테스트86/86(테스트 경고0), 새 공식에 맞춘 유물 PIE169개·연출 PIE65개 성공. 최초 무저장 BP292개 컴파일 오류/경고0, 유물 BP286개/연출258호출·132종/676핵심 에셋/24세트 단계·카탈로그/ID/T1~T4·121연출/965프레임 검사 통과. UI134DA·스킬30개Player 및 DOT10노드false 재로드 통과. 수동 화면·전 조합·Shipping/패키징은 별도다.
- 검사 fixture도 이행했다: normal_weapon_hit은 피해 호출 직후 자동 그로기를 확인하고 경직 결과 재호출의 중복 없음 확인; N130/S07/S06의 일반 적중 그로기 기대값을 반영했다. saved sets_reload_all.py는 이전 Short==Detailed 가정을 새 short_description으로 바꿨다. 초기 실패 로그를 보존했다. Source의 git show(LF)와 Windows checkout(CRLF) 해시 차이는 Source/Config가HEAD와 같음을 Git으로 확인한 뒤 체크아웃 바이트로 정리했다.
- 보호 기준은 기존2173파일 전체 스냅샷에 이번 동기화 전 로컬 백업 SHA와 새 main Source/Config를 겹쳐 만든 derived_pre_migration.json. 보호2163파일 SHA·신규0·ArtSource ignore/추적0·nsh·Git whitespace 검사 통과. 백업과 달라진 내용은 허용된10개 유물BP 및 제작기/검사기/기록으로 한정했다.
- 근거 Saved/Relics/main_sync_20261007의 before/local_files, dot_apply/dot_check, relic_pie/visual_pie, all_relics/saved_bindings, ui_check, scope/final.json. 자동 검사 Saved/Automation/MainSync016/index.json, 로그 Main016*.log 및 BuildEditor.log. test_relic_groggy_015_pie.py라는 기존 파일명은 유지하지만 현재0.1.6 자동 적용을 검사한다.
- 기존 대기인 N086의 즉시 삭제된 적 처치 후 연쇄는 이번 main에도 위치 스냅샷 기능이 없어 해결되지 않았다. 공통 코드/기획을 임의로 바꾸지 않는다.


## 2026-10-16 · 팀 main 0.3.2 수신

- 작업 브랜치0.2.0에 main8b51c66 반영, 로컬 유물 설명 작업 보존. 유물132종 자체 에셋 수정 없음, ArtSource 추적0·업로드 없음.
- 빌드·공통93·유물PIE169·연출PIE65·BP286컴파일/258연결·132종/676핵심·121연출/965프레임 통과. 수신 후 보호3350파일 SHA 동일. 레이아웃 경고1건은 로그에 보존했다.
- N086용 피해 전 위치 스냅샷 API가0.2.1부터 제공되지만 유물 BP 새 연결은 미실행. 원탁(World0.001/Player1)과 World 기준 유물 효과 주기의 조합도 화면 검수가 필요하다.
- 상세는 [작업 기록](../../Docs/Content/Relics/유물_제작_상세기록.md)의 2026-10-16 항목, 근거는 Saved/Relics/main_sync_20261016. 0.3.3 별도 브랜치·수동 화면/전 조합/최종 패키지·새 커밋/푸시는 당시 범위에서 제외했다.


## 2026-10-16 · N086 위치 스냅샷 연결 완료

- `BP_Relic_N086.HandleDamageHit`가 원래 대상 Actor 대신 `HitContext.TargetLocationSnapshot`을 사용한다. 사망 콜백에서 이동·즉시 삭제되어도 타격 당시 위치에서 탐색·벽 판정·번개 연결광을 처리한다. 250cm 최근접1명·위력55%·간격4초 유지, N008·공통 시스템은 보존했다.
- N086 전용 PIE51개·기존 연출PIE65개·저장 재로드/컴파일·132종/676핵심/24단계·문서 생성/SHA 통과, 보호3349파일 동일·신규0·ArtSource 추적0. 수정 전 실패를 같은 즉시 삭제 시험으로 보존했다. 수동 화면·전체 조합·패키징은 미검증이다.
- `fix_relic_n086_snapshot.py --apply`로 N086만 이행, 기본 실행은 검사. 회귀는 `test_relic_n086_snapshot_pie.py`. 근거 Saved/Relics/n086_snapshot_20261016, 자세한 내용은 상세 기록의 같은 날짜 항목을 따른다. 이전 N086 API/연결 대기 안내는 이 완료 기록으로 대체한다.


## 2026-10-16 · 유물 픽셀 기준·보호막 방향 적용

- 원본32×32px=100×100cm, PPU0.32. 유물Sprite132+VFX965프레임에 적용했다. 일반 연출은 기본 배율1, 장판·파동·광선·연쇄·예고 표식은 기존 판정 cm에 맞춰 배율을 보정했다. 원본 PNG·UI 이미지 픽셀·사거리·판정·피해는 유지한다.
- 보호막 생성/유지/파괴는 소유자 카메라의 오른쪽/위쪽 축에 정렬해 그림 아래가 화면 아래를 보게 한다. 캐릭터/카메라/맵/공통 코드 수정 없음.
- migrate_relic_pixel_scale.py --apply 이행, 기본 실행/--check 저장 검사.1230에셋 저장·신규0,132BP 비연출 핀 보존. 재로드 수정0·BP286/카탈로그/965프레임·D3D12 PIE78·N086PIE51·보호2120SHA·문서 생성/전체22HTML1989링크 통과. 실제 방향 비교는 Saved/Relics/pixel_scale_20261016/shield_orientation.png(왼쪽 이전/오른쪽 수정, 같은 방패 이미지의 진단 장면).
- 초기 캡처의 Static 테스트 컴포넌트 문제를 수정한 로그와 백업은 같은 폴더에 보존했다. 사람의 원래 맵 플레이·전 조합·패키징은 별도다. 현재 기준은 상세 HTML에도 반영했다.


## 2026-10-16 · 실제 픽셀 밀도 후속 수정

- 모든121연출을 점검해 범위형31종284프레임을 실제32px/m 해상도로 재추출했다. 장판 N015/N083/N119/N127은128/96/160/192px, N009의650cm 광선은208px다. 작은 완성 PNG 확대 대신 기존 AI 고해상도 마스터를 사용하며 원본은 별도 보존한다.
- 가변 길이 광선/연쇄7종은 유물 전용 M_RelicPixelDensity로 현재 길이의 픽셀 간격도 보정한다. 정수 픽셀 반올림 뒤 미세 배율로 기존cm를 유지하며 피해/판정/비용/수명·캐릭터/공통 코드/맵은 바꾸지 않는다. 아트 버전0.2.0-relics-vfx-2.
- 제작: resize_relic_vfx.py → migrate_relic_vfx_density.py --apply. 저장 검사: migrate_relic_vfx_density.py --check, create_relic_vfx.py --check. 실제 재생: test_relic_vfx_density_pie.py. 실행 전 항상 루트 검증 파일을 읽는다.
- 기존351에셋 수정·신규 머티리얼1개, 재로드 변경0·BP286/258연결·965프레임·D3D12 PIE97·GPU 픽셀 격자 비교14·보호2999SHA·카탈로그/문서 통과. ArtSource Git 추적0/외부 업로드 없음, 커밋/푸시 없음. 수동 원래 맵·패키징은 별도다.
- 근거/백업 Saved/Relics/density32_20261016, 초기 오류와 보완은 상세 기록의 같은 날짜 후속 항목 참조.

## 2026-10-24 · 유물 아트 가독성 보정

- 아이콘8종(N013/037/056/099/105/116/121/131)과 N019/N127 장판·N123/N125 보호막6종을 재제작했다. 아이콘32px, 장판141/192px, 보호막48px로 적용하며 효과·수치·거리·판정은 유지한다.
- 연쇄/광선7종은 resize_relic_vfx.py의 끝점 추출을 보정했다. 새 그림이 이전 PaperSprite 렌더 영역에 잘리는 문제는 선택한 스프라이트의 SourceBoundingBox 렌더 영역으로 해결했다. 프레임 수/시간/루프/화면 아래 정렬은 유지한다.
- 선택 재임포트는 refresh_relic_art.py --icons ... --vfx ...; --check는 저장 검사만 수행한다. preview_relic_vfx.py는 실제 병합 명세에서121종·965프레임 미리보기를 갱신한다. 순수 래스터 회귀는 test_relic_vfx_raster.py다.
- 기존149아트 에셋 저장·신규0, 재로드 수정0·121종/965프레임·밀도31종/284프레임/36연결·D3D12 PIE97·GPU14·설명서 검사 통과. 근거 Saved/Relics/art_quality_fix_20261024. 원래 맵 수동 플레이·모든 조합·패키징은 미검증이다.
- 원본/이전 제작물은 ArtSource/Items/Relics/QualityRevision_20261024에 보존했다. ArtSource 추적0·외부 업로드/커밋/푸시 없음.

# 2026-11-04 기능 이름·설명

유물132종의 기능 이름은 `relic_manifest.json`의 `ability_name`, 제목을 포함한 상세 설명은 `detailed_description`이 원본이다. `effect`는 기존 효과·수치를 보존한 본문이며 짧은 설명도 유지한다. `update_relic_ability_names.py`는 상세 설명과 액티브27종의 `SkillDisplayName`만 갱신한다. `-VerifyRelicAbilityNames`는 저장 없이 재로드를 검사한다. ItemId/SkillId·스킬 설명·비용·쿨타임·기본 스탯·런타임은 변경하지 않는다. 새 생성기의 설명/표시 이름도 이 필드를 재사용한다. 실제 반영·재로드·필드 보존 결과는 `Saved/Relics/ability_names_20261104`에 기록한다.
