# AA1S 베기 검풍 복구

최신 후속: [2026-10-13 검풍 방향 보정](EXCALIBUR_AA1S_DIRECTION_FIX_KO.md). 원본 검풍은 +이미지X 전방이므로 추가90도를 제거하고 실행 AimYaw만 적용한다. 실제8방향 화면/반대후퇴와 회귀293체크를 통과했다. 아래는 최초 복구 당시 기록이다.

2026-10-12 · 로컬 콘텐츠 수정 · Git 커밋/푸시·버전 변경 없음.

AA1S 후퇴 검격은 기존에 후퇴 속도선만 표시했다. `BP_Excalibur_Visual`에 `AA1SSlash` Flipbook 컴포넌트를 추가해 기존 `FB_knight_slash_v01`의 베기 검풍을 별도로 재생한다. 기존 후퇴용 `Trail`과 A1S용 `SecondTrail`은 덮어쓰지 않는다.

- `UpdateAA1SSlash`: 유효한 AA1S 실행에서 기본 공격 시간0.21~0.60초에만 표시. 실행 시작 시 고정한 `TimeScale`을 사용하므로 공속에 비례한다. 8개 프레임을 해당 구간에 나눠 재생하고 공유 Flipbook의 FPS는 바꾸지 않는다.
- 방향·중심: 실행의 고정 Aim과 시작 Origin을 사용한다. 브라우저 연출처럼 전방4px·카메라 위3px 중심을 사용하여 후퇴하는 몸에 끌려가지 않는다. 범위 배율은 기존 무기 `Radius / 80`과 같다. 충돌·그림자 없음, 기존 노출 독립 머티리얼·깊이 판정 유지.
- `UpdateBlade`의 기존 흐름이 끝난 후 검풍 표시만 갱신한다. 다른 스킬·종료·비활성 구간은 숨긴다.
- `ClearAA1SSlash`: 표시만 해제한다. `BeginReturn`과 `Attack.CancelExecution`의 기존 취소 처리 앞에서 호출하므로 취소 즉시 정리한다. Visual이 없으면 기존 취소 흐름만 진행한다. 드롭 시 기존 Visual 파괴에 함께 정리된다.

실제 게임 에셋 수정 대상은 `BP_Excalibur_Visual`과 `BP_Excalibur_Attack` 두 개다. 피해·이동·자원·쿨타임·입력·DA·공통 C++·카메라·원본 도트·공유 Flipbook은 변경하지 않는다.

백업과 시험 기록은 `Saved/AA1SWindRepair_20261012`에 있다. 최초 진단 기록은 `Saved/AA1SInspection_20261012`이며 수정 전 속도선만 나오던 화면과 비교할 수 있다. `Render/aa1s_032.png`는 베기 검풍과 후퇴 잔상이 함께 나온 실제 Unreal 촬영, `Render/wind_only_030.png`는 새 검풍만 분리한 촬영이다.

재적용은 에디터/PIE를 닫고 외부 도구 `repair_aa1s_wind.py`를 실행한다. 전체 재생성이나 마법검 수리 뒤에도 이 패치를 마지막에 적용한다. `rebuild_visual_repair.py`와 `run_magic_round_repair.py`에 마지막 호출을 추가했다. HTML은 이미 두 효과를 표시하므로 이번 수정에서 원본 갤러리·독립 HTML은 바꾸지 않는다.

## 검증 결과

- 최종 실제 PIE 전용 검사20사례·220체크 통과: 방향8개, 공속50/100/200/400, 범위 배율, 8프레임 진행·종료, 취소 전/후·취소 즉시 숨김, 반복 실행, A1S 이연격·평타·1S·AAA1S·2S 비간섭, 실제 무기 교체 시 Visual 제거. 스태미나20 비용도 그대로다.
- 기존 마법검·콤보·원탁·도트 회귀80체크 통과. 마지막 두 검사 프로세스exit0, Blueprint Runtime Error/LogPython Error/Traceback0.
- 새 검풍 추가 뒤 실제 Unreal 촬영9장 및 검풍만 분리한 촬영으로 표시를 확인했다. 이후 취소 표시해제 연결을 보강하고 최종 PIE 검사를 수행했다.
- Visual·Attack BP컴파일/저장 성공. 의도된 표시 연결 외 기존 Visual31·Attack72 그래프의 노드·핀 기본값 서명 유지. 1099개 보호파일 중 두 BP만 변경됐으며 나머지1097개(Source/Config/Runtime/DA/공유아트/사용자맵·캐릭터/uproject)는 SHA동일하다.
- 시행착오: 적 없는 초기 fixture의 후퇴 레이어 비교, 취소 즉시 정리 누락, 에디터의 별도 함수 작성 중 접근위반, 장착무기에 사용할 수 없는 Discard 호출을 각각 기록했다. 취소는 직접 유효성 검사·표시해제 연결로 수정해 재검사했고, 무기 제거는 기존 공개 무기 교체 경로로 시험했다. 공통 시스템 규칙을 바꾸지 않았다. 기존 엔진 시작 Condition failed15 진단은 별도이며 전체엔진/Shipping무오류 판정이 아니다.
