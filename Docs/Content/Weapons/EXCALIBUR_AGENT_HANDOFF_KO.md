# 엑스칼리버 제작·수정 인계

2026-10-30 최신 가열 후속: 공유 `M_Excalibur_Blade`에 검날 가로 폭 UV 게이트를 추가했다. 칼리번/봉인된 칼리번의 크로스가드 끝이2S 때 달아오르던 현상을 제거했고, Ex 금색 가드·세 무기의 검날 가열/룬/투명도는 보존했다. 저장 재질 GPU전후12장·가드/손잡이 변색0·검날/비가열 전후 차이0·보호10719파일 동일·런타임 오류0. [단계별 안내](CALIBURN_FAMILY_KO.md) 및 `Saved/BladeHeat_20261030` 참조. 재질1개만 게임 파일 저장, 미커밋/미푸시·버전 유지. 기존 생성기로 이 재질을 덮어쓰지 않는다.

2026-10-30 최우선 정렬 후속: 칼리번/봉인된칼리번의 sprite가 기본CENTER(16,32)여서 손잡이가 아래로 밀리던 것을 기존Ex와 같은CUSTOM(16,11)로 고쳤다. 두 sprite만 저장하고 원본텍스처/ArtSource·모션·판정·플레이어·맵은 보존했다. 실제Pixel플레이어8방향/7검술45자세·208검사/GPU6장·PIE오류0, 다른10718파일 동일. [단계별 안내](CALIBURN_FAMILY_KO.md)와 `Saved/CaliburnAlignment_20261030`을 확인한다. 현재 audit 도구에도3단계 손잡이 피벗 검사를 추가했다. 이전305전투검사는 이 시각 검사를 포함하지 않는다. 미커밋/미푸시·버전 유지.

2026-10-29 최우선 후속: [칼리번3단계](CALIBURN_FAMILY_KO.md). 벼락45는 `beb4314`로 로컬 커밋/미푸시한 뒤 새 두 단계의 자식 런타임·DA·픽업을 제작했다. 부모 검술 시간·계수·판정을 공유하며 충전2/2/3·벼락15/30/45, 마법검 없음/투척2대상/3대상, 일반/완충/강화2S 및 엑스칼리버 전용 X를 구분한다. 계승 유지·슈퍼아머·CC 면역·날개·게이지10 Player초/반동7초. 독립 효과는 생성 단계 설정을 저장하고, 기존 진화 후보만 봉인→칼리번→엑스칼리버로 연결한다. 새 후속은 미커밋/미푸시. Foundation·플레이어·기존 맵·ArtSource·HTML·버전은 보존하며 현재 플레이어 BP의 별도 사용자 변경은 손대지 않는다. 아래 기존 후속의 미커밋/7초 계승/두 단계 미제작 표기는 작성 당시 상태다.

2026-10-29 최우선 벼락 개편: [45스택 적용·검증](EXCALIBUR_LIGHTNING45_KO.md). 기존 연출 작업은245a147로 먼저 로컬 커밋했다. 이후 평타적중+1/1스킬적중+3,AAA1S는꽂기만+3·격발/회전/장판/화상제외, 획득기회제거/최대45·관통경계15/30/45,10Player초마다15감소·실제HP피해당9감소, 최대치유효적중갱신·계승45고정으로 변경했다. Source Id/기존 충전회복/호숫가온힛/다른판정은 보존했다. Runtime/OwnerEffects2BP만 수정·보호6230파일/77그래프 동일·재로드 실제전투124검사 통과. 새 개편은 미커밋/미푸시, 버전 변경 없음. 아래30스택/5회예산 설명은 과거 기록이다.

2026-10-29 사용자 의도 정정 완료: 최초 X는 대기 검 고정이 아니라 기존 검 들어 올리기→올린 정점 유지→시전 후 평소 자세 복귀다. 잘못 추가한 ResetIdle 우회/대기 가림을 제거했고, 기존Curve31의0~8번 올리기는 보존하면서9번 조기 대기 복귀만8번 정점으로 교체했다. 약0.27초 올리기 후1.4초 시전 끝까지 유지한다. Visual BP만 수정·나머지67그래프 보존·저장본 GPU PIE87검사 통과. 날개/마법진/7초 보호·플레이어/C++ 변경 없음. 거절된 이전 grip 도구는 외부 백업 후 제거하고 `patch_excalibur_raised_hold.py`로 대체했다. [현 동작·근거](EXCALIBUR_DRAGON_WINGS_KO.md). 아래 대기 손잡이 고정 설명은 이전의 잘못 해석한 단계다.

2026-10-29 손잡이·날개 식별성 후속 완료: 최초 X는 기존 대기 손잡이 자세와 방향별 가림을 유지한다. 날개는 크기 변경 없이 약0.85초에 선명해지고 시전 중 밝기·가장자리 입자로 강조한다. 중앙 용 문양만 옅게 해 분리하고 바깥 마법진은 유지한다. Visual2그래프·중앙 문양 색상과 날개 전용 C++만 수정. Editor/게임 빌드·GPU PIE80검사 통과, 고정 프레임 촬영으로 전체 마법진 유지 확인. [상세·검증 제한](EXCALIBUR_DRAGON_WINGS_KO.md).

2026-10-29 추가 요청 완료: 최초 X 마법진·용 문양을 시전 완료 1.4초까지 유지하고, 계승 발동 후 7 Player초 슈퍼아머·저지불가를 부여한다. 계승 조기 종료/사망/해제 시 자신의 핸들만 회수한다. Visual/OwnerEffects의 해당 그래프만 수정했고 기존 88개 그래프 보존·GPU PIE74검사 통과. [적용 상세와 증거](EXCALIBUR_DRAGON_WINGS_KO.md).

2026-10-29 최신 후속은 [계승 용 날개](EXCALIBUR_DRAGON_WINGS_KO.md)와 [사망 시 검 숨김](EXCALIBUR_DEATH_HIDE_KO.md)이다. 최초 X 시전 1.4 Player초/World0.001, 완료 후 기존 7초 계승·0.4배 감속 유지. 승인한 작은 용 날개의 투명도 전환·8방향 및 이동 금빛 입자를 기존 무기 연출에 더했다. 무기 전용 C++와 Attack/OwnerEffects만 연결했고 플레이어 원본·Foundation은 유지한다. Editor·게임 빌드와 GPU PIE39검사 통과. `0.5.0.1` 커밋 이후 미커밋 후속이므로 이전 문서의 날개 미적용 문구는 이력으로 본다.

2026-10-25 로컬0.3.3.3의 [최신 표시 보정](../Player/PLAYER_LOCAL_0333_KO.md)을 우선한다. 대기 검은 몸체 WASD와 별개인 HTML 마우스 기준 가림으로 복원했고, X 문양·원탁·잔상·AAA1S 장판은 몸체 뒤, 기사검/마법검은 위치 기준으로 정리했다. 피해·판정·시간·그림은 유지한다. 달리기 배율0.2/상한20fps와 함께5BP를 저장했다. 0.3.3.1의 중심·잔여 전환·A1S 첫타 수명 보정은 루트 LOCAL_PATCHES.md를 따른다. 아래 'A1S 개선은 다음 작업' 문구는 당시 이력이다. 전체 이전 생성기로 덮어쓰지 않는다.

2026-10-25 AAA·일반1S의 최우선 아트/거리 후속은 [확정32×32 찌르기](EXCALIBUR_THRUST32_KO.md)다. AAA 은백색/1S 금빛 강화·몸 양옆 보조 검풍·뒤말림 제거·앞뒤층·입자/차징을 저장했다. 전방200cm/폭75, 완성형0.10·소멸최소0.04. 새 ApprovedThrust32 폴더와 외부/ArtSource06·활성HTML을 사용한다. 아래 이전 AAA/1S 삼각형·슬림 추가층·150cm 및 그림불변 문구는 이력이다. A1S 검풍 개선은 다음 작업이며 기존 A1S/AA1S·공통·플레이어·맵·VERSION0.3.3·Git공유는 유지한다.

2026-10-24 최신 검풍 수명은 [독립 검풍](EXCALIBUR_WIND_LIFECYCLE_KO.md)을 우선한다. 사용자 확정 완성형0.10 Player초/소멸 각 단계 최소0.04 Player초/생성 공속비례/20%잔류 보정 없음. 평타와1S·A1S·AA1S 검풍을 독립 Visual 인스턴스로 재생해 다음 공격이 이전 검풍을 덮어쓰지 않는다. 정상 종료는 잔여 소멸, 취소는 해당 실행 검풍 제거, 해제/사망은 유효성 검사 정리. 피해·선후딜·장판·공통·캐릭터·맵·버전/Git 미변경. 저장2BP/보호5,395파일 보존, 실제 PIE22사례317검사·HTML149검사·GPU6장·최종30검사 통과. 외부/ArtSource의05_WindTiming_20261024는 그림 변경 없는 코드 후속이다. 이전 전체 생성기로 덮어쓰지 않는다.

2026-10-23 최우선 후속은 [검풍·화상·아발론 적용](EXCALIBUR_FINAL_FIXES_KO.md). Visual의 Trail/SecondTrail 전용 투명 재질, 격발·장판 화상의 새 DOT 비중첩 기간갱신/틱유지 및 장판 검사0.25초, 아발론7스탯 처치당 독립 무기한 증가분을 적용했다.100회 상한·최종보상·해제후 성장 유지. 아래 같은 날짜의 검사1초/공통 변경 보류/실제 화상 미연결 문구는 이전 단계다. 원본4BP 백업과 저장후 전투47/기존밸런스165검사 통과, 비대상194그래프·보호5,394파일 동일. GPU/HTML 최종 결과는 전용 문서 참조. 추가 공통·스탯·플레이어·아트·맵·버전·브랜치·커밋·푸시 변경 없음.

2026-10-23 최신 후속은 [밸런스·연출 적용](EXCALIBUR_BALANCE_VFX_20261023_KO.md)을 우선한다. AAA/일반1S 타격0.7~0.9·총1.2초/AP1.3·2.0, A/AA/A1S/AA1S250cm·2S완충400cm, AAA1S꽂기0.5초·검풍동기균열/예열6불씨/지속붉은균열맥동/추가6분출불꽃, 독립1S금빛입자와2S격발·취소기준쿨다운을 적용했다. 공통 변경과 화상검사0.25초는 사용자 지시로 보류(현재1초). 게임4BP+신규전용아트, 외부/ArtSource04·활성HTML을 사용한다. 기존공통·플레이어·맵·DA·버전보존, 커밋/푸시 없음. 아래 같은 날짜의 게임플레이미변경/꽂기0.6초는 앞선 단계 기록이다.

2026-10-23 최신 외형은 [승인 HTML VFX 프로젝트 적용](EXCALIBUR_HTML_APPROVED_VFX_KO.md)을 따른다. AAA원형검풍/성장·지속균열/첫격발/전역불똥/조용한경계/구큰불장판제외,회복현재발0.5초,일반검풍색보정·1S추가금빛층제거. Visual/Attack.UpdateVisual/GroundField 표시만 변경하며 피해·공전·공통/플레이어·맵·버전·Git은 유지한다. 아래10/21의 균열없음·기존불꽃유지는 과거 외형이다. 최종 검사 상태는 현재 작업 기록과 Saved/Excalibur_HTMLApply_20261023을 확인한다.

2026-10-21 최신 [AAA1S 은은한 검 열기/Trail 후속](EXCALIBUR_AAA1S_CURRENT_KO.md) 저장 완료. 사용자가 아래 큰 균열 바닥을 거절해 교체 지면을 숨기고 원래 바닥이 보이는 저알파 붉은 기운/0.67배 가시 반경의 작은 방출로 바꿨다. 검날은 꽂기0.6→격발1.5초 가열, 기존2S0~3초 유지. 플레이어32×32와 VFX192×192 기반은 별개이며32×32 효과로 변환했다고 말하지 않는다. UpdateAAAEarth의 파괴 후 동일Tick 재생 접근을 수명 종료 요청/유효성 가드로 수정했다. Visual/GroundField/M_AAAEarth3에셋만 저장,4572보호파일 동일. D3D12 정상16/취소11 및 재로드·범위·GPU·한글 오류검사34 PASS. Saved/AAA1SEmbersRefine_20261021이 최신이고 아래 EarthRework 외형/오류 검사 이력은 현재 승인 외형을 뜻하지 않는다. 꽂기125/격발장판250, 장판 화상만 갱신 및 공통/플레이어/HTML/버전/푸시 미변경.

2026-10-21 최우선 [AAA1S 대지 예열/화상 장판 개편](EXCALIBUR_AAA1S_CURRENT_KO.md) 완료. 사용자 승인으로 꽂기만 반경125cm, 격발/장판250cm×사거리배율. 장판 SP0.5 직접 피해/온힛을 제거하고 동일화상2초 비중첩 갱신만 수행. 기존 꽂기화상금지/격발SP1마법+화상 유지. 원형 예열0.6~1.5→지열격발1.5~1.95→범위표시 열지면/기존불꽃으로 변경, 새 래스터 없이 절차형 머티리얼/풀캔버스 복제 사용. Attack/Visual/GroundField3BP+표현4에셋, 다른4568원본파일 동일. 실제5사례75검사/재로드·스코프·GPU47검사/최종9장 중3장 직접 확인 PASS. Saved/AAA1SEarthRework_20261021의 단계별영수증/백업/실기/GPULayers/validation이 최신. 아래 이전 화상8틱/장판직접피해·전체250반경/타원·기존AttackSHA 기록을 현재로 사용하지 않는다. 기존외부HTML·사진/공통·플레이어/다른무기/버전·커밋/푸시 미변경.

2026-10-21 최우선 [AAA1S 현재 효과/화상 시점](EXCALIBUR_AAA1S_CURRENT_KO.md): 사용자 지시로 꽂기 화상을 격발 성공 적중으로 이동했다. Attack.InitializeExecution의 AAA Burn=false/StartSecondHit의 AAA Burn=true 두 기본값만 저장. 꽂기0.6초 AP1물리만,1.5초 SP1마법격발+화상부여,1.75초부터0.25초 간격8틱 SP0.25화염,장판2.5/3.5/4.5초 SP0.5화염. 기본반경250cm×사거리/100 고정원/기존5초 마법검 회전·확산 파동·온힛 유지. 저장본 정상19+격발전취소9+재로드7검사 PASS, 다른75그래프·보호4570파일 동일. 기존 다른 BP/아트/공통·맵·버전/커밋/푸시 미변경. Saved/AAA1SBurnTiming_20261021에 원본·결과. 아래 ‘꽂기 화상 유지’는 이 수정 전 이력이며 예전 확산 영수증의 Attack SHA/화상 피해 순서는 최신 상태가 아니다.

2026-10-21 [AAA1S 확산 파동 복원](EXCALIBUR_AAA_SPREAD_KO.md) 완료. 사용자가 불장판은 보이고 파동만 없다고 확인했다. 기존 확정 impact8장을 재사용해 Kind15 독립 파동을1.5~1.95초에 연결했다. Attack.StartSecondHit의 기존Kind14분기/OwnerEffects.EmitEffect/new Visual.InitializeAAA1SBurst 및 전용 Flipbook1개만 저장. 기존139그래프·보호4567파일 보존. 전체 합성 GPU8장/격발3장 직접 확인, 피해 회귀15검사/재로드30검사 통과. 꽂기·격발·화상·장판 피해13건의 Source/속성/수치/순서와 앞선 빨간 적중/왕 중복 수정 유지. 새 그림·공통C++·몸체·맵·버전/커밋/푸시 없음. Saved/AAA1SSpreadFix_20261021와 AAA1SSpreadAudit_20261021에 결과·백업 보존. 앞선 적중 스파크만 촬영한 검사는 전체 확산 파동 검증과 구분한다.

2026-10-21 [왕 적중 중복·AAA1S 격발 피격](EXCALIBUR_HIT_PRESENTATION_KO.md) 후속 완료. Attack의 무조건 왕 Kind8 호출만 제거하고 실제 피해 표시/착지 파동·후광을 유지했다. OwnerEffects는 실제 AAA1S 격발(Main/Magic) 적중에 기존 화염 피격 Kind2를 추가했다. 사용자 확정은 ‘불꽃이 퍼지는 격발부터’이며0.6초 꽂기와 별도 화상은 그대로다. 두 BP만 변경/기존93그래프·보호4568파일 동일. 실제 AAA 전후 피해 Source/속성/수치/순서13건 동일, 빨간 피격1.51초 추가·장판3회 유지. 궁극기13온힛/기사12+왕1 피해, 피격12+왕1/착지파동·후광 보존 통과. 재로드 실행각11확인/GPU3장 직접 확인. 아트·몸체/BPI·런타임 공통·버전/커밋/푸시는 변경하지 않았다. 원본/결과 Saved/ExcaliburHitPresentation_20261021, 기존 전체 생성기를 임의 실행하면 이 후속이 사라질 수 있다.

2026-10-18 새 플레이어 연결 후속: [몸체 BPI/무기별 프로필 계약](../Player/PLAYER_PIXEL_BP_KO.md). Attack/Runtime/Visual 세 BP의 좁은 호출 지점만 수정하고 DA_ExcaliburBodyAnimation을 추가했다. 평타3·1S4파생·2S차징/발사·Q·X 최초/재시전을 새 몸체와 연결한다. 새 플레이어의 무기 대기는 몸체의 WASD 방향을 사용하며, BPI 미구현 기존 테스트 플레이어는 이전 마우스 방향을 유지한다. 피해/계수·시전시간·비용·온힛·충전·기존 손/VFX 아트는 그대로다. 기존2779노드/핀 값 보존과4558보호파일 불변을 대조했다. 실제 PIE/화면 최종 결과는 현재 작업 기록을 따른다. 전체 무기 생성기를 재실행하면 이전 모든 후속 패치 뒤에 `Scripts/Player/connect_excalibur_body.py`를 적용해야 한다. 버전/커밋/푸시 없음. 아래 ‘새 몸체 미적용’은 이 연결 이전 이력이다.

2026-10-17 동일0.3.3 후속 공유 대상: [흰선 잔류 정리](EXCALIBUR_TRAIL_RESET_KO.md)·[칼날 기부/2스킬0~3초 가열](EXCALIBUR_HEAT_FOLLOWUP_KO.md)·[원탁13회 온힛/왕6·6/계승 충전](EXCALIBUR_ROUND_ONHIT_CHARGES_KO.md). 머티리얼1+Visual/Attack/OwnerEffects/Runtime4에셋을 기존 검사 영수증 SHA와 대조했다. 아래 작업 당시의 미푸시 표기는 과거 이력이며 최종 원격 공유는 Git 기록을 따른다. 플레이어 신형 몸체/애니메이션은 게임 미적용이며 이번 공유에도 포함하지 않는다.

2026-10-16 최신 로컬 밸런스: [원탁13회 온힛/왕6·6/최초 X3충전·반동0](EXCALIBUR_ROUND_ONHIT_CHARGES_KO.md). 재시전은 충전 수/회복 진행도를 보존한다. Runtime/OwnerEffects/Attack3에셋만 저장, 비대상그래프140개/보호3,366파일 불변. 저장본 네이티브 PIE385확인·12기사검+왕1 실제 OnDamageHit13회·충전전환/쿨감40% 회복 통과. 공통C++/Visual/기존아트·플레이어·맵/버전0.3.3·커밋/푸시는 변경하지 않았다. 과거 전체 생성기는 옛 OnHit=false/왕5·5를 복원할 수 있어 마지막에 patch_excalibur_round_onhit.py를 확인한다. 실제 화면/모든 표적 배치 보장은 별도다.

2026-10-16 로컬 추가 후속: [평타·스킬 손 표시](EXCALIBUR_ACTION_HANDS_KO.md)를 Visual BP에 연결했다. 쥔 구간만 기존 독립 손을 표시하며 AAA1S 박힘·원탁 거대화/원격 귀환·복귀에는 숨긴다. 승인 A 대기/기존39그래프/보호3,368파일 불변, 재로드·임시 PIE2,543단언/실제입력5개 통과. 플레이어/GPU 최종 맞물림은 후속, 버전0.3.3/커밋/푸시 변경 없음. 아래 공격 손 미적용 표기는 이 후속 이전 이력이다.

2026-10-16 로컬 후속: 사용자 A 선택으로 [마우스 회전 대기·독립 손·가림](EXCALIBUR_IDLE_A_KO.md)을 Visual BP에만 적용했다. 기존 공격·스킬/플레이어는 불변이며 새 몸체는 미적용이다. 저장본 재로드·임시 PIE 281단언 통과, GPU 외형은 미검증. 전체 과거 제작기를 재실행하면 덮어쓸 수 있으므로 이 후속 패치를 별도로 확인한다. 버전0.3.2 유지·커밋/푸시 없음.

최신 공유0.3.2: [원탁 극저속·슬림 검풍·맵 연결](EXCALIBUR_032_KO.md). 원탁 재시전만 World0.001, 이전 해방 감속은 유지하고 종료/취소/사망 정리로 복구. 검풍은 실제 판정 폭과 분리한 고정 두께, 길이만 사거리 비례. 아래 판정폭·미푸시·0.3.1 표기는 당시 기록. feature/map-integration에 공유하며 맵 최종cm/px는 미확정. 사용자 요청으로 이번 최종판은 최소검사만 하고 전체회귀/GPU촬영/Shipping은 생략. 재생성 마지막은 export_thrust_wind.cjs → repair_thrust_wind.py → patch_round_time_freeze.py.

2026-10-14 추가 표현 후속: [평타3·1S 검풍 실제 적용](EXCALIBUR_THRUST_WIND_KO.md). 은백색 평타 검풍을 실제 판정 폭에 가깝게 두껍게 하고 금빛1S와 구분, Visual 표현 레이어만 추가. 이전 원탁/룬/AA1S/쿨다운 후속 모두 보존. 재생성 마지막에 `export_thrust_wind.cjs → repair_thrust_wind.py` 적용. 로컬만 저장, 버전/커밋/푸시 없음.

2026-10-14 최우선 후속: [연계 쿨다운·자동사출7초](EXCALIBUR_RHYTHM_AND_MAGIC_TIMER_KO.md). 1스킬 사용 간격=각 실제 액션 EndTime/TimeScale, 충전10초/CDR 유지. 회전/2S 종료 뒤 새7초, AAA 회전 시작 검 지급 제거. 아래5초/남은 시간 보존/AAA1개 지급은 이전 기록. 재생성 마지막에 `Scripts/Weapons/patch_excalibur_rhythm.py` 적용. 이름은 호숫가의 여인의 축복. 현재 feature/map-integration/0.3.1, 커밋·푸시 없음. 원탁 후속은 [원탁 잔상 수정](EXCALIBUR_KING_VFX_REVIEW_KO.md).

최신0.3.1: [AA1S 실제 후퇴 경로](EXCALIBUR_AA1S_RETREAT_PATH_KO.md). 실제 위치를 샘플링한4월드구간에 잔상을 남긴다. 이동/벽/취소223+기존회귀220=443체크 PASS. 이전 검풍·방향·룬 패치도 함께 공유하며 재생성 마지막은 `repair_rune_presentation.py → repair_aa1s_retreat_path.py`다. 아래 「푸시 없음」은 각 작업 당시 기록이며 최종 결과는 루트검증/Git를 따른다.

최신 방향 보정: [AA1S 검풍 방향](EXCALIBUR_AA1S_DIRECTION_FIX_KO.md). 새 검풍의 잘못된 +90도를 제거했다. 마우스 쪽 검풍/반대쪽 실제 후퇴를8방향 GPU와 원본프레임으로 대조했다. 방향·이동65+픽셀8+기존회귀220=293체크 PASS, Visual 한 함수만 변경/다른35그래프 및3106보호파일 동일. 기존 룬 효과 유지. `repair_aa1s_wind.py`도 직접AimYaw로 생성한다. 커밋/푸시 없음.

최신 표현 후속: [보유 룬·완성 입자](EXCALIBUR_RUNE_PRESENTATION_KO.md). 원본 룬22픽셀의 단계별 점등·점멸,4자루 진입 강조와 검신을 따라가는 작은 푸른 도트를 적용했다. 재생성의 마지막에 `repair_rune_presentation.py`를 실행한다. 실제PIE367체크+GPU픽셀4대조 PASS/촬영11장,3107파일 중 예정4에셋만 차이. 커밋/푸시하지 않았다.

최신 로컬 수정: [AA1S 베기 검풍 복구](EXCALIBUR_AA1S_WIND_FIX_KO.md). Visual의 AA1SSlash 레이어와 Attack 취소 시 표시해제를 추가했다. 재생성 마지막에 `repair_aa1s_wind.py`를 실행한다. 이전0.3.0 공유 이후의 로컬 수정이며 아직 커밋/푸시하지 않았다.

공유 버전: **0.3.1** · `feature/excalibur` · update 대상 PR용. 엑스칼리버 VFX 후속을 게임 Content·문서로 공유한다. 각 작업 당시의 「커밋/푸시 없음」은 작업 시점 기록이다. 독립 HTML 설명서·갤러리·원본 도트·제작 도구는 별도 전달한다. 최종 원격 공유 결과는 프로젝트 루트 `Docs/History/작업_기록_검증.md`와 Git 기록을 확인한다.

최신 기능 후속: [자동 투척 일시정지](EXCALIBUR_AUTO_THROW_PAUSE_KO.md). AAA1S 회전/2S 차징 중 남은 자동 투척 시간만 보존하고 마지막 조건 해제 뒤 재개한다. 정지 중 획득 갱신은 남은5초, 충전/패시브/UI 반복 타이머는 유지한다. Runtime BP 전용이며 재생성의 마지막에 `repair_auto_throw_pause.py`를 적용한다. 이번 작업은 로컬 적용이고 커밋/푸시하지 않았다.

최신 표현 수정은 [도트 탑뷰 적용·검증](EXCALIBUR_PIXEL_PRESENTATION_KO.md)을 먼저 확인한다(2026-10-12 후속). 렌더 설정과 노출 독립 머티리얼, 원탁12표식/계승 테두리/개별 꼬리/거대검 후광 및 장판 방향을 적용했다. 재생성 마지막은 `repair_magic_round_rules.py → repair_pixel_presentation.py → stabilize_pixel_exposure.py`이며, 앞서 `export_pixel_presentation.cjs`로 프레임을 컴파일한다. 이 작업은 로컬 변경이며 별도 커밋/푸시하지 않았다.

2026-10-12 · UE 5.8 · `feature/excalibur` · 대상: **3차 엑스칼리버**

다음 에이전트는 프로젝트 루트의 `AGENTS.md`, `Docs/History/작업_기록_검증.md`, `Docs/AI/AI전용.md`, `TEAM_DEVELOPMENT_RULES.md`를 먼저 읽는다. 모든 실행 호출 전 검증 파일을 실제로 다시 읽는다. 공통 C++·캐릭터·다른 담당자의 기존 변경을 수정하지 않는다. 이 문서의 최신 규칙은 같은 날짜의 앞선 연출 보강 기록보다 우선한다.

## 바로 시험하기

Unreal Content Browser에서 `/Game/Game/Tests/Weapons/Excalibur/L_ExcaliburTrial`을 열어 **Play**한다. 시험 설정 Actor가 기존 플레이어에 무기와 임시 스탯을 지급한다. Simulate와 실제 소유 플레이는 다르다.

- 좌클릭: 평타. 우클릭: 기사왕의 검술. Shift: 서른 개의 횃불과 같은 빛. Q: 마법검 투척. X: 계승/원탁.
- 1스킬은 처음 충전0, 기본10 Player초마다 충전1. 시험 시간을 줄이려면 전용 시험 설정 또는 무기 BP를 조절한다.
- 계승 사용권은 같은 플레이어/DA 최초 획득 때1회. 반복 획득으로 다시 지급하지 않는다. 층당 보충은 층 담당자의 `GrantInheritanceUses` 연결이 필요하다.
- 기본 스탯과 최종 cm/px는 미정이다. 현재 시험 도트 크기는3.125cm, 몸 그림은 별도32×32 임시 Proxy다.

## 최신 수정 규칙

### 마법검

보유 상한4. `HeldSwords` 배열의 유효한 Actor가 실제 보유 스택이며 비행 중인 검은 배열에서 빠진다.

자동 사출은 **Player5초**다. 다음 두 조건이 모두 시계를 다시5초로 잡는다.

1. 검 획득·수동/자동 투척·검 제거로 보유 수가 바뀜.
2. 검술의 유효 피해 적중으로 검 획득이 시도됨. 이미4개여도 갱신하며5번째 검은 생성하지 않는다.

1S/A1S/AA1S의 사용/빗나감은 갱신하지 않는다. 해당 검술의 실제 성공 피해만 `PerformHit → ResetAutoThrowTimer`를 호출하고 획득 게이트를 통과한다. A1S는 두 타격 각각 최대1회 생성이다. 같은 타격이 여러 적에게 닿는 것은 여러 자루 생성이 아니다.

AAA1S는 기존 합의대로 **공격 회전 시작(시작+1.5초)**에 검1개 획득을 시도한다. 꽂기(0.6초)에는 생성하지 않는다. 격발이 빗나가도 회전은 시작되므로 이 획득은 별도 시작 조건이다. 이미4개면 수는 유지하고 시계만 갱신한다. 회전 중 다시 사용하면 회전 종료 시각을 새+5초로 연장하며 기존 회전 진행/이번 바퀴 적중 집합은 유지한다.

회전·비행·장판·추가 온힛 피해 자체는 획득 시계를 갱신하거나 검을 추가하지 않는다. 새 검은 현재 공통 회전의 남은 시간에 합류하고 물리 슬롯0/2/1/3 중 빈 곳을 사용한다. 계승 중 황금검은 투척과 동시에 보충되어4개를 유지한다. 투척 쿨타임1초와 Player2초 수명/정상 비행 속도는 유지한다.

파괴된 보유 Actor는 런타임의 `SyncHeldSwordCount`가 역순으로 정리한다. 자동 시계/보유 수를 UI 전용 변수와 따로 중복 관리하지 않는다.

### 평타 콤보

평타 완료 뒤 **1.0 Player초** 유지(종전1.2초에서 단축), 공속과 무관하다. 종료 직전0.2초 입력 예약과0.18초 복귀/0.08초 동작 연결은 유지한다.

구르기가 성공하면 시전 중/평타 사이의 콤보와 예약 입력을 지운다. 다른 스킬 승인에도 지운다. 1스킬은 먼저 A/AA/AAA를 읽어 연계 형태를 선택한 뒤0으로 소비한다. 실패/쿨타임 차단 입력은 성공한 스킬 사용으로 취급하지 않는다.

평타 사이의 구르기/다른 등록 스킬은 `ComboGuard`라는 보호·이동·비용 없는 감시 액션과 기존 `OnActionCancelled`를 사용한다. 이 감시 액션은 콤보 유지 중 액션 개수에1개 추가되지만 행동을 차단하지 않는다. Roll 사유는 즉시 `ClearCombo`; OtherSkill은 동기 입력 분기의 기본공격 연속/검술 단계를 소비한 뒤 정리하며 다른 아이템 입력은 다음0.03초 무기 타이머에서 정리한다. 같은 프레임의 콤보 입력을 Tick에서 먼저 지워 연계를 끊지 않도록 주의한다. 만료·해제 때 감시 액션과 구독을 정리한다.

취소된 실행의 `FinishCombo`가 이미 초기화한 단계를 뒤늦게 복구하면 안 된다. 기존 CC/수동 취소 후의 짧은 유지 규칙은 별도로 보존한다.

### 원탁과 도트 크기

소환 용 문양64×64와 원128×128, 출격 전12검은 **플레이어 중심**이다. `RoundCenter`는 공격 표적이며 소환 위치로 재사용하지 않는다. 각 단계에서 표적 중심을 조회한 뒤 비행 궤적은 고정한다. 마지막 왕의 일격은 표적 위치에서 발생한다.

문양의 최종 덮어쓰기는 `UpdateBlade → UpdateExtraVisuals 반환 → ShowRoyalSigils`에서 매 프레임 실행한다. 이전처럼 조건 분기의 말단에만 붙이면 초기 소환 프레임에서 표적 원이 다시 나타난다.

본체검32×64와 기사검12종32×64는 모두 동일 cm/px다. 기사검 추가1.25배 확대를 제거했고 `KnightVisualScale=1.0`/`MotionPixelSize=Visual.PixelSize`다. 검마다 실제 그림의 폭과 형상이 다르므로 보이는 폭이 같아야 하는 것은 아니다. 원탁 물리 대검128×256도 같은 PixelSize라 더 큰 원본 도트 수만큼 커진다. 사거리 대응 검풍·오오라·실루엣의 연출 스케일과 무기 원본의 도트 배율을 혼동하지 않는다.

원탁 기사검 판정 폭75cm, 왕의 일격 원형반경250cm는 승인된 시험값이다. 평타/검술/횃불 해당 범위와 검풍은 `S=max(Range,0)/BaseRange` 선형 배율. 원탁 폭·마법검 공전/비행은 별도 규칙이다.

## 실제 에셋과 함수

- `/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur`: 비용/입력/스킬 정의/UI 상태 정의.
- `/Game/Game/Objects/Items/Weapons/Excalibur/RunTime/BP_Excalibur_W`: 등록/해제, 스킬별 진입 함수, 콤보/충전/보유 검/자동 사출. `GrantHeldSword`, `BeginSwordOrbit`, `TryLaunchHeldSword`, `ResetAutoThrowTimer`, `SyncHeldSwordCount`, `ClearCombo`가 이번 핵심이다.
- `Actors/BP_Excalibur_Attack`: 실행별 핸들/시계, 판정/피해/이동, 원탁12경로와 왕의 일격.
- `Actors/BP_Excalibur_Visual`: 검/룬/열기/검풍/소환 문양. 평시 자세가 실행 자세를 덮어쓰지 않게 한다.
- `Actors/BP_Excalibur_MagicSword`, `BP_Excalibur_GroundField`: 보유·회전·독립 비행/독립 장판.
- `Actors/BP_Excalibur_OwnerEffects`: 플레이어 수명의 버프·계승·감속 복구·반동·전용UI.
- 무기 루트의 `BP_Excalibur_Pickup`, `UI`, `Effects`; 아트는 `/Game/Game/Art/Items/Weapons/Excalibur`.

## 제작 도구: 프로젝트 밖, Git 제외

실제 도구 폴더:

`C:/Users/ghksd/Desktop/Action_RogLike/game_dev/Excalibur_Production_Tools`

프로젝트의 `Scripts/Weapons/Excalibur`는 이 폴더를 가리키는 **로컬 Windows 디렉터리 연결(junction)**이다. 사본이 아니다. 기존 생성기의 모듈/경로를 유지하려는 호환 연결이며 Git에 포함하지 않는다. 다른 PC에서는 이 폴더를 별도로 받아 `Connect-Project.ps1`로 연결한다. Git clone만으로 제작기 Python을 받을 수 없다. **저장된 BP/DA/uasset은 Python 없이 정상 실행·수동 수정할 수 있다.**

도구별 역할:

- `rebuild_visual_repair.py`: 기존 무기 콘텐츠 전체 재작성. 마지막 순서는 `repair_visual_parity.py → repair_magic_round_rules.py`다. 앞선 수동 수정은 덮어써지므로 대상 BP 백업 후 실행한다.
- `run_magic_round_repair.py`: 이번 규칙만 갱신하는 진입점. 최종 규칙 보강 후 피해 함수를 연결한다.
- `refresh_giant_material.py`: 거대검 빛/머티리얼 부분 갱신 후 최신 규칙 재적용.
- `bp_authoring.py`: 그래프/핀/함수/컴파일/저장 도우미.
- `test_magic_round_rules.py`, `test_basic_continuity.py`, `test_excalibur_round.py`: 새 규칙/연타/13판정 시험.
- `test_excalibur_{pie,skills,boundaries,death,trial,walls}.py`: 기존 통합/경계 시험.
- `test_excalibur_render.py`: 실제 Unreal SceneCapture. 브라우저 미리보기가 아니다.
- `run_saved_weapon_audit.py`: 저장 에셋 컴파일/카탈로그 검사. 촬영/PIE와 동시에 저장하지 않는다.
- `Inputs/art_import.json`: 재생성용 임포트 매니페스트 보관본. 프로젝트 `Saved/Excalibur/art_import.json`은 최초 제작 시 기록이다.
- `tool_manifest.json`: 분리 시 도구/입력 파일 SHA256 목록.

갤러리 입력은 프로젝트와 같은 상위 폴더의 `Weapon_Design_Gallery`에서 읽는다. `BasicAttacks`, `SkillOne`, `SkillTwo`, `Inheritance`의 확정 동작 JSON 및 원본 아트가 전체 재생성에 필요하다. 갤러리/도구는 별도 로컬 자료다. `ArtSource` 원본은 Git/외부 업로드하지 않는다. 생성된 게임 Content 아트 uasset은 참조 보존을 위해 Git LFS로 공유한다.

에디터/PIE를 닫고 `.uproject`를 명시해 UE5.8 `UnrealEditor-Cmd.exe -ExecutePythonScript=...`로 제작기/검증기를 실행한다. 기능 시험은 `-nullrhi`, 실제 렌더는 `-RenderOffscreen`을 사용한다. 대화형 에디터를 켠 채 다른 프로세스에서 같은 uasset을 저장하지 않는다. 필요할 때는 닫힌 에디터에서 정식 Editor 빌드(`-NoHotReload`)를 한다. `ARItemInstance` 시작 충돌을 Content 삭제/클래스 이름 변경으로 해결하지 않는다.

## 검증과 남은 범위

이번 실제 결과는 [최신 검증 결과](EXCALIBUR_MAGIC_ROUND_FIX_VALIDATION_KO.md)를 확인한다. 과거 전체 연출 비교는 [전체 비교서](EXCALIBUR_ANIMATION_PARITY_AUDIT_KO.md), 상세 스킬 수치/타이밍은 [확정 구현 계획](EXCALIBUR_IMPLEMENTATION_PLAN.md), 사용법은 [Blueprint 안내](EXCALIBUR_BLUEPRINT_USAGE_KO.md)다.

Source/Config·기존 테스트 적/맵/플레이어는 이번 수정 전 SHA를 보존한다. 별도로 남아 있던 사용자 변경은 이번 커밋 대상이 아니다. 무기 자체의 Content/Config 태그/인계 문서만 공유한다. 버전0.2.1을 새 정식 릴리스로 재선언하거나 main/update에 직접 푸시하지 않는다.

남은 것은 실제 사람의 조작감/밸런스/최종 캐릭터와 UI 통합, 미제공 SFX, 최종 cm/px, 층당 사용권 지급, 봉인된 칼리번·칼리번의 별도 런타임/진화, SaveGame/새 Player Actor 보존, 여러 아이템의 월드감속 소유권, Shipping 패키징 시험이다. 현재 Blueprint 시제품을 이 범위까지 완료했다고 주장하지 않는다.
