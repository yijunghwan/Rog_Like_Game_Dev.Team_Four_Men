# 엑스칼리버 후딜 취소 검풍 잔류 수정

> 2026-10-30 문서 구분: 아래는 당시 시안·설계·수정·검증 기록이다. 현재 규칙/공유 상태는 [무기 현재 기준](../../../../Weapons/검/README.md)을 우선한다. 옛7초 계승/반동·30스택·칼리번 미제작·장판1초 검사·A1S 수정 대기는 현행 조건이 아니다. 최근 후속은 외부HTML과 모두 동기화되지 않았다.

2026-10-16 사용자 승인으로 [이전 진단](EXCALIBUR_HEAT_FOLLOWUP_KO.md)의 흰선 잔류를 수정했다. 버전0.3.3·커밋/푸시는 변경하지 않았다.

## 변경 범위

`BP_Excalibur_Visual.BeginPose` 첫 실행에 새 `ClearPoseTrails`를 연결했다. 새 자세를 캡처/실행하기 **전**에 해당 무기 Visual이 소유한 `Trail`, `SecondTrail`, `ThrustWind`만 숨긴 뒤 기존 BeginPose 실행선을 그대로 잇는다. 별도 마법검·장판·피격 Actor는 제거하지 않는다. 액션/피해/스택/쿨타임/공속/가열 계산·대기 A·손·검풍 아트는 변경하지 않는다. 게임 저장 변경은 Visual BP 한 개이며 다른42개 기존 그래프는 동일하다.

## 검사

- 별도 에디터 저장본 재로드 후 실제 평타3→후딜 중 우클릭 AAA1S→2스킬 입력 모두 성공했다.
- 취소 전 기존 찌르기 Trail은 visible=True였고, AAA1S 준비0~0.58초 표본에서는 잔류 표시0건이었다. 세 검풍을 의도적으로 켠 후 BeginPose 호출 시 모두 숨김도 확인했다.
- 네이티브 PIE282확인·56개 열기 조합/실제2스킬0~3초 가열·실제 장판 피해 이벤트 통과. Source/Config/Content/VERSION3,368파일은 테스트 전후 동일하다. 패치 시 Visual 외 보호 파일3,368개(루트 유물 문서 포함)도 동일하다.
- `Saved/ExcaliburTrailDeath_20261016/trail_patch.json`/`runtime_post.json`/`trail_patch.log`/`trail_runtime.log`에 결과, `Before/BP_Excalibur_Visual.uasset`에 수정 전 원본이 있다.
- 에디터 시작 때 기존 `Condition failed` 로그가 재등장했다. 이 패치의 그래프 컴파일·실제 입력·명시적 검사는 통과했지만 프로젝트 전체 무오류나 해당 기존 로그의 해결을 뜻하지 않는다. GPU 실제 화면 검사는 수행하지 않았다.

재실행: `Scripts/Weapons/test_excalibur_pose_trail_reset.py`. 기존 연계/장판/가열 테스트를 재사용하되 이전 잔류 재현 기대를 잔류 없음으로 전환한다. 임시 진단 그래프/테스트 맵은 저장하지 않는다. 패치 도구는 `patch_excalibur_pose_trail_reset.py`이며 완료 영수증이 있으면 재적용을 거절한다.
