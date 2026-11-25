# 엑스칼리버 A 방식 대기 적용

> 2026-10-30 문서 구분: 아래는 당시 시안·설계·수정·검증 기록이다. 현재 규칙/공유 상태는 [무기 현재 기준](../../../../Weapons/검/README.md)을 우선한다. 옛7초 계승/반동·30스택·칼리번 미제작·장판1초 검사·A1S 수정 대기는 현행 조건이 아니다. 최근 후속은 외부HTML과 모두 동기화되지 않았다.

2026-10-25 로컬0.3.3.3: 새 픽셀 플레이어에서도 대기 검의 방향과 가림을 기존 HTML A 방식의 마우스 기준으로 복원했다. 몸체는 WASD 기준이며 ResetIdle의 손잡이·호흡 계산은 유지한다. [최신 표시 보정](../../../../Weapons/Player/PLAYER_LOCAL_0333_KO.md)을 우선한다.

후속: A 대기 자체는 유지하고 [평타·스킬에도 별도 손 표시](EXCALIBUR_ACTION_HANDS_KO.md)를 로컬 적용했다. 아래 대기 전용/공격 손 미적용 문구는 이 문서 작성 당시 상태다.

2026-10-16 · 사용자 A 선택 · `feature/player-design` · 버전 0.3.2 유지. 로컬 적용이며 커밋/푸시하지 않았다.

## 적용 범위

- `Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset`: `ResetIdle` 계산 교체, 기존 `UpdateBlade` 전체 실행 뒤에 `UpdateIdleGripHand` 추가. 나머지 기존 38개 그래프는 노드/핀/연결 서명이 동일하다.
- `Content/Game/Art/Items/Weapons/Excalibur/Textures/T_excalibur_idle_hand_4x4.uasset`, `Sprites/S_excalibur_idle_hand_4x4.uasset`: 비교판의 별도 4×4 손. 최근접/밉맵 없음/충돌·그림자 없음, 기존 노출 안정화 재질 재사용. 검/플레이어 PNG에 손을 합치지 않는다.
- 플레이어 외형/공통 C++/맵/아이템 DA/런타임·판정·공격·스킬은 변경하지 않았다. **새 플레이어 몸체는 게임 미적용**이다. 공격·스킬 중 손 추가도 후속이다.

## 동작·수명

남쪽 대기 기준 그립을 화면 픽셀 좌표로 유지하고 `delta=마우스 화면각−90°`만큼 그립과 검·손을 함께 회전한다. 검 각도는 `−60°+작은 호흡+delta`로, 검끝을 커서에 직접 조준하는 B와 다르다. 북쪽에서 검날이 아래로 내려가는 것은 A 규칙의 결과다. 카메라 Right/Up 벡터로 월드 XY에 변환하며 기존 픽셀 크기 3.125를 유지한다.

호흡은 Player 시계 `floor(t×8)`의 24단계/3초 주기다. 앞뒤 순서는 N/NE/E/NW 앞, SE/S/SW/W 뒤. 독립 손은 검과 동일한 피벗·최종 변환을 사용한다.

손 소유자는 Visual Actor다. 기본 숨김, 유효한 소유자/대기/검 표시 상태에서만 켜진다. 공격·스킬·독립 이펙트·복귀 보간 중에는 숨기고 공격용 정렬 순서를 복원한다. Actor와 함께 정리되며 새 타이머/액션/구독은 없다. 기존 `ApplyPoseBlend`를 유지했으므로 복귀 완료 다음 무기 갱신 때 손이 다시 표시된다.

## 검증과 한계

- `Scripts/Weapons/audit_excalibur_idle.py`: 저장 전 읽기 전용 그래프/컴포넌트 감사.
- `Scripts/Weapons/patch_excalibur_idle_a.py`: 대상 BP 복구본, 컴파일·저장, 허용 3개 에셋 외 Source/Config/Content 3,364파일 SHA 불변 확인. 외부 제작 도구 `Scripts/Weapons/Excalibur` 및 별도 갤러리의 손 PNG가 필요하다. 전체 과거 제작 스크립트를 재실행하지 않는다.
- `Scripts/Weapons/test_excalibur_idle_a.py`: 새 UE 프로세스에서 저장본 재로드/컴파일, 임시 빈 맵 PIE **281개 단언 통과**. 카메라 yaw 0°/90° 각각 8방향·임의각·가림 경계 14각(총28), A 그립/검 각도/손 피벗·배율·가림, 10개 동작 종류의 손 숨김·공격 변환 보존, 복귀/독립 이펙트 숨김, 실제 평타 입력 후 대기·손 복귀 확인. 검사 함수는 메모리에만 생성, 에셋/맵 저장 없음. 검사 후 Visual/보호 3,364파일 SHA 불변, 최종 종료코드0.
- 최초 패치는 저장 성공 뒤 도구 종료 중 `ModeManagerInteractiveToolsContext` 오류/종료코드1이었다. 이후 별도 프로세스 재로드·최종 PIE는 정상 종료했다. 첫 PIE 단언은 보간 해제와 손 표시를 같은 갱신으로 가정해 실패했으며, 실제 기존 갱신 순서에 맞춰 다음 갱신 이후 검사하여 통과했다. 게임 복귀 그래프는 변경하지 않았다.
- 기존 엔진 시작 `Condition failed` 15건/기존 delegate 경고는 별도 문제다. 임시 검사 함수 생성 전 조회 로그 `Failed to find graph named IdleAuditSet…` 4건도 있으며 생성 후 컴파일/실행은 통과했다. 런타임 Accessed None은 발견하지 않았다.
- NullRHI의 네이티브 변환·PIE 검사다. GPU 화면 외형/새 몸체와 실제 가림/장시간·전체 스킬·패키지는 미검증이다. 새 플레이어 적용 뒤 최종 시각 확인이 필요하다.

보고서/복구본: `Saved/ExcaliburIdleA_20261016/{before_audit.json,patch.json,test.json,Before/BP_Excalibur_Visual.uasset}`. 최종 로그: `Saved/Logs/ExcaliburIdleA_TestFinal.log`. 원본/승인 정보는 Git 제외 `ArtSource/Items/Weapons/Excalibur/IdleMouseReview_v02`에 보존한다.
