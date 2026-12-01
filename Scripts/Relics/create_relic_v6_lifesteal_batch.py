"""유물 재설계 v6 구현 7단계: 흡혈 축 BP를 만든다.

대상: N038 붉은 매듭끈, N039 응급 브로치, N041 핏줄 호박석 + 혈맹 2·3세트(S12), N056 가시바늘 통, N062 갈대 목걸이, N063 말라붙은 씨앗,
N080 접은 구급붕대(액티브), N089 온기의 심장석, N095 붉은 유리 플라곤, N109 은빛 치유 차임(액티브), N114 검은 생명 씨앗, N118 생명의 파동석,
N120 심판의 저울(액티브). 규칙·값은 재설계안 v6과 시연 HTML v16 코드(builds.js 흡혈 저체력, relics_v7, buff_v8 혈맹, vfx_v11~v14) 그대로.
시연 체력 수치는 최대 체력 100 기준이라 게임에서는 최대 체력 %로 바꾼다.
대기: N040·N042·N131·혈맹 핏빛 칼날 발사(공격 시작 알림 C1), N040·N131 체력 소모·N125 지연 피해(체력 직접 감소 C9),
HUD 아이콘 숫자(N041 저장고·N089 온기·N095 피 칸)와 N095 처치 구슬 → HUD 아이콘(C7).
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일> [--rebuild=ID,...]
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_v6_element_batch as E  # noqa: E402
import create_relic_v6_shield_batch as S  # noqa: E402
from create_relic_v6_element_batch import (Fn, function, finish, break_hit, subscribe_all, end_action, action, fcall, wire, val, tidy,  # noqa: E402
                                           T_ACTOR, T_VECTOR, T_HIT, T_RESULT, T_INT, T_REAL, T_NAME, HUB, VFX, KML, B, G, req)
from create_relic_v6_shield_batch import loop_over, ticker, chain, marker, gain  # noqa: E402

CC = '/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl'
HURT = '플레이어 피격'
KILL = '플레이어 처치'
HIT = '플레이어 적중'


def hp(fn):
    return (fn.h('GetPlayerHealthFraction', exec_=False), 'ReturnValue')


def hp_le(fn, x):
    return (fn.pure(KML + 'LessEqual_DoubleDouble', A=hp(fn), B=x), 'ReturnValue')


def hp_lt(fn, x):
    return (fn.pure(KML + 'Less_DoubleDouble', A=hp(fn), B=x), 'ReturnValue')


def max_hp(fn):
    return (fn.h('GetPlayerMaxHealth', exec_=False), 'ReturnValue')


def result_break(fn, pin):
    b = action(fn.g, 'Utilities|Struct|BreakARCombatDamageResult')
    wire(pin[0], pin[1], b, 'ARCombatDamageResult')
    return b


def hit_amount(fn, hit):
    return (fn.pure(HUB + 'GetDamageAmount', Result=(hit, 'Result')), 'ReturnValue')


def mul(fn, a, b):
    return (fn.pure(KML + 'Multiply_DoubleDouble', A=a, B=b), 'ReturnValue')


def member(bp, name, t=None, d='0'):
    ev = G.get_graph_editor(B.find_event_graph(bp))
    req(ev.add_member_variable(name, t or T_REAL, d), '변수 ' + name)


def get(fn, name):
    return (fn.g.add_get_member_variable_node(name), name)


def setv(fn, name, value):
    n = fn.g.add_set_member_variable_node(name)
    fn.run(n)
    if isinstance(value, tuple):
        wire(value[0], value[1], n, name)
    else:
        val(n, name, value)
    return n


def stat_ex(fn, src, stat, op, value, enable=True):
    return fn.h('SetPlayerStatEx', SourceId=src, StatType=stat, Operation=op, Value=value, bEnable=enable)


def stat_ex_off(src):
    return lambda z: z.h('SetPlayerStatEx', SourceId=src, StatType='MaxHealth', Operation='Flat', Value=0, bEnable=False)


def active(bp, body):
    ev = G.get_graph_editor(B.find_event_graph(bp))
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    body(fn)
    end = end_action(fn, execute)
    fn.run(end, 'then')
    tidy(ev)
    return fn, end


# ---------------------------------------------------------------- 혈맹 세트(S12)

def s12_set_fns(bp):
    """혈맹 2세트(builds.js S12_2 + buff_v8): 적중 흡혈 4%(체력 50% 이하 8%), 받는 피해 +15%, 체력 50% 이하면 화면 가장자리 붉은 맥동,
    흡혈은 체력 50%를 넘지 않고 넘친 피는 핏빛 칼날(허브·연출 실행기가 자동). 혈맹 3세트(builds.js S12_3): 직접 적중 때 쓴 피 ×3 고정 피해(0.1초 뒤)."""
    member(bp, 'SpentDmg')
    fn, entry = function(bp, 'S12_Count', [('SetId', T_NAME), ('Count', T_INT)])
    count = fn.h('GetSetCount', exec_=False, SetId='S12')
    two = fn.pure(KML + 'GreaterEqual_IntInt', A=(count, 'ReturnValue'), B=2)
    fn.h('SetPlayerStat', SourceId='S12.Cost', StatType='OverallDamageTakenIncrease', Value=15, bEnable=(two, 'ReturnValue'))
    finish(fn)
    fn, entry = function(bp, 'S12_Hit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(fn.set_owner('S12', 2))
    rate = fn.pure(KML + 'SelectFloat', A=.08, B=.04, bPickA=hp_le(fn, .5))
    fn.h('Lifesteal', Target=(hit, 'Target'), Amount=mul(fn, hit_amount(fn, hit), (rate, 'ReturnValue')), RelicId='S12')
    finish(fn)
    fn, entry = function(bp, 'S12_Blood', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.branch(fn.is_valid((entry, 'Target')))
    fn.h('ApplyRelicFlatDamage', Target=(entry, 'Target'), Amount=get(fn, 'SpentDmg'), Attribute='Physical', RelicId='S12', Kind='Plain')
    fn.v('FxRing', Location=fn.visual((entry, 'Target')), OffsetX=0, OffsetY=-6, R0=3, R1=12, Color='#ff5a4a', Duration=.2, N=8)
    finish(fn)
    fn, entry = function(bp, 'S12_Direct', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(fn.set_owner('S12', 3))
    fn.branch((hit, 'bWeapon'))
    spent = fn.h('ConsumeBloodSpent')
    some = fn.pure(KML + 'Greater_DoubleDouble', A=(spent, 'ReturnValue'), B=0)
    fn.branch((some, 'ReturnValue'))
    setv(fn, 'SpentDmg', mul(fn, (spent, 'ReturnValue'), 3))
    after = fn.v('After', Seconds=.1, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'S12_Blood')
    finish(fn)


S12_SUBS = [(HIT, 'S12_Hit'), (HIT, 'S12_Direct'), ('세트 개수 바뀜', 'S12_Count')]
S12_OFF = lambda z: z.h('SetPlayerStat', SourceId='S12.Cost', StatType='OverallDamageTakenIncrease', Value=0, bEnable=False)  # noqa: E731


def make_n038(bp):
    # 잃은 체력 10%당 피해 +5%(붉은 끈). 대가: 최대 체력 -15%
    s12_set_fns(bp)
    fn, entry = function(bp, 'KnotTick', [])
    lost = fn.pure(KML + 'Subtract_DoubleDouble', B=hp(fn), A=1)
    tens = fn.pure(KML + 'FFloor', A=mul(fn, (lost, 'ReturnValue'), 10))
    amp = fn.pure(KML + 'Multiply_IntInt', A=(tens, 'ReturnValue'), B=5)
    on = fn.pure(KML + 'Greater_IntInt', A=(amp, 'ReturnValue'), B=0)
    stat_ex(fn, 'N038.Dmg', 'OverallDamageAmplification', 'Flat', (amp, 'ReturnValue'), (on, 'ReturnValue'))
    finish(fn)
    subscribe_all(bp, S12_SUBS,
                  chain(lambda a: stat_ex(a, 'N038.MaxHp', 'MaxHealth', 'Multiplicative', .85), marker('N038', 1), ticker('KnotTick')),
                  chain(stat_ex_off('N038.MaxHp'), stat_ex_off('N038.Dmg'), marker('N038', 0), S12_OFF))


def make_n039(bp):
    # 방마다 1번, 체력 30% 아래로 떨어지면 2초 무적 + 이동 +30%(금빛 칼 고리)
    s12_set_fns(bp)
    member(bp, 'Brooch', T_INT, '1')
    fn, entry = function(bp, 'OnEnter', [])
    setv(fn, 'Brooch', 1)
    finish(fn)
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    ready = fn.pure(KML + 'Greater_IntInt', A=get(fn, 'Brooch'), B=0)
    both = fn.pure(KML + 'BooleanAND', A=(ready, 'ReturnValue'), B=hp_lt(fn, .3))
    fn.branch((both, 'ReturnValue'))
    setv(fn, 'Brooch', 0)
    fn.h('SetPlayerInvulnerable', SourceId='N039.Inv', Seconds=2)
    fn.h('ApplyPlayerStatTimed', SourceId='N039.Speed', StatType='MoveSpeed', Operation='AdditivePercent', Value=30, Seconds=2)
    fn.v('SetPlayerMarkerTimed', Marker='N039', Seconds=2)
    fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, R0=6, R1=26, Color='#f2c04a', Duration=.4, N=16)
    fn.v('Punch', Stop=.05, Shake=.1, Flash=.1, FlashColor='#f2c04a')
    finish(fn)
    subscribe_all(bp, [('방 입장', 'OnEnter'), (HURT, 'OnHurt')] + S12_SUBS, None, S12_OFF)


def make_n041(bp):
    # 잃은 체력이 저장고에 쌓이고(HUD 숫자 C7 대기), 처치하면 저장고의 15%가 시체에서 피 구슬로 날아와 회복
    s12_set_fns(bp)
    member(bp, 'Pool')
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    r = result_break(fn, (entry, 'Result'))
    add = fn.pure(KML + 'Add_DoubleDouble', A=get(fn, 'Pool'), B=(r, 'HealthDamage'))
    setv(fn, 'Pool', (add, 'ReturnValue'))
    fn.v('SetHudCounter', Count=(fn.pure(KML + 'Round', A=get(fn, 'Pool')), 'ReturnValue'), bOn=(fn.pure(KML + 'Greater_DoubleDouble', A=get(fn, 'Pool'), B=0), 'ReturnValue'))
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    has = fn.pure(KML + 'Greater_DoubleDouble', A=get(fn, 'Pool'), B=0)
    fn.branch((has, 'ReturnValue'))
    req(fn.g.add_local_variable('A', T_REAL, '0'), '지역 변수 A')
    sa = fn.g.add_set_local_variable_node('A'); fn.run(sa); wire(*mul(fn, get(fn, 'Pool'), .15), sa, 'A')
    a = (fn.g.add_get_local_variable_node('A'), 'A')
    left = fn.pure(KML + 'Subtract_DoubleDouble', A=get(fn, 'Pool'), B=a)
    setv(fn, 'Pool', (left, 'ReturnValue'))
    fn.v('SetHudCounter', Count=(fn.pure(KML + 'Round', A=get(fn, 'Pool')), 'ReturnValue'), bOn=(fn.pure(KML + 'Greater_DoubleDouble', A=get(fn, 'Pool'), B=0), 'ReturnValue'))
    fn.h('HealOrb', From=fn.visual((hit, 'Target')), FromOffsetY=-8, Amount=a, Color='#e0302a', Size=3, Duration=.5, Height=22, RelicId='N041')
    finish(fn)
    subscribe_all(bp, [(HURT, 'OnHurt'), (KILL, 'OnKill')] + S12_SUBS, lambda a: a.v('SetHudCounter', Count=0, bOn=False), chain(S12_OFF, lambda z: z.v('RemoveHudCounter')))


def make_n056(bp):
    # 치명 시 출혈 4초(핏방울). 출혈 적을 때리면 피해의 3% 흡혈, 출혈 적은 매초 위력의 15%. 치명 +20%. 대가: 받는 피해 +5%
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch((hit, 'bCritical'))
    fn.h('MarkTarget', Key='N056.Bleed', Target=(hit, 'Target'), Seconds=4)
    finish(fn)
    fn, entry = function(bp, 'OnHitSteal', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    m = fn.h('IsTargetMarked', exec_=False, Key='N056.Bleed', Target=(hit, 'Target'))
    pos = fn.pure(KML + 'Greater_DoubleDouble', A=hit_amount(fn, hit), B=0)
    both = fn.pure(KML + 'BooleanAND', A=(m, 'ReturnValue'), B=(pos, 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    fn.h('Lifesteal', Target=(hit, 'Target'), Amount=mul(fn, hit_amount(fn, hit), .03), RelicId='N056')
    finish(fn)
    fn, entry = function(bp, 'BleedTick', [])
    cd = fn.h('TryCooldown', Key='N056.Tick', Seconds=1)
    fn.branch((cd, 'ReturnValue'))
    marked = fn.h('GetMarkedTargets', exec_=False, Key='N056.Bleed')
    loop, body = loop_over(fn, (marked, 'ReturnValue'))
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=.15, Attribute='Physical', RelicId='N056', Kind='Tick')
    finish(fn)
    # 표식(OnHit) 뒤에 흡혈 확인(OnHitSteal)이 오도록 같은 이벤트에 차례로 구독
    subscribe_all(bp, [(HIT, 'OnHit'), (HIT, 'OnHitSteal')],
                  chain(lambda a: a.h('SetPlayerStat', SourceId='N056.Cost', StatType='OverallDamageTakenIncrease', Value=5, bEnable=True),
                        lambda a: stat_ex(a, 'N056.Crit', 'CriticalChance', 'Flat', 20), marker('N056', 1), ticker('BleedTick')),
                  chain(lambda z: z.h('SetPlayerStat', SourceId='N056.Cost', StatType='OverallDamageTakenIncrease', Value=0, bEnable=False),
                        stat_ex_off('N056.Crit'), marker('N056', 0)))


def make_n062(bp):
    # 체력 50% 이하면 이동·공격 속도 +15%(갈대가 흔들림)
    fn, entry = function(bp, 'ReedTick', [])
    low = hp_le(fn, .5)
    stat_ex(fn, 'N062.Move', 'MoveSpeed', 'AdditivePercent', 15, low)
    stat_ex(fn, 'N062.Atk', 'AttackSpeed', 'AdditivePercent', 15, low)
    finish(fn)
    subscribe_all(bp, [], chain(marker('N062', 1), ticker('ReedTick')), chain(stat_ex_off('N062.Move'), stat_ex_off('N062.Atk'), marker('N062', 0)))


def make_n063(bp):
    # 체력 50% 이하에서 처치하면 씨앗이 터지고(초록 파편) 체력 3% 구슬이 HUD 체력 바로
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(hp_le(fn, .5))
    center = fn.visual((hit, 'Target'))
    fn.v('FxShards', Location=center, OffsetX=0, OffsetY=-4, N=8, Color='#7ac04a', Speed=50, Life=.3, Size=2, Gravity=0)
    fn.h('GainFromHud', From=center, FromOffsetY=-6, Bar='Health', Amount=mul(fn, max_hp(fn), .03), Color='#8ee08a', RelicId='N063')
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill')])


def make_n080(bp):
    # 액티브: 체력 10% 회복 + 4초간 적중 흡혈 4%. 대가: 그동안 받는 피해 +20%
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    on = fn.h('IsTimerKeyActive', exec_=False, Key='N080.Band')
    pos = fn.pure(KML + 'Greater_DoubleDouble', A=hit_amount(fn, hit), B=0)
    both = fn.pure(KML + 'BooleanAND', A=(on, 'ReturnValue'), B=(pos, 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    fn.h('Lifesteal', Target=(hit, 'Target'), Amount=mul(fn, hit_amount(fn, hit), .04), RelicId='N080')
    finish(fn)

    def body(fn):
        fn.h('HealPlayerPercent', Percent=10, RelicId='N080')
        fn.h('StartTimerKey', Key='N080.Band', Seconds=4)
        fn.h('ApplyPlayerStatTimed', SourceId='N080.Cost', StatType='OverallDamageTakenIncrease', Operation='Flat', Value=20, Seconds=4)
    active(bp, body)
    subscribe_all(bp, [(HIT, 'OnHit')])


def make_n089(bp):
    # 받은 피해의 25%가 온기로 쌓이고(가슴 불씨, HUD 숫자 C7 대기), 처치하면 온기만큼 체력 구슬이 HUD로 + 불꽃 혀
    member(bp, 'Warm')

    def show(fn):
        pct = fn.pure(KML + 'Divide_DoubleDouble', A=mul(fn, get(fn, 'Warm'), 100), B=max_hp(fn))
        fn.v('SetPlayerMarkerValue', Marker='N089', Value=(pct, 'ReturnValue'))
        n = fn.pure(KML + 'Round', A=get(fn, 'Warm'))
        fn.v('SetHudCounter', Count=(n, 'ReturnValue'), bOn=(fn.pure(KML + 'Greater_DoubleDouble', A=get(fn, 'Warm'), B=0), 'ReturnValue'))
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    amt = fn.pure(HUB + 'GetDamageAmount', Result=(entry, 'Result'))
    add = fn.pure(KML + 'Add_DoubleDouble', A=get(fn, 'Warm'), B=mul(fn, (amt, 'ReturnValue'), .25))
    setv(fn, 'Warm', (add, 'ReturnValue'))
    show(fn)
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    big = fn.pure(KML + 'Greater_DoubleDouble', A=get(fn, 'Warm'), B=mul(fn, max_hp(fn), .005))
    fn.branch((big, 'ReturnValue'))
    req(fn.g.add_local_variable('A', T_REAL, '0'), '지역 변수 A')
    sa = fn.g.add_set_local_variable_node('A'); fn.run(sa); wire(*get(fn, 'Warm'), sa, 'A')
    setv(fn, 'Warm', 0)
    show(fn)
    fn.h('GainFromHud', From=fn.visual((hit, 'Target')), FromOffsetY=-8, Bar='Health', Amount=(fn.g.add_get_local_variable_node('A'), 'A'), Color='#ffb070', RelicId='N089')
    fn.v('WarmBurst')
    finish(fn)
    subscribe_all(bp, [(HURT, 'OnHurt'), (KILL, 'OnKill')], None, chain(lambda z: z.v('SetPlayerMarkerValue', Marker='N089', Value=0), lambda z: z.v('RemoveHudCounter')))


def make_n095(bp):
    # 처치마다 피 1칸(최대 3, 허리의 플라곤). 체력 50% 아래면 1초마다 한 칸 마셔 10% 회복. 처치 구슬 → HUD 아이콘은 C7 대기
    member(bp, 'Flask', T_INT, '0')

    def show(fn):
        f = fn.pure('/Script/Engine.KismetMathLibrary.Conv_IntToDouble', InInt=get(fn, 'Flask'))
        fn.v('SetPlayerMarkerValue', Marker='N095', Value=(f, 'ReturnValue'))
        fn.v('SetHudCounter', Count=get(fn, 'Flask'), bOn=(fn.pure(KML + 'Greater_IntInt', A=get(fn, 'Flask'), B=0), 'ReturnValue'))
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    lt = fn.pure(KML + 'Less_IntInt', A=get(fn, 'Flask'), B=3)
    fn.branch((lt, 'ReturnValue'))
    inc = fn.pure(KML + 'Add_IntInt', A=get(fn, 'Flask'), B=1)
    setv(fn, 'Flask', (inc, 'ReturnValue'))
    show(fn)
    fn.v('LaunchOrbToHudIcon', From=fn.visual((break_hit(fn, entry), 'Target')), FromOffsetY=-8, Color='#c0302a', Size=2, Duration=.5, Height=20)
    finish(fn)
    fn, entry = function(bp, 'DrinkTick', [])
    has = fn.pure(KML + 'Greater_IntInt', A=get(fn, 'Flask'), B=0)
    both = fn.pure(KML + 'BooleanAND', A=(has, 'ReturnValue'), B=hp_lt(fn, .5))
    fn.branch((both, 'ReturnValue'))
    cd = fn.h('TryCooldown', Key='N095.Drink', Seconds=1)
    fn.branch((cd, 'ReturnValue'))
    dec = fn.pure(KML + 'Subtract_IntInt', A=get(fn, 'Flask'), B=1)
    setv(fn, 'Flask', (dec, 'ReturnValue'))
    fn.h('HealPlayerPercent', Percent=10, RelicId='N095')
    fn.v('FlagonDrink')
    show(fn)
    finish(fn)
    subscribe_all(bp, [(KILL, 'OnKill')], chain(lambda a: a.v('SetPlayerMarkerValue', Marker='N095', Value=0), ticker('DrinkTick')),
                  chain(lambda z: z.v('SetPlayerMarkerValue', Marker='N095', Value=-1), lambda z: z.v('RemoveHudCounter')))


def make_n109(bp):
    # 액티브: 체력 20% 회복 + 60px 안 적 0.5초 기절 + 차임 고리 두 겹
    def body(fn):
        fn.h('HealPlayerPercent', Percent=20, RelicId='N109')
        within = fn.h('GetEnemiesWithin', exec_=False, Center=fn.player_loc(), RadiusPixels=60)
        loop, b = loop_over(fn, (within, 'ReturnValue'))
        cc = fcall(fn.g, CC)
        b.run(cc)
        wire(loop, 'ArrayElement', cc, 'Target'); val(cc, 'CCType', 'Stun'); val(cc, 'Duration', .5); val(cc, 'bAffectedByTenacity', 'false')
        fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, R0=6, R1=60, Color='#e6f0ff', Duration=.4, N=22, Flat=.6)
        fn.v('FxRing', Location=fn.player_loc(), OffsetX=0, OffsetY=-4, R0=4, R1=40, Color='#ffffff', Duration=.3, N=16, Flat=.6)
        fn.v('Punch', Stop=.04, Shake=.1, Flash=0, FlashColor='#ffffff')
    active(bp, body)


def make_n114(bp):
    # 처음엔 최대 체력 -25%. 전투방을 클리어할 때마다 최대 체력 +6(최대 +72) + 싹·HUD 체력 구슬
    member(bp, 'Seed')
    fn, entry = function(bp, 'OnClear', [])
    lt = fn.pure(KML + 'Less_DoubleDouble', A=get(fn, 'Seed'), B=72)
    fn.branch((lt, 'ReturnValue'))
    add = fn.pure(KML + 'Add_DoubleDouble', A=get(fn, 'Seed'), B=6)
    setv(fn, 'Seed', (add, 'ReturnValue'))
    # 최대 체력 = (기본 + 고정) × 0.75 이므로 +6이 되도록 6 / 0.75씩 더한다
    flat = fn.pure(KML + 'Divide_DoubleDouble', A=get(fn, 'Seed'), B=.75)
    stat_ex(fn, 'N114.Seed', 'MaxHealth', 'Flat', (flat, 'ReturnValue'))
    fn.h('HealPlayer', Amount=6, RelicId='N114', bMaxHealthIncrease=True)  # 시연 P.hp += 6(회복 이벤트 없음)
    fn.v('SeedSprout')
    finish(fn)
    subscribe_all(bp, [('방 클리어', 'OnClear')], lambda a: stat_ex(a, 'N114.Base', 'MaxHealth', 'Multiplicative', .75),
                  chain(stat_ex_off('N114.Base'), stat_ex_off('N114.Seed')))


def make_n118(bp):
    # 회복할 때마다(흡혈 포함) 회복량을 모아 0.4초마다 주변 70px에 회복량의 300% 파동
    member(bp, 'Acc')
    fn, entry = function(bp, 'OnHealed', [('Amount', T_REAL)])
    add = fn.pure(KML + 'Add_DoubleDouble', A=get(fn, 'Acc'), B=(entry, 'Amount'))
    setv(fn, 'Acc', (add, 'ReturnValue'))
    finish(fn)
    fn, entry = function(bp, 'WaveTick', [])
    has = fn.pure(KML + 'Greater_DoubleDouble', A=get(fn, 'Acc'), B=0)
    fn.branch((has, 'ReturnValue'))
    cd = fn.h('TryCooldown', Key='N118.Wave', Seconds=.4)
    fn.branch((cd, 'ReturnValue'))
    req(fn.g.add_local_variable('A', T_REAL, '0'), '지역 변수 A')
    sa = fn.g.add_set_local_variable_node('A'); fn.run(sa); wire(*get(fn, 'Acc'), sa, 'A')
    setv(fn, 'Acc', 0)
    a = (fn.g.add_get_local_variable_node('A'), 'A')
    within = fn.h('GetEnemiesWithin', exec_=False, Center=fn.player_loc(), RadiusPixels=70)
    fn.v('LifeWave', Hit=(within, 'ReturnValue'))
    fn.h('ApplyRelicFlatDamageList', Targets=(within, 'ReturnValue'), Amount=mul(fn, a, 3), Attribute='Magic', RelicId='N118', Kind='Plain')
    finish(fn)
    subscribe_all(bp, [('플레이어 회복', 'OnHealed')], ticker('WaveTick'))


def make_n120(bp):
    # 액티브: 240px 안 가장 가까운 적의 체력%가 내 체력%보다 높으면 저울이 기울고 판결의 검: 차이 × 적 최대 체력(최대 위력의 500%).
    # 내 체력%가 높으면 '저울이 기울지 않음'(쿨다운만 돎)
    member(bp, 'Verdict')
    member(bp, 'Diff')
    fn, entry = function(bp, 'Strike', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('ApplyRelicFlatDamage', Target=(entry, 'Target'), Amount=get(fn, 'Verdict'), Attribute='Physical', RelicId='N120', Kind='Extra')
    finish(fn)

    def body(fn):
        near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=240)
        br = fn.branch(fn.is_valid((near, 'ReturnValue')))
        ee = fn.h('GetEnemyHealthFraction', exec_=False, Target=(near, 'ReturnValue'))
        d = fn.pure(KML + 'Subtract_DoubleDouble', A=(ee, 'ReturnValue'), B=hp(fn))
        setv(fn, 'Diff', (d, 'ReturnValue'))  # 이벤트 그래프라 멤버 변수에 한 번 담음
        diff = get(fn, 'Diff')
        emax = fn.h('GetEnemyMaxHealth', exec_=False, Target=(near, 'ReturnValue'))
        amt = fn.pure(KML + 'FMin', A=mul(fn, (fn.h('GetPlayerPower', exec_=False), 'ReturnValue'), 5), B=mul(fn, diff, (emax, 'ReturnValue')))
        setv(fn, 'Verdict', (amt, 'ReturnValue'))
        pos = fn.pure(KML + 'Greater_DoubleDouble', A=diff, B=0)
        tilt = fn.pure(KML + 'FMin', A=6, B=mul(fn, diff, 12))
        t = fn.pure(KML + 'SelectFloat', A=(tilt, 'ReturnValue'), B=0, bPickA=(pos, 'ReturnValue'))
        sc = fn.v('ScaleJudgment', Target=(near, 'ReturnValue'), Tilt=(t, 'ReturnValue'))
        fn.delegate(sc, 'OnStrike', 'Strike')
        fn._else = (br, 'else')
    fn, end = active(bp, body)
    wire(fn._else[0], fn._else[1], end, 'execute')


IDS = ['N038', 'N039', 'N041', 'N056', 'N062', 'N063', 'N080', 'N089', 'N095', 'N109', 'N114', 'N118', 'N120']
BUILDERS = {'N038': make_n038, 'N039': make_n039, 'N041': make_n041, 'N056': make_n056, 'N062': make_n062, 'N063': make_n063, 'N080': make_n080,
            'N089': make_n089, 'N095': make_n095, 'N109': make_n109, 'N114': make_n114, 'N118': make_n118, 'N120': make_n120}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}
GRAPHS = ['S12_Count', 'S12_Hit', 'S12_Blood', 'S12_Direct', 'KnotTick', 'OnEnter', 'OnHurt', 'OnKill', 'OnHit', 'OnHitSteal', 'BleedTick', 'ReedTick',
          'DrinkTick', 'OnClear', 'OnHealed', 'WaveTick', 'Strike']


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
    u.log('[relic v6] 흡혈 묶음 완료: ' + ', '.join(IDS))


if __name__ == '__main__':
    main()
