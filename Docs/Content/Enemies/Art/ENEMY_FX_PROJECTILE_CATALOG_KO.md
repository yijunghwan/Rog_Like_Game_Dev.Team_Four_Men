# 적 이펙트·투사체 제작 목록

2026-11-18 토/물 추가 정정: 토탄환/전조/파쇄는 뗀석기 모양을 유지하며 흙빛 갈색5색으로 변경했다. 물구슬은 빈 고리/완벽한 원형 테두리를 없앤 비대칭 물덩어리로, 접촉은 대칭 삼각봉우리 대신 곡선 물줄기/불규칙한 얕은 물결·물방울로 직접 수정했다. 토/물 오라·현재 토네이도와 다른 마법/규격/시간/게임 값은 유지한다. Effects/Production/SoilWaterRevision 및 Current_Instructions가 현재 외형/범위 보존 검증 기준이다.

2026-11-18 로드 마법 외형 후속: 토3종(탄환/전조/파쇄)은 회색 뗀석기형의 날카롭게 깨진 가장자리와 넓은 파쇄면으로, 토네이도3종(생성/반복/소멸)은 현재 주술사처럼 낮고 넓게 감기는 형태로 다시 직접 작성했다. 캔버스·피벗·프레임·시간·게임반경과 기존 토오라/끌림흐름/다른마법·주술사원본은 유지한다. Effects/Production/ShapeRevision 및 Current_Instructions가 최신 외형 기준이다.

2026-11-18 오크 로드 마법FX 제작: `OrcLord/Effects`에 토/불/물/바람/번개/저주/토템소환 보조30종·방향별258 PNG와 ASE/시트/GIF를 저장했다. 아래 옛 계획표보다 현재 `Effects/README_KO.md`, `FX_Catalog.json`, `Production/Current_Instructions_KO.md`가 우선한다. 기존 본체/토템/주술사/다른 아트5098개 SHA 보존 및 파일검사를 완료했으며 사용자 외형 검수 대기다. 실제 엔진 연결은 하지 않았다.

| 현재 로드 전용 세트 | 제작 원본 |
|---|---|
| 토 | 암석탄24×24/8(RL), 파쇄48×32/8, 전조40×48/12, 오라112×128/6 |
| 불 | 화염구32×32/8(RL), 폭발80×80/10, 전조40×48/12, 오라112×128/6 |
| 물 | 벽튕김 구슬32×32/8, 짧은 접촉160×80/8, 전조40×48/12, 오라112×128/6 |
| 바람 | 회오리176×208/5·16·5, 끌림320×160/8, 전조40×48/12, 오라112×128/6 |
| 번개 | 목표 원96×48/6, 지점 낙뢰288×192/12, 지면 잔류96×48/8, 전조48×48/12, 오라112×128/6 |
| 저주 | 해골 장판112×56/4·6·4, 시전자 문양112×56/6, 오라112×128/6 |
| 토템 소환 보조 | 빛기둥48×96/10, 시전자 문양112×56/6. 기존 토템3종 유지 |

5속성 전조의08~11 Ready4장200ms ASE는 별도 제공한다. 지면8종은 WorldPlane48프레임과 정확한 카메라 반높이·원형 마스크/월드 환산을 제공한다(끌림700cm·낙뢰150cm·저주300cm). 물은 포물선/새 장판이 아닌 벽튕김 구슬이고, 번개는 부채꼴이 아닌 개별 지점 낙뢰다. 실제 발사수/이동·튕김/피해/수명/판정은 게임 담당이다. 옛 지팡이 휘두름/실드 강화는 이번 세트에 없다.

2026-11-17 오크 주술사4속성 FX 원본 제작: OrcShaman/Effects에 캐릭터 없는 투명PNG/시트/ASE13종을 저장했다. 불=성장전조24×24/화염구16×16/명중48×48, 물=물방울모임전조24×24/벽튕김용구슬16×16/짧은접촉32×24(장판없음), 바람=회전전조24×24/토네이도104×128 생성·반복·소멸/끌림흐름224×112, 번개=일렁임전조32×32/부채방전·잔류192×112. 전조각12장600ms·08~11준비반복/Ready ASE별도, 발사·이동·충돌·시간조절은 기존게임담당. 번개는 현재422cm/반각45도 회전용 비압축192×224WorldPlane도 제공. 효과만 담은 검토GIF·파일목록 FX_Catalog.json/README_KO와 실제검사 Final_Validation.json이 현재 납품기준. 기존캐릭터도트/게임/BP/수치 미변경·실제임포트/플레이검증 없음. 아래 과거 물장판/포물선 그림 계획은 현재 주술사 물FX에 적용하지 않는다.

> **2026-11-16 현재 게임 기준** — 아래 옛 내용보다 이 요약과 [적 스킬 판정표](ENEMY_SKILL_TABLE.html)가 우선합니다(판정표 수치는 게임 값에서 자동 생성).
> - 늑대 우두머리(BP_Boss_Wolf): 기본 물기 5연타(+전진) / 돌진 4연속, 돌진 중 참격 0.15초마다 1발씩 최대 3발 / 도약 3연속 + 착지 뒤 퍼지는 도넛 고리 2개 / 내리찍기 2회 + 충격파 8방향 / 포효 = 스킬(쿨 18, 6초간 이동·공격속도 +100% + 늑대 소환) / 패시브 돌진 적중 시 확정 출혈. 발톱 난타·참격 3갈래·할퀴기 3연타는 없음.
> - 오크 로드(BP_Boss_OrkLord): 기본 토 속성(8발 흩뿌리기 × 3회, 발마다 속도 무작위) / 화염구(원형 10발 × 6연사) / 튕기는 물(5발 부채꼴, 벽에 튕기며 4초, 맞으면 2초 둔화) / 토네이도 6개 / 번개(12곳 × 3회, 기절) / 저주 장판 5곳 / 토템 3개(전역 약화 + 장판). 스킬을 쓰면 다른 원소 마법 1번 더 시전. 지팡이 휘두르기·실드 강화는 없음.
> - 던전 코어(BP_Boss_DungeonCore): 기본 공격 없음. 방사형 일제사격·동심원·나선 탄막(옆 공 각도 25° 이상)·분열 구슬 ×3 / 회전·수렴 레이저(맵에 배치되는 내리꽂히는·가로지르는 레이저는 2026-11-18 삭제) / 구역 폭발 / 실제 맵에서만 10웨이브 소환(웨이브 중 무적). 에너지 볼·낙석·반사 보호막은 없음.
> - 타락한 영웅 아서(BP_Boss_Arthur): 기본 = 플레이어 등 뒤로 순간이동 → 부채꼴 전조 0.4초 → 부채꼴 베기(+잔상 4타) × 3회 / 순보 기습 ×3 / 초승달 참격 / 이기어검 / 검의 비(코어 구역 폭발 방식, 원이 터진 뒤 2초 남아 피해) / 난도질 ×3(12줄) / 검 솟구침 ×3(원을 + 모양으로 이은 범위) / 에너지 볼(천천히 따라오다 4초 뒤 멈춰 폭발) / 광역 기절 / 그림자 손길 / 난무 / 패시브 20% 확률로 피해 무시(반사 없음).
> - 보스 공통: 페이즈 없음(처음부터 2페이즈 상태), 그로기 게이지(코어 제외), 경직 없음, 오래 안 쓴 스킬 우선, 스킬 후 다른 스킬 1.5초 잠금, 보스 전조(선딜) 1.25배, 모든 몬스터 공격속도 100(선딜·후딜 = 실제 초). 보스 공격력은 테스트용 1.
> - 오크 주술사 물 공도 튕기는 물(3발 부채꼴)로 변경. 그림: 늑대 우두머리 = WolfLeader 그림(BiteCombo·Run·LeapP2·ClawCombo·Roar·Move·Idle, 피격 그림 없음). 2층·3층·최종 11종 = 대기·걷기만(공격·피격 때도 대기 그림).
> - 그림 행 대응: 할퀴기 3연타 → 내리찍기 동작(ClawCombo) / 참격 3갈래 → 돌진 참격·내리찍기 충격파(BP_WolfSlash 그림 재사용) / 도약 ×3 → LeapP2 / 포효 → Roar / 2페이즈 전환 그림 → 사용 안 함 / 그로기 → 게이지 그로기만.
> - 새로 필요한 그림: 늑대 도약 도넛 고리 FX·늑대 보스 피격, 오크 로드 토 속성 샷건 투사체, 코어 탄막 변형(이중·꽃잎·되돌아오는 나선)·수렴/가로지르는 레이저·구역 폭발 원, 아서 순간이동 베기·난도질 선·검 솟구침, 2층~최종 11종의 공격·피격·사망 동작.


2026-11-12 GoblinArrow 비행 원본 제작:16×8/E정지1장,고블린 궁수 Attack 장전과 같은 화살 도트. 발사20번/1180ms에 캐릭터화살 제거·별도생성용 PNG/ASE 및 합성GIF 저장. 실제게임 미연결,꽂힘4/벽종료3·별도전조FX 미제작/사용자검수대기.

2026-11-04 · 기존 스킬 설명/규격 대조 및 누락 연출 보완. 이번 작업은 **제작 목록 정리**이며 그림 생성·게임 변경·임포트는 하지 않았다.

기준: [적 아트 가이드](ENEMY_PIXEL_ART_GUIDE_KO.md)의 7-0/7-1(규격), 7-2(전조), 7-3(시간 변화), [스킬 판정표](ENEMY_SKILL_TABLE.html), [현행 기획 변경 기록](../ENEMY_CONCEPT_DESIGN_KO.html)의 상단 최신 변경. 3장의 작은 옛 예시와 충돌하면 7-0/7-1을 따른다.

## 검토 결과

- 스킬표 **45행 모두**에 제작/재사용 항목을 연결했다. 발사체 기본 외형은 **10계열**, 전체 목록은 **92개 제작 묶음**이다. 묶음 하나에 생성/비행/명중 등 여러 파일이 포함될 수 있으므로 이 숫자는 PNG 수나 스킬 수가 아니다.
- 불/물 공·화살/볼트·참격·에너지 볼·소환검이 발사체다. 토네이도는 이동형 지속 공격장, 낙석은 수직 낙하물, 번개는 즉시 부채꼴, 아서 검기 소환은 목표 위치의 바닥 공격이다.
- 과거의 직선 물바늘/초록 바람칼/날아가는 아서 검기를 현행 필수 투사체로 추가하지 않는다.
- 구체화한 항목: 오크 화살 충돌, 볼트 충돌, 이기어검 종료 그림, 레이저 벽 접촉, 그림자 손길의 시전빛·손아귀·연결/접점. 선택 제안은 짧은 비행 꼬리·토템 점등 전환·독 거품·보호막 피격 파문·조용한 수명 종료다.
- 상태 FX10개와 전조/장판 머티리얼3개의 실파일 존재를 확인했다. 게임 연결/외형 재사용 적합성 검수와 제작 완료는 별개다. 적 전용 FX의 신규 완성 그림으로 표시하지 않는다.

## 제작과 합성 규칙

1. 적이 들고 있는 무기·팔·몸은 통합 프레임을 유지한다. 발사 후 날아가는 화살·볼트·소환검과 별도 궤적/충돌 FX는 독립 부품이다.
2. 방향성이 있는 비행체와 베기 궤적은 E(오른쪽) 기준으로 제작해 진행 방향에 회전한다. 바닥 원형 FX는 회전 없이 사용한다. 원형 구체는 본체를 고정하고 꼬리 방향만 바꾼다.
3. 아서 검은 기존16×48과 E기준 표기가 함께 있어 축이 모호하다. 제작 정렬안은 수직16×48을 검의 비에 쓰고, E비행은 같은 픽셀을90도 회전한48×16으로 내보내는 것이다. 길이48/폭16을 유지하며 새 게임 규격을 정하지 않는다.
4. 생성·최대모양/접촉·끝 핵심 그림을 먼저 검수하고 픽셀 정리 후 중간 프레임을 만든다. 화살 본체처럼 정지1장인 것은 억지로4장 반복을 만들지 않고 별도 충돌/소멸 단계와 함께 구성한다.
5. 로드4속성·종별 베기/발톱 궤적은 각각의 기존 규격으로 따로 그린다. 다른 적 FX를 엔진 확대해 대체하지 않는다. 같은 발사체의3발/10발/32자루 패턴은 기본 외형을 공유한다.
6. 최소 팔레트/가까운 색/연결된 색면/정수 픽셀을 유지한다. 투명 PNG, Nearest, 일정 피벗. 바닥 효과는2:1 타원, FX의 반투명은 필요한 잔상에 제한한다.
7. 캐릭터 보스 칸+32는 무기/FX 자동 확대 지시가 아니다. 로드 오라112×128·코어 보호막192×224·아서 후광64×32는 현재 몸과 합성 검수하고 필요한 변경을 별도로 기록한다.
8. 판정·피해·CC·속도·수명·발사 수·발동 시점은 기존 게임/스킬표를 따른다. PNG 여백이나 추가 섬광을 새 피해 범위로 삼지 않는다. 벽에 막힘 FX와 실제 재발사/반사탄은 구분한다.

## 제작 항목

**2026-11-04 전체 스킬 재감사:** [본체·전조·발동·명중/잔류·종료 체크리스트](ENEMY_SKILL_ART_REQUIREMENTS_KO.md)와 함께 사용한다. 그림자 손길은 사용자 확인으로 기존 끌어당기기의 그림자 손 외형이다. 사슬 연출은 교체한다.

**기존 정리**는 계획, **누락 구체화**는 흩어진 설명/부품의 명시, **사용자 확정 외형**은 최신 사용자 선택이다. **선택**은 없어도 기능에 영향이 없다. 칸 미정 항목은 기존 문서에 치수가 없어 임의로 정하지 않았다. 제작/게임 적용 완료 표시가 아니다.

### 발사체

| ID / 사용 적 | 그림 | 규격 | 단계 | 근거 / 상태 | 메모 |
|---|---|---|---|---|---|
| `GoblinArrow` / GoblinArcher | 고블린 화살 | 16×8 · 비행1~2/기본정지1 | 비행 / 꽂힘4 / 벽 종료3 | 7-0 C / 7-3 · 기존 정리 | 단발용. 화살촉·깃/나무자루를 현재 고블린 궁수 활과 맞춤. |
| `OrcArrow` / OrcArcher | 오크 화살 | 24×8 · 비행1~2/기본정지1 | 비행 / 별도 꽂힘·벽 종료 보완 | 7-0 C / 7-1 2층 · 기존 정리 | 3발은 같은 화살을 각도만 달리 사용. 고블린 화살을 엔진 확대하지 않음. |
| `GolemBolt` / GolemArcher | 골렘 마력 볼트 | 16×8 · 기본정지1/EW | 독립PNG/ASE 제작·사용자검수대기, 충돌·종료 보완 별도 | 7-0 C / 7-1 3층 · 2026-11-17 화살 요청 | 석재·푸른마력4색, +X기본/피벗8,4. Projectiles/GolemBolt. 실제 게임 연결 없음. |
| `WolfCrescent` / WolfLeader | 늑대 우두머리 참격탄 | 48×48 | 생성2 / 비행4반복+꼬리 / 흩어짐3 | 7-0 C / 7-3 · 기존 정리 | 흰 초승달. 3갈래는 같은 외형의 각도 차이, 근접 발톱궤적과 별도. |
| `ShamanFireball` / OrcShaman | 주술사 파이어볼 | 본체16×16 / 명중폭발48×48 | 생성2 / 비행4반복·불씨꼬리 / 폭발5 | 7-0 C / 7-1 2층 / 7-3 · 기존 정리 | 플레이어/벽 충돌 폭발 외형 공유. 화상 상태표시는 기존 공용. |
| `LordFireball` / OrcLord | 로드 파이어볼 | 본체32×32 / 명중폭발80×80 | 생성·비행4반복·불씨꼬리 / 폭발7 | 7-0 C / 7-1 2층 · 기존 정리 | 로드 전용 그림. 주술사 것의 엔진 확대 금지. |
| `ShamanWaterOrb` / OrcShaman | 주술사 물 공 | 본체16×16 / 착지112×56 | 생성2 / 포물선 비행4반복 / 물튀김5 | 7-0 C / 7-3 · 기존 정리 | 바닥 물결64×32는 선택, 장판은 기존 데칼. 직선 물바늘은 과거 기획. |
| `LordWaterOrb` / OrcLord | 로드 물 공 | 본체32×32 / 착지160×80 | 포물선 비행4반복 / 물튀김7 | 7-0 C / 7-1 2층 · 기존 정리 | 로드 전용 그림. 둔화 장판의 판정/수명은 기존 값 유지. |
| `CoreEnergyOrb` / DungeonCore | 던전 코어 에너지 볼 | 16×16 | 생성2 / 맥동4반복 / 터짐4 | 7-0 C / 7-3 · 기존 정리 | 산탄12/연사8/혼합은 같은 외형. 둥근 본체는 고정, 진행 꼬리만 회전. |
| `ArthurSwordBody` / Arthur | 아서 소환검 공통 외형 | 기존16×48 / E축 정렬안48×16 | 검의비: 떠오름3·빛4반복·낙하2 / 이기어검: 소환4·공전4반복 | 7-0 C·D / 7-3 · 누락 구체화 | 검의 비와 동일한 검 디자인 공유. E비행은 길이48/폭16을 유지해 무손실90도 회전하는 제작 정렬안. 기존 표의16×48(E) 방향 표기를 보완하며 그림 크기를 늘리지 않음. |

### 충돌·발사

| ID / 사용 적 | 그림 | 규격 | 단계 | 근거 / 상태 | 메모 |
|---|---|---|---|---|---|
| `OrcArrowContacts` / OrcArcher | 오크 화살 꽂힘/벽 종료 | 화살24×8 기준 · 꽂힘4/벽3은 화살 공통 단계 적용안 | 대상 꽂힘 / 벽에 부딪혀 짧게 종료 | 7-0 C 화살 공통 / 7-3 · 누락 구체화 | 벽 튕김은 시각적 종료, 실제 되쏘기/추가 피해 규칙을 만들지 않음. |
| `BoltContacts` / GolemArcher | 볼트 명중/벽 파쇄 | 제작 제안16×16 · 3~4프레임 | 푸른 마력·작은 돌/금속 파편이 짧게 흩어짐 | 7-3 투사체 충돌 규칙 · 추가 제안 | 화살의 나무 꽂힘과 구별. 단독 볼트 몸체와 별도 저장. |
| `CrossbowFlash` / GolemArcher | 석궁 발사 섬광 | 8×8 · 2프레임 | 발사 시 순간 섬광 | 3장 / 7-1 3층 · 기존 정리 | 석궁/몸체는 본체 프레임, 이 섬광만 별도 FX. |
| `ArrowTrail` / GoblinArcher,OrcArcher | 물리 화살 짧은 잔상 | 제작 제안16×8 · 2~3프레임 | 중립색 짧은 꼬리 | 7-3 꼬리 규칙 · 추가 제안 · 선택 | 선택. 작은 화살을 가리지 않는 길이, 강한 마법 꼬리로 바꾸지 않음. |
| `BoltTrail` / GolemArcher | 볼트 마력 꼬리 | 제작 제안24×8 · 3~4프레임 | 짧은 푸른 잔상 소멸 | 7-3 꼬리 규칙 · 추가 제안 · 선택 | 10연발의 누적 밝기/잔상 길이 검수. |
| `ArthurSwordTrail` / Arthur | 이기어검 비행 궤적 | 4프레임 · 캔버스는 제작 시 확정 | 비행 방향의 검은/금색 짧은 궤적 | 3장 / 7-0 C / 7-3 · 기존 정리 | 검 몸체와 별도. 비행 회전 중 방향 끊김 검수. |
| `ArthurSwordShatter` / Arthur | 이기어검 명중/벽/수명 끝 부서짐 | 4프레임 · 제작 제안32×32 | 검 파편이 사라지는 종료 | 7-0 C / 7-3 · 누락 구체화 | 동일 종료 그림 재사용 가능. 새 폭발 피해 없음. |
| `ExpiryFade` / _Shared | 사거리/수명 종료 구분 | 기존 본체/잔상 또는 머티리얼 · 별도 치수 없음 | 필요 시 조용한 소멸 | 현행 기획 독립수명 / 7-3 · 추가 제안 · 선택 | 명중 폭발과 이벤트를 구분. 기존 소멸을 유지할 수 있고 새 PNG가 필수는 아님. |

### 근접·착지

| ID / 사용 적 | 그림 | 규격 | 단계 | 근거 / 상태 | 메모 |
|---|---|---|---|---|---|
| `GoblinSlash` / GoblinWarrior | 단검 베기 | 48×48 | 3프레임 | 7-0 A·B / 7-1 · 기존 정리 | 통합 단검 모션의 날끝을 따라 짧게 합성. 본체와 궤적의 타격 순간을 일치시킴. |
| `WolfClaw` / Wolf | 발톱3줄 | 64×64 | 3프레임 | 7-0 A·B / 7-1 · 기존 정리 | 세 줄 발톱 흐름을 앞발 모션과 일치시킴. 별도 무기 그림 없음. |
| `WolfLeaderClaw` / WolfLeader | 우두머리 근접 발톱궤적 | 112×112 | 3프레임·3연타 좌우 흐름 | 7-0 A·B / 7-1 · 기존 정리 | 왼쪽/오른쪽/마무리 3타 궤적을 구분해 타격별3프레임 검수. 전진하는 몸과 발톱 접점 일치. |
| `OrcAxeCombo` / OrcWarrior | 도끼2연타 궤적 | 64×64 | 타격별3프레임·서로 다른2종 | 7-0 A·B / 7-1 · 기존 정리 | 서로 다른 두 도끼 궤적을 각 타격에 연결. 손·도끼는 본체 모션 유지. |
| `LordStaffSweep` / OrcLord | 지팡이 원형 휘두름 | 160×80 | 발동 궤적·프레임은 제작 시 확정 | 7-0 A·B / 7-1 · 기존 정리 | 지팡이 원형 휘두름에 맞춘 바닥 궤적. 지팡이 자체는 본체 통합. |
| `GolemThrust` / GolemKnight | 창 찌르기 섬광 | 80×24 | 3프레임 | 7-0 A·B / 7-1 · 기존 정리 | 창끝 전진 방향으로 짧은 찌르기 섬광. 창과 팔은 본체 통합. |
| `GiantSlash` / GiantGolemKnight | 거대검 베기 | 96×96 | 3프레임 | 7-0 A·B / 7-1 · 기존 정리 | 거대검 베기 방향과 타격 시점에 맞춤. 다른 적 궤적을 확대해 대체하지 않음. |
| `GiantParry` / GiantGolemKnight | 방패 패링 충격파 | 176×88 | 7프레임 | 7-0 A·B / 7-1 · 기존 정리 | 패링 성공 순간 방패 접점에서 충격파. 방패와 몸은 통합 모션. |
| `GiantBlock` / GiantGolemKnight | 막기 불꽃 | 32×32 | 4프레임 | 7-0 A·B / 7-1 · 기존 정리 | 실제 막은 접점에 짧게 합성. 패링 충격파와 구별. |
| `ArthurSlash` / Arthur | 아서 대검2연타 | 96×96 | 타격별3프레임 | 7-0 A·B / 7-1 · 기존 정리 | 좌우 흐름이 다른 1타/2타 궤적을 각각 검수. 하나의96×96 세트 안 타격별3프레임, 검·팔은 본체 통합. |
| `WolfLand` / Wolf | 늑대 착지 먼지 | 64×32 | 5프레임 | 7-0 A·B / 7-1 · 기존 정리 | 도약 착지 순간 발밑에 합성. 일반 발걸음 먼지와 구별. |
| `WolfLeaderLand` / WolfLeader | 우두머리 착지 충격파 | 128×64 | 5프레임 | 7-0 A·B / 7-1 · 기존 정리 | 보스 도약의 착지 접점을 중심으로 합성. 일반 늑대 먼지의 엔진 확대판으로 대체하지 않음. |

### 마법·장판

| ID / 사용 적 | 그림 | 규격 | 단계 | 근거 / 상태 | 메모 |
|---|---|---|---|---|---|
| `ShamanLightning` / OrcShaman | 주술사 부채꼴 번개 | 192×128 | 번개 번쩍4 + 잔상 전기2(7-3) | 7-0 A / 7-1 / 7-3 · 기존 정리 | 즉시 부채꼴 공격. 날아가는 번개탄을 추가하지 않음. |
| `LordLightning` / OrcLord | 로드 부채꼴 번개 | 288×192 | 6프레임·2번 번쩍/잔상 | 7-0 A / 7-1 · 기존 정리 | 로드 전용. 판정 시작 시각은 기존 공격 값에 맞춤. |
| `ShamanTornado` / OrcShaman | 주술사 이동 토네이도 | 104×128 | 생성4 / 반복A·B 각6 / 소멸4 | 7-0 E / 7-1 · 기존 정리 | 앞으로 이동하는 지속 공격장. 날아가는 단발 바람칼 아님. |
| `ShamanPullFloor` / OrcShaman | 주술사 끌림 바닥 | 224×112 | 희미한 바람줄6반복 | 7-0 E / 7-3 · 기존 정리 | 피해 범위보다 넓은 끌림 범위를 표현. 별도 피해를 추가하지 않음. |
| `LordTornado` / OrcLord | 로드 이동 토네이도 | 176×208 | 생성5 / 반복A·B 각8 / 소멸5 | 7-0 E / 7-1 · 기존 정리 | 로드 전용 별도 그림, 바닥 끌림도 따로. |
| `LordPullFloor` / OrcLord | 로드 끌림 바닥 | 320×160 | 바람줄 반복 · 프레임은 제작 시 확정 | 7-0 E / 7-1 · 기존 정리 | 외곽은 끌림, 토네이도 내부 피해와 읽힘 구분. |
| `WaterRipple` / OrcShaman,OrcLord | 둔화 장판 물결 | 64×32 | 6반복 | 3장 / 7-0 E · 기존 정리 · 선택 | 선택 오버레이. 장판 자체는 기존 M_GroundZone, 장판 위 추가 피해 없음. |
| `CurseZone` / OrcLord | 저주 장판 문양/연기 | 112×56 | 생성4 / 반복6 / 끝4·마지막 깜빡임 | 7-0 E / 7-3 · 기존 정리 | 기존 보라/검정 문양, 피해·스태미나 감소는 기존 스킬. |
| `GreenFoam` / GreenSlime | 산성 자국 거품 | 32×16 | 4반복 | 3장 / 7-0 E · 기존 정리 · 선택 | 선택 표면 오버레이. 기본 장판은 기존 데칼. |
| `PurpleFoam` / PurpleSlime | 독 장판 거품 | 제작 제안32×16 | 4반복 제안 | 7-0 E 독장판 기반 시각 보완 · 추가 제안 · 선택 | 녹색 거품의 팔레트 변형 가능. 중독 표시는 기존 공용, 새 효과/게이지 없음. |
| `ArthurGroundAura` / Arthur | 아서 위치 지정 검기 | 96×48 | 베기5 / 잔상3 | 7-0 D / 7-3 · 기존 정리 | 희미한 금빛 자국 뒤 목표 위치에서 발동. 비행 검기 투사체 아님. |
| `ArthurFlurry` / Arthur | 아서 난무 고리 | 176×88 | 6반복(3장 프레임)·시작/끝 키포즈 별도 검수 | 7-0 F / 7-1 · 기존 정리 | 몸 회전 모션과 타격 타이밍을 맞춤. |
| `ArthurStunWave` / Arthur | 아서 광역 기절 충격파 | 240×120 | 확장6 / 소멸3 | 7-0 D / 7-3 · 기존 정리 | 기존 기절 공격이며 피해 없음, 금빛/CC 경고 유지. |

### 설치물·보호

| ID / 사용 적 | 그림 | 규격 | 단계 | 근거 / 상태 | 메모 |
|---|---|---|---|---|---|
| `Totems` / OrcLord | 3종 토템 | 24×48 × 빨강/파랑/보라 | 비활성1 / 활성4반복 / 파괴5 · 직접도트/PNG·ASE 제작,검수대기 | 3장 / 7-0 E · 2026-11-18 제작/머리수정 | 로드 해골투구와 같은 굵은 곡선뿔·넓은 이마. 칼/주문/방패 문양·색으로 구분,각7색이내. OrcLord/Totems. 실제 게임 연결 없음. |
| `TotemActivate` / OrcLord | 토템 켜짐 전환 | 제작 제안24×48 · 3프레임 | 꺼짐→문양점등→활성 반복 | 기존 비활성/활성 사이 전환 보완 · 추가 제안 · 선택 | 토템 상태가 바뀐 순간만 읽기 쉽게 함. |
| `LordShieldAura` / OrcLord | 로드 실드 강화 오라 | 112×128 | 6반복·생성/소멸은 공용 실드와 조합 | 3장 / 7-0 G · 기존 정리 | 로드 본체96×128로 확대 취소(2026-11-08), 새 본체와 합성 검수 필요. 이번에 오라 규격을 자동 확대하지 않음. |
| `CoreLaser` / DungeonCore | 회전 레이저 부품 세트 | 충전/시작/중간타일/끝 각32×32 | 충전5 / 빔타일4반복 / 종료4 | 3장 / 7-0 F / 7-3 · 기존 정리 | 타일 좌우 이음매·시작/끝 분리. 기존 길이/폭에 맞춰 타일 배치, 벽 뒤에는 빔 없음. |
| `CoreLaserContact` / DungeonCore | 레이저 끝/벽 착탄 불꽃 | 제작 제안32×32 · 4반복 | 실제 충돌 끝점에서만 접촉 번쩍임 | 3장 착탄 / 7-3 끝 지점 불꽃 · 누락 구체화 | 끝 캡과 충돌 불꽃을 분리해 거리 끝에서 벽 충돌처럼 보이지 않게 함. |
| `CoreRock` / DungeonCore | 낙석 낙하 돌 본체 | 32×32 · 기존낙하3프레임 | 낙하 / 바닥 접촉 / 남는 돌은 CoreWall로 연결 | 7-0 D / 7-3 · 기존 정리 | 그림자는 CoreRockShadow로 분리. 낙하 돌/착지 먼지/남는 벽을 한 이미지에 굽지 않음. 남지 않는 돌에 임의의 충돌/잔해 규칙을 추가하지 않음. |
| `CoreRockLand` / DungeonCore | 낙석 착지 먼지 | 48×24 | 5프레임 | 3장 / 7-3 · 기존 정리 | 원형 위험 전조는 별도 기존 머티리얼/그림자. |
| `CoreWall` / DungeonCore | 남는 바위 벽 | 32×40 | 멀쩡 / 금감 / 부서짐6 | 7-0 E / 7-3 · 기존 정리 | 양쪽 투사체/레이저를 막는 기존 벽. 몸체 상태와 공용 돌피격 조합. |
| `CoreSummon` / DungeonCore | 적 소환 마법진 | 64×32 | 8프레임 | 7-0 G / 7-1 · 기존 정리 | 새 적 종류 그림 추가 없음. 소환되는 기존 몬스터 + 공용 등장 마력. |
| `CoreReflectShield` / DungeonCore | 코어 반사 보호막 | 192×224 | 생성5 / 반복6 / 깨짐6 | 3장 / 7-0 G / 7-3 · 기존 정리 | 육각 막. 캐릭터 칸 확대와 별개로 현재 보호막 규격 유지/합성 검수. |
| `CoreReflectFlash` / DungeonCore | 코어 반사 섬광 | 32×32 | 4프레임 | 3장 / 7-0 G · 기존 정리 | 피격 접점 피드백. 별도의 반사탄/되쏘기 스킬을 새로 만들지 않음. |
| `CoreShieldRipple` / DungeonCore | 보호막 피격 잔물결 | 제작 제안32×32 · 3프레임 | 피격 지점의 짧은 육각 파문 | 기존 보호막 피드백 보완 · 추가 제안 · 선택 | 반사 섬광만으로 충분하면 생략. |
| `CoreDeathBurst` / DungeonCore | 코어 사망 폭발 | 224×224 | 14프레임 | 3장 / 7-0 I · 기존 정리 | 수정 균열/붉은 깜빡임은 본체 모션과 연계. |
| `ArthurRainImpact` / Arthur | 검의 비 착지/꽂힘 | 32×24 | 착지·꽂힘5 / 소멸3 | 3장 / 7-0 D / 7-3 · 기존 정리 | 떠 있는 검 외형은 ArthurSwordBody 공유, 낙하/착지 상태는 별도. |
| `ArthurTeleport` / Arthur | 아서 순보 잔상 | 64×80 | 4프레임 | 7-0 H / 7-1 · 기존 정리 | 사라짐/등장 자세는 본체 모션. 착지 예고 그림자는 기존 전조 표현. |
| `ArthurPull` / Arthur | 그림자 손길 연결 그림자 | 32×16 연결 타일 · 기존4프레임 | 손에서 이어짐 / 당기는 방향 흐름 / 연결 풀림 | 3장 기존 타일 / 2026-11-04 사용자 외형 교체 · 사용자 확정 외형 | 사슬 타일 대신 연결된 검은 그림자. 손아귀는 ArthurShadowHand, 시전 손 빛은 ArthurHandGlow. 순간 당김 판정과 동기화하며 연출을 새 지속 효과로 취급하지 않음. |
| `ArthurPullAnchor` / Arthur | 그림자 손길 대상 접점 | 제작 제안32×16 · 3~4프레임 | 대상을 붙잡는 발밑/몸 접점 / 풀림 | 7-2 기존 대상 접점 / 2026-11-04 그림자 손 선택 · 누락 구체화 · 선택 | 기존 발밑 사슬 고리는 사용하지 않음. 손아귀와 닿는 그림자로 바꾸며 ArthurShadowHand에 자연스럽게 포함되면 별도 PNG 생략. |
| `ArthurReflect` / Arthur | 아서 반사 섬광 | 32×32 | 4프레임 | 3장 / 7-0 I · 기존 정리 | 금색 피드백, 기존 반사 패시브와 연결. 새로운 검탄을 만들지 않음. |
| `ArthurPhaseHalo` / Arthur | 아서 2페이즈 후광 | 64×32 | 6반복 | 3장 · 기존 정리 | 목표80×96 본체 후광(아서 그림 재제작 대기)과 합성/앞뒤 가림 검수. 자동 크기 변경 없음. |
| `WolfRoar` / WolfLeader | 우두머리 포효 고리 | 128×64 | 8프레임 | 3장 / 7-0 G · 기존 정리 | 피해 없는 포효, 소환된 늑대는 기존 늑대 기본그림/등장 FX. |

### 공용

| ID / 사용 적 | 그림 | 규격 | 단계 | 근거 / 상태 | 메모 |
|---|---|---|---|---|---|
| `EnemyGlint` / _Shared | 무기끝/눈 반짝임 | 16×16 | 3프레임 | 7-2 · 기존 정리 | 무기 자체를 별도 회전시키지 않고 통합 모션의 해당 위치에 붙이는 작은 FX. |
| `ElementCharge` / _Shared | 지팡이 속성 빛 | 16×16 × 4원소색 | 4반복 | 3장 · 기존 정리 | 불/물/바람/번개의 시전 예고. 몸/팔/지팡이는 기존 통합 그림. |
| `HitSpark` / _Shared | 공용 피격 불꽃 | 16×16 | 4프레임 | 3장 공용 · 기존 정리 | 필요한 접점에만, 피격 하얀 번쩍임은 머티리얼. |
| `StoneHit` / _Shared | 공용 돌 파편 피격 | 16×16 | 4프레임 | 3장 공용 · 기존 정리 | 골렘/낙석 벽 접점 공용. |
| `DeathMana` / _Shared | 사망 마력 흩어짐 S/M/L | 32/64/128 각 정사각 | 8프레임 | 3장 공용 · 기존 정리 | 종별 몸체 사망 모션과 따로 합성. |
| `SpawnMana` / _Shared | 등장 마력 모임 S/M/L | 32/64/128 각 정사각 | 8프레임 | 3장 공용 · 기존 정리 | 소환된 몬스터 등장에도 사용. |
| `GroggyStar` / _Shared | 그로기 별 | 32×16 | 6반복 | 3장 공용 · 기존 정리 | 코어에는 사용하지 않음. |
| `PhasePulse` / _Shared | 2페이즈 폭발 고리 | 128×64 | 6프레임 | 3장 공용 · 기존 정리 | 기존 보스 페이즈 전환용. |
| `Dust` / _Shared | 작은 돌진/발걸음 먼지 | 16×8 | 4프레임 | 3장 공용 · 기존 정리 | 슬라임·늑대 돌진 등에 선택적 재사용. |
| `LandDust` / _Shared | 공용 작은 착지 먼지 | 48×16 | 5프레임 | 3장 공용 · 기존 정리 | 늑대 전용64×32/보스128×64를 이것의 엔진 확대판으로 대체하지 않음. |

### 재사용

| ID / 사용 적 | 그림 | 규격 | 단계 | 근거 / 상태 | 메모 |
|---|---|---|---|---|---|
| `ReuseStatus` / _Shared | 상태/버프/실드 공용 VFX | 기존 FB_FX_Shared_* 사용 | 신규 그림 없음 | 3장 상태FX / 실파일 확인 · 재사용 | 10개 관련 Flipbook 존재 확인. 게임 바인딩/새 보스 체형 합성은 별도 검증. |
| `ReuseTelegraph` / _Shared | 원·부채꼴·직선 전조 | M_EnemyTelegraph / M_EnemyTelegraph_Line | 신규 PNG 없음 | 3장 / 7-2 / 실파일 확인 · 재사용 | 크기/색/채움은 기존 머티리얼 표현. 공통 시스템 변경은 담당자 범위. |
| `ReuseGround` / _Shared | 슬라임/물 장판 바닥 | M_GroundZone | 신규 바닥 PNG 없음 | 3장 / 7-0 E / 실파일 확인 · 재사용 | 필요한 거품/물결만 별도 오버레이. |
| `ReuseMaterial` / _Shared | 피격/가드 번쩍·돌진 잔상·슈퍼아머 | 본체/머티리얼 연출 | 별도 신체 복제 PNG 없음 | 3장 / 7-2 · 재사용 | 예고/가드/잔상은 이미 확정된 본체 모션과 머티리얼로 처리. |
| `BossWarningAura` / _Shared | 보스 큰 기술 보조 오라/멈춤 | 기존 본체/발광 머티리얼 우선 / 독립 칸 미정 | 기존 강조 전조에 맞춘 오라 / 해제 | 7-2 보스 큰 기술 · 재사용 검토 | 새로 시간을 추가하지 않음. 원소/아서 금빛 등 확정 색을 사용. 스킬별 별도 오라와 중복 합성하지 않음. |

### 전조·보조

| ID / 사용 적 | 그림 | 규격 | 단계 | 근거 / 상태 | 메모 |
|---|---|---|---|---|---|
| `ArthurHandGlow` / Arthur | 그림자 손길 시전 손의 검은 빛 | 본체 손 위치 / 별도 FX 칸 미정 | 손을 뻗기 / 검은 빛 / 종료 | 7-2 / 2026-11-04 사용자 · 누락 구체화 | 손·팔은 본체 통합 그림. 빛은 기존 발광 표현과 합성하며 새 파지/피해 규칙 없음. |
| `ArthurShadowHand` / Arthur | 그림자 손길 손아귀 | 손아귀 캔버스 미정 / 기존 연결 타일32×16 유지 | 나타남 / 손가락 펼침→붙잡음 / 당김 모양 / 풀려 흩어짐 | 2026-11-04 사용자: 끌어당기기=그림자 손 · 사용자 확정 외형 | 기존 사슬 외형을 교체. 기존 한 번의 즉시 당김·피해 없음 유지. 붙잡음은 그림 상태이며 추가 속박/지속 채널링을 만들지 않음. 손가락이 읽히는 실제 칸은 제작 전 확정. |
| `ArthurGroundPreview` / Arthur | 검기 소환의 희미한 금빛 자국 | 본 발동96×48 기준 / 전조는 같은 위치·별도 상태 | 희미한 베기 자국 / 본 발동 직전 / 잔상으로 전환 | 7-2 / 7-3 · 누락 구체화 | 원 전조 머티리얼과 장식 자국은 다른 역할. 이미 판정이 난 베기로 오해할 만큼 밝게 그리지 않음. |
| `ArthurTeleportShadow` / Arthur | 순보 도착 위치 그림자 | 칸 미정 / 목표80×96 본체 발 기준점(아서 재제작 대기)과 정렬 | 기존 도착0.2초 전 / 등장 때 종료 | 7-2 / 7-0 H · 누락 구체화 | 검은 연기 잔상64×80과 별개. 도착 그림자를 본체로 오해하지 않도록 바닥에만 표시. 기존 머티리얼로 재현 가능하면 새 PNG 불필요. |
| `ArthurSwordLaunchGlint` / Arthur | 이기어검 발사 직전 검끝 섬광 | EnemyGlint16×16 재사용 / 기존 검 픽셀 | 목표를 향함 / 기존 발사0.2초 전 섬광 / 발사 | 7-0 C / 7-2 · 누락 구체화 | 검 6자루마다 기존 검/섬광 공유. 유도 각도와 타이밍을 새로 정하지 않음. |
| `ArthurStunCharge` / Arthur | 광역 기절 대검 금빛 충전 | 기존 본체/칼날 발광 / 독립 PNG 칸 미정 | 검을 머리 위로 / 금빛이 커짐 / 내려꽂는 발동 자세로 연결 | 7-0 D / 7-1 / 7-2 · 누락 구체화 | 전조의 머리 위 자세와 본체 Stun_Slam의 내려꽂기를 전후 포즈로 잇는 제작안. 기존 기절·피해 없음·시간 유지. |
| `TotemSummonColumn` / OrcLord | 토템 자리 등장 빛기둥 | 토템24×48 배치 기준 / 기둥 캔버스 미정 | 자리 빛 / 솟음 / 토템 표시 뒤 소멸 | 7-2 토템 자리 빛기둥 · 누락 구체화 | 3자리 같은 기둥 재사용. 토템의 3종 문양/색과 비활성·활성·파괴는 Totems에 별도 포함. |
| `LordCastRune` / OrcLord | 로드 토템/저주 시전 발밑 문양 | 제작 칸 미정 / 바닥2:1 | 희미한 문양 / 시전 / 사라짐 | 7-2 로드 토템·저주 전조 · 누락 구체화 | 시전자 발밑 장식과 플레이어 목표 저주 장판을 구분. 문양은 새로운 피해 영역이 아님. |
| `LordCastAura` / OrcLord | 로드 속성 시전 몸 주변 오라 | 칸 미정 / 현재96×128 본체와 합성 | 원소색 오라 / 발동 / 회복 때 해제 | 7-0 A·C / 7-1 로드4속성 · 누락 구체화 | 실드 유지 오라와 별개 상태. 기존 발광 머티리얼 재현 여부 확인 후 독립 PNG 필요성을 확정. |
| `LightningEdgePreview` / OrcShaman,OrcLord | 번개 부채꼴 가장자리 전기 | 주술사192×128 / 로드288×192 발동 영역 기준 | 원소빛3단계 / 가장자리 작은 전기 / 첫 본 번쩍임 | 7-0 A / 7-2 · 누락 구체화 | 전조 작은 전기와 실제 발동 번개를 명암으로 구분. 로드 전용 그림 기준 유지. |
| `CoreLaserEdge` / DungeonCore | 회전 레이저 가장자리 불꽃 | 기존32×32 빔 타일과 맞춤 / 반복4 공유 | 빔 루프와 함께 / 가늘어지는 종료와 함께 | 7-3 레이저 가장자리 불꽃 · 누락 구체화 | 독립 작은 타일 또는 빔 타일 안에 포함 가능. 접촉점 불꽃 CoreLaserContact와 구별하며 빔 길이/폭 변경 없음. |
| `CoreShieldPreview` / DungeonCore | 반사 보호막 육각 전조 | 기존 보호막192×224 / 생성5의 앞부분 재사용 | 희미한 육각 / 생성 / 유지로 연결 | 7-2 / 7-3 · 누락 구체화 | 새 세트가 아니라 기존 생성 구간의 필수 읽힘 점검. 반사탄 생성 없음. |
| `ArthurRainShadow` / Arthur | 검의 비 공중 검 아래 작은 그림자 | 칸 미정 / 기존 검16×48과 동일 바닥 기준 | 공중 대기 / 동시 낙하 / 종료 | 7-2 검의 비 선택 그림자 · 기존 선택 연출 구체화 · 선택 | 선택. ＋자 전체 바닥 경고를 새로 추가하지 않음. 그림자가 없어도 떠 있는 검 자체가 전조. |
| `CoreRockShadow` / DungeonCore | 낙석 바닥 그림자 | 64×32 · 기존6프레임 | 기존1.2초 동안 커짐 / 낙하·접촉 때 종료 | 7-0 D / 7-3 · 누락 구체화 | CoreRock에서 제작 부품을 명시적으로 분리. 돌 본체32×32·착지 먼지48×24·벽32×40과 같은 바닥 기준점. 6개는 같은 그림자 재사용. |

## 파일과 이름

- 저장: `ArtSource/Characters/Enemies/<Ch>/<적ID>/FX/<효과ID>/` · 공용은 `.../Enemies/_Shared/FX/`.
- 비행/방향형: `<효과ID>_<Spawn|Fly|Hit|Wall|End>_E_<00>.png`. 바닥/방사형은 방향 접미사를 생략한다.
- 원본 그림·프롬프트·팔레트·실제 크기 PNG·편집 파일·확대 검토본을 분리한다. 상태별 칸/피벗을 기록하고 시트/Aseprite 픽셀 일치를 검수한다.
- 게임 T/S/FB 이름은 기존 가이드 규칙을 따르고 실제 연결은 담당자 작업으로 분리한다. `ArtSource` Git 제외 유지.

## 기존 공용 자산 확인

아래 파일은 존재만 확인했다. 새 보스 몸과의 합성 및 런타임 연결은 미검수다.

| 용도 | 기존 Flipbook |
|---|---|
| dotFire | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_dotFire/FB_FX_Shared_dotFire.uasset` |
| dotPhysical | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_dotPhysical/FB_FX_Shared_dotPhysical.uasset` |
| dotPoison | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_dotPoison/FB_FX_Shared_dotPoison.uasset` |
| slow | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_slow/FB_FX_Shared_slow.uasset` |
| stun | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_stun/FB_FX_Shared_stun.uasset` |
| stamina | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_stamina/FB_FX_Shared_stamina.uasset` |
| buff | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_buff/FB_FX_Shared_buff.uasset` |
| shieldSpawn | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_shieldSpawn/FB_FX_Shared_shieldSpawn.uasset` |
| shieldLoop | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_shieldLoop/FB_FX_Shared_shieldLoop.uasset` |
| shieldBreak | `Content/Game/Art/Items/Relics/Shared/VFX/FX_Shared_shieldBreak/FB_FX_Shared_shieldBreak.uasset` |

전조/장판 머티리얼은 `Content/Game/Objects/Characters/Enemies/Data/` 아래 `M_EnemyTelegraph`, `M_EnemyTelegraph_Line`, `M_GroundZone`를 확인했다. 공통 머티리얼/시스템을 이번 작업에서 수정하지 않았다.

## 우선 제작 순서

1. 고블린 화살 → 오크 화살 → 골렘 볼트, 각 비행/명중/벽/종료를 한 세트로 검수.
2. 공용 피격/반짝임/먼지 → 고블린·늑대·오크·골렘의 각 공격 궤적.
3. 주술사4속성 전체 수명 → 로드 전용4속성과 토템/저주/실드.
4. 코어 에너지 볼·레이저·낙석/벽·소환/보호막.
5. 아서 공통 소환검 외형 → 검의비/이기어검 상태 → 검기/난무/순보/그림자 손길/반사.
6. 선택 연출은 기본 판독성/게임 화면 밀도 확인 뒤 추가.

## 스킬별 누락 점검표

본체 자세와 전조/명중/종료까지는 [전체 스킬 그림 체크리스트](ENEMY_SKILL_ART_REQUIREMENTS_KO.md)를 따른다. 아래는 원문45행과 제작 부품의 연결이다. 선택 부품도 포함하므로 모든 ID가 필수 신규 PNG라는 뜻은 아니다.

| 사용 적 | 스킬 | 연결된 제작/재사용 ID |
|---|---|---|
| 1F고블린 전사 | 베기 | `GoblinSlash`, `EnemyGlint`, `ReuseTelegraph`, `HitSpark` |
| 1F늑대엘리트 | 할퀴기 | `WolfClaw`, `EnemyGlint`, `ReuseTelegraph`, `HitSpark` |
| 1F늑대 우두머리보스 | 할퀴기 3연타 + 전진 0.8m씩 | `WolfLeaderClaw`, `EnemyGlint`, `ReuseTelegraph`, `HitSpark` |
| 2F오크 전사 | 2연타 + 전진 0.5m씩 | `OrcAxeCombo`, `EnemyGlint`, `ReuseTelegraph`, `HitSpark` |
| 2F오크 주술사엘리트 | 번개 | `ShamanLightning`, `ElementCharge`, `LightningEdgePreview`, `ReuseTelegraph`, `ReuseStatus` |
| 2F오크 로드보스 | 번개 ★ | `LordLightning`, `ElementCharge`, `LightningEdgePreview`, `ReuseTelegraph`, `ReuseStatus`, `LordCastAura`, `BossWarningAura` |
| 3F자이언트 골렘 기사엘리트 | 검 베기 | `GiantSlash`, `EnemyGlint`, `ReuseTelegraph`, `ReuseMaterial`, `HitSpark` |
| 3F자이언트 골렘 기사엘리트 | 패링 ★ (가드 중 피격 시) | `GiantParry`, `GiantBlock`, `ReuseMaterial`, `ReuseStatus` |
| 최종타락한 영웅 아서 | 검 2연타 | `ArthurSlash`, `EnemyGlint`, `ReuseTelegraph`, `HitSpark` |
| 1-3F슬라임 3종 | 돌진 | `Dust`, `ReuseTelegraph`, `ReuseMaterial`, `ReuseGround`, `GreenFoam`, `ReuseStatus`, `PurpleFoam` |
| 3F골렘 기사 | 창 찌르기 | `GolemThrust`, `EnemyGlint`, `ReuseTelegraph`, `ReuseMaterial`, `HitSpark` |
| 1F늑대 우두머리 | 돌진 ★ | `Dust`, `EnemyGlint`, `ReuseMaterial`, `ReuseTelegraph`, `HitSpark`, `BossWarningAura` |
| 1F늑대 | 도약 | `WolfLand`, `EnemyGlint`, `ReuseTelegraph`, `HitSpark` |
| 1F늑대 우두머리 | 도약 1회 + 2페이즈 추가 내리찍기(두 접점) | `WolfLeaderLand`, `ReuseTelegraph`, `HitSpark` |
| 1F고블린 궁수 | 화살 | `GoblinArrow`, `EnemyGlint`, `ReuseTelegraph`, `ArrowTrail`, `ExpiryFade` |
| 2F오크 궁수 | 3방향 화살 | `OrcArrow`, `OrcArrowContacts`, `EnemyGlint`, `ReuseTelegraph`, `ArrowTrail`, `ExpiryFade` |
| 3F골렘 궁수 | 10연발 ★ | `GolemBolt`, `CrossbowFlash`, `BoltContacts`, `EnemyGlint`, `ReuseMaterial`, `ReuseTelegraph`, `BoltTrail`, `ExpiryFade` |
| 1F늑대 우두머리 | 참격 3갈래 | `WolfCrescent`, `EnemyGlint`, `ReuseTelegraph`, `HitSpark` |
| 2F오크 주술사 | 파이어볼 | `ShamanFireball`, `ElementCharge`, `ReuseTelegraph`, `ReuseStatus`, `ExpiryFade` |
| 2F오크 로드 | 파이어볼 ★ | `LordFireball`, `ElementCharge`, `ReuseTelegraph`, `ReuseStatus`, `LordCastAura`, `BossWarningAura`, `ExpiryFade` |
| 2F오크 주술사 | 물 공 (포물선) | `ShamanWaterOrb`, `ElementCharge`, `ReuseTelegraph`, `ReuseGround`, `ReuseStatus`, `WaterRipple` |
| 2F오크 로드 | 물 공 ★ | `LordWaterOrb`, `ElementCharge`, `ReuseTelegraph`, `ReuseGround`, `ReuseStatus`, `LordCastAura`, `BossWarningAura`, `WaterRipple` |
| 3F던전 코어 | 에너지 볼 | `CoreEnergyOrb`, `ReuseMaterial`, `ExpiryFade` |
| 최종타락한 영웅 아서 | 이기어검 ★ | `ArthurSwordBody`, `ArthurSwordTrail`, `ArthurSwordShatter`, `ArthurSwordLaunchGlint`, `BossWarningAura` |
| 2F오크 로드 | 지팡이 휘두르기 | `LordStaffSweep`, `EnemyGlint`, `ReuseTelegraph`, `HitSpark` |
| 최종타락한 영웅 아서 | 검기 소환 | `ArthurGroundPreview`, `ArthurGroundAura`, `ReuseTelegraph`, `HitSpark` |
| 최종타락한 영웅 아서 | 광역 기절 ★ | `ArthurStunCharge`, `ArthurStunWave`, `ReuseTelegraph`, `ReuseStatus`, `BossWarningAura` |
| 최종타락한 영웅 아서 | 검의 비 ★ | `ArthurSwordBody`, `ArthurRainImpact`, `BossWarningAura`, `ArthurRainShadow` |
| 3F던전 코어 | 낙석 | `CoreRockShadow`, `CoreRock`, `CoreRockLand`, `CoreWall`, `StoneHit`, `ReuseMaterial` |
| 2F오크 주술사 | 토네이도 | `ShamanTornado`, `ShamanPullFloor`, `ElementCharge`, `ReuseTelegraph` |
| 2F오크 로드 | 토네이도 ★ | `LordTornado`, `LordPullFloor`, `ElementCharge`, `ReuseTelegraph`, `LordCastAura`, `BossWarningAura` |
| 2F오크 로드 | 저주 장판 | `LordCastRune`, `CurseZone`, `EnemyGlint`, `ReuseTelegraph`, `ReuseStatus` |
| 2F오크 로드 | 토템 소환 ★ | `Totems`, `TotemSummonColumn`, `LordCastRune`, `EnemyGlint`, `BossWarningAura`, `TotemActivate` |
| 2F녹색 슬라임 | 산성 자국 | `ReuseGround`, `GreenFoam` |
| 3F보라 슬라임 | 독 장판 | `ReuseGround`, `ReuseStatus`, `PurpleFoam` |
| 3F던전 코어 | 낙석 벽 | `CoreRockShadow`, `CoreRock`, `CoreWall`, `StoneHit` |
| 최종타락한 영웅 아서 | 난무 ★ | `ArthurFlurry`, `ReuseTelegraph`, `HitSpark`, `BossWarningAura` |
| 3F던전 코어 | 회전 레이저 ★ | `CoreLaser`, `CoreLaserEdge`, `CoreLaserContact`, `ReuseTelegraph`, `ReuseMaterial`, `BossWarningAura` |
| 1F늑대 우두머리 | 포효 ★ | `WolfRoar`, `ReuseStatus`, `SpawnMana`, `BossWarningAura` |
| 2F오크 로드 | 실드 강화 ★ | `LordShieldAura`, `ReuseStatus`, `BossWarningAura` |
| 3F던전 코어 | 소환 | `CoreSummon`, `SpawnMana`, `ReuseMaterial` |
| 3F던전 코어 | 반사 보호막 ★ | `CoreShieldPreview`, `CoreReflectShield`, `CoreReflectFlash`, `BossWarningAura`, `CoreShieldRipple` |
| 3F자이언트 골렘 기사 | 가드 ★ | `GiantBlock`, `ReuseMaterial` |
| 최종타락한 영웅 아서 | 순보 | `ArthurTeleportShadow`, `ArthurTeleport` |
| 최종타락한 영웅 아서 | 그림자 손길 (끌어당기기) | `ArthurHandGlow`, `ArthurPull`, `ArthurShadowHand`, `ReuseTelegraph`, `ArthurPullAnchor` |

기계 판독 목록: [ENEMY_FX_PROJECTILE_CATALOG.json](ENEMY_FX_PROJECTILE_CATALOG.json). 확정 기본 시트와 게임 규칙은 유지한다.


2026-11-11 늑대보스 도약 아트: 현재회색160×128/기존9색범위·R/L각24장1800ms. 웅크림→뒷발박차기→몸뻗는공중→18앞발먼저접촉/뒷발공중→19체중받기→복귀. 2페이즈LeapP2는같은첫20장후뒷발접지/상체·양앞발들기→준비→앞발내리찍기30 추가충격,RL각36장2540ms. 새전체핵심native확인후새중간A/B/Slam원본/실제프롬프트 및Build_Leap/Build_Leap_Preview/Finish_Leap 우선. 기존1회도약/강화내리찍기규칙유지,이전×3도약표기는과거값. 이동/그림자/128×64기술고리는PreviewOnly이며최종FX/피해반지름이아님. 기존모든적아트1397SHA보호,게임/임포트/플레이·수치미변경/사용자검수대기.


2026-11-11 도약 공중연장/파동분리 최신: 공중 새전체중간8장/RL 추가로 공중12장500ms→20장900ms. 기본Leap RL32장2200ms/LeapP2 RL44장2940ms,앞발착지26/추가내리찍기38·공유첫28장. 기존120PNG는삽입후번호만+8이며SHA동일. 웅크림/착지/상체들고찍기그림·시간보존,160×128/기존9색유지. 파동은별도FX후속제작하며현재미리보기에서합성제거/임시고리5장정리·재생성코드제거. 현재AirExtension_Drawing/Prompt·Build_Leap/Build_Leap_Preview/Finish_Air_Extended_Leap 우선. 기존타적1397SHA보호·엔진/판정미변경/사용자검수대기.
