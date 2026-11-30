"""유물 재설계 v6 구현 6단계: 보호막 축 BP를 만든다.

대상: N010 벽돌 버클, N011 경면 갑판, N012 수호 말뚝 + 장벽 2·3세트(S05), N045 겹가죽 주머니, N052 가죽 완장, N061 손거울 조각,
N067 둥근 수호패, N070 녹슨 가시단추, N078 멈춤의 쇠방울(액티브), N090 예비 방패띠, N112 판결의 종, N128 갤러해드의 흰 방패.
규칙·값은 재설계안 v6과 시연 HTML v16 코드(builds.js 무한 보호막, relics_v7, vfx_v9·v12·v13·v14) 그대로.
시연 보호막 수치는 최대 체력 100 기준이라 게임에서는 최대 체력의 %로 준다. 옛 BP는 그대로 두고 Runtime/BP_Relic_N###_v6을 만든다.
대기: N094(막기 전 피해량 필요)·N100(CC 막힘 알림 필요)·N104·N123(투사체 막기 C5).
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일> [--rebuild=ID,...]
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_v6_element_batch as E  # noqa: E402
from create_relic_v6_element_batch import (Fn, function, finish, break_hit, subscribe_all, end_action, action, fcall, wire, val, tidy,  # noqa: E402
                                           T_ACTOR, T_VECTOR, T_HIT, T_RESULT, T_INT, T_REAL, T_NAME, HUB, VFX, KML, B, G, req)

CC = '/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl'
LOOP = '/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop'
SH_BROKEN = '플레이어 보호막 파괴'
HURT = '플레이어 피격'


def loop_over(fn, array):
    loop = fn.g.add_macro_node(LOOP)
    fn.run(loop, 'Completed', 'Exec')
    wire(array[0], array[1], loop, 'Array')
    body = Fn(fn.bp, fn.g, loop, 'LoopBody')
    body._hub, body._vfx, body._owner = fn.hub(), fn.vfx(), fn.owner()
    return loop, body


def shield_pct(fn):
    return (fn.h('GetPlayerShieldPercent', exec_=False), 'ReturnValue')


def has_shield(fn):
    return (fn.pure(KML + 'Greater_DoubleDouble', A=shield_pct(fn), B=0), 'ReturnValue')


def no_shield(fn):
    return (fn.pure(KML + 'LessEqual_DoubleDouble', A=shield_pct(fn), B=0), 'ReturnValue')


def gain(fn, pct, rid):
    return fn.h('GainShieldPercent', Percent=pct, RelicId=rid)


def ticker(name, every=1.0 / 60):
    def reg(a):
        timer = action(a.g, 'AR|Item|Timer|SetItemTimerbyEvent')
        a.run(timer); val(timer, 'Time', every); val(timer, 'bLooping', 'true')
        a.delegate(timer, 'Event', name)
    return reg


def chain(*regs):
    def f(a):
        for r in regs:
            if r:
                r(a)
    return f


def marker(mid, state):
    return lambda a: a.v('SetPlayerMarker', Marker=mid, State=state)


def stat_off(src):
    return lambda z: z.h('SetPlayerStat', SourceId=src, StatType='OverallDamageTakenIncrease', Value=0, bEnable=False)


def armor_off(src):
    return lambda z: z.h('SetPlayerSuperArmor', SourceId=src, bEnable=False)


# ---------------------------------------------------------------- 장벽 세트(S05)

def s05_set_fns(bp):
    """장벽 2세트(builds.js S05_2): 보호막이 깨질 때 벽돌 파편 8개(위력의 50%).
    장벽 3세트(builds.js S05_3): 깨지면 6초에 한 번, 2초 뒤 벽돌이 모여들고 0.3초 뒤 보호막 15%(말뚝 안 초당 3%는 N012 장판)."""
    fn, entry = function(bp, 'S05_BrickHit', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.5, Attribute='Physical', RelicId='S05', Kind='Plain')
    finish(fn)
    fn, entry = function(bp, 'S05_Break2', [('Amount', T_REAL)])
    fn.branch(fn.set_owner('S05', 2))
    burst = fn.v('SpriteBurst', Location=fn.player_loc(), OffsetY=-6, Count=8, SpeedX=220, SpeedY=160, Life=.35, RadiusPixels=10, Sprite='BrickChunk', SpinRate=10)
    fn.delegate(burst, 'OnHit', 'S05_BrickHit')
    finish(fn)
    fn, entry = function(bp, 'S05_Regen', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    gain(fn, 15, 'S05')
    finish(fn)
    fn, entry = function(bp, 'S05_Return', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.v('BrickReturn')
    after = fn.v('After', Seconds=.3, Location=fn.player_loc())
    fn.delegate(after, 'Then', 'S05_Regen')
    finish(fn)
    fn, entry = function(bp, 'S05_Break3', [('Amount', T_REAL)])
    fn.branch(fn.set_owner('S05', 3))
    cd = fn.h('TryCooldown', Key='S05.Regen', Seconds=6)
    fn.branch((cd, 'ReturnValue'))
    after = fn.v('After', Seconds=2, Location=fn.player_loc())
    fn.delegate(after, 'Then', 'S05_Return')
    finish(fn)


S05_SUBS = [(SH_BROKEN, 'S05_Break2'), (SH_BROKEN, 'S05_Break3')]


def armor_tick(bp, src):
    """보호막이 있는 동안 밀려나지 않음(재설계안 v6 N010·N045)"""
    fn, entry = function(bp, 'ArmorTick', [])
    fn.h('SetPlayerSuperArmor', SourceId=src, bEnable=has_shield(fn))
    finish(fn)


def make_n010(bp):
    # 방 입장 시 보호막 15%(벽돌 고리: 플레이어 표시 N010), 보호막 동안 슈퍼아머
    s05_set_fns(bp)
    armor_tick(bp, 'N010')
    fn, entry = function(bp, 'OnEnter', [])
    gain(fn, 15, 'N010')
    finish(fn)
    subscribe_all(bp, [('방 입장', 'OnEnter')] + S05_SUBS, chain(marker('N010', 1), ticker('ArmorTick')),
                  chain(marker('N010', 0), armor_off('N010')))


def make_n011(bp):
    # 보호막이 받은 피해의 50%를 공격자에게 반사(빛줄기). 대가: 보호막이 없으면 받는 피해 +15%(몸에 붉은 금·'+15%')
    s05_set_fns(bp)
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    absorbed = fn.pure(HUB + 'DidShieldAbsorb', Result=(entry, 'Result'))
    br = fn.branch((absorbed, 'ReturnValue'))
    on = Fn(bp, fn.g, br, 'then'); on._hub, on._vfx, on._owner = fn.hub(), fn.vfx(), fn.owner()
    att = on.h('GetDamageAttacker', exec_=False, Result=(entry, 'Result'))
    on.branch(on.is_valid((att, 'ReturnValue')))
    on.v('FxLine', From=on.player_loc(), To=on.visual((att, 'ReturnValue')), FromOffsetY=-6, ToOffsetY=-6, Color='#e6f0ff', Duration=.2, Step=3, Size=2)
    amt = on.pure(HUB + 'GetDamageAmount', Result=(entry, 'Result'))
    half = on.pure(KML + 'Multiply_DoubleDouble', A=(amt, 'ReturnValue'), B=.5)
    on.h('ApplyRelicFlatDamage', Target=(att, 'ReturnValue'), Amount=(half, 'ReturnValue'), Attribute='Physical', RelicId='N011', Kind='Plain')
    off = Fn(bp, fn.g, br, 'else'); off._hub, off._vfx, off._owner = fn.hub(), fn.vfx(), fn.owner()
    off.v('FloatText', Location=off.player_loc(), OffsetX=12, OffsetY=-20, Sprite='Text_Plus15', Life=.7)
    finish(fn)
    fn, entry = function(bp, 'CostTick', [])
    fn.h('SetPlayerStat', SourceId='N011.Cost', StatType='OverallDamageTakenIncrease', Value=15, bEnable=no_shield(fn))
    finish(fn)
    subscribe_all(bp, [(HURT, 'OnHurt')] + S05_SUBS, chain(marker('N011', 1), ticker('CostTick')),
                  chain(marker('N011', 0), stat_off('N011.Cost')))


def make_n012(bp):
    # 보호막이 깨지면 발밑(+10px)에 수호 말뚝 4초(64px): 안의 적 이동 -30%, 안에서 받는 피해 -30%, 장벽 3세트면 안에서 초당 보호막 3%
    s05_set_fns(bp)
    fn, entry = function(bp, 'StakeTick', [('Location', T_VECTOR)])
    count = fn.h('GetSetCount', exec_=False, SetId='S05')
    three = fn.pure(KML + 'GreaterEqual_IntInt', A=(count, 'ReturnValue'), B=3)
    fn.branch((three, 'ReturnValue'))
    inside = fn.h('IsPlayerInside', exec_=False, Center=(entry, 'Location'), RadiusPixels=64)
    fn.branch((inside, 'ReturnValue'))
    gain(fn, 3, 'S05')
    finish(fn)
    fn, entry = function(bp, 'OnBreak', [('Amount', T_REAL)])
    zone = fn.v('StartZone', Location=fn.offset(fn.player_loc(), 0, 10), Visual='GuardStake', Seconds=4, RadiusPixels=64, TickEvery=1)
    fn.delegate(zone, 'OnTick', 'StakeTick')
    fn.v('SetZoneSlow', ZoneId=(zone, 'ReturnValue'), SlowPercent=30)
    fn.v('Punch', Stop=.06, Shake=.2, Flash=0, FlashColor='#ffffff')
    finish(fn)
    fn, entry = function(bp, 'GuardTick', [])
    inside = fn.v('IsPlayerInsideZone', exec_=False, Visual='GuardStake')
    fn.h('SetPlayerStat', SourceId='N012.Stake', StatType='OverallDamageReduction', Value=30, bEnable=(inside, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [(SH_BROKEN, 'OnBreak')] + S05_SUBS, ticker('GuardTick'), stat_off('N012.Stake'))


def make_n045(bp):
    # 방 입장 시 보호막 10%, 보호막 동안 슈퍼아머
    armor_tick(bp, 'N045')
    fn, entry = function(bp, 'OnEnter', [])
    gain(fn, 10, 'N045')
    finish(fn)
    subscribe_all(bp, [('방 입장', 'OnEnter')], ticker('ArmorTick'), armor_off('N045'))


def make_n052(bp):
    # 보호막이 없을 때 맞으면 0.05초 뒤 완장이 펴지며 보호막 10%(8초에 한 번)
    fn, entry = function(bp, 'Armband', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    gain(fn, 10, 'N052')
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-2, R0=4, R1=18, Color='#c8924a', Duration=.3, N=12, Flat=1.1)
    finish(fn)
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    fn.branch(no_shield(fn))
    cd = fn.h('TryCooldown', Key='N052', Seconds=8)
    fn.branch((cd, 'ReturnValue'))
    after = fn.v('After', Seconds=.05, Location=fn.player_loc())
    fn.delegate(after, 'Then', 'Armband')
    finish(fn)
    subscribe_all(bp, [(HURT, 'OnHurt')])


def make_n061(bp):
    # 보호막이 깨질 때 260px 안 가장 가까운 적에게 반사 광선: 깨진 보호막 양(최소 최대 체력 10%)의 300%
    fn, entry = function(bp, 'OnBreak', [('Amount', T_REAL)])
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=260)
    fn.branch(fn.is_valid((near, 'ReturnValue')))
    fn.v('FxLine', From=fn.player_loc(), To=fn.visual((near, 'ReturnValue')), FromOffsetY=-8, ToOffsetY=-6, Color='#ffffff', Duration=.25, Step=2, Size=2)
    floor = fn.pure(KML + 'Multiply_DoubleDouble', A=(fn.h('GetPlayerMaxHealth', exec_=False), 'ReturnValue'), B=.1)
    big = fn.pure(KML + 'FMax', A=(entry, 'Amount'), B=(floor, 'ReturnValue'))
    dmg = fn.pure(KML + 'Multiply_DoubleDouble', A=(big, 'ReturnValue'), B=3)
    fn.h('ApplyRelicFlatDamage', Target=(near, 'ReturnValue'), Amount=(dmg, 'ReturnValue'), Attribute='Magic', RelicId='N061', Kind='Plain')
    fn.v('FxFlash', Location=fn.visual((near, 'ReturnValue')), OffsetX=0, OffsetY=-6, RX=8, RY=9, Color='#ffffff', Duration=.15)
    finish(fn)
    subscribe_all(bp, [(SH_BROKEN, 'OnBreak')])


def make_n067(bp):
    # 치명 시 보호막 6%(4초에 한 번) + 금빛 고리 + 둥근 수호패(vfx_v14)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch((hit, 'bCritical'))
    cd = fn.h('TryCooldown', Key='N067', Seconds=4)
    fn.branch((cd, 'ReturnValue'))
    gain(fn, 6, 'N067')
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, R0=3, R1=14, Color='#e8b55e', Duration=.3, N=10)
    fn.v('RoundCharm')
    finish(fn)
    subscribe_all(bp, [('플레이어 적중', 'OnHit')])


def make_n070(bp):
    # 맞으면 공격자에게 가시 반격 150%(깊이 0) + 녹슨 가시. 대가: 받는 피해 +5%
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    att = fn.h('GetDamageAttacker', exec_=False, Result=(entry, 'Result'))
    fn.branch(fn.is_valid((att, 'ReturnValue')))
    fn.h('ApplyRelicDamage', Target=(att, 'ReturnValue'), Multiplier=1.5, Attribute='Physical', RelicId='N070', Kind='Summon')
    fn.v('RustSpike', Target=(att, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, [(HURT, 'OnHurt')],
                  lambda a: a.h('SetPlayerStat', SourceId='N070', StatType='OverallDamageTakenIncrease', Value=5, bEnable=True),
                  stat_off('N070'))


def make_n078(bp):
    # 액티브: 60px 안 적 0.7초 속박 + 보호막 15% + 회색 고리
    ev = G.get_graph_editor(B.find_event_graph(bp))
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    within = fn.h('GetEnemiesWithin', exec_=False, Center=fn.player_loc(), RadiusPixels=60)
    loop, body = loop_over(fn, (within, 'ReturnValue'))
    cc = fcall(fn.g, CC)
    body.run(cc)
    wire(loop, 'ArrayElement', cc, 'Target'); val(cc, 'CCType', 'Root'); val(cc, 'Duration', .7); val(cc, 'bAffectedByTenacity', 'false')
    gain(fn, 15, 'N078')
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, R0=6, R1=60, Color='#c8c8d8', Duration=.35, N=20, Flat=.6)
    end = end_action(fn, execute)
    fn.run(end, 'then')
    tidy(ev)


def make_n090(bp):
    # 보호막이 깨지면 다음 구르기가 방패 돌진: 구르는 동안 26px 안 적(적마다 0.5초) 80% + 50px 밀쳐냄 + 보호막 10%. 구르기가 끝나면 풀림
    ev = G.get_graph_editor(B.find_event_graph(bp))
    req(ev.add_member_variable('Arm', T_INT, '0'), '변수 Arm')
    fn, entry = function(bp, 'OnBreak', [('Amount', T_REAL)])
    s = fn.g.add_set_member_variable_node('Arm'); fn.run(s); val(s, 'Arm', 1)
    fn.v('SetPlayerMarker', Marker='N090', State=1)
    finish(fn)
    fn, entry = function(bp, 'OnRollEnd', [])
    s = fn.g.add_set_member_variable_node('Arm'); fn.run(s); val(s, 'Arm', 0)
    fn.v('SetPlayerMarker', Marker='N090', State=0)
    finish(fn)
    fn, entry = function(bp, 'BashTick', [])
    arm = fn.g.add_get_member_variable_node('Arm')
    armed = fn.pure(KML + 'Greater_IntInt', A=(arm, 'Arm'), B=0)
    rolling = fn.h('IsPlayerRolling', exec_=False)
    both = fn.pure(KML + 'BooleanAND', A=(armed, 'ReturnValue'), B=(rolling, 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    within = fn.h('GetEnemiesWithin', exec_=False, Center=fn.player_loc(), RadiusPixels=26)
    loop, body = loop_over(fn, (within, 'ReturnValue'))
    cd = body.h('TryTargetCooldown', Key='N090.Bash', Target=(loop, 'ArrayElement'), Seconds=.5)
    body.branch((cd, 'ReturnValue'))
    body.v('FxShards', Location=body.visual((loop, 'ArrayElement')), OffsetX=0, OffsetY=-6, N=6, Color='#e8e2cf', Speed=60, Life=.25, Size=2, Gravity=0)
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=.8, Attribute='Physical', RelicId='N090', Kind='Plain')
    body.h('KnockEnemy', Target=(loop, 'ArrayElement'), From=body.player_loc(), DistancePixels=50)
    gain(body, 10, 'N090')
    body.v('Punch', Stop=.04, Shake=.12, Flash=0, FlashColor='#ffffff')
    finish(fn)
    subscribe_all(bp, [(SH_BROKEN, 'OnBreak'), ('구르기 끝', 'OnRollEnd')], ticker('BashTick'), marker('N090', 0))


def make_n112(bp):
    # 보호막이 깨지면 가장 가까운 적에게 종 낙하(0.4초): 40px 안 230% + 기절 1초, 맞은 적 수 × 보호막 5%
    fn, entry = function(bp, 'BellImpact', [('Location', T_VECTOR)])
    within = fn.h('GetEnemiesWithin', exec_=False, Center=(entry, 'Location'), RadiusPixels=40)
    hit = fn.h('ApplyRelicDamageList', Targets=(within, 'ReturnValue'), Multiplier=2.3, Attribute='Physical', RelicId='N112', Kind='Plain', StunSeconds=1)
    n = fn.pure('/Script/Engine.KismetArrayLibrary.Array_Length', TargetArray=(hit, 'ReturnValue'))
    pct = fn.pure(KML + 'Multiply_IntInt', A=(n, 'ReturnValue'), B=5)
    gain(fn, (pct, 'ReturnValue'), 'N112')
    finish(fn)
    fn, entry = function(bp, 'OnBreak', [('Amount', T_REAL)])
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=100000)
    fn.branch(fn.is_valid((near, 'ReturnValue')))
    bell = fn.v('BellDrop', Target=(near, 'ReturnValue'))
    fn.delegate(bell, 'OnImpact', 'BellImpact')
    finish(fn)
    subscribe_all(bp, [(SH_BROKEN, 'OnBreak')])


BEAM_DIRS = [(0, 1), (0, -1), (-1, 0), (1, 0)]  # 시연 [1,0] [-1,0] [0,1] [0,-1] → 월드(X = 화면 위)


def make_n128(bp):
    # 보호막이 깨지면(4초에 한 번) 붉은 십자, 0.4초 뒤 4방향 성광(화면 끝까지, 폭 14px): 200% + 기절 1초,
    # 맞은 적마다 빛 구슬이 플레이어로, 0.35초 뒤 맞은 수 × 보호막 4%
    ev = G.get_graph_editor(B.find_event_graph(bp))
    req(ev.add_member_variable('BeamHits', T_INT, '0'), '변수 BeamHits')
    fn, entry = function(bp, 'BeamGain', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    hits = fn.g.add_get_member_variable_node('BeamHits')
    pct = fn.pure(KML + 'Multiply_IntInt', A=(hits, 'BeamHits'), B=4)
    gain(fn, (pct, 'ReturnValue'), 'N128')
    finish(fn)
    fn, entry = function(bp, 'Beams', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    s0 = fn.g.add_set_member_variable_node('BeamHits'); fn.run(s0); val(s0, 'BeamHits', 0)
    origin = fn.offset((entry, 'Location'), 0, 2)
    for dx, dy in BEAM_DIRS:
        dirv = fn.pure(KML + 'MakeVector', X=dx, Y=dy, Z=0)
        line = fn.h('GetEnemiesOnLine', exec_=False, Origin=origin, Direction=(dirv, 'ReturnValue'), LengthPixels=900, WidthPixels=14)
        hit = fn.h('ApplyRelicDamageList', Targets=(line, 'ReturnValue'), Multiplier=2, Attribute='Magic', RelicId='N128', Kind='Plain', StunSeconds=1)
        cur = fn.g.add_get_member_variable_node('BeamHits')
        n = fn.pure('/Script/Engine.KismetArrayLibrary.Array_Length', TargetArray=(hit, 'ReturnValue'))
        add = fn.pure(KML + 'Add_IntInt', A=(cur, 'BeamHits'), B=(n, 'ReturnValue'))
        st = fn.g.add_set_member_variable_node('BeamHits'); fn.run(st); wire(add, 'ReturnValue', st, 'BeamHits')
        loop, body = loop_over(fn, (hit, 'ReturnValue'))
        body.v('LaunchOrb', From=body.visual((loop, 'ArrayElement')), FromOffsetY=-6, To=body.owner(), Color='#e6f0ff', Size=2, Duration=.35, Height=10)
    tot = fn.g.add_get_member_variable_node('BeamHits')
    some = fn.pure(KML + 'Greater_IntInt', A=(tot, 'BeamHits'), B=0)
    fn.branch((some, 'ReturnValue'))
    after = fn.v('After', Seconds=.35, Location=(entry, 'Location'))
    fn.delegate(after, 'Then', 'BeamGain')
    finish(fn)
    fn, entry = function(bp, 'OnBreak', [('Amount', T_REAL)])
    cd = fn.h('TryCooldown', Key='N128.Cross', Seconds=4)
    fn.branch((cd, 'ReturnValue'))
    fn.v('HolyBeams', Location=fn.player_loc())
    after = fn.v('After', Seconds=.4, Location=fn.offset(fn.player_loc(), 0, 8))
    fn.delegate(after, 'Then', 'Beams')
    finish(fn)
    subscribe_all(bp, [(SH_BROKEN, 'OnBreak')])


IDS = ['N010', 'N011', 'N012', 'N045', 'N052', 'N061', 'N067', 'N070', 'N078', 'N090', 'N112', 'N128']
BUILDERS = {'N010': make_n010, 'N011': make_n011, 'N012': make_n012, 'N045': make_n045, 'N052': make_n052, 'N061': make_n061,
            'N067': make_n067, 'N070': make_n070, 'N078': make_n078, 'N090': make_n090, 'N112': make_n112, 'N128': make_n128}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['S05_BrickHit', 'S05_Break2', 'S05_Break3', 'S05_Return', 'S05_Regen', 'ArmorTick', 'OnEnter', 'CostTick', 'StakeTick', 'OnBreak', 'GuardTick',
          'Armband', 'OnRollEnd', 'BashTick', 'BellImpact', 'BeamGain', 'Beams']


def check_graphs(bp, key):
    for gname in GRAPHS:
        try:
            g = G.get_graph_editor_by_name(bp, gname)
        except Exception:
            g = None
        if g:
            req(not g.list_nodes_with_errors(), '그래프 오류: ' + key + ' ' + gname)


def main():
    E.BUILDERS.update(BUILDERS)
    for key in IDS:
        req(key in ROWS, '목록에 없음: ' + key)
        row = ROWS[key]
        bp = E.build(row)
        check_graphs(bp, key)
        E.swap_definition(row, bp)
        u.log('[relic v6] ' + key + ' ok')
    u.log('[relic v6] 보호막 묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
