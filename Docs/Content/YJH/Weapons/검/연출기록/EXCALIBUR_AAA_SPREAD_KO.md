# AAA1S 격발 확산 파동 복원

> 2026-10-30 문서 구분: 아래는 당시 시안·설계·수정·검증 기록이다. 현재 규칙/공유 상태는 [무기 현재 기준](../../../../Weapons/검/README.md)을 우선한다. 옛7초 계승/반동·30스택·칼리번 미제작·장판1초 검사·A1S 수정 대기는 현행 조건이 아니다. 최근 후속은 외부HTML과 모두 동기화되지 않았다.

최신 후속은 [AAA1S 현재 효과/화상 시점](../현재기준/EXCALIBUR_AAA1S_CURRENT_KO.md)이다. 꽂기는 물리 피해만 주고 격발에 맞은 적에게 화상을 부여한다. 아래 화상 피해 시각/Attack SHA는 확산 복원 당시의 역사적 검사다.

2026-10-21. 사용자 확인: 불장판은 보이지만 확산 파동이 보이지 않는다. 빨간 적중 스파크와 범위 전체에 퍼지는 파동은 별개다. 앞선 [적중 표시 수정](EXCALIBUR_HIT_PRESENTATION_KO.md)은 유지한다.

## 원인과 수정

확정 HTML의 AAA1S에는 impact 1.5~1.95초와 fire 1.5~4.5초가 동시에 있다. 게임의 StartSecondHit은 격발 피해와 GroundField를 만들지만 impact 호출이 없었다. 수정 전 전체 합성 D3D12 촬영에서도 1.5초 원형 불장판만 보였다.

- `BP_Excalibur_Attack.StartSecondHit`: 기존 Kind14 분기 안에서만 OwnerEffects.EmitEffect(Kind15)를 호출하고 원래 피해/장판 실행을 이어간다. A1S/다른 공격 분기와 원래 노드는 보존한다. 적중 대상 유무와 독립된 격발 연출이다.
- `BP_Excalibur_OwnerEffects.EmitEffect`: 기존 InitializeEffect 바로 뒤에 같은 새 배우의 InitializeAAA1SBurst를 호출한다.
- `BP_Excalibur_Visual.InitializeAAA1SBurst`: EffectOnly/Kind15에만 적용한다. 기존 knight_impact_v01의 정확히 같은 8개 Sprite를 참조한 `Content/Game/Art/Items/Weapons/Excalibur/Flipbooks/FB_AAA1SBurst`를 재생한다. 공유 원본 Flipbook/FPS/사진은 수정하지 않았다. 전용 재생시간0.45초, 비루프, 카메라 평면 정렬, HTML처럼 화면 세로비0.62, 크기 Radius/80이다. 정렬5로 기존 장판0보다 위에 표시한다.

기존 독립 효과 배우의 Player 시계/EffectLifetime 정리 경로를 재사용한다. 약0.45초 뒤 파괴되고 검 회수·몸체 Idle 전환으로 중간에 숨겨지지 않는다. 격발 전 취소는 기존 StartSecondHit 미실행 경로를 따른다. 소유자 파괴/아이템 해제/시간 배율의 추가 실기 회귀는 이번에 별도로 실행하지 않았다. 공통 시스템/C++·몸체·입력·맵·계수/피해·비용/쿨타임·화상·장판 시간은 바꾸지 않았다.

## 저장·검증

- 게임 저장: 위3BP와 전용 Flipbook1개. 다른139기존그래프(Attack76/OwnerEffects18/Visual45), 보호4567파일 SHA 동일. 원본 백업과 영수증 `Saved/AAA1SSpreadFix_20261021/{Before,patch.json}`. 보호 집계는 기존 게임/Source/Config 중 대상3개 제외와 VERSION/유물 작업 문서 포함이다.
- 새 프로세스 재로드·3BP컴파일, 원본8Sprite 참조/0.45초 및 결과 검증30건 통과: `validation.json`.
- 새 BP_Player_Pixel/실제 무기/모든 생성 효과/장판을 함께 촬영한8장: `Saved/AAA1SSpreadAudit_20261021/After/report.json`, success=true. 1.46초 파동 없음,1.53초0프레임,1.69초3프레임,1.91초7프레임,2.20초 파동 제거/장판 유지. 해당 3개 격발 PNG를 직접 확인했다. 이 전체 합성 장면은 사용자 맵이 아닌 임시 월드이며 피해 적중 검증을 대신하지 않는다.
- 별도 실제 네이티브 AAA1S 피해 회귀15확인 통과: `Saved/AAA1SSpreadFix_20261021/HitRegression/aaa_post.json`. 꽂기0.6135초, 격발/파동/빨간 적중 각1개1.5136초, 장판2.5136/3.5136/4.5137초. 기존 피해13건의 Source/속성/수치/순서 동일, 화상8틱 보존. 파동7프레임까지 진행하고1.95초 이후 제거. 이전 왕/적중 수정 그래프는 이번 변경에서 동일하다. 궁극기 실기 재실행은 이번 파동 수정에서 별도로 하지 않았다.
- 촬영/회귀/재로드 검증은 기존4569게임/Source/Config 파일을 저장하지 않았으며 실행 전후 SHA 동일. 전후 캡처·실패 로그도 보존했다.

도구는 `Scripts/Weapons/patch_excalibur_aaa_spread.py`, `validate_excalibur_aaa_spread.py`, 기존 `test_excalibur_hit_presentation.py -AAASpreadRegression`이다. 완료 영수증이 있으면 패치 재실행을 거절한다. 초기2회 작성은 순환 BP를 재컴파일한 뒤 Attack 그래프를 편집하다 native crash로 종료됐고 게임 저장 전이었다. 백업 대조 후 Attack 분기를 먼저 편집하는 순서로 수정한 patch_retry2.log가 최종 저장본이다. 신규 함수 존재 조회의 엔진 오류 로그로 작성 commandlet exit1이지만 실제 컴파일/저장 영수증과 별도 새 프로세스 validation exit0을 확인했다. 초기 실패를 게임 실행 실패로 혼동하지 않는다.

기존 전체 생성기는 후속 연결을 지울 수 있으므로 임의 재실행하지 않는다. ArtSource/외부 사진/HTML은 이미 확정 파동이 있어 변경하지 않았다. 버전·커밋·푸시 없음. 사용자 맵·모든 방향/다중표적·장기플레이·Shipping은 별도다.
