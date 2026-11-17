# N002 사망 대상 참조 오류 진단·수정

## 2026-11-14 수정 완료

N002(송풍 풀무)의 저장 BP와 `create_effect_relic_batch.py`를 수정했다. 적의 Actor 좌표를 다시 조회하던 노드 한 개를 제거하고, 사망 전 `TargetLocationSnapshot`을 반경·시야·폭발 연출 중심 세 곳에 연결했다. 기존 처치 Branch는 `bKilledTarget AND bHasTargetSpatialSnapshot`으로 검사한다. 두 입력 모두 복사된 bool 값이며 삭제된 Actor를 평가하지 않는다. 좌표 `(0,0,0)`도 유효한 위치로 처리한다.

기존 노드 위치와 폭발 연출 연결, 화염 피해50%·반경150cm·간격4초, S01 세트 및 아이템 구독은 유지했다. `bind_ranges`는 이미 반경 계산의 중심 핀을 따라 연출을 연결하므로 별도 수정이 필요하지 않았다.

- 저장·새 프로세스 재로딩·BP 컴파일 성공. Item ID2·패시브·문자열 T2·런타임/아이콘 참조·액티브 비용 없음·전체 아이템 카탈로그 검사 통과.
- 수정 전 회귀 시험은 사망 즉시 삭제 시 주변 피해 누락에서 실패했다(1000 유지, 기대985). 실패 자료를 보존했다.
- 수정 후 실제 임시 PIE **96개 항목 성공, 실패0**. 시체 유지·실제 Goblin 즉시 삭제·삭제 전 위치 이동·원점 좌표·여러 주변 적·150cm 경계/151cm 제외·벽 차단·일반 적중 및 온히트 꺼짐 제외·4초 간격/재발동·S01 별도 범위/피해·해제를 검사했다. 폭발 연출 생성 수와 원래 XY 중심도 검사했다.
- 게임 파일은 `BP_Relic_N002.uasset` 한 개만 변경했고 나머지 Content/Source/Config **6685개 파일 해시 동일**, 신규 게임 에셋0이다. 캐릭터·공통 시스템·맵·다른 유물·ArtSource는 보존했다.
- 검사 로그에서 Blueprint/Python 오류 토큰0. 사용자가 보낸 정확한 오류 문구 자체의 수집 여부와 별개로, 위험한 위치 조회 연결이 제거되었고 효과 누락 재현이 통과로 바뀐 것을 확인했다.

재사용 도구: `Scripts/Relics/fix_relic_n002_snapshot.py`는 기본 검사만 수행하며 `--apply`에서 해당 BP만 패치·저장한다. `Scripts/Relics/test_relic_n002_snapshot_pie.py`는 저장하지 않는 임시 월드를 사용한다. 결과·백업·실패 로그는 `Saved/Relics/n002_snapshot_fix_20261114/`에 있다. 최초 시험 보조 코드의 import 누락과 Unreal 스크립트 경로 인수 오류는 게임 수정 없이 보완했고 별도 실패 로그로 남겼다.

이번 완료는 N002에 한정한다. 다른 유물 전체 조합·사람의 화면/입력·패키징은 미검증이다. 버전 변경·커밋·푸시·PR·ArtSource 공유는 하지 않았다. 아래 내용은 수정 전 진단 기록이다.

## 2026-11-13 진단 당시 기록

확인일: 2026-11-13. 요청 범위는 원인 확인이다. 게임 에셋과 생성기는 수정하지 않았다.

## 확인한 원인

저장된 `BP_Relic_N002`의 `HandleDamageHit`(43개 노드)는 처치 판정 이후에도 HitContext의 `Target`으로 `Get Actor Location`을 호출한다. 이 좌표는 반경 계산·시야 검사·연출 중심 세 곳에 연결되어 있다. 같은 구조체에 있는 `bHasTargetSpatialSnapshot`과 `TargetLocationSnapshot` 출력은 연결되지 않았다.

공통 피해 처리 순서는 사망 전 공간 스냅샷 저장 → 체력 피해 적용 → OnDamageHit 방송이다. 체력 피해 처리 중 적이 삭제될 수 있으므로, 이벤트를 받은 유물에서 Target Actor의 좌표를 다시 읽는 것은 안전하지 않다. Branch는 연결된 순수 노드의 값을 평가하다 오류가 표시되는 지점이며, 직접적인 위험 참조는 Target의 위치 조회다.

- 생성기: `Scripts/Relics/create_effect_relic_batch.py:303`의 `make_n002`.
- 공통 처리: `Source/Action_RogueLike/Private/Foundation/Combat/ARCombatSubsystem.cpp:506`, `536`, `544`.
- 저장 위치 필드: `Source/Action_RogueLike/Public/Foundation/Combat/ARDamageTypes.h:57`–`58`.
- 조사 에셋: `/Game/Game/Objects/Items/Relics/Passive/N002/Runtime/BP_Relic_N002`.

## 임시 월드 재현

원본 에셋을 저장하거나 변경하지 않고 저장된 BP를 사용했다. 공격력·주문력 30, 주변 적 HP 1000, 원래 피격 위치에서 주변 적까지 100cm로 구성했다. 사망 즉시 삭제 사례는 실제 `BP_Goblin`을 생성한 뒤 시험용 사망 리스너에서 삭제했다.

- 시체가 남는 사례: 주변 적 HP 1000 → 985. 처치 폭발 피해 15가 들어갔다.
- OnDamageHit 전에 적이 삭제되는 사례: 주변 적 HP 1000 → 1000. 처치 폭발 피해가 누락됐다.
- 두 사례 모두 사망 전 위치 스냅샷은 정상적으로 남아 있었다.
- N002가 없는 삭제 대조군도 별도로 확인했다.

시험은 잘못된 참조 경로와 삭제 시 효과 누락을 확인한 것이다. 사용자에게 전달된 런타임 오류 문구 자체는 이번 명령행 로그에서 수집되지 않았으므로 동일 문구를 재현했다고 기록하지 않는다. `reproduction.json`의 success는 시험 수행 성공이며 버그 수정 성공을 뜻하지 않는다.

## 수정 방향

N086의 기존 처리처럼 위치 스냅샷 존재 여부를 확인하고, `TargetLocationSnapshot`을 반경·시야·연출의 기준 좌표로 사용한다. 원래 Target과의 객체 동일성 비교는 위치 조회와 구분한다. 단순히 `IsValid(Target)` 실패 시 종료하면 처치 후 적이 즉시 삭제될 때 폭발 효과까지 사라지므로 그 방식만으로 처리하지 않는다.

이번 조사에서 공통 시스템 추가는 필요하지 않은 것으로 확인했다. N002 생성기와 저장 BP의 수정 및 수정 후 재시험은 아직 수행하지 않았다. 다른 유물 전체 점검도 이번 범위에 포함하지 않았다.

## 보존 확인 및 증거

작업 전후 N002 BP·DA, N086 BP, Source, Config, 맵 등 보호 대상 662개 파일의 SHA-256이 모두 같다. ArtSource 변경·추가·공유 및 Git 커밋·푸시는 하지 않았다.

로컬 검사 자료: `Saved/Relics/n002_dead_target_20261113/`의 `graphs.json`, `probe.py`, `reproduction.json`, `execution.json`, `preservation.json`.
