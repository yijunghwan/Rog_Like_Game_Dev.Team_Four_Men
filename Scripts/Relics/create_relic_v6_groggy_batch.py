"""유물 재설계 v6 구현 12단계: 그로기 축 중 지금 만들 수 있는 BP를 만든다.

대상: N058 흔들리는 쇠구슬, N073 단단한 이마띠, N077 주머니 투석구(액티브), N085 맞물린 사슬잠금쇠, N093 균열 표식.
규칙·값은 재설계안 v6과 시연 HTML v16 코드(relics_v7, vfx_v14) 그대로.
대기: N077·N085 그로기 +30(고정 그로기 피해 C11), N016 철제 쐐기·N053 납작한 납탄(대상별·적중별 그로기 배율 C12, N053은 공격 시작 C1도),
N017 돌 추·공성 2세트(그로기 상태 조회·그로기 시간 C13), N018 공성종·공성 3세트(C11), N019 지진의 인장·공성 4세트(C1·C11·C13 즉시 그로기),
N121 롱고미니아드(C13 즉시 그로기).
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일> [--rebuild=ID,...]
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_v6_element_batch as E  # noqa: E402
import create_relic_v6_shield_batch as S  # noqa: E402
import create_relic_v6_lifesteal_batch as L  # noqa: E402
from create_relic_v6_element_batch import (Fn, function, finish, break_hit, subscribe_all, end_action, action, fcall, wire, val, tidy,  # noqa: E402
                                           T_ACTOR, T_VECTOR, T_HIT, T_RESULT, T_INT, T_REAL, T_NAME, HUB, VFX, KML, B, G, req)
from create_relic_v6_shield_batch import loop_over, ticker, chain, marker  # noqa: E402
from create_relic_v6_lifesteal_batch import member, get, setv, stat_ex, stat_ex_off, active, result_break  # noqa: E402

CC = '/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl'
HIT = '플레이어 적중'


def depth0(fn, hit):
    return (fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0), 'ReturnValue')


def make_n058(bp):
    # 그로기 피해 +40%, 무기 적중마다 쇠구슬이 묵직하게 침. 대가: 공격 속도 -10%
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch((hit, 'bWeapon'))
    fn.v('IronBallSwing', Target=(hit, 'Target'))
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')],
                  chain(lambda a: stat_ex(a, 'N058.Grog', 'GroggyDamageAmplification', 'Flat', 40),
                        lambda a: stat_ex(a, 'N058.Atk', 'AttackSpeed', 'Multiplicative', .9)),
                  chain(stat_ex_off('N058.Grog'), stat_ex_off('N058.Atk')))


def make_n073(bp):
    # 적이 그로기에 빠질 때마다 1초간 받는 피해 -30%(이마띠가 붉게)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    r = result_break(fn, (hit, 'Result'))
    fn.branch((r, 'bGroggyDepleted'))
    fn.h('ApplyPlayerStatTimed', SourceId='N073', StatType='OverallDamageReduction', Operation='Flat', Value=30, Seconds=1)
    fn.v('SetPlayerMarkerTimed', Marker='N073', Seconds=1)
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')])


def make_n077(bp):
    # 액티브: 240px 안 가까운 적 3명에게 돌 조각(각 위력의 35%, 깊이 0), 맞으면 120px 안 다른 적에게 한 번 튕김(35%). 그로기 +30은 C11 대기
    fn, entry = function(bp, 'Bounce', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.35, Attribute='Physical', RelicId='N077', Kind='Extra')
    fn.h('ApplyGroggy', Target=(entry, 'Target'), Amount=30)
    finish(fn)
    fn, entry = function(bp, 'StoneHit', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.35, Attribute='Physical', RelicId='N077', Kind='Summon')
    fn.h('ApplyGroggy', Target=(entry, 'Target'), Amount=30)
    o = fn.h('GetNearestEnemy', exec_=False, From=fn.visual((entry, 'Target')), RangePixels=120, Exclude=(entry, 'Target'))
    fn.branch(fn.is_valid((o, 'ReturnValue')))
    fl = fn.v('LaunchSpriteFlyer', From=fn.visual((entry, 'Target')), FromOffsetY=-8, To=(o, 'ReturnValue'), Sprite='RockRound', Duration=.25, Height=12)
    fn.delegate(fl, 'OnArrive', 'Bounce')
    finish(fn)

    def body(fn):
        near = fn.h('GetNearestEnemies', exec_=False, From=fn.player_loc(), Count=3, RangePixels=240)
        loop, b = loop_over(fn, (near, 'ReturnValue'))
        f = b.v('LaunchSpriteFlyer', From=b.player_loc(), FromOffsetY=-8, To=(loop, 'ArrayElement'), Sprite='RockRound', Duration=.25, Height=10)
        b.delegate(f, 'OnArrive', 'StoneHit')
    active(bp, body)


def make_n085(bp):
    # 깊이 0 적중 3타째마다 사슬로 바닥에 0.5초 묶고 0.05초 뒤 위력의 70%. 그로기 +30은 C11 대기
    member(bp, 'Lock', T_INT, '0')
    fn, entry = function(bp, 'Strike', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.branch(fn.is_valid((entry, 'Target')))
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.7, Attribute='Physical', RelicId='N085', Kind='Extra')
    fn.h('ApplyGroggy', Target=(entry, 'Target'), Amount=30)
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(depth0(fn, hit))
    setv(fn, 'Lock', (fn.pure(KML + 'Add_IntInt', A=get(fn, 'Lock'), B=1), 'ReturnValue'))
    m = fn.pure(KML + 'Percent_IntInt', A=get(fn, 'Lock'), B=3)
    z = fn.pure(KML + 'EqualEqual_IntInt', A=(m, 'ReturnValue'), B=0)
    fn.branch((z, 'ReturnValue'))
    n = fcall(fn.g, CC); fn.run(n)
    wire(hit, 'Target', n, 'Target'); val(n, 'CCType', 'Root'); val(n, 'Duration', .5); val(n, 'bAffectedByTenacity', 'false')
    fn.v('GroundChains', Target=(hit, 'Target'), Seconds=.5)
    after = fn.v('After', Seconds=.05, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'Strike')
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')])


def make_n093(bp):
    # 같은 적 깊이 0 적중 5타째마다 갑옷이 깨져 4초간 받는 피해 +30%(갑옷 조각·파편·고리)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(depth0(fn, hit))
    c = fn.h('AddTargetCounter', Key='N093', Target=(hit, 'Target'), Delta=1)
    five = fn.pure(KML + 'GreaterEqual_IntInt', A=(c, 'ReturnValue'), B=5)
    fn.branch((five, 'ReturnValue'))
    fn.h('ResetTargetCounter', Key='N093', Target=(hit, 'Target'))
    fn.h('MarkTarget', Key='N093.Armor', Target=(hit, 'Target'), Seconds=4)
    fn.h('ApplyEnemyStatTimed', Target=(hit, 'Target'), SourceId='N093', StatType='OverallDamageTakenIncrease', Operation='Flat', Value=30, Seconds=4)
    fn.v('FxShards', Location=fn.visual((hit, 'Target')), OffsetX=0, OffsetY=-6, N=10, Color='#8a8a96', Speed=70, Life=.35, Size=2, Gravity=80)
    fn.v('FxRing', Location=fn.visual((hit, 'Target')), OffsetX=0, OffsetY=-6, R0=4, R1=18, Color='#c8c8d8', Duration=.25, N=10)
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')], marker('N093', 1), marker('N093', 0))


IDS = ['N058', 'N073', 'N077', 'N085', 'N093']
BUILDERS = {'N058': make_n058, 'N073': make_n073, 'N077': make_n077, 'N085': make_n085, 'N093': make_n093}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['OnHit', 'Bounce', 'StoneHit', 'Strike']


def main():
    E.BUILDERS.update(BUILDERS)
    S.GRAPHS[:] = GRAPHS
    for key in IDS:
        req(key in ROWS, '목록에 없음: ' + key)
        row = ROWS[key]
        bp = E.build(row)
        S.check_graphs(bp, key)
        E.swap_definition(row, bp)
        u.log('[relic v6] ' + key + ' ok')
    u.log('[relic v6] 그로기 묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
