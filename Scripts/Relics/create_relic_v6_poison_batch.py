"""유물 재설계 v6 구현 5단계(5b): 원소 독 묶음 BP를 만든다.

대상: N013 독초 표본, N014 뿌리 압착기, N015 맹독 향로(액티브) + 독초 2·3세트(강화안), N103 부식의 잉크주사기(액티브),
N127 폭풍 샘의 은그릇(액티브). 규칙·값은 재설계안 v6·세트 강화안(결정 v4)과 시연 HTML v16 코드 그대로.
독·부식 피해 속성 = 마법(사용자 결정 2026-11-29), 번개 = 마법. 옛 BP·옛 생성기는 그대로 두고 Runtime/BP_Relic_N###_v6을 만든다.
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일>
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_v6_element_batch as E  # noqa: E402
from create_relic_v6_element_batch import (Fn, function, finish, break_hit, subscribe_all, end_action, action, fcall, wire, val, tidy,  # noqa: E402
                                           T_ACTOR, T_VECTOR, T_HIT, T_INT, T_NAME, HUB, VFX, KML, B, G, req)

CC = '/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl'
LOOP = '/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop'


def psn_max(fn):
    """독초 2세트면 독 최대 8, 아니면 5(시연 psnMax)"""
    count = fn.h('GetSetCount', exec_=False, SetId='S06')
    two = fn.pure(KML + 'GreaterEqual_IntInt', A=(count, 'ReturnValue'), B=2)
    return (fn.pure(KML + 'SelectInt', A=8, B=5, bPickA=(two, 'ReturnValue')), 'ReturnValue')


def poison_attr(fn):
    n = action(fn.g, 'Class|ARRelicCombatHub|Get독속성')
    wire(fn.hub(), 'ReturnValue', n, 'self')
    return (n, 'PoisonAttribute')


def state_of(fn, target):
    st = fn.h('GetEnemyState', exec_=False, Target=target)
    br = action(fn.g, 'Utilities|Struct|BreakARRelicEnemyState')
    wire(st, 'ReturnValue', br, 'ARRelicEnemyState')
    return br


def loop_over(fn, array):
    loop = fn.g.add_macro_node(LOOP)
    fn.run(loop, 'Completed', 'Exec')
    wire(array[0], array[1], loop, 'Array')
    body = Fn(fn.bp, fn.g, loop, 'LoopBody')
    body._hub, body._vfx, body._owner = fn.hub(), fn.vfx(), fn.owner()
    return loop, body


def s06_refresh_fn(bp):
    """독 상한을 물들임 짙기 기준에 넣는다(구성품이 같은 값을 다시 넣음)"""
    fn, entry = function(bp, 'OnSetCountChanged', [('SetId', T_NAME), ('Count', T_INT)])
    n = action(fn.g, 'Class|ARRelicVfxSubsystem|Set독상한')
    fn.run(n)
    wire(fn.vfx(), 'ReturnValue', n, 'self')
    wire(psn_max(fn)[0], 'ReturnValue', n, 'PoisonMax')
    finish(fn)


def s06_set_fns(bp):
    """독초 2세트(relics_v7 B_POISON.kill + 강화안 buff_v8 S06_2): 독 적 처치 → 중첩 절반이 160px 안 가까운 적에게, 매초 2m 안으로 독 1 번짐.
    독초 3세트 강화안(buff_v8 psnAdd): 독 6중첩이면 0.05초 뒤 터짐(위력의 120%, 48px 안 독 +4)."""
    # 2세트 처치 전염
    fn, entry = function(bp, 'S06_Kill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(fn.set_owner('S06', 2))
    st = state_of(fn, (hit, 'Target'))
    has = fn.pure(KML + 'Greater_IntInt', A=(st, 'Poison'), B=0)
    fn.branch((has, 'ReturnValue'))
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.visual((hit, 'Target')), RangePixels=160, Exclude=(hit, 'Target'))
    fn.branch(fn.is_valid((near, 'ReturnValue')))
    half = fn.pure(KML + 'Divide_IntInt', A=(fn.pure(KML + 'Add_IntInt', A=(st, 'Poison'), B=1), 'ReturnValue'), B=2)
    fn.v('LaunchPoisonTransfer', From=(hit, 'Target'), To=(near, 'ReturnValue'), Amount=(half, 'ReturnValue'), MaxStacks=psn_max(fn))
    finish(fn)
    # 2세트 매초 번짐
    fn, entry = function(bp, 'S06_SpreadTick', [])
    fn.branch(fn.set_owner('S06', 2))
    cd = fn.h('TryCooldown', Key='S06.Spread', Seconds=1)
    fn.branch((cd, 'ReturnValue'))
    fn.v('PoisonSpread', RadiusPixels=64, MaxStacks=psn_max(fn))
    finish(fn)
    # 3세트 폭발
    fn, entry = function(bp, 'S06_Boom', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    center = fn.visual((entry, 'Target'))
    fn.h('ClearPoison', Target=(entry, 'Target'))
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=1.2, Attribute=poison_attr(fn), RelicId='S06', Kind='Plain')
    fn.v('FxRing', Location=center, OffsetX=0, OffsetY=-4, R0=4, R1=48, Color='#7ac04a', Duration=.35, N=18, Flat=.6)
    fn.v('FxShards', Location=center, OffsetX=0, OffsetY=-6, N=14, Color='#a8e070', Speed=80, Life=.4, Size=2, Gravity=0)
    fn.h('AddPoisonInArea', Center=center, RadiusPixels=48, Amount=4, MaxStacks=psn_max(fn), Exclude=(entry, 'Target'))
    fn.v('Punch', Stop=.04, Shake=.1, Flash=0, FlashColor='#ffffff')
    finish(fn)
    fn, entry = function(bp, 'S06_PoisonChanged', [('Target', T_ACTOR), ('Location', T_VECTOR), ('Stacks', T_INT)])
    fn.branch(fn.set_owner('S06', 3))
    six = fn.pure(KML + 'GreaterEqual_IntInt', A=(entry, 'Stacks'), B=6)
    fn.branch((six, 'ReturnValue'))
    cd = fn.h('TryTargetCooldown', Key='S06.Boom', Target=(entry, 'Target'), Seconds=.06)
    fn.branch((cd, 'ReturnValue'))
    after = fn.v('After', Seconds=.05, Target=(entry, 'Target'), Location=(entry, 'Location'))
    fn.delegate(after, 'Then', 'S06_Boom')
    finish(fn)


def s06_timer(a):
    timer = action(a.g, 'AR|Item|Timer|SetItemTimerbyEvent')
    a.run(timer); val(timer, 'Time', .1); val(timer, 'bLooping', 'true')
    a.delegate(timer, 'Event', 'S06_SpreadTick')


S06_SUBS = [('플레이어 처치', 'S06_Kill'), ('독 늘어남', 'S06_PoisonChanged'), ('세트 개수 바뀜', 'OnSetCountChanged')]


def s06_common(bp):
    s06_refresh_fn(bp)
    s06_set_fns(bp)


def make_n013(bp):
    # 적중마다 독 1(깊이 0), 최대 5(2세트 8). 독 피해는 허브 기반 규칙(매초 중첩당 5%, 마법)
    s06_common(bp)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    d0 = fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0)
    fn.branch((d0, 'ReturnValue'))
    fn.h('AddPoison', Target=(hit, 'Target'), Amount=1, MaxStacks=psn_max(fn))
    finish(fn)
    subscribe_all(bp, [('플레이어 적중', 'OnHit')] + S06_SUBS, s06_timer)


def make_n014(bp):
    # 독이 가득 찬 적이 죽으면 뿌리가 솟아 50px 안 적 1초 속박 + 남은 독을 옮김
    s06_common(bp)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    st = state_of(fn, (hit, 'Target'))
    full = fn.pure(KML + 'GreaterEqual_IntInt', A=(st, 'Poison'), B=psn_max(fn))
    fn.branch((full, 'ReturnValue'))
    center = fn.visual((hit, 'Target'))
    fn.v('RootBurst', Location=center)
    within = fn.h('GetEnemiesWithin', exec_=False, Center=center, RadiusPixels=50)
    loop, body = loop_over(fn, (within, 'ReturnValue'))
    cc = fcall(fn.g, CC)
    body.run(cc)
    wire(loop, 'ArrayElement', cc, 'Target'); val(cc, 'CCType', 'Root'); val(cc, 'Duration', 1.0); val(cc, 'bAffectedByTenacity', 'false')
    body.h('AddPoison', Target=(loop, 'ArrayElement'), Amount=(st, 'Poison'), MaxStacks=psn_max(fn))
    finish(fn)
    subscribe_all(bp, [('플레이어 처치', 'OnKill')] + S06_SUBS, s06_timer)


def make_n015(bp):
    # 액티브: 240px 안 가장 가까운 적 발밑(+6px)에 독안개 4초(52px, 1초마다 독 +1)
    s06_common(bp)
    fn, entry = function(bp, 'FogTick', [('Location', T_VECTOR)])
    fn.h('AddPoisonInArea', Center=(entry, 'Location'), RadiusPixels=52, Amount=1, MaxStacks=psn_max(fn))
    finish(fn)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=240)
    br = fn.branch(fn.is_valid((near, 'ReturnValue')))
    zone = fn.v('StartZone', Location=fn.offset(fn.visual((near, 'ReturnValue')), 0, 6), Visual='PoisonFog', Seconds=4, RadiusPixels=52, TickEvery=1)
    fn.delegate(zone, 'OnTick', 'FogTick')
    end = end_action(fn, execute)
    fn.run(end, 'then')
    wire(br, 'else', end, 'execute')
    tidy(ev)
    subscribe_all(bp, S06_SUBS, s06_timer)


def make_n103(bp):
    # 액티브: 240px 안 가장 가까운 적에게 잉크주사기 → 부식 5초(받는 피해 +30%, 매초 15%), 부식 적이 죽으면 잉크가 90px 안 2명에게 튀어 부식
    fn, entry = function(bp, 'Corrode', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    fn.h('MarkTarget', Key='N103.Corrode', Target=(entry, 'Target'), Seconds=5)
    fn.v('SetEnemyTint', Target=(entry, 'Target'), Kind='N103', Color='#4a2a6a', Alpha=.55, Seconds=5, bDrip=True)
    fn.v('FxShards', Location=fn.visual((entry, 'Target')), OffsetX=0, OffsetY=-6, N=6, Color='#6a3a8a', Speed=40, Life=.3, Size=2, Gravity=0)
    rm = fcall(fn.g, '/Script/Action_RogueLike.ARStatsBlueprintLibrary.RemoveStatModifiersBySource')
    fn.run(rm)
    wire(entry, 'Target', rm, 'Target'); val(rm, 'Category', 'Relic'); val(rm, 'SourceId', 'N103')
    spec = action(fn.g, 'Utilities|Struct|MakeARStatModifierSpec')
    for name, v in [('StatType', 'OverallDamageTakenIncrease'), ('Operation', 'Flat'), ('Value', 30), ('Duration', 5.0), ('bAffectedByTenacity', 'false')]:
        val(spec, name, v)
    info = action(fn.g, 'Utilities|Struct|MakeARSourceInfo')
    val(info, 'Category', 'Relic'); val(info, 'SourceId', 'N103')
    wire(info, 'ARSourceInfo', spec, 'Source')
    ap = fcall(fn.g, '/Script/Action_RogueLike.ARStatsBlueprintLibrary.ApplyStatModifier')
    fn.run(ap)
    wire(entry, 'Target', ap, 'Target'); wire(spec, 'ARStatModifierSpec', ap, 'Spec')
    finish(fn)
    fn, entry = function(bp, 'CorrodeTick', [])
    cd = fn.h('TryCooldown', Key='N103.Tick', Seconds=1)
    fn.branch((cd, 'ReturnValue'))
    marked = fn.h('GetMarkedTargets', exec_=False, Key='N103.Corrode')
    loop, body = loop_over(fn, (marked, 'ReturnValue'))
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=.15, Attribute=poison_attr(fn), RelicId='N103', Kind='Tick')
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    m = fn.h('IsTargetMarked', exec_=False, Key='N103.Corrode', Target=(hit, 'Target'))
    fn.branch((m, 'ReturnValue'))
    center = fn.visual((hit, 'Target'))
    fn.v('FxShards', Location=center, OffsetX=0, OffsetY=-4, N=14, Color='#4a2a6a', Speed=80, Life=.4, Size=2, Gravity=100)
    near = fn.h('GetNearestEnemies', exec_=False, From=center, Count=2, RangePixels=90)
    loop, body = loop_over(fn, (near, 'ReturnValue'))
    orb = body.v('LaunchOrb', From=center, FromOffsetY=-6, To=(loop, 'ArrayElement'), Color='#6a3a8a', Size=2, Duration=.3, Height=14)
    body.delegate(orb, 'OnArrive', 'Corrode')
    finish(fn)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    near = fn.h('GetNearestEnemy', exec_=False, From=fn.player_loc(), RangePixels=240)
    br = fn.branch(fn.is_valid((near, 'ReturnValue')))
    fly = fn.v('LaunchSpriteFlyer', From=fn.player_loc(), FromOffsetY=-8, To=(near, 'ReturnValue'), Sprite='InkSyringe', Duration=.25, Height=10)
    fn.delegate(fly, 'OnArrive', 'Corrode')
    end = end_action(fn, execute)
    fn.run(end, 'then')
    wire(br, 'else', end, 'execute')
    tidy(ev)

    def reg(a):
        timer = action(a.g, 'AR|Item|Timer|SetItemTimerbyEvent')
        a.run(timer); val(timer, 'Time', .1); val(timer, 'bLooping', 'true')
        a.delegate(timer, 'Event', 'CorrodeTick')
    subscribe_all(bp, [('플레이어 처치', 'OnKill')], reg)


def make_n127(bp):
    # 액티브: 은그릇 놓기(1단계 70px) → 부을수록 2단계(120px) → 3단계(방 전체, 3초 폭풍 후 사라짐).
    # 범위 안 원소 상태 2배. 불(불씨·점화)+전하 적에게 0.8초마다 낙뢰 80%. 3단계 폭풍 중 0.15초마다 무작위 적 낙뢰 100%·전하
    ev = G.get_graph_editor(B.find_event_graph(bp))
    for name, t, d in (('BowlLevel', T_INT, '0'), ('BowlArea', T_INT, '0'), ('BowlLoc', T_VECTOR, '')):
        req(ev.add_member_variable(name, t, d), '변수 ' + name)

    fn, entry = function(bp, 'BowlTick', [])
    lv = fn.g.add_get_member_variable_node('BowlLevel')
    on = fn.pure(KML + 'Greater_IntInt', A=(lv, 'BowlLevel'), B=0)
    fn.branch((on, 'ReturnValue'))
    # 섞임 낙뢰
    mix = fn.h('TryCooldown', Key='N127.Mix', Seconds=.8)
    brm = fn.branch((mix, 'ReturnValue'))
    enemies = fn.h('GetLivingEnemies', exec_=False)
    loop, body = loop_over(fn, (enemies, 'ReturnValue'))
    area = fn.g.add_get_member_variable_node('BowlArea')
    inb = body.h('IsInElementBoostArea', exec_=False, Target=(loop, 'ArrayElement'), AreaId=(area, 'BowlArea'))
    lv3 = body.pure(KML + 'GreaterEqual_IntInt', A=(lv, 'BowlLevel'), B=3)
    inside = body.pure(KML + 'BooleanOR', A=(inb, 'ReturnValue'), B=(lv3, 'ReturnValue'))
    st = state_of(body, (loop, 'ArrayElement'))
    ign = body.pure(KML + 'Greater_DoubleDouble', A=(st, 'IgniteLeft'), B=0)
    emb = body.pure(KML + 'Greater_IntInt', A=(st, 'Ember'), B=0)
    fire = body.pure(KML + 'BooleanOR', A=(ign, 'ReturnValue'), B=(emb, 'ReturnValue'))
    chg = body.pure(KML + 'Greater_DoubleDouble', A=(st, 'ChargeLeft'), B=0)
    a1 = body.pure(KML + 'BooleanAND', A=(inside, 'ReturnValue'), B=(fire, 'ReturnValue'))
    a2 = body.pure(KML + 'BooleanAND', A=(a1, 'ReturnValue'), B=(chg, 'ReturnValue'))
    body.branch((a2, 'ReturnValue'))
    body.v('SkyBolt', Target=(loop, 'ArrayElement'), bFromScreenTop=False, XJitter=10, Duration=.2, ToOffsetY=-6)
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=.8, Attribute='Magic', RelicId='N127', Kind='Plain')
    body.v('Zap', Location=body.visual((loop, 'ArrayElement')), OffsetX=0, OffsetY=-6)
    # 3단계 폭풍(섞임 확인이 끝난 뒤 또는 쿨다운이면 바로)
    fn.prev = (brm, 'else')
    finish(fn)
    # 폭풍 단계는 별도 함수로 두고 섞임 뒤와 쿨다운 분기에서 모두 부른다
    fn2, entry2 = function(bp, 'StormStep', [])
    lv2 = fn2.g.add_get_member_variable_node('BowlLevel')
    is3 = fn2.pure(KML + 'GreaterEqual_IntInt', A=(lv2, 'BowlLevel'), B=3)
    fn2.branch((is3, 'ReturnValue'))
    active = fn2.h('IsTimerKeyActive', exec_=False, Key='N127.Storm')
    bra = fn2.branch((active, 'ReturnValue'))
    on2 = Fn(bp, fn2.g, bra, 'then'); on2._hub, on2._vfx = fn2.hub(), fn2.vfx()
    cd = on2.h('TryCooldown', Key='N127.Bolt', Seconds=.15)
    on2.branch((cd, 'ReturnValue'))
    # 무작위 적은 순수 노드라 쓰는 곳마다 다시 뽑힌다 → 지역 변수에 한 번 담아 같은 적에게 번개·피해·전하
    req(fn2.g.add_local_variable('Pick', T_ACTOR, ''), '지역 변수 Pick')
    rnd = on2.h('GetRandomEnemy', exec_=False)
    sp = fn2.g.add_set_local_variable_node('Pick'); on2.run(sp); wire(rnd, 'ReturnValue', sp, 'Pick')
    pick = fn2.g.add_get_local_variable_node('Pick')
    on2.branch(on2.is_valid((pick, 'Pick')))
    on2.v('SkyBolt', Target=(pick, 'Pick'), bFromScreenTop=True, XJitter=14, Duration=.18, ToOffsetY=-4)
    on2.h('ApplyRelicDamage', Target=(pick, 'Pick'), Multiplier=1.0, Attribute='Magic', RelicId='N127', Kind='Plain')
    on2.h('AddCharge', Target=(pick, 'Pick'), Seconds=5)
    on2.v('Punch', Stop=0, Shake=.06, Flash=0, FlashColor='#ffffff')
    off = Fn(bp, fn2.g, bra, 'else'); off._hub, off._vfx = fn2.hub(), fn2.vfx()
    sl = fn2.g.add_set_member_variable_node('BowlLevel'); off.run(sl); val(sl, 'BowlLevel', 0)
    ga = fn2.g.add_get_member_variable_node('BowlArea')
    off.h('RemoveEmberBoostArea', AreaId=(ga, 'BowlArea'))
    gl = fn2.g.add_get_member_variable_node('BowlLoc')
    off.v('SetBowl', Location=(gl, 'BowlLoc'), Level=0)
    finish(fn2)
    # BowlTick 끝(섞임 뒤·쿨다운 분기)에서 폭풍 단계
    B.compile_blueprint(bp)
    g1 = G.get_graph_editor_by_name(bp, 'BowlTick')
    path = B.generated_class(bp).get_path_name() + '.StormStep'
    c1 = g1.add_call_function_node(path); c2 = g1.add_call_function_node(path)
    req(c1 is not None and c2 is not None, 'StormStep 호출')
    wire(loop, 'Completed', c1, 'execute')
    wire(brm, 'else', c2, 'execute')
    tidy(g1)

    # 액티브
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    lv = ev.add_get_member_variable_node('BowlLevel')
    first = fn.pure(KML + 'EqualEqual_IntInt', A=(lv, 'BowlLevel'), B=0)
    br = fn.branch((first, 'ReturnValue'))
    # 처음: 놓기
    pl = Fn(bp, ev, br, 'then'); pl._hub, pl._vfx, pl._owner = fn.hub(), fn.vfx(), fn.owner()
    loc = pl.offset(pl.player_loc(), 0, 10)
    s_loc = ev.add_set_member_variable_node('BowlLoc'); pl.run(s_loc); wire(loc[0], loc[1], s_loc, 'BowlLoc')
    s_lv = ev.add_set_member_variable_node('BowlLevel'); pl.run(s_lv); val(s_lv, 'BowlLevel', 1)
    gloc = ev.add_get_member_variable_node('BowlLoc')
    area = pl.h('AddElementBoostArea', Center=(gloc, 'BowlLoc'), RadiusPixels=70, Seconds=0)
    s_ar = ev.add_set_member_variable_node('BowlArea'); pl.run(s_ar); wire(area, 'ReturnValue', s_ar, 'BowlArea')
    pl.v('SetBowl', Location=(gloc, 'BowlLoc'), Level=1)
    pl.v('FxRing', Location=(gloc, 'BowlLoc'), OffsetX=0, OffsetY=0, R0=4, R1=20, Color='#cfe2ff', Duration=.3, N=12, Flat=.4)
    end = end_action(pl, execute)
    pl.run(end, 'then')
    # 붓기
    po = Fn(bp, ev, br, 'else'); po._hub, po._vfx, po._owner = fn.hub(), fn.vfx(), fn.owner()
    gloc2 = ev.add_get_member_variable_node('BowlLoc')
    po.v('LaunchOrb', From=po.player_loc(), FromOffsetY=-8, ToLocation=(gloc2, 'BowlLoc'), Color='#9cd8ff', Size=2, Duration=.3, Height=16)
    lt3 = po.pure(KML + 'Less_IntInt', A=(lv, 'BowlLevel'), B=3)
    up = po.branch((lt3, 'ReturnValue'))
    inc = po.pure(KML + 'Add_IntInt', A=(lv, 'BowlLevel'), B=1)
    s2 = ev.add_set_member_variable_node('BowlLevel'); po.run(s2); wire(inc, 'ReturnValue', s2, 'BowlLevel')
    nlv = ev.add_get_member_variable_node('BowlLevel')
    is2 = po.pure(KML + 'EqualEqual_IntInt', A=(nlv, 'BowlLevel'), B=2)
    radius = po.pure(KML + 'SelectFloat', A=120, B=0, bPickA=(is2, 'ReturnValue'))
    garea = ev.add_get_member_variable_node('BowlArea')
    po.h('SetBoostAreaRadius', AreaId=(garea, 'BowlArea'), RadiusPixels=(radius, 'ReturnValue'))
    po.v('SetBowl', Location=(gloc2, 'BowlLoc'), Level=(nlv, 'BowlLevel'))
    po.v('Punch', Stop=.04, Shake=.1, Flash=0, FlashColor='#ffffff')
    is3 = po.pure(KML + 'EqualEqual_IntInt', A=(nlv, 'BowlLevel'), B=3)
    b3 = po.branch((is3, 'ReturnValue'))
    po.h('StartTimerKey', Key='N127.Storm', Seconds=3)
    po.v('Punch', Stop=.08, Shake=.3, Flash=.15, FlashColor='#cfe2ff')
    po.run(end, 'then')
    wire(up, 'else', end, 'execute')
    wire(b3, 'else', end, 'execute')
    tidy(ev)

    def reg(a):
        timer = action(a.g, 'AR|Item|Timer|SetItemTimerbyEvent')
        a.run(timer); val(timer, 'Time', 1.0 / 60); val(timer, 'bLooping', 'true')
        a.delegate(timer, 'Event', 'BowlTick')

    def unreg(z):
        gl = z.g.add_get_member_variable_node('BowlLoc')
        z.v('SetBowl', Location=(gl, 'BowlLoc'), Level=0)
    subscribe_all(bp, [], reg, unreg)


IDS = ['N013', 'N014', 'N015', 'N103', 'N127']
BUILDERS = {'N013': make_n013, 'N014': make_n014, 'N015': make_n015, 'N103': make_n103, 'N127': make_n127}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}


def main():
    E.BUILDERS.update(BUILDERS)
    for key in IDS:
        row = ROWS[key]
        bp = E.build(row)
        E.swap_definition(row, bp)
        u.log('[relic v6] ' + key + ' ok')
    u.log('[relic v6] 독 묶음 완료: ' + ', '.join(IDS))


main()
