# 엑스칼리버 계승 용 날개 연출

> 2026-10-30 현재: 계승 유지·슈퍼아머·CC 면역·날개·게이지10 Player초, 이후 반동도10 Player초다. 최초 시전1.4초/World0.001, 유지World0.4다. [단계별 규칙](../현재기준/CALIBURN_FAMILY_KO.md)과 [공유 상태](../../../../Weapons/검/README.md)를 따른다. 아래7초 전제 도구/검증은 제작 당시 이력이다.

계승 연출은 `245a147` 및 후속 칼리번 커밋으로 작업 브랜치에 푸시했다. 이후 반동10초는 로컬 미커밋 후속이며 공유 VERSION0.5.0/로컬 표기0.5.0.1을 유지한다.

## 적용 동작

- 최초 X 계승 시전은 기존 0.3초에서 1.4 Player초로 늘렸다. 시전 중 World 시간 배율은 원탁 재시전과 같은 0.001이며, 완료 시 기존 계승의 World 배율 0.4배·10 Player초 강화로 이어진다.
- 후속 요청 반영: 최초 X의 금색 마법진 `CastRing`과 용 문양 `Sigil`은 1.4초 시전이 끝날 때까지 유지한다. 기존 0.3초 표시 제한을 바꿨으며, 원탁 재시전의 표시 시간은 유지한다.
- 계승 강화가 실제 발동한 순간부터 10 Player초 동안 슈퍼아머와 저지불가(CC 면역)를 추가한다. 시전 중의 기존 액션 보호에서 계승 보호로 이어진다. 계승 조기 종료·사망·해제 시 저장한 개별 핸들로 계승 보호만 회수하고 다른 출처의 보호는 유지한다.
- 승인한 작은 금빛 용 날개를 플레이어 뒤에 표시한다. 식별성 후속으로 시전 후 0.10초부터 0.75초 동안 투명도를 높여 약 0.85초에 선명해진다. 크기나 펼침 동작은 바꾸지 않는다. 시전 중 한 번의 약한 밝기 강조와 가장자리 생성 입자를 더하며, 계승 유지 중에도 실제 플레이어의 8방향 표시를 따른다.
- 사용자 의도 정정: 최초 X의 기존 검 들어 올리기 동작을 약0.27초 재생하고, 가장 높이 올린 자세를1.4초 시전 종료까지 유지한다. 원래 `Curve31`의0~8번 올리기 샘플을 보존하고,9번의 대기 복귀 샘플만8번 정점으로 바꿔 유지한다. 시전 완료 후 기존 복귀 흐름으로 평소 자세로 돌아간다. 앞선 `ResetIdle` 대기 고정과 대기식 가림은 잘못 해석한 변경으로 제거했다. 다른 공격·원탁과 플레이어 애니메이션은 그대로다.
- 날개와 같은 금색으로 겹치는 중앙 용 문양만 최초 X 동안 불투명도 0.6→0.22로 낮춘다. 바깥 마법진은 원래 밝기와 시전 완료까지의 표시를 유지한다. 원탁 문양의 밝기는 변경하지 않는다.
- 이동·구르기 등 실제 속도가 있는 동안 작은 금빛 입자를 0.13 Player초 간격으로 남긴다. 각 입자의 생성 위치는 월드에 남고 약 1.05초 동안 조금 떠오르며 사라진다.
- 기존 계승 문양·검·원탁 및 다른 스킬 연출에 추가하는 방식이다. 플레이어 애니메이션과 원본 도트는 수정하지 않았다. 기존 [사망 시 검 숨김](EXCALIBUR_DEATH_HIDE_KO.md)도 유지한다.
- 시전 취소, 계승 종료, 사망에서 날개·입자를 정리한다. 시전의 극저속은 기존 World 배율로 먼저 복구한 뒤 원래 계승 처리에 넘겨 0.001이 계승의 기준 배율로 저장되지 않도록 했다. 무기 소유 효과가 없어지는 경우와 액터 EndPlay에서도 시전 배율을 복구한다.

## 제작 도구·검증 이력

아래 코드 경로와7초 수치는 각 제작 당시 기록이며 현재 완료본에 당시 패치를 재실행하지 않는다. 반동10초의 실제17검사 결과는 `Saved/Recoil10_20261030`과 [현재 안내](../../../../Weapons/검/README.md)를 따른다.

### 파일과 재현

- 연결 BP: `/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Attack`, `BP_Excalibur_OwnerEffects`, `BP_Excalibur_Visual`.
- 무기 전용 C++: `Source/Action_RogueLike/Public/Weapons/ExcaliburDragonWings.h`, `Private/Weapons/ExcaliburDragonWings.cpp`. Foundation·캐릭터 공통 코드는 변경하지 않았다.
- 게임 아트: `/Game/Game/Art/Items/Weapons/Excalibur/DragonWings`의 텍스처·스프라이트 18개.
- 원본: `ArtSource/Items/Weapons/Excalibur/07_DragonWings_20261029`. Git 공유 대상이 아니다. 날개 레이어는 캐릭터 바깥 끝을 보존하기 위해 40×32이고, 플레이어와 동일한 32px/m(1px=3.125cm)을 사용한다. 원본 32×32 플레이어를 확대하거나 수정한 것이 아니다.
- 생성·연결 도구: `Scripts/Weapons/import_dragon_wings.py`, `patch_excalibur_dragon_wings.py`. 연결 도구는 적용 전 0.3초 저장본을 전제로 하므로 현재 적용본에 반복 실행하지 않는다. 게임 실행에는 원본 이미지나 생성기가 필요하지 않다.
- 사전 백업: 프로젝트 밖 `game_dev/_Backups/ExcaliburInheritanceWings_20261029`. 사망 숨김까지 적용되어 있던 두 BP를 해시 대조 보관했다.
- 마법진·보호 후속: `Scripts/Weapons/patch_excalibur_inheritance_protection.py`. 기존 일반 컴포넌트 노드를 사용해 `Duration=7`, 출처 `Weapon / Excalibur.InheritanceProtection`으로 부여한다. 시전 액션에 귀속시키지 않아 시전 완료와 함께 보호가 사라지지 않는다. 후속 직전 세 BP는 `game_dev/_Backups/ExcaliburCastProtection_20261029`에 해시 대조 백업했다.
- 날개 식별성 후속: `patch_excalibur_wing_contrast.py`는 최초 X의 중앙 문양 색상만 조정하며 날개 전용 C++의 투명도·강조·생성 입자도 함께 수정했다. 직전 Visual/C++2파일은 `game_dev/_Backups/ExcaliburCastReadability_20261029`에 해시 대조 보관했다.
- 검 올리기 정정 도구는 `Scripts/Weapons/patch_excalibur_raised_hold.py`다. 잘못 추가된 대기 우회·가림을 제거하고 원래 올리기 곡선의 정점 유지로 변경한다. 거절된 `patch_excalibur_inheritance_grip.py`는 제거했으며 직전 Visual과 이전 도구·검사는 `game_dev/_Backups/ExcaliburRaisedHold_20261029`에 보존했다. 이번 수정은 Visual BP뿐이며 날개·마법진·7초 보호와 C++는 변경하지 않는다.

## 확인 결과

- 최우선 정정: 검 올리기 복원 저장본 GPU PIE87검사 통과. 원래 올리는 중간 자세에서 정점으로 움직이는 것, 약0.27초의 정점 손 위치·각도를 시전 후반까지 유지하는 것,1.4초 시전 완료 후 평소 자세로 돌아오는 것을 확인했다. 날개·마법진 표시 상태·7초 보호·8방향·종료/취소/사망 회귀도 통과했다. Visual의 나머지67그래프와 기존 올리기0~8번 샘플은 보존했고9번의 조기 대기 복귀만 정점 유지로 변경했다. 근거 `Saved/ExcaliburRaisedHold_20261029/patch.json`, `pie_gpu.json`, `wing_ingame_raise_mid.png`, `wing_ingame_raised.png`, `wing_ingame_cast_late.png`. 해당 실행 반환0·Blueprint 런타임 오류0. BP 수정만이므로 추가 C++ 빌드·패키징은 수행하지 않았다. 아래 대기 자세 유지80검사 기록은 사용자 의도를 잘못 해석했던 이전 단계다.
- UE 5.8 Development Editor·Development 게임 빌드 성공.
- 새 프로세스에서 저장본을 다시 불러온 실제 PIE 39검사 통과: X 입력, 1.4초 시전, 0→1 투명도 전환, 8방향 몸체·날개 일치, 이동 입자, 계승 종료, 정상 액션 취소, 계승 중 실제 사망과 World 배율 복구.
- 실제 GPU 촬영에서 기존 엑스칼리버와 날개의 동시 표시를 확인했다. 결과: `Saved/ExcaliburInheritanceWings_20261029/pie_gpu.json`, `wing_ingame_idle.png`, `wing_ingame_move.png`. 해당 실행의 Blueprint 런타임 오류·Accessed None 없음.
- 초반 검사 실패는 Python 색상 조회 방법, 액션을 거치지 않은 직접 취소, 시전 무적 중 치명 피해 시도였다. 검사 도구를 수정하고 최종 저장본의 전체 검사를 통과했다. 게임의 무적·취소 규칙을 바꾸지 않았다.
- 수동 장시간 플레이, 최종 패키지, Shipping은 이번 확인 범위가 아니다. 독립 HTML·버전·커밋·푸시는 변경하지 않았다.

후속 저장본은 새 프로세스의 GPU PIE 74검사를 통과했다. 시전 후반 마법진 유지/시전 종료·취소 시 숨김, 7 Player초 보호와 자연 만료, 실제 기절 요청 차단, 조기 종료에서 독립 보호 핸들 보존, 사망 정리를 확인했다. 다른 88개 기존 BP 그래프의 노드·핀·연결은 그대로이며 추가 C++ 변경이나 빌드는 없다. 근거 `Saved/ExcaliburCastProtection_20261029/patch.json`, `pie_gpu.json`, `wing_ingame_cast_late.png`. 해당 최종 실행의 Blueprint 런타임 오류·Accessed None 없음.

손잡이·날개 식별성 후속은 Editor·Development 게임 빌드 성공 및 재로드 GPU PIE80검사 통과. 초기 손잡이 위치를 별도 벡터로 복사해 시전 후반과 대조했고, 작은 대기 흔들림 범위 안에서 검 위치·각도와 접촉 손 표시가 유지됐다. 시전 완료 전 날개 불투명도1, 정지 시 생성 입자, 바깥 마법진 밝기1/중앙 문양0.22와 기존7초 보호·8방향·종료·취소·사망도 확인했다. 지연 촬영에서는 시전 종료 뒤 프레임이 섞일 수 있어 시전 후반을 잠시 일시정지하고 렌더 갱신 후 마법진 전체를 재확인했다. 이 일시정지는 검사 도구에만 있으며 게임 시전 규칙은 변경하지 않는다. 근거 `Saved/ExcaliburCastReadability_20261029`의 `grip_patch.json`, `contrast_patch.json`, `pie_gpu.json`, `wing_ingame_cast_late.png`. 대비 조정 도구의 최초 노드 조회 실패는 저장 전 발생했고 수정 후 성공했다. 마지막 고정 촬영 프로세스는 반환코드1이었으나80검사 보고서는 성공·정상 종료 로그였고 앞선 같은 저장본 검사는 반환코드0이었다. 최종 패키지·장시간 수동 플레이는 미검증이다.
