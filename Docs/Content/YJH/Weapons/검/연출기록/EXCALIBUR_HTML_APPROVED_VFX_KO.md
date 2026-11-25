# 승인 HTML 연출 프로젝트 적용 — 2026-10-23

> 2026-10-30 문서 구분: 아래는 당시 시안·설계·수정·검증 기록이다. 현재 규칙/공유 상태는 [무기 현재 기준](../../../../Weapons/검/README.md)을 우선한다. 옛7초 계승/반동·30스택·칼리번 미제작·장판1초 검사·A1S 수정 대기는 현행 조건이 아니다. 최근 후속은 외부HTML과 모두 동기화되지 않았다.

2026-10-25 AAA·일반1S만 [확정32×32 찌르기](EXCALIBUR_THRUST32_KO.md)로 후속 교체했다. 본문의1S rush/추가금빛층제거는 당시 단계다. AAA1S 균열·장판/회복 및 다른 기술은 이 묶음과 기존 후속을 계속 사용한다.

AAA1S/회복/일반1스킬 검풍의 현재 외형은 사용자 승인 HTML을 따른다. 버전0.3.3 유지, 커밋/푸시 없음. 아래는 연출 변경이며 피해 규칙 변경이 아니다.

- AAA1S0.6초 원형 꽂기 검풍,0.6~1.5초 차징·중앙 균열·연장 경로. 굵기 대신 길이·잔가지를 늘린다.
- 1.5초 마법 격발에 짧은 높은 불꽃이 한 번 솟고 이후 균열·틈 불꽃·전역 불똥·얇은 저채도 경계가 이어진다. 구 굵은 띠·거대 불꽃·절차형 교체 바닥은 숨긴다.
- 독립 장판은 기존 World3초 수명/화상 갱신 그대로다. 처음0.4초 분출은 추가 피해가 아니다. 마지막0.3초에 함께 식는다.
- 회복32px 파랑·초록 입자는 현재 시각적 발을 따라가며0.5 Player초에 끝난다. 실제 회복 수치/시점은 그대로다.
- 일반1S/A1S/AA1S는 HTML의 원본 검풍·색보정/밝은 점을 사용한다.1S의 별도 금빛 ThrustWind만 끄고 평타3 검풍은 유지한다. AA1S의 실제 후퇴 경로 샘플링은 보존한다.
- 게임 마법검 원형 공전·Runtime/OwnerEffects/MagicSword·피해 그래프는 변경하지 않는다.

## 에셋과 원본

신규 게임 에셋은 `/Game/Game/Art/Items/Weapons/Excalibur/HTMLApproved`의 Texture/Sprite/Flipbook이다. 기존 아트를 삭제하거나 덮어쓰지 않았다. 수정 BP는 Visual/Attack/GroundField3개이며 Attack은 UpdateVisual만 변경한다.

원본52프레임(검풍12/차징28/회복12)은 실제32×32다. 성장 균열/장판117장은 승인32px 레이어를 좌표·색·배율대로 합성한192×192 게임용 프레임이며 단일32×32 이미지라고 부르지 않는다. 일반 검풍24장은 기존192×192 원본+HTML 색보정이다. 총193프레임, 네이티브32px 도트와 좌표는 별도 보존한다.

- 외부 확정: `엑스칼리버/현재확정시안/03_HTML승인VFX_20261023/`
- 프로젝트: `ArtSource/Items/Weapons/Excalibur/03_HTML승인VFX_20261023/`
- `project-clips.json`:각 프레임SHA256/크기/FPS/피벗/배율.
- `NativeSources/`:승인 HTML 원본 스냅샷. 그 안의 preview/appliedToProject는 당시 HTML 자료 상태이며 현재 게임 적용 상태는 본 문서/patch.json을 따른다.

기본 꽂기R125cm 물리AP1,1.5초 격발R250cm 마법SP1, 격발 전 화상 없음. 장판은 직접 피해 없이 화상 비중첩 갱신. 기존화상SP0.25/0.25World초·2초 지속/갱신시다음틱·기간초기화·사거리배율·시계·온힛은 그대로다. [피해 상세](../현재기준/EXCALIBUR_AAA1S_CURRENT_KO.md)의 과거 바닥 외형 설명만 이번 승인 연출로 대체한다.

## 제작·검증

기존 전체 제작기 실행 금지. 외부 export-project-clips.cjs가 승인 HTML 결과를 출력하고 patch_excalibur_html_approved.py가3BP만 좁게 수정한다. 공통C++/플레이어/맵 설정을 바꾸지 않는다. 예전 Kind15/16 표시는 수명0/숨김을 요청하고 기존 공유 Tick 정리로 종료한다. Trail 유효성 가드를 유지한다.

직전3BP와 결과는 Saved/Excalibur_HTMLApply_20261023에 있다. patch.json=저장, Normal/Cancelled=실제 입력·피해, actions.json=일반검풍/회복/정리, GPU/report.json·PNG=실제D3D12 합성, validation.json=최종 대조. 최종 성공 여부는 현재 작업 기록과 검사 JSON을 따른다. 임시PIE/SceneCapture는 사용자 맵·OS키·Shipping 검사가 아니다.
