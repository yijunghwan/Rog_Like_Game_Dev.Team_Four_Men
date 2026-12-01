"""유물 재설계 v6 구현 9단계: 소환 축 BP를 만든다.

대상: N028 묘지의 밀랍 열쇠, N029 빈 족쇄, N030 작은 납골함, N031 은빛 수의, N032 혼불 랜턴 + 혼불 2·3·5세트(S10),
N059 길 잃은 추, N088 여섯 면의 램프. 혼불 움직임·그림은 허브·연출 실행기 기반(4단계 전부터 있음).
규칙·값은 재설계안 v6과 시연 HTML v16 코드(builds.js 소환, relics_v7 B_WISP, vfx_v12·v13) 그대로. 혼불 수명 20초는 재설계안 v6 N028 값.
대기: N129 이상한 띠의 검(내 공격마다 함께 벰 — 공격 시작 알림 C1).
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
from create_relic_v6_lifesteal_batch import stat_ex, stat_ex_off  # noqa: E402

KILL = '플레이어 처치'
HURT = '플레이어 피격'
LIFE = 20  # 재설계안 v6 N028: 혼불 20초
ARRAY_LEN = '/Script/Engine.KismetArrayLibrary.Array_Length'


def set_count_ge(fn, n):
    c = fn.h('GetSetCount', exec_=False, SetId='S10')
    return (fn.pure(KML + 'GreaterEqual_IntInt', A=(c, 'ReturnValue'), B=n), 'ReturnValue')


def add_wisp(fn, loc):
    cap = fn.h('GetWispCap', exec_=False)
    return fn.h('AddWisp', Location=loc, Cap=(cap, 'ReturnValue'), LifeSeconds=LIFE)


def s10_set_fns(bp):
    """혼불 2세트(builds.js S10_2.enter): 방에 들어올 때 혼불 2개. 분열·관통·큰 혼불은 혼불을 날리는 납골함(N030)이 처리"""
    fn, entry = function(bp, 'S10_Enter', [])
    fn.branch(fn.set_owner('S10', 2))
    add_wisp(fn, fn.player_loc())
    add_wisp(fn, fn.player_loc())
    finish(fn)


S10_SUBS = [('방 입장', 'S10_Enter')]


def make_n028(bp):
    # 처치한 적에서 혼불이 나와 따라다님(최대 3, 랜턴 6, 20초)
    s10_set_fns(bp)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    add_wisp(fn, fn.visual((hit, 'Target')))
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill')] + S10_SUBS)


def make_n029(bp):
    # 맞을 때 혼불 하나가 터지며 피해 50% 막음(혼불이 있는 동안 받는 피해 -50%, 맞으면 하나 씀)
    s10_set_fns(bp)
    fn, entry = function(bp, 'GuardTick', [])
    n = fn.h('GetWispCount', exec_=False)
    has = fn.pure(KML + 'Greater_IntInt', A=(n, 'ReturnValue'), B=0)
    fn.h('SetPlayerStat', SourceId='N029', StatType='OverallDamageReduction', Value=50, bEnable=(has, 'ReturnValue'))
    finish(fn)
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    c = fn.h('ConsumeWisp')
    fn.branch((c, 'ReturnValue'))
    fn.v('FxRing', Location=(c, 'Location'), OffsetX=0, OffsetY=0, R0=4, R1=16, Color='#cdb8ff', Duration=.3, N=10, Flat=1)
    finish(fn)
    subscribe_all(bp, [(HURT, 'OnHurt')] + S10_SUBS, ticker('GuardTick'),
                  lambda z: z.h('SetPlayerStat', SourceId='N029', StatType='OverallDamageReduction', Value=0, bEnable=False))


def make_n030(bp):
    # 4초마다 공전 중인 혼불들이 가까운 적부터 날아가 위력의 60%(혼불 적중 = 내 적중, 깊이 0).
    # 혼불 2세트: 날아갈 때마다 분열 / 3세트: 관통 / 5세트: 5개 이상이면 크고 맞힐 때 폭발
    s10_set_fns(bp)
    fn, entry = function(bp, 'LaunchTick', [])
    on = fn.h('IsTimerKeyActive', exec_=False, Key='N030.Next')
    no = fn.pure(KML + 'Not_PreBool', A=(on, 'ReturnValue'))
    fn.branch((no, 'ReturnValue'))
    fn.h('StartTimerKey', Key='N030.Next', Seconds=4)
    launched = fn.h('LaunchOrbitingWisps', bPierce=set_count_ge(fn, 3))
    loop, body = loop_over(fn, (launched, 'ReturnValue'))
    body.branch(set_count_ge(body, 2))
    add_wisp(body, (loop, 'ArrayElement'))
    n = fn.pure(ARRAY_LEN, TargetArray=(launched, 'ReturnValue'))
    some = fn.pure(KML + 'Greater_IntInt', A=(n, 'ReturnValue'), B=0)
    fn.branch((some, 'ReturnValue'))
    fn.v('Punch', Stop=.03, Shake=0, Flash=0, FlashColor='#ffffff')
    finish(fn)
    fn, entry = function(bp, 'OnArrive', [('WispId', T_INT), ('Target', T_ACTOR), ('Location', T_VECTOR)])
    v = fn.is_valid((entry, 'Target'))
    br = fn.branch(v)
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.6, Attribute='Magic', RelicId='N030', Kind='Summon')
    rest = Fn(bp, fn.g, fn.prev[0], fn.prev[1]); rest._hub, rest._vfx, rest._owner = fn.hub(), fn.vfx(), fn.owner()
    fx = rest.v('FxFlash', Location=(entry, 'Location'), OffsetX=0, OffsetY=2, RX=8, RY=9, Color='#e0d0ff', Duration=.2)
    wire(br, 'else', fx, 'execute')
    rest.v('FxRing', Location=(entry, 'Location'), OffsetX=0, OffsetY=2, R0=4, R1=16, Color='#cdb8ff', Duration=.25, N=8, Flat=1)
    cnt = rest.h('GetWispCount', exec_=False)
    five = rest.pure(KML + 'GreaterEqual_IntInt', A=(cnt, 'ReturnValue'), B=5)
    both = rest.pure(KML + 'BooleanAND', A=set_count_ge(rest, 5), B=(five, 'ReturnValue'))
    rest.branch((both, 'ReturnValue'))
    rest.h('WispBigBurst', Location=(entry, 'Location'))
    finish(fn)
    fn, entry = function(bp, 'OnPass', [('WispId', T_INT), ('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.6, Attribute='Magic', RelicId='N030', Kind='Summon')
    finish(fn)
    subscribe_all(bp, [('혼불 도착', 'OnArrive'), ('혼불 관통', 'OnPass')] + S10_SUBS,
                  chain(lambda a: a.h('StartTimerKey', Key='N030.Next', Seconds=4), ticker('LaunchTick')))


def make_n031(bp):
    # 혼불 1개당 회피 +4%p
    s10_set_fns(bp)
    fn, entry = function(bp, 'EvadeTick', [])
    n = fn.h('GetWispCount', exec_=False)
    pct = fn.pure(KML + 'Multiply_IntInt', A=(n, 'ReturnValue'), B=4)
    has = fn.pure(KML + 'Greater_IntInt', A=(n, 'ReturnValue'), B=0)
    stat_ex(fn, 'N031', 'Evasion', 'Flat', (pct, 'ReturnValue'), (has, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, S10_SUBS, ticker('EvadeTick'), stat_ex_off('N031'))


def make_n032(bp):
    # 혼불 최대 +3. 3개 이상이면 랜턴 빛(70px) 안 적 이동 -20%(연출 실행기가 처리)
    s10_set_fns(bp)
    subscribe_all(bp, S10_SUBS, chain(lambda a: a.h('SetWispCapBonus', Bonus=3), marker('N032', 1)),
                  chain(lambda z: z.h('SetWispCapBonus', Bonus=0), marker('N032', 0)))


def make_n059(bp):
    # 추가 따라다니며 6초마다(300px 안에 적이 있을 때) 돌탄(위력의 45%)이 3번 튕김
    fn, entry = function(bp, 'StoneTick', [])
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=300)
    fn.branch(fn.is_valid((near, 'ReturnValue')))
    cd = fn.h('TryCooldown', Key='N059', Seconds=6)
    fn.branch((cd, 'ReturnValue'))
    fn.v('StoneChain', Bounces=3)
    finish(fn)
    subscribe_all(bp, [], chain(marker('N059', 1), ticker('StoneTick')), marker('N059', 0))


def make_n088(bp):
    # 60px 안 적이 3명 이상이면(5초마다) 램프가 내려앉아 3초간 돌며 6방향 빛줄기(0.5초마다 각 위력의 60%, 깊이 0)
    fn, entry = function(bp, 'LampHit', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.6, Attribute='Magic', RelicId='N088', Kind='Summon')
    finish(fn)
    fn, entry = function(bp, 'LampTick', [])
    within = fn.h('GetEnemiesWithin', exec_=False, Center=fn.player_loc(), RadiusPixels=60)
    n = fn.pure(ARRAY_LEN, TargetArray=(within, 'ReturnValue'))
    three = fn.pure(KML + 'GreaterEqual_IntInt', A=(n, 'ReturnValue'), B=3)
    fn.branch((three, 'ReturnValue'))
    cd = fn.h('TryCooldown', Key='N088', Seconds=5)
    fn.branch((cd, 'ReturnValue'))
    lamp = fn.v('HexLamp', Location=fn.player_loc())
    fn.delegate(lamp, 'OnHit', 'LampHit')
    finish(fn)
    subscribe_all(bp, [], ticker('LampTick'))


IDS = ['N028', 'N029', 'N030', 'N031', 'N032', 'N059', 'N088']
BUILDERS = {'N028': make_n028, 'N029': make_n029, 'N030': make_n030, 'N031': make_n031, 'N032': make_n032, 'N059': make_n059, 'N088': make_n088}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['S10_Enter', 'OnKill', 'GuardTick', 'OnHurt', 'LaunchTick', 'OnArrive', 'OnPass', 'EvadeTick', 'StoneTick', 'LampHit', 'LampTick']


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
    u.log('[relic v6] 소환 묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
