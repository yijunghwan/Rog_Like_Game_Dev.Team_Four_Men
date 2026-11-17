"""Normal Python: rebuild sections A-I of Docs/Content/Enemies/Art/ENEMY_SKILL_TABLE.html from the values in the game
(2026-11-16, user '문서가 안 맞아, 싹 다 지금 거로'). Every number comes from Saved/EnemyAnimRun/balance_apply.json (made by
balance_to_json.py from ENEMY_BALANCE.xlsx, which matches the BPs after an apply + re-dump) and enemy_tunables.json (dump).
Only shapes / behaviour words and the art columns are written here. Run after any balance change:
  python Scripts/EnemyArt/balance_to_json.py && python Scripts/EnemyArt/build_enemy_skill_table.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = ROOT / 'Docs/Content/Enemies/Art/ENEMY_SKILL_TABLE.html'
D = json.loads((ROOT / 'Saved/EnemyAnimRun/balance_apply.json').read_text(encoding='utf-8'))
TUN = json.loads((ROOT / 'Saved/EnemyAnimRun/enemy_tunables.json').read_text(encoding='utf-8'))
HIT_R = {'Ch1/BP_Goblin': 28, 'Ch1/BP_Goblin_Archer': 30, 'Ch1/BP_Blue_Slime': 33, 'Ch1/BP_Wolf': 56, 'Ch1/BP_Boss_Wolf': 88,
         'Ch2/BP_Ork': 60, 'Ch2/BP_Ork_Archer': 52, 'Ch2/BP_Ork_Shaman': 56, 'Ch2/BP_Green_Slime': 33, 'Ch2/BP_Boss_OrkLord': 88,
         'Ch3/BP_StoneGolem': 38, 'Ch3/BP_Golem_Archer': 70, 'Ch3/BP_purple_Slime': 33, 'Ch3/BP_GiantStoneGolem': 72,
         'Ch3/BP_Boss_DungeonCore': 88, 'Final/BP_Boss_Arthur': 88}   # capsule radius cm (set_enemy_hit_radius.py)
W, OL, CO, AR = 'Ch1/BP_Boss_Wolf', 'Ch2/BP_Boss_OrkLord', 'Ch3/BP_Boss_DungeonCore', 'Final/BP_Boss_Arthur'


def a(bp, aid, f):
    return D['attacks'][bp][aid][f]


def v(bp, var):
    if var in D['vars'].get(bp, {}):
        return D['vars'][bp][var]
    for x in TUN.get(bp, {}).get('vars', []):
        if x['var'] == var:
            return x['value']
    raise KeyError(f'{bp}.{var}')


def gate(bp, aid):
    g = D['gates'].get(bp, {})
    ids = g.get('SkillIds', [])
    return (g['SkillFirstDelays'][ids.index(aid)], g['SkillLocks'][ids.index(aid)]) if aid in ids else None


n = lambda x: f'{x:g}'  # noqa: E731
m = lambda cm: f'{cm / 100:g}m'  # noqa: E731
ms = lambda cms: f'{cms / 100:g}m/s'  # noqa: E731


def t(sec):
    return f'{sec:g} ({max(1, round(sec * 8))})'


def tw(bp, aid):
    return '#' + t(a(bp, aid, 'WindupSeconds'))


def tr(bp, aid):
    return '#' + t(a(bp, aid, 'RecoverySeconds'))


def cd(bp, aid):
    g = gate(bp, aid)
    return f'#{n(a(bp, aid, "Cooldown"))}' + (f' (첫 사용 {n(g[0])}초 뒤)' if g and g[0] else '')


def coef(bp, aid, word='피해'):
    pre = '마법 ' if a(bp, aid, 'DamageAttribute') == 'Magic' else ''
    return f'{pre}{word} ×{n(a(bp, aid, "AttackPowerCoef"))}'


FL = {1: '1F', 2: '2F', 3: '3F', 4: '최종'}


def mon(f, name, tag=''):
    first = str(f).split()[0]
    label = '1-3F' if str(f) == '1 2 3' else ('보스 공통' if str(f) == '1 2 3 4' else FL[int(first)])
    return f'<td class="mon"><span class="fl" data-f="{first}">{label}</span>{name}{f"<small>{tag}</small>" if tag else ""}</td>'


def row(f, name, tag, cells):
    tds = ''.join(f'<td class="n">{c[1:]}</td>' if isinstance(c, str) and c.startswith('#') else f'<td>{c}</td>' for c in cells)
    return f'      <tr data-f="{f}">{mon(f, name, tag)}{tds}</tr>'


def sector(bp, aid, rng=None):
    r = (rng if rng is not None else a(bp, aid, 'MaxRange')) / 100
    half = a(bp, aid, 'HalfAngle')
    chord = 2 * r * math.sin(math.radians(half))
    rp, cp = r * 32, chord * 32
    return (f'#{r:g}m · {half * 2:g}°', f'#{chord:.2f}m', f'#{r - HIT_R[bp] / 100:.2f}m', f'#{rp:.0f}×{cp / 2:.0f} / {cp:.0f}×{rp / 2:.0f}')


def table(code, title, note, heads, rows):
    p = f'  <p>{note}</p>\n' if note else ''
    th = ''.join(f'<th>{h}</th>' for h in heads)
    return (f'<section class="grp" data-type="{code}">\n  <h2><span class="code">{code}</span>{title}</h2>\n{p}'
            f'  <div class="tablebox"><table>\n    <thead><tr>{th}</tr></thead>\n    <tbody>\n' + '\n'.join(rows) +
            '\n    </tbody>\n  </table></div>\n</section>\n')


cc = lambda x: f'<span class="cc">{x}</span>'  # noqa: E731
nd = '<span class="nodmg">피해 없음</span>'
star = ' <span class="star">★</span>'
G_, GA, BS, WF, OK, OA, SH, GS, PS, SG, GA3, GG = ('Ch1/BP_Goblin', 'Ch1/BP_Goblin_Archer', 'Ch1/BP_Blue_Slime', 'Ch1/BP_Wolf',
                                                   'Ch2/BP_Ork', 'Ch2/BP_Ork_Archer', 'Ch2/BP_Ork_Shaman', 'Ch2/BP_Green_Slime',
                                                   'Ch3/BP_purple_Slime', 'Ch3/BP_StoneGolem', 'Ch3/BP_Golem_Archer', 'Ch3/BP_GiantStoneGolem')
reach = v(AR, 'ArthurMeleeReach')

A = [
    row(1, '고블린 전사', '', ['베기', tw(G_, 'Slash'), '#즉시', tr(G_, 'Slash'), cd(G_, 'Slash'), *sector(G_, 'Slash'), coef(G_, 'Slash'), '단검 끝 반짝', '#48×48 (3)']),
    row(1, '늑대', '엘리트', ['물기', tw(WF, 'Slash'), '#즉시', tr(WF, 'Slash'), cd(WF, 'Slash'), *sector(WF, 'Slash'), coef(WF, 'Slash'), '부채꼴 전조', '#물기 32×32 (8)']),
    row(1, '늑대 우두머리', '보스', [f'물기 {n(v(W, "ComboHitsP2"))}연타 + 전진({ms(v(W, "ComboLungeSpeed"))} × {n(v(W, "ComboLungeTime"))}초)', tw(W, 'Bite'), '#연타',
                                  tr(W, 'Bite'), cd(W, 'Bite'), *sector(W, 'Bite'), coef(W, 'Bite') + f' (+출혈 {n(v(W, "BleedChance") * 100)}%)', '부채꼴 전조', '#—']),
    row(2, '오크 전사', '', [f'연타 + 전진({ms(v(OK, "ComboLungeSpeed"))} × {n(v(OK, "ComboLungeTime"))}초)', tw(OK, 'Combo'), '#연타', tr(OK, 'Combo'), cd(OK, 'Combo'),
                          *sector(OK, 'Combo'), coef(OK, 'Combo'), '도끼날 반짝', '#64×64 (3)']),
    row(2, '오크 주술사', '엘리트', ['번개', tw(SH, 'Lightning'), '#즉시', tr(SH, 'Lightning'), cd(SH, 'Lightning'), *sector(SH, 'Lightning'),
                                 coef(SH, 'Lightning') + f' + {cc("기절 " + n(v(SH, "LightningStun")))}', '노란빛 3단계, 가장자리 전기', '#192×128 (4)']),
    row(3, '골렘 기사', '', ['창 찌르기', tw(SG, 'Slash'), '#즉시', tr(SG, 'Slash'), cd(SG, 'Slash'), *sector(SG, 'Slash'), coef(SG, 'Slash') + ', 슈퍼아머',
                          '균열이 파랗게', '#섬광 80×24 (3)']),
    row(3, '자이언트 골렘 기사', '엘리트', [f'검 베기 ({m(a(GG, "Slash", "MinRange"))} 안쪽에선 안 씀)', tw(GG, 'Slash'), '#즉시', tr(GG, 'Slash'), cd(GG, 'Slash'),
                                  *sector(GG, 'Slash'), coef(GG, 'Slash'), '검 끝 반짝', '#96×96 (3)']),
    row(3, '자이언트 골렘 기사', '엘리트', [f'가드 → 패링{star}', tw(GG, 'Guard'), '#가드 중 피격 시', tr(GG, 'Guard'), cd(GG, 'Guard'), *sector(GG, 'Slash'),
                                  f'반격 + {cc("기절 " + n(v(GG, "ParryStunDuration")))}', '방패가 하얗게 번쩍', '#176×88 (7)']),
    row(4, '타락한 영웅 아서', '보스', [f'기본 베기 = 순간이동 베기: 플레이어 등 뒤 {m(v(AR, "BackstabDistance"))}로 순간이동 → 베기 + 잔상 {n(v(AR, "AfterImageHits"))}타'
                                   f'({n(v(AR, "AfterImageInterval"))}초)', tw(AR, 'Slash') + ' (전조 없음)', f'#순간이동 → 부채꼴 전조 {n(v(AR, "ArthurSlashTele"))}초 → 판정', tr(AR, 'Slash'), cd(AR, 'Slash'),
                                   *sector(AR, 'Slash', reach), coef(AR, 'Slash') + f' (사용 거리 ≤{m(a(AR, "Slash", "MaxRange"))})', '순간이동 뒤 부채꼴 전조', '#96×96 (3)']),
    row(4, '타락한 영웅 아서', '보스', [f'순보 기습{star} ×{n(v(AR, "BackstabCount"))}: 등 뒤 {m(v(AR, "BackstabDistance"))}로 순간이동',
                                   tw(AR, 'Backstab'), f'#{n(v(AR, "BackstabDelay"))} 뒤 판정, {n(v(AR, "BackstabGap"))} 간격', tr(AR, 'Backstab'), cd(AR, 'Backstab'),
                                   *sector(AR, 'Backstab', reach), coef(AR, 'Backstab') + f' (사용 거리 ≤{m(a(AR, "Backstab", "MaxRange"))})', '매번 플레이어 자리 작은 원',
                                   '#잔상 64×80']),
]


def slime(bp):
    return f'{m(a(bp, "Dash", "MaxRange"))} 안에서 사용, {ms(v(bp, "DashSpeed"))}로 최대 {m(v(bp, "DashDistance"))}(≤{n(v(bp, "DashMaxSeconds"))}초)'


B = [
    row(1, '파랑 슬라임', '', ['돌진', tw(BS, 'Dash'), '#' + slime(BS), tr(BS, 'Dash'), cd(BS, 'Dash'), f'#직선, 판정 반지름 {m(v(BS, "DashHitRadius"))}', '#—', coef(BS, 'Dash'),
                           '납작해지며 2번 밝아짐', '#먼지 16×8']),
    row(2, '녹색 슬라임', '', ['돌진', tw(GS, 'Dash'), '#' + slime(GS), tr(GS, 'Dash'), cd(GS, 'Dash'), f'#직선, 판정 반지름 {m(v(GS, "DashHitRadius"))}', '#—',
                           coef(GS, 'Dash') + ' + 산성 자국', '납작해지며 2번 밝아짐', '#먼지 16×8']),
    row(3, '보라 슬라임', '', ['돌진', tw(PS, 'Dash'), '#' + slime(PS), tr(PS, 'Dash'), cd(PS, 'Dash'), f'#직선, 판정 반지름 {m(v(PS, "DashHitRadius"))}', '#—',
                           coef(PS, 'Dash') + ' + 독 장판', '납작해지며 2번 밝아짐', '#먼지 16×8']),
    row(1, '늑대', '엘리트', ['도약', tw(WF, 'Leap'), f'#{m(a(WF, "Leap", "MinRange"))}~{m(a(WF, "Leap", "MaxRange"))}, 체공 {n(v(WF, "LeapDuration"))}', tr(WF, 'Leap'), cd(WF, 'Leap'),
                           f'#착지 원 r{m(v(WF, "LeapLandRadius"))}', '#—', coef(WF, 'Leap'), '웅크림 + 착지 원', '#할퀴기 64×64, 착지 먼지 64×32 (5)']),
    row(1, '늑대 우두머리', '보스', [f'돌진{star} 연속 {n(v(W, "DashChainCount"))}회 + 돌진 중 참격', tw(W, 'Dash'),
                                  f'#{ms(v(W, "DashSpeed"))}, 최대 {m(v(W, "DashDistance"))}(≤{n(v(W, "DashMaxSeconds"))}초), 사이 멈춤 {n(v(W, "DashPause"))} + 조준선',
                                  f'#연쇄 끝 {n(v(W, "WolfChainRest"))} 휴식', cd(W, 'Dash'),
                                  f'#직선, 판정 반지름 {m(v(W, "DashHitRadius"))}, 조준선 폭 {m(v(W, "DashAimWidth"))}', '#—',
                                  coef(W, 'Dash') + f' (+출혈 {n(v(W, "BleedChance") * 100)}%), 플레이어 몸을 통과', '돌진 방향 조준선', '#잔상(색조)']),
    row(1, '늑대 우두머리', '보스', [f'도약 ×{n(v(W, "LeapRepeatsP2"))}{star} + 퍼지는 고리', tw(W, 'Leap'),
                                  f'#최대 {m(a(W, "Leap", "MaxRange"))}, 체공 {n(v(W, "LeapDuration"))}, 사이 {n(v(W, "LeapRepeatGap"))} + 전조 {n(v(W, "LeapRepeatWarn"))}',
                                  f'#연쇄 끝 {n(v(W, "WolfChainRest"))} 휴식', cd(W, 'Leap'),
                                  '#착지 r{0} → 고리 {1}개(폭 {0}, {2}초 간격)'.format(m(v(W, 'LeapLandRadius')), n(v(W, 'RingCount') - 1), n(v(W, 'RingInterval'))),
                                  '#—', coef(W, 'Leap') + ', 고리는 안쪽 원 밖에 있을 때만', '착지 원 → 다음 고리 빨간 전조', '#충격파 128×64 (5)']),
]
C = [
    row(1, '고블린 궁수', '', ['화살', tw(GA, 'Shoot'), tr(GA, 'Shoot'), cd(GA, 'Shoot'), f'#1발 · {ms(v(GA, "ArrowSpeed"))} · 사용 ≤{m(a(GA, "Shoot", "MaxRange"))}, 비행 {m(v(GA, "ArrowMaxDistance"))}',
                           '#—', coef(GA, 'Shoot'), '#16×8, 꽂힘 4, 튕김 3']),
    row(2, '오크 궁수', '', ['화살', tw(OA, 'Shoot'), tr(OA, 'Shoot'), cd(OA, 'Shoot'), f'#{ms(v(OA, "ArrowSpeed"))} · 사용 ≤{m(a(OA, "Shoot", "MaxRange"))}, 연사 간격 {n(v(OA, "ShotInterval"))}',
                          '#—', coef(OA, 'Shoot'), '#24×8']),
    row(3, '골렘 궁수', '', ['연사', tw(GA3, 'Shoot'), tr(GA3, 'Shoot'), cd(GA3, 'Shoot'), f'#{ms(v(GA3, "ArrowSpeed"))} · 사용 ≤{m(a(GA3, "Shoot", "MaxRange"))}, 연사 간격 {n(v(GA3, "ShotInterval"))}',
                          '#—', coef(GA3, 'Shoot'), '#볼트 16×8, 섬광 8×8']),
    row(2, '오크 주술사', '엘리트', ['파이어볼', tw(SH, 'Fire'), tr(SH, 'Fire'), cd(SH, 'Fire'), f'#1발 · {ms(v(SH, "FireballSpeed"))} · {m(v(SH, "FireballMaxDistance"))}', '#—',
                                 coef(SH, 'Fire') + f' + 화상(×{n(v(SH, "FireballBurnCoef"))})', '#16×16, 폭발 48×48 (5)']),
    row(2, '오크 주술사', '엘리트', ['튕기는 물', tw(SH, 'Water'), tr(SH, 'Water'), cd(SH, 'Water'),
                                 f'#{n(v(SH, "WaterShots"))}발 부채꼴({n(v(SH, "WaterAngleStep"))}° 간격, 플레이어 조준) · {ms(v(SH, "WaterBallSpeed"))} · {n(v(SH, "WaterBallLifetime"))}초 동안 벽에 튕김',
                                 '#—', coef(SH, 'Water') + f' + {cc("2초 이동 −40%")}', '#16×16, 물 튀김 112×56']),
    row(2, '오크 로드', '보스', ['튕기는 물', tw(OL, 'Water'), tr(OL, 'Water'), cd(OL, 'Water'),
                              f'#{n(v(OL, "WaterShots"))}발 부채꼴({n(v(OL, "WaterAngleStep"))}° 간격, 플레이어 조준) · {ms(v(OL, "WaterBallSpeed"))} · {n(v(OL, "WaterBallLifetime"))}초 동안 벽에 튕김',
                              '#—', coef(OL, 'Water') + f' + {cc("2초 이동 −40%")}', '#32×32, 물 튀김 160×80 (7)']),
    row(1, '늑대 우두머리', '보스', ['돌진 참격 (돌진 중)', '#돌진 중', '#—', '#돌진 쿨', f'#돌진 중 {n(v(W, "DashSlashInterval"))}초마다 1발씩 최대 {n(v(W, "DashSlashCount"))}발(돌진 방향)',
                                  '#—', coef(W, 'Dash'), '#초승달 48×48 (반복 4)']),
    row(1, '늑대 우두머리', '보스', ['내리찍기 충격파', '#내리찍기와 함께', '#—', '#내리찍기 쿨', f'#{n(v(W, "ShockwaveCount"))}방향', '#—', coef(W, 'GroundSlam'), '#초승달 48×48']),
    row(2, '오크 로드', '보스', [f'화염구{star}', tw(OL, 'Fire'), tr(OL, 'Fire'), cd(OL, 'Fire'),
                              f'#원형 {n(v(OL, "FireRingCount"))}발 × {n(v(OL, "FireVolleys"))}연사({n(v(OL, "FireVolleyInterval"))}초, 매번 {n(v(OL, "FireVolleyAngleStep"))}° 회전) · {ms(v(OL, "FireSpeed"))} · {m(v(OL, "FireMaxDistance"))}',
                              f'#크기 ×{n(v(OL, "FireScale"))}', coef(OL, 'Fire') + f' + 화상(×{n(v(OL, "FireBurnCoef"))})', '#32×32, 폭발 80×80 (7)']),
    row(2, '오크 로드', '보스', ['토 속성 (기본 공격)', tw(OL, 'Earth'), tr(OL, 'Earth'), cd(OL, 'Earth'),
                              f'#{n(v(OL, "EarthCount"))}발 흩뿌리기(플레이어 쪽 {n(v(OL, "EarthSpread"))}° 안 무작위 방향, 발마다 속도·사거리 {n(v(OL, "EarthSpeedMinRatio") * 100)}~100% 무작위) × {n(v(OL, "EarthRepeats"))}회(사이 {n(v(OL, "EarthRepeatGap"))} + 전조 {n(v(OL, "EarthRepeatWarn"))}) · {ms(v(OL, "EarthSpeed"))} · {m(v(OL, "EarthMaxDistance"))}',
                              '#—', coef(OL, 'Earth') + ', 매 회 부채꼴 전조', '#—']),
    row(3, '던전 코어', '보스', ['방사형 일제사격', tw(CO, 'Radial'), tr(CO, 'Radial'), cd(CO, 'Radial'),
                              f'#{n(v(CO, "RadialWaves"))}회({n(v(CO, "RadialInterval"))}초), 매번 원형 {n(v(CO, "RadialCount"))} / 조준 부채꼴 {n(v(CO, "FanCount"))}({n(v(CO, "FanSpread"))}°) / 십자 4×3속도 / 흩뿌림 {n(v(CO, "RadialCount"))} · {ms(v(CO, "BulletSpeed"))} · {m(v(CO, "BulletMaxDistance"))}',
                              '#—', coef(CO, 'Radial'), '#16×16']),
    row(3, '던전 코어', '보스', ['동심원 탄막', tw(CO, 'Concentric'), tr(CO, 'Concentric'), cd(CO, 'Concentric'),
                              f'#{n(v(CO, "ConcRings"))}고리({n(v(CO, "ConcInterval"))}초) × {n(v(CO, "ConcCount"))}발, 고리마다 전체 / 틈 {n(v(CO, "ConcGap"))}발 / 이중(느린 {ms(v(CO, "BulletSlowSpeed"))}) / 꽃잎, 고리마다 {n(v(CO, "ConcStagger"))}° 회전',
                              '#—', coef(CO, 'Concentric'), '#16×16']),
    row(3, '던전 코어', '보스', ['나선 탄막', tw(CO, 'Spiral'), tr(CO, 'Spiral'), cd(CO, 'Spiral'),
                              f'#{n(v(CO, "SpiralShots"))}발({n(v(CO, "SpiralInterval"))}초), 매 발 {n(v(CO, "SpiralStep"))}° 회전, 2팔 / 4팔 / 역회전 / 되돌아오는 3팔', '#—',
                              coef(CO, 'Spiral'), '#16×16']),
    row(3, '던전 코어', '보스', [f'분열 구슬 ×{n(v(CO, "OrbRepeats"))}', tw(CO, 'SplitOrb'), tr(CO, 'SplitOrb'), cd(CO, 'SplitOrb'),
                              f'#{ms(v(CO, "OrbSpeed"))}, 멈춘 곳에서 4방향 분열, {n(v(CO, "OrbRepeatGap"))}초 뒤 재조준 + 전조 {n(v(CO, "OrbRepeatWarn"))}', '#—',
                              coef(CO, 'SplitOrb'), '#—']),
    row(4, '타락한 영웅 아서', '보스', [f'초승달 참격{star}', tw(AR, 'Crescent'), tr(AR, 'Crescent'), cd(AR, 'Crescent'),
                                   f'#{n(v(AR, "CrescentCount"))}개({n(v(AR, "CrescentSpread"))}°) × {n(v(AR, "CrescentShots"))}연발({n(v(AR, "CrescentInterval"))}초) · {ms(v(AR, "CrescentSpeed"))} · {m(v(AR, "CrescentDistance"))}',
                                   f'#직사각 전조 폭 {m(v(AR, "CrescentTeleWidth"))}', coef(AR, 'Crescent'), '#초승달 48×48']),
    row(4, '타락한 영웅 아서', '보스', ['에너지 볼', tw(AR, 'EnergyBall'), tr(AR, 'EnergyBall'), cd(AR, 'EnergyBall'),
                                   f'#{n(v(AR, "EnergyBallCount"))}발 · {ms(v(AR, "EnergyBallSpeed"))}로 플레이어를 따라감(방향 전환 {n(v('Final/BP_ArthurEnergyBall', "BallTurnRate"))}), 플레이어·벽 통과, {n(v('Final/BP_ArthurEnergyBall', "BallLife"))}초 뒤 폭발',
                                   f'#폭발 r{m(v('Final/BP_ArthurEnergyBall', "BallRadius"))}, 폭발 {n(v('Final/BP_ArthurEnergyBall', "BallWarn"))}초 전 멈춤 + 원 전조', coef(AR, 'EnergyBall'), '#—']),
    row(4, '타락한 영웅 아서', '보스', [f'이기어검{star}', tw(AR, 'Feathers'), tr(AR, 'Feathers'), cd(AR, 'Feathers'),
                                   f'#{n(v(AR, "FeatherCount"))}자루(r{m(v(AR, "FeatherRingRadius"))} 떠 있음, {n(v(AR, "FeatherWarn"))}초) × {n(v(AR, "FeatherVolleys"))}회({n(v(AR, "FeatherVolleyInterval"))}초) · 발사 순간 조준 · {ms(v(AR, "FeatherSpeed"))} · {m(v(AR, "FeatherDistance"))}',
                                   '#—', coef(AR, 'Feathers'), '#검 16×48 (E 한 장 + 회전), 궤적 4']),
]
D_ = [
    row(1, '늑대 우두머리', '보스', [f'내리찍기 ×{n(v(W, "SlamHits"))} + 충격파', tw(W, 'GroundSlam'), f'#즉시, {n(v(W, "SlamInterval"))}초 뒤 반복', tr(W, 'GroundSlam'),
                                  cd(W, 'GroundSlam'), f'#원 r{m(v(W, "SlamHitRadius"))} (사용 거리 ≤{m(a(W, "GroundSlam", "MaxRange"))})', '#—',
                                  coef(W, 'GroundSlam') + f', 매번 충격파 {n(v(W, "ShockwaveCount"))}방향', '원 전조 → 다음 원 전조', '#—']),
    row(2, '오크 로드', '보스', [f'번개{star} ×{n(v(OL, "LightningRepeats"))}', tw(OL, 'Lightning'), f'#사이 {n(v(OL, "LightningRepeatGap"))} + 전조 {n(v(OL, "LightningRepeatWarn"))}',
                              tr(OL, 'Lightning'), cd(OL, 'Lightning'), f'#{n(v(OL, "LightningCount"))}곳 고루, 원 r{m(v(OL, "LightningRadius"))}', '#—',
                              coef(OL, 'Lightning') + f' + {cc("기절 " + n(v(OL, "LightningStun")))}', '원 전조', '#—']),
    row(3, '던전 코어', '보스', ['내리꽂히는 레이저', tw(CO, 'DropLasers'), '#즉시', tr(CO, 'DropLasers'), cd(CO, 'DropLasers'), f'#{n(v(CO, "DropCount"))}곳, 원 r{m(v(CO, "DropRadius"))}',
                              '#—', coef(CO, 'DropLasers'), '원 전조', '#—']),
    row(3, '던전 코어', '보스', [f'구역 폭발{star}', tw(CO, 'ZoneBlast'), f'#{n(v(CO, "ZoneWaves"))}회({n(v(CO, "ZoneWaveInterval"))}초), 원 경고 {n(v(CO, "ZoneWarn"))}',
                              tr(CO, 'ZoneBlast'), cd(CO, 'ZoneBlast'), f'#원(r{m(v(CO, "ZoneRadius"))})을 이은 줄, 회차마다 무작위 모양 / 밀어붙이기 / 안전지대 / 좁혀오기',
                              '#—', coef(CO, 'ZoneBlast'), '원 전조', '#—']),
    row(4, '타락한 영웅 아서', '보스', [f'검의 비{star}', tw(AR, 'SwordRain'), f'#{n(v(AR, "RainWaves"))}회({n(v(AR, "RainWaveInterval"))}초), 경고 {n(v(AR, "RainWarn"))} → 판정 {n(v(AR, "RainActive"))}',
                                   tr(AR, 'SwordRain'), cd(AR, 'SwordRain'), f'#줄 {n(v(AR, "RainLaneCount"))}개 × 폭 {m(v(AR, "RainLaneWidth"))}, 회차마다 무작위 모양 / 밀어붙이기 / 안전지대 / 좁혀오기',
                                   '#—', f'피해 ×{n(v(AR, "RainCoef"))}', '줄 전조', '#검 16×48, 착지 32×24']),
    row(4, '타락한 영웅 아서', '보스', [f'난도질 ×{n(v(AR, "SlashRounds"))}', tw(AR, 'SlashStorm'),
                                   f'#{n(v(AR, "SlashRounds"))}회({n(v(AR, "SlashRoundGap"))}초), 줄 {n(v(AR, "SlashStagger"))}초 간격, 마지막 뒤 {n(v(AR, "SlashFinalWarn"))} → 판정 {n(v(AR, "SlashActive"))}',
                                   tr(AR, 'SlashStorm'), cd(AR, 'SlashStorm'), f'#{n(v(AR, "SlashLines"))}줄 × 길이 {m(v(AR, "SlashLength"))} × 폭 {m(v(AR, "SlashWidth"))}, 무작위 방향',
                                   '#—', f'피해 ×{n(v(AR, "SlashCoef"))}', '선 전조', '#—']),
    row(4, '타락한 영웅 아서', '보스', [f'검 솟구침 ×{n(v(AR, "SpikeCount"))}', tw(AR, 'SwordSpike'), f'#{n(v(AR, "SpikeInterval"))} 간격, 경고 {n(v(AR, "SpikeWarn"))}',
                                   tr(AR, 'SwordSpike'), cd(AR, 'SwordSpike'), f'#플레이어 자리 + 모양: 원 r{m(v(AR, "SpikeRadius"))} 가운데 1 + 팔마다 {n(v(AR, "SpikeArmCount"))}개({m(v(AR, "SpikeArmStep"))} 간격)', '#—', coef(AR, 'SwordSpike') + ' (안에 있으면 1회)', '+ 모양 원 전조', '#—']),
    row(4, '타락한 영웅 아서', '보스', [f'광역 기절{star}', tw(AR, 'StunWave'), '#즉시', tr(AR, 'StunWave'), cd(AR, 'StunWave'), f'#원 r{m(v(AR, "StunRadius"))}', '#—',
                                   f'{cc("기절 " + n(v(AR, "StunDuration")))} {nd}', '대검을 머리 위로', '#240×120 (6)']),
]
E = [
    row(2, '오크 주술사', '엘리트', ['토네이도', f'#{n(a(SH, "Wind", "WindupSeconds"))} / 즉시 / {n(a(SH, "Wind", "RecoverySeconds"))} / {n(a(SH, "Wind", "Cooldown"))}',
                                 f'#피해 r{m(v(SH, "TornadoRadius"))} · 끌림 r{m(v(SH, "TornadoPullRadius"))}({ms(v(SH, "TornadoPullSpeed"))})', '#—',
                                 f'#{n(v(SH, "TornadoLifetime"))}초, {ms(v(SH, "TornadoMoveSpeed"))} 직진', f'마법 피해 ×{n(v(SH, "TornadoDamageCoef"))} + 끌어당김', '#104×128 (4 / 6+6 / 4)']),
    row(2, '오크 로드', '보스', [f'토네이도{star}', f'#{n(a(OL, "Wind", "WindupSeconds"))} / 즉시 / {n(a(OL, "Wind", "RecoverySeconds"))} / {n(a(OL, "Wind", "Cooldown"))}',
                              f'#{n(v(OL, "TornadoCount"))}개 무작위 지점·방향, 피해 r{m(v(OL, "TornadoRadius"))} · 끌림 r{m(v(OL, "TornadoPullRadius"))}({ms(v(OL, "TornadoPullSpeed"))})',
                              '#—', f'#{n(v(OL, "TornadoLifetime"))}초, {ms(v(OL, "TornadoMoveSpeed"))}', f'마법 피해 ×{n(v(OL, "TornadoDamageCoef"))} + 끌어당김',
                              '#176×208 (5 / 8+8 / 5)']),
    row(2, '오크 로드', '보스', ['저주 장판', f'#{n(a(OL, "Curse", "WindupSeconds"))} / 즉시 / {n(a(OL, "Curse", "RecoverySeconds"))} / {n(a(OL, "Curse", "Cooldown"))}',
                              f'#{n(v(OL, "CurseCount"))}곳, r{m(v(OL, "CurseRadius"))}', '#—', f'#{n(v(OL, "CurseLifetime"))}초',
                              f'{n(v(OL, "CurseInterval"))}초마다 마법 피해 ×{n(v(OL, "CurseDamageCoef"))} + {cc("스태미나 −" + n(v(OL, "CurseStamina")))}', '#112×56 (4 / 6 / 4)']),
    row(2, '오크 로드', '보스', [f'토템 소환{star}', f'#{n(a(OL, "Totem", "WindupSeconds"))} / 즉시 / {n(a(OL, "Totem", "RecoverySeconds"))} / {n(a(OL, "Totem", "Cooldown"))}',
                              f'#빈 자리 3곳 모두(반경 {m(v(OL, "TotemRingRadius"))})', '#토템 24×48', f'#부술 때까지 (HP {n(D["stats"]["Ch2/BP_OrkTotem"]["MAX_HEALTH"])})',
                              '살아 있는 동안 전역 약화 1개 무작위({0} / {1} / {2}) + 주변 r{3} 장판(자리별 {4})'.format(
                                  cc('쿨 감소 ' + n(v('Ch2/BP_OrkTotem', 'GlobalCooldownFlat'))), cc('마나 회복 ' + n(v('Ch2/BP_OrkTotem', 'GlobalManaRegenPercent')) + '%'),
                                  cc('공격속도 ' + n(v('Ch2/BP_OrkTotem', 'GlobalAttackSpeedPercent')) + '%'), m(v('Ch2/BP_OrkTotem', 'ZoneRadius')),
                                  cc('공격력 / 주문력 / 마법 방어 ' + n(v('Ch2/BP_OrkTotem', 'ZonePercent')) + '%')),
                              '#꺼짐 / 켜짐 4 / 파괴 5 × 3색']),
    row(2, '녹색 슬라임', '', ['산성 자국', '#돌진 중', '#작은 원', '#38×19', '#—', '위에 있는 동안 피해', '#데칼 (+거품 32×16)']),
    row(3, '보라 슬라임', '', ['독 장판', '#돌진 중', '#작은 원', '#38×19', '#—', f'피해 + 독 게이지 → {cc("중독")}', '#데칼, 공용 중독']),
]
Fh = [
    row(4, '타락한 영웅 아서', '보스', [f'난무{star}', tw(AR, 'Flurry'),
                                   f'#{n(v(AR, "FlurryBursts"))}묶음 × {n(v(AR, "FlurryHits"))}타({n(v(AR, "FlurryHitInterval"))}초), 묶음 사이 {n(v(AR, "FlurryGap"))}',
                                   tr(AR, 'Flurry'), cd(AR, 'Flurry'),
                                   f'#주변 원 r{m(v(AR, "FlurryRadius"))}, 매 묶음 플레이어에게 날아듦(최대 {m(v(AR, "FlurryLungeMax"))}, {m(v(AR, "FlurryStopDist"))} 앞 멈춤)',
                                   coef(AR, 'Flurry') + ' 다단', f'착지 원 전조 {n(v(AR, "FlurryTele"))}', '#고리 176×88']),
    row(3, '던전 코어', '보스', [f'회전 레이저{star}', tw(CO, 'Lasers') + f' + 경고 {n(v(CO, "LaserWarn"))}', f'#{n(v(CO, "LaserActive"))}초, 초당 {n(v(CO, "LaserRotateSpeed"))}°',
                              tr(CO, 'Lasers'), cd(CO, 'Lasers'), f'#{n(v(CO, "LaserCount"))}줄 × 길이 {m(v(CO, "LaserLength"))} × 폭 {m(v(CO, "LaserWidth"))}',
                              f'마법 피해 ×{n(v(CO, "LaserCoef"))} 지속', '가는 조준선', '#충전 5, 빔 타일 32×32 (반복 4), 끝 4']),
    row(3, '던전 코어', '보스', ['가로지르는 레이저', tw(CO, 'LineLasers') + f' + 경고 {n(v(CO, "LineLaserWarn"))}', f'#판정 {n(v(CO, "LineLaserActive"))}', tr(CO, 'LineLasers'),
                              cd(CO, 'LineLasers'), f'#{n(v(CO, "LineLaserCount"))}줄 × 길이 {m(v(CO, "LineLaserLength"))} × 폭 {m(v(CO, "LineLaserWidth"))}, 무작위 위치',
                              f'마법 피해 ×{n(v(CO, "LaserCoef"))}', '줄 전조', '#빔 타일 재사용']),
    row(3, '던전 코어', '보스', ['수렴 레이저', tw(CO, 'Converge') + f' + 경고 {n(v(CO, "ConvergeWarn"))}',
                              f'#판정 {n(v(CO, "ConvergeActive"))}, {n(v(CO, "ConvergeWaves"))}회({n(v(CO, "ConvergeInterval"))}초)', tr(CO, 'Converge'), cd(CO, 'Converge'),
                              f'#{n(v(CO, "ConvergeCount"))}줄, 플레이어 주변 {m(v(CO, "ConvergeDist"))}에서 모임, 폭 {m(v(CO, "ConvergeWidth"))}', coef(CO, 'Converge'), '줄 전조',
                              '#빔 타일 재사용']),
]
G = [
    row(1, '늑대 우두머리', '보스', [f'포효{star} (스킬로 반복)', tw(W, 'Roar'), '#즉시', tr(W, 'Roar'), cd(W, 'Roar'),
                                  f'{n(v(W, "RoarBuffDuration")) if "RoarBuffDuration" in D["vars"][W] else "6"}초간 자신 이동속도 +{n(v(W, "RoarMoveSpeedPercent"))}%·공격속도 +{n(v(W, "RoarAttackSpeedPercent"))}%, '
                                  f'주변 {m(v(W, "RoarSummonRadius"))}에 늑대 소환(맵 소환 규칙, 테스트 맵에서는 소환 안 됨)', '#고리 128×64, 공용 버프']),
    row(3, '던전 코어', '보스', ['웨이브 소환', '#—', '#—', '#—', '#—',
                              f'실제 맵에서만(테스트 맵 제외). {n(v(CO, "WaveCount"))}웨이브, 웨이브를 전부 처치해야 다음 웨이브. 웨이브당 7~8마리: 초반 저층 일반 → 3층·엘리트 섞임 → 후반 엘리트만. '
                              f'1층 몬스터 HP +{n(v(CO, "Floor1HpBoost"))}%·공격력 +{n(v(CO, "Floor1AtkBoost"))}%, 2층 +{n(v(CO, "Floor2HpBoost"))}%·+{n(v(CO, "Floor2AtkBoost"))}%(2.5층 수준). 웨이브 중 코어 무적',
                              '#마법진 64×32 (8)']),
    row(3, '자이언트 골렘 기사', '엘리트', [f'가드{star}', tw(GG, 'Guard'), '#가드 유지', tr(GG, 'Guard'), cd(GG, 'Guard'), '이동 불가, 피해 무시, 맞으면 패링(A)', '#막기 불꽃 32×32']),
]
H = [
    row(4, '타락한 영웅 아서', '보스', ['그림자 손길 (끌어당기기)', tw(AR, 'ShadowHand'), tr(AR, 'ShadowHand'), cd(AR, 'ShadowHand'),
                                   f'{m(v(AR, "PullRange"))} 안의 플레이어를 아서 앞 {m(v(AR, "PullStopDistance"))}로 순간이동, 이동 상태는 걷기로 복구 {nd}',
                                   '손의 검은 빛 + 그림자 손', '#그림자 연결 32×16 타일 + 손아귀(칸 미정)']),
]
st = D['stats']
gro = ' / '.join(f'{nm} {n(st[bp]["MAX_GROGGY"])}' for nm, bp in (('늑대', W), ('오크 로드', OL), ('아서', AR)))
locks = sorted({x for bp in (W, OL, CO, AR) for x in D['gates'].get(bp, {}).get('SkillLocks', [])})
I_rows = [
    row(1, '늑대 우두머리', '보스', [f'모든 공격 적중 시 {n(v(W, "BleedChance") * 100)}% 확률로 출혈 ({n(v(W, "BleedDuration"))}초, {n(v(W, "BleedInterval"))}초마다 공격력 ×{n(v(W, "BleedCoef"))})', '공용 출혈 VFX']),
    row(4, '타락한 영웅 아서', '보스', [f'피격 시 {n(v(AR, "ReflectChance") * 100)}% 확률로 피해 무시 + 아서 공격력 ×{n(v(AR, "ReflectRatio"))} 반사', '#금빛 섬광 32×32']),
    row(3, '골렘 기사 · 자이언트', '', ['공격 중 경직되지 않음 (기절은 걸림)', '보라 외곽 빛 (머티리얼)']),
    row('1 2 3 4', '페이즈', '', ['페이즈 없음: 4보스 모두 처음부터 2페이즈 상태로 시작(체력에 따른 전환·전환 그로기 없음)', '—']),
    row('1 2 3 4', '그로기', '', [f'게이지 = {gro} (받은 실제 피해만큼 감소). 0이 되면 {n(v(W, "GroggyStunTime"))}초 그로기, 진행 중인 반복 패턴 취소. 마지막 피격 '
                                f'{n(st[W]["GROGGY_RECOVERY_DELAY"])}초 뒤부터 초당 최대치의 1/10 회복. 던전 코어는 그로기 없음', '그로기 별']),
    row('1 2 3 4', '스킬 선택', '', [f'사거리·쿨이 맞는 스킬 중 가장 오래 안 쓴 것부터. 스킬마다 전투 시작 후 첫 사용 대기(쿨 칸 괄호), 스킬을 쓰면 다른 스킬 {"/".join(n(x) for x in locks)}초 잠금(기본 공격은 제외). 쿨은 후딜이 끝난 뒤부터. 보스는 경직되지 않음', '—']),
    row('1 2 3 4', '시간·피해', '', ['모든 몬스터 공격속도 {0} → 표의 선딜·후딜 = 실제 초. 피해 = 공격력 × 계수(방어·치명타 전). 보스 공격력: {1}'.format(
        '/'.join(sorted({n(s['ATTACK_SPEED']) for s in st.values()})), ', '.join(f'{nm} {n(st[bp]["ATTACK_POWER"])}' for nm, bp in (('늑대', W), ('오크 로드', OL), ('코어', CO), ('아서', AR))))
        + (' (테스트용, 원래 15·15·20·17)' if st[W]['ATTACK_POWER'] == 1 else ''), '—']),
    row('1 2 3 4', '피격 범위', '', ['캡슐 반지름(그림 몸 크기 기준, cm): ' + ', '.join(f'{bp.split("/")[1][3:]} {r}' for bp, r in HIT_R.items()) +
                                f'. 보스 4종은 캡슐 높이 상한 88. 근접 판정 원 = 몬스터 중심에서 사거리 반지름, 아서 근접 판정만 {m(reach)} 고정', '—']),
    row('1 2 3 4', '사용자 패턴', '', ['ENEMY_BALANCE.xlsx 패턴(9×9 칸 폭발)·탄막 시트에 보스·스킬을 적으면 그 스킬은 원래 동작 대신 그 패턴으로 나감. 현재 지정: ' +
                                 (', '.join(f'{bp.split("_")[-1]} {x}' for bp, arr in D.get('arrays', {}).items() for x in sorted(set(arr.get('GridSkills', {}).get('v', []) + arr.get('BulletPatSkills', {}).get('v', []))))
                                  or '없음(견본만)'), '—']),
    row('1 2 3 4', '상태 이상', '', ['화상 · 출혈 · 중독 · 둔화 · 기절 · 스태미나 감소 · 버프', '유물 공용 VFX 재사용']),
]
removed = ('이전 판(2026-11-01 기획)에서 빠진 것: 늑대 우두머리 할퀴기 3연타·참격 3갈래·발톱 난타 / 오크 로드 지팡이 휘두르기·실드 강화 / '
           '던전 코어 에너지 볼·낙석·낙석 벽·반사 보호막·15초 쿨 소환 / 아서 검 2연타·검기 소환·무작위 순보. 이 표는 build_enemy_skill_table.py가 게임 값으로 만듭니다.')
body = (table('A', '근접 부채꼴', '판정 = 몬스터 중심의 원(반지름 = 사거리) 중 부채꼴 안. 현 = 바깥 끝 폭(2·r·sin 반각). 몸 밖 = 반지름 − 피격 반지름. 화면 px = 바닥에 그린 부채꼴(오른쪽 볼 때 / 아래 볼 때). 시간은 초, 괄호 = 8fps 프레임.',
              ['몬스터', '스킬', '전조', '발동', '후딜', '쿨', '반지름 · 전체 각', '현', '몸 밖', '화면 px (→ / ↓)', '효과', '전조 표시', 'FX'], A)
        + '\n' + table('B', '직선 · 돌진 · 도약', '', ['몬스터', '스킬', '전조', '발동', '후딜', '쿨', '판정', '화면 px (→ / ↓)', '효과', '전조 표시', 'FX'], B)
        + '\n' + table('C', '투사체', '모든 투사체: 날아감 반복 + 꼬리 + 명중 + 벽에 막힘을 따로 그림. 오른쪽(E) 한 장만 그리고 엔진에서 진행 방향으로 회전.',
                       ['몬스터', '스킬', '전조', '후딜', '쿨', '수 · 속도 · 사거리', '크기 / 폭발', '효과', 'FX'], C)
        + '\n' + table('D', '바닥 범위 (즉시 판정)', '보스 범위 공격은 위치를 고루 퍼뜨리고(살짝 겹침 허용), 반복형은 매 회 새 전조를 띄운 뒤 판정.',
                       ['몬스터', '스킬', '전조', '발동', '후딜', '쿨', '판정', '화면 px', '효과', '전조 표시', 'FX'], D_)
        + '\n' + table('E', '지속 장판 · 설치물', '장판은 사라지기 0.5초 전부터 깜빡여 끝나는 시간을 알려 줍니다.',
                       ['몬스터', '스킬', '생성 (전조 / 발동 / 후딜 / 쿨)', '크기', '화면 px', '유지', '효과', 'FX'], E)
        + '\n' + table('F', '지속 공격', '', ['몬스터', '스킬', '전조', '지속', '후딜', '쿨', '판정', '효과', '전조 표시', 'FX'], Fh)
        + '\n' + table('G', '소환 · 버프 · 보호', '', ['몬스터', '스킬', '전조', '발동', '후딜', '쿨', '내용', 'FX'], G)
        + '\n' + table('H', '이동기 · 행동 방해', '', ['몬스터', '스킬', '전조', '후딜', '쿨', '내용', '전조 표시', 'FX'], H)
        + '\n' + table('I', '패시브 · 공통 규칙', removed, ['대상', '내용', '그림'], I_rows) + '\n')
s = HTML.read_text(encoding='utf-8-sig')
i, j = s.index('<section class="grp" data-type="A">'), s.index('<section class="grp" id="calc-sec">')
s = s[:i] + body + s[j:]
import re  # noqa: E402
s = re.sub(r'Four Men · Enemy Reference · [^<]*', 'Four Men · Enemy Reference · 게임 적용 값 (build_enemy_skill_table.py)', s, 1)
s = re.sub(r'몬스터 16종의 공격을 판정 모양별로 묶었습니다\.[^<]*', '몬스터 16종의 공격을 판정 모양별로 묶었습니다. 모든 수치는 지금 게임(BP)에 들어간 값이며, '
           'ENEMY_BALANCE.xlsx를 고쳐 반영한 뒤 build_enemy_skill_table.py로 다시 만듭니다. 그림 크기·프레임 기준으로도 씁니다.', s, 1)
HTML.write_text('﻿' + s, encoding='utf-8')
print('rows', sum(len(x) for x in (A, B, C, D_, E, Fh, G, H, I_rows)))
