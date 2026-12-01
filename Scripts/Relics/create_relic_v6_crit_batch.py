"""유물 재설계 v6 구현 13단계: 치명 축 중 지금 만들 수 있는 BP를 만든다.

대상: N048 깨진 돋보기, N087 갈라진 수정 렌즈, N110 세 번째 시침. 유물 피해(파편·시계 폭발)는 게임 치명 판정을 그대로 탄다(시연 critRoll).
규칙·값은 재설계안 v6과 시연 HTML v16 코드(relics_v7, vfx_v11·v14) 그대로.
대기: N054 깨진 석판·N065 붉은 눈 바늘(대상별 확정 치명 C6), N124 아서의 망토(은신 C4·확정 치명 C6).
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
from create_relic_v6_lifesteal_batch import member, get, setv, stat_ex, stat_ex_off  # noqa: E402

HIT = '플레이어 적중'


def not_from(fn, hit, relic):
    eq = fn.pure(KML + 'EqualEqual_NameName', A=(hit, 'RelicId'), B=relic)
    return (fn.pure(KML + 'Not_PreBool', A=(eq, 'ReturnValue')), 'ReturnValue')


def make_n048(bp):
    # 치명 확률 +15%p. 무기 치명이면 금 간 렌즈가 떠오름. 대가: 치명 피해 -25%
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    both = fn.pure(KML + 'BooleanAND', A=(hit, 'bCritical'), B=(hit, 'bWeapon'))
    fn.branch((both, 'ReturnValue'))
    fn.v('CrackLens', Target=(hit, 'Target'))
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')],
                  chain(lambda a: stat_ex(a, 'N048.Crit', 'CriticalChance', 'Flat', 15), lambda a: stat_ex(a, 'N048.Mul', 'CriticalDamage', 'Multiplicative', .75)),
                  chain(stat_ex_off('N048.Crit'), stat_ex_off('N048.Mul')))


def make_n087(bp):
    # 치명 맞은 적이 금 간 상태(3초). 금 간 적을 깊이 0으로 때리면 깨지며 파편: 그 적과 80px 안 3명에게 위력의 60%(파편도 치명 가능)
    fn, entry = function(bp, 'ShardHit', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.6, Attribute='Physical', RelicId='N087', Kind='Extra')
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(not_from(fn, hit, 'N087'))
    cr = fn.h('IsTargetMarked', exec_=False, Key='N087.Crack', Target=(hit, 'Target'))
    d0 = fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0)
    brk = fn.pure(KML + 'BooleanAND', A=(cr, 'ReturnValue'), B=(d0, 'ReturnValue'))
    br = fn.branch((brk, 'ReturnValue'))
    fn.h('MarkTarget', Key='N087.Crack', Target=(hit, 'Target'), Seconds=0)
    center = fn.visual((hit, 'Target'))
    fn.v('FxShards', Location=center, OffsetX=0, OffsetY=-8, N=12, Color='#d8f0ff', Speed=90, Life=.35, Size=2, Gravity=0)
    near = fn.h('GetNearestEnemies', exec_=False, From=center, Count=4, RangePixels=80)
    loop, body = loop_over(fn, (near, 'ReturnValue'))
    orb = body.v('LaunchOrb', From=center, FromOffsetY=-8, To=(loop, 'ArrayElement'), Color='#d8f0ff', Size=2, Duration=.18, Height=4)
    body.delegate(orb, 'OnArrive', 'ShardHit')
    other = Fn(bp, fn.g, br, 'else'); other._hub = fn.hub()
    other.branch((hit, 'bCritical'))
    other.h('MarkTarget', Key='N087.Crack', Target=(hit, 'Target'), Seconds=3)
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')])


def make_n110(bp):
    # 치명을 맞은 적 발밑에 시계(바늘 1/3씩). 한 바퀴면 2초 뒤 종이 울려 시계가 있는 적이 모두 터짐(위력의 160%, 치명 가능)
    member(bp, 'Pending', T_INT, '0')
    fn, entry = function(bp, 'Ring', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    setv(fn, 'Pending', 0)
    marked = fn.h('ConsumeTargetCounters', Key='N110')
    loop, body = loop_over(fn, (marked, 'ReturnValue'))
    body.v('ClockBurst', Target=(loop, 'ArrayElement'))
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=1.6, Attribute='Physical', RelicId='N110', Kind='Extra')
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    ok = fn.pure(KML + 'BooleanAND', A=(hit, 'bCritical'), B=not_from(fn, hit, 'N110'))
    fn.branch((ok, 'ReturnValue'))
    c = fn.h('AddTargetCounter', Key='N110', Target=(hit, 'Target'), Delta=1)
    over = fn.pure(KML + 'Greater_IntInt', A=(c, 'ReturnValue'), B=3)
    b1 = fn.branch((over, 'ReturnValue'))
    back = fn.h('AddTargetCounter', Key='N110', Target=(hit, 'Target'), Delta=-1)
    cur = fn.h('GetTargetCounter', exec_=False, Key='N110', Target=(hit, 'Target'))
    full = fn.pure(KML + 'GreaterEqual_IntInt', A=(cur, 'ReturnValue'), B=3)
    idle = fn.pure(KML + 'EqualEqual_IntInt', A=get(fn, 'Pending'), B=0)
    both = fn.pure(KML + 'BooleanAND', A=(full, 'ReturnValue'), B=(idle, 'ReturnValue'))
    b2 = fn.branch((both, 'ReturnValue'))
    wire(b1, 'else', b2, 'execute')
    setv(fn, 'Pending', 1)
    fn.v('ClockBell')
    after = fn.v('After', Seconds=2, Location=fn.player_loc())
    fn.delegate(after, 'Then', 'Ring')
    finish(fn)
    subscribe_all(bp, [(HIT, 'OnHit')], marker('N110', 1), marker('N110', 0))


IDS = ['N048', 'N087', 'N110']
BUILDERS = {'N048': make_n048, 'N087': make_n087, 'N110': make_n110}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['OnHit', 'ShardHit', 'Ring']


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
    u.log('[relic v6] 치명 묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
