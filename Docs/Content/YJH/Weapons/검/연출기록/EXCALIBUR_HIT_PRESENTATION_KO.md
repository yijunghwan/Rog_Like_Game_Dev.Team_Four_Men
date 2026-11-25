# 왕 적중 중복·AAA1S 격발 피격 표시

> 2026-10-30 문서 구분: 아래는 당시 시안·설계·수정·검증 기록이다. 현재 규칙/공유 상태는 [무기 현재 기준](../../../../Weapons/검/README.md)을 우선한다. 옛7초 계승/반동·30스택·칼리번 미제작·장판1초 검사·A1S 수정 대기는 현행 조건이 아니다. 최근 후속은 외부HTML과 모두 동기화되지 않았다.

후속: 사용자의 격발 전 화상 금지 지시로 [AAA1S 현재 효과](../현재기준/EXCALIBUR_AAA1S_CURRENT_KO.md)에서 꽂기 화상을 격발 성공 적중으로 옮겼다. 아래 ‘화상 유지’ 및 전후13건 순서 동일은 당시 적중 표시 수정만의 기록이다.

2026-10-21 사용자 승인: 왕의 일격 중복 이펙트 정리, AAA1S 빨간 피격은 ‘불꽃이 퍼지는 격발부터’. 피해 시점/계수/속성·온힛·비용·충전·쿨타임·화상·장판은 변경하지 않는다.

## 왕의 일격

이전에는 실제 Excalibur.King 피해 콜백이 Kind8을 생성하고, FireKingsStrike가 RoundCenter에 Kind8을 한 번 더 무조건 생성했다. 고정 단일 적 실행에서 왕 피해1회에 같은 위치·동일시각의 왕 피격2개가 확인됐다.

`BP_Excalibur_Attack.FireKingsStrike`에서 마지막 무조건 `Visual.PlayHitEffect(Kind8,RoundCenter)` 호출만 제거했다. 실제 피해에 따른 Kind8은 그대로이며, 별도 착지 파동11/후광12는 보존한다. 따라서 실제 피해가 적용된 적마다 피격을 표시하고, 착지는 적중 여부와 별도 연출을 유지한다. 피해 추가/제거는 하지 않는다.

## AAA1S

수정 전 실제 입력 검사: 약0.61초 꽂기 물리 피해20, 약1.52초 격발 마법 피해30, 약2.52/3.52/4.52초 장판 화염 피해15씩이었다(검사용 AP20/SP30). 별도 화상은 약0.86초부터0.25초 주기로 발생했다. 빨간 피격 Kind2는 장판3회에만 있었고 격발에는 없었다.

`BP_Excalibur_OwnerEffects.PresentAAA1SBurstHit(Result)`를 추가해 기존 PresentHit 진입 앞에서 호출한다. 실제 Applied 결과이고, Attacker가 이 무기의 소유자이며, SourceId=Excalibur.Main·Attribute=Magic인 결과의 TargetLocationSnapshot에 기존 화염 피격 Kind2를1회 표시한다. 수명0.7초·Player 시계다. 현재 저장된 요청에서 이 조합은 AAA1S의 격발이다. 피해 요청의 Source/DamageName/Attribute/계수는 바꾸지 않았다. 향후 다른 Excalibur.Main 마법 타격을 추가한다면 이 표현 분류도 함께 검토해야 한다.

0.6초 꽂기 물리 피해는 빨간 피격을 만들지 않는다. 기존 화상 불꽃 Kind1과 후속 장판의 빨간 피격은 각각 원래 피해 콜백에서 그대로 표시한다. 격발에 맞지 않은 적의 위치에 임의 피격을 만들지 않는다. 화상 이펙트와 빨간 타격 스파크는 다른 표현이다.

## 범위·도구

- 저장 게임 에셋: Attack, OwnerEffects 두 BP만.
- 기존 비대상 그래프: Attack76개/OwnerEffects17개 동일. 새 몸체/BPI·기존 Visual·아트·Source·Config·다른 기존 게임 파일은 보호했다.
- 패치: `Scripts/Weapons/patch_excalibur_hit_presentation.py`. 완료 영수증이 있으면 재적용을 거절하며 원본은 `Saved/ExcaliburHitPresentation_20261021/Before`에 보존한다.
- AAA1S 전후 실행 검사: `Scripts/Weapons/test_excalibur_hit_presentation.py`, `aaa_pre.json`/`aaa_post.json`. GPU 옵션 `-HitVfxGPU`로 실제 격발의 빨간 피격만 분리 촬영한다. 검사 중 BP 확장/맵은 저장하지 않는다.
- 왕 후속 검사: 이전 진단 도구에 `-KingPost`를 사용해 결과를 `KingPost`에 분리 보존한다. 최초 중복2개 기록은 `Saved/UltimateHitAudit_20261021`에 유지한다.

## 최종 검증

- AAA1S `aaa_post.json`: success=true/11확인. 꽂기 약0.61초/격발 약1.51초/장판 약2.52·3.53·4.51초. 빨간 피격은 실제 격발에 정확히1개 추가됐고 준비/꽂기에는 없으며, 기존 장판3회에도 각1개씩 유지됐다. 전후 실제 피해13건(꽂기+격발+화상8틱+장판3틱)의 Source/속성/수치/순서가 전부 동일하다. 시각은 프레임 간격 오차만 있다.
- 궁극기 `KingPost/runtime.json`: success=true/11확인. 실제 기사검12+왕1 피해와13회 온힛=true 유지. 공허 피격12개/왕 피격1개, 기존 착지 파동11·후광12각1개 확인. 실제 생성 배우가 보이고 프레임이 진행됐다.
- 수정 후 재로드 검사에서 기존 게임/Source/Config4568파일은 실행 전후 SHA 동일. 패치 시 다른 그래프93개와 보호4568파일도 동일했다. 백업/패치 영수증은 같은 폴더의 Before/patch.json에 있다.
- 실제 격발의 화염 피격 PNG와 기사검/왕 적중 PNG 총3장을 D3D12로 출력하고 직접 확인했다. 각각 실제 생성 배우를 분리 촬영했으며 사용자 맵 전체 화면/다중 적/모든 방향의 가독성·OS키·장기플레이·Shipping 검증은 별도다. 초기 진단용 Attribute→int 배열 연결 실패는 명시적 ByteToInt로 보완한 도구 오류이며 원본 게임 에셋은 그 시도에서 저장하지 않았다. 기존 엔진 초기 Condition/delegate 경고는 이 수정으로 해결한 것이 아니다.

기존 전체 생성기를 재실행하면 이번 연결이 사라지거나 중복 호출이 복원될 수 있으므로 임의 전체 재생성을 하지 않는다. 버전/커밋/푸시는 변경하지 않았다.
