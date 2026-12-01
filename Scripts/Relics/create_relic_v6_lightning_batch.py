"""유물 재설계 v6 구현 5단계(5a): 원소 번개 묶음 BP를 만든다.

대상: N007 구리 접지못, N008 전하 포크, N009 폭풍 코일(액티브) + 천둥 2·3세트, N086 번개 자석, N096 기억하는 프리즘,
N102 번갯불 약병(액티브), N119 폭풍의 심장(액티브). 규칙·값은 재설계안 v6과 시연 HTML v16 코드 그대로.
번개 피해 속성은 마법(N096 판정 "마법 피해 = 전하"와 같은 계열, 독·냉기 마법 결정과 같은 기준).
옛 BP·옛 생성기는 그대로 두고 Runtime/BP_Relic_N###_v6을 만든 뒤 DA 런타임만 바꾼다(불·서리 생성기와 같은 방식, 그 도우미를 쓴다).
실행: 에디터 꺼진 상태에서 UnrealEditor-Cmd ... -run=pythonscript -script=<이 파일> [--check]
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(u.Paths.project_dir()) / 'Scripts/Relics'))
import create_relic_v6_element_batch as E  # noqa: E402
from create_relic_v6_element_batch import (Fn, function, finish, break_hit, subscribe_all, end_action, action, fcall, wire, val, tidy,  # noqa: E402
                                           T_ACTOR, T_VECTOR, T_HIT, T_RESULT, T_INT, T_NAME, HUB, VFX, KML, B, G, req)

T_STEP = [('Target', T_ACTOR), ('Location', T_VECTOR), ('Step', T_INT)]
CC = '/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl'


def depth0(fn, hit):
    return (fn.pure(KML + 'EqualEqual_IntInt', A=(hit, 'Depth'), B=0), 'ReturnValue')


def s04_counts(fn):
    """천둥 2세트면 2갈래·3단계, 아니면 1갈래·2단계(builds.js N008 / relics_v7 S04_3)"""
    count = fn.h('GetSetCount', exec_=False, SetId='S04')
    two = fn.pure(KML + 'GreaterEqual_IntInt', A=(count, 'ReturnValue'), B=2)
    br = fn.pure(KML + 'SelectInt', A=2, B=1, bPickA=(two, 'ReturnValue'))
    hops = fn.pure(KML + 'SelectInt', A=3, B=2, bPickA=(two, 'ReturnValue'))
    return (br, 'ReturnValue'), (hops, 'ReturnValue')


def chain_step_fn(bp):
    """연쇄 번개 한 번: 45% 마법(적중 아님) + 전하"""
    fn, entry = function(bp, 'ChainStep', T_STEP)
    fn.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.45, Attribute='Magic', RelicId='S04', Kind='Plain')
    fn.h('AddCharge', Target=(entry, 'Target'), Seconds=5)
    finish(fn)


def s04_set_fns(bp):
    """천둥 3세트(relics_v7 S04_3): 전하 적에게 들어가는 무기 외 적중(깊이 1까지)도 연쇄(적마다 0.4초), 전하 적 3명 이상이면 5초마다 번개 그물(50%)"""
    fn, entry = function(bp, 'S04_Hit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(fn.set_owner('S04', 3))
    not_weapon = fn.pure(KML + 'Not_PreBool', A=(hit, 'bWeapon'))
    d1 = fn.pure(KML + 'LessEqual_IntInt', A=(hit, 'Depth'), B=1)
    ch = fn.h('IsCharged', exec_=False, Target=(hit, 'Target'))
    a1 = fn.pure(KML + 'BooleanAND', A=(not_weapon, 'ReturnValue'), B=(d1, 'ReturnValue'))
    a2 = fn.pure(KML + 'BooleanAND', A=(a1, 'ReturnValue'), B=(ch, 'ReturnValue'))
    fn.branch((a2, 'ReturnValue'))
    cd = fn.h('TryTargetCooldown', Key='S04.C3', Target=(hit, 'Target'), Seconds=.4)
    fn.branch((cd, 'ReturnValue'))
    br, hops = s04_counts(fn)
    chain = fn.v('ChainLightning', From=(hit, 'Target'), Branches=br, Hops=hops, RangePixels=120)
    fn.delegate(chain, 'OnHit', 'ChainStep')
    finish(fn)
    fn, entry = function(bp, 'S04_NetTick', [])
    fn.branch(fn.set_owner('S04', 3))
    charged = fn.h('GetChargedEnemies', exec_=False)
    n = fn.pure('/Script/Engine.KismetArrayLibrary.Array_Length', TargetArray=(charged, 'ReturnValue'))
    ge3 = fn.pure(KML + 'GreaterEqual_IntInt', A=(n, 'ReturnValue'), B=3)
    fn.branch((ge3, 'ReturnValue'))
    cd = fn.h('TryCooldown', Key='S04.Net', Seconds=5)
    fn.branch((cd, 'ReturnValue'))
    fn.v('LightningNet', Targets=(charged, 'ReturnValue'))
    loop = fn.g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    fn.run(loop, 'Completed', 'Exec')
    wire(charged, 'ReturnValue', loop, 'Array')
    body = Fn(bp, fn.g, loop, 'LoopBody')
    body._hub = fn.hub()
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=.5, Attribute='Magic', RelicId='S04', Kind='Plain')
    finish(fn)


def s04_timer(a):
    timer = action(a.g, 'AR|Item|Timer|SetItemTimerbyEvent')
    a.run(timer)
    val(timer, 'Time', .1)
    val(timer, 'bLooping', 'true')
    a.delegate(timer, 'Event', 'S04_NetTick')


def s04_common(bp):
    chain_step_fn(bp)
    s04_set_fns(bp)


def make_n007(bp):
    # 적중마다 전하 5초(깊이 0). 전하 적은 그로기 +20%(허브 설정)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(depth0(fn, hit))
    fn.h('AddCharge', Target=(hit, 'Target'), Seconds=5)
    finish(fn)
    s04_common(bp)

    def reg(a):
        n = action(a.g, 'Class|ARRelicCombatHub|Set전하적그로기추가')
        a.run(n); wire(a.hub(), 'ReturnValue', n, 'self'); val(n, 'ChargedGroggyBonus', .2)
        s04_timer(a)

    def unreg(z):
        n = action(z.g, 'Class|ARRelicCombatHub|Set전하적그로기추가')
        z.run(n); wire(z.hub(), 'ReturnValue', n, 'self'); val(n, 'ChargedGroggyBonus', 0)
    subscribe_all(bp, [('플레이어 적중', 'OnHit'), ('플레이어 적중', 'S04_Hit')], reg, unreg)


def make_n008(bp):
    # 적중 전에 이미 전하였던 적을 때리면(깊이 0) 번개가 옆 적으로 튐(0.5초 간격)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    both = fn.pure(KML + 'BooleanAND', A=depth0(fn, hit), B=(hit, 'bWasCharged'))
    fn.branch((both, 'ReturnValue'))
    cd = fn.h('TryCooldown', Key='N008.Chain', Seconds=.5)
    fn.branch((cd, 'ReturnValue'))
    br, hops = s04_counts(fn)
    chain = fn.v('ChainLightning', From=(hit, 'Target'), Branches=br, Hops=hops, RangePixels=120)
    fn.delegate(chain, 'OnHit', 'ChainStep')
    fn.v('Punch', Stop=.04, Shake=0, Flash=.06, FlashColor='#cfe2ff')
    finish(fn)
    s04_common(bp)
    subscribe_all(bp, [('플레이어 적중', 'OnHit'), ('플레이어 적중', 'S04_Hit')], s04_timer)


def make_n009(bp):
    # 액티브: 260px 안 가장 가까운 적 쪽으로 300px 벼락 광선: 150% + 전하, 이미 전하였던 적은 0.8초 기절
    # 시연 순서: 이전 전하 기억 → 피해(적중, 전하 포크가 이전 상태를 보게) → 전하 → 불티 → 이미 전하였으면 기절·전기 튐
    fn0, entry0 = function(bp, 'BeamHit', [('Target', T_ACTOR)])
    req(fn0.g.add_local_variable('Was', B.get_basic_type_by_name('bool'), 'false'), '지역 변수 Was')
    was_now = fn0.h('IsCharged', exec_=False, Target=(entry0, 'Target'))
    set_was = fn0.g.add_set_local_variable_node('Was')
    fn0.run(set_was)
    wire(was_now, 'ReturnValue', set_was, 'Was')
    fn0.h('ApplyRelicDamage', Target=(entry0, 'Target'), Multiplier=1.5, Attribute='Magic', RelicId='N009', Kind='Summon')
    fn0.h('AddCharge', Target=(entry0, 'Target'), Seconds=5)
    fn0.v('Sparks', Location=fn0.visual((entry0, 'Target')), OffsetX=0, OffsetY=-6, N=8, Palette='storm', Speed=90, Life=.3)
    get_was = fn0.g.add_get_local_variable_node('Was')
    fn0.branch((get_was, 'Was'))
    cc = fcall(fn0.g, CC)
    fn0.run(cc)
    wire(entry0, 'Target', cc, 'Target'); val(cc, 'CCType', 'Stun'); val(cc, 'Duration', .8); val(cc, 'bAffectedByTenacity', 'false')
    fn0.v('Zap', Location=fn0.visual((entry0, 'Target')), OffsetX=0, OffsetY=-6)
    finish(fn0)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    origin = fn.player_loc()
    near = fn.h('GetNearestEnemy', exec_=False, From=origin, RangePixels=260)
    br = fn.branch(fn.is_valid((near, 'ReturnValue')))
    to = fn.pure(KML + 'Subtract_VectorVector', A=fn.visual((near, 'ReturnValue')), B=origin)
    fn.v('LightningBeam', Origin=origin, Direction=(to, 'ReturnValue'), LengthPixels=300)
    line = fn.h('GetEnemiesOnLine', exec_=False, Origin=origin, Direction=(to, 'ReturnValue'), LengthPixels=300, WidthPixels=14)
    loop = ev.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    fn.run(loop, 'Completed', 'Exec')
    wire(line, 'ReturnValue', loop, 'Array')
    B.compile_blueprint(bp)
    call = ev.add_call_function_node(B.generated_class(bp).get_path_name() + '.BeamHit')
    req(call is not None, 'BeamHit 호출 노드')
    wire(loop, 'LoopBody', call, 'execute')
    wire(loop, 'ArrayElement', call, 'Target')
    end = end_action(fn, execute)
    fn.run(end, 'then')
    wire(br, 'else', end, 'execute')
    tidy(ev)
    s04_common(bp)
    subscribe_all(bp, [('플레이어 적중', 'S04_Hit')], s04_timer)


def make_n086(bp):
    # 적중(깊이 0) 대상 쪽으로 90px 안 적을 30px 끌어당기고 끌려온 적에게 전하(4초 간격)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    fn.branch(depth0(fn, hit))
    cd = fn.h('TryCooldown', Key='N086.Magnet', Seconds=4)
    fn.branch((cd, 'ReturnValue'))
    center = fn.visual((hit, 'Target'))
    others = fn.h('GetEnemiesWithin', exec_=False, Center=center, RadiusPixels=90)
    loop = fn.g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    fn.run(loop, 'Completed', 'Exec')
    wire(others, 'ReturnValue', loop, 'Array')
    body = Fn(bp, fn.g, loop, 'LoopBody')
    body._hub, body._vfx = fn.hub(), fn.vfx()
    same = body.pure(KML + 'EqualEqual_ObjectObject', A=(loop, 'ArrayElement'), B=(hit, 'Target'))
    notsame = body.pure(KML + 'Not_PreBool', A=(same, 'ReturnValue'))
    body.branch((notsame, 'ReturnValue'))
    body.h('PullEnemy', Target=(loop, 'ArrayElement'), Toward=center, DistancePixels=30)
    body.h('AddCharge', Target=(loop, 'ArrayElement'), Seconds=5)
    body.v('BoltFx', From=body.visual((loop, 'ArrayElement')), FromOffsetY=-6, ToActor=(hit, 'Target'), ToLocation=center, ToOffsetY=-6, Duration=.25, Segments=6, Jag=4, bThick=False)
    n = fn.pure('/Script/Engine.KismetArrayLibrary.Array_Length', TargetArray=(others, 'ReturnValue'))
    gt = fn.pure(KML + 'Greater_IntInt', A=(n, 'ReturnValue'), B=1)
    fn.branch((gt, 'ReturnValue'))
    fn.v('FxRing', Location=center, OffsetX=0, OffsetY=-6, R0=30, R1=6, Color='#9cc8ff', Duration=.3, N=12, Flat=.8)
    finish(fn)
    subscribe_all(bp, [('플레이어 적중', 'OnHit')])


def make_n096(bp):
    # 받은 원소 기억: 불 피해 → 불(1), 마법 피해 → 마법(2), 물리는 기억하지 않음. 다음 무기 적중 0.05초 뒤 그 원소 90% + 불씨 3 / 전하
    ev = G.get_graph_editor(B.find_event_graph(bp))
    for name in ('Prism', 'PendingPrism'):
        req(ev.add_member_variable(name, T_INT, '0'), '변수 ' + name)
    fn, entry = function(bp, 'PrismBurst', [('Target', T_ACTOR), ('Location', T_VECTOR)])
    pend = fn.g.add_get_member_variable_node('PendingPrism')
    isfire = fn.pure(KML + 'EqualEqual_IntInt', A=(pend, 'PendingPrism'), B=1)
    br = fn.branch((isfire, 'ReturnValue'))
    f1 = Fn(bp, fn.g, br, 'then'); f1._hub, f1._vfx = fn.hub(), fn.vfx()
    f1.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.9, Attribute='Fire', RelicId='N096', Kind='Extra')
    f1.h('AddEmber', Target=(entry, 'Target'), Amount=3, MaxEmbers=f1.ember_max(), IgniteSeconds=3)
    f1.v('FireBurst', Location=(entry, 'Location'), bWhite=False)
    f2 = Fn(bp, fn.g, br, 'else'); f2._hub, f2._vfx = fn.hub(), fn.vfx()
    f2.h('ApplyRelicDamage', Target=(entry, 'Target'), Multiplier=.9, Attribute='Magic', RelicId='N096', Kind='Extra')
    f2.h('AddCharge', Target=(entry, 'Target'), Seconds=5)
    f2.v('Zap', Location=(entry, 'Location'), OffsetX=0, OffsetY=-6)
    finish(fn)
    fn, entry = function(bp, 'OnHurt', [('Result', T_RESULT)])
    res = action(fn.g, 'Utilities|Struct|BreakARCombatDamageResult')
    wire(entry, 'Result', res, 'ARCombatDamageResult')
    ctx = action(fn.g, 'Utilities|Struct|BreakARDamageHitContext')
    wire(res, 'HitContext', ctx, 'ARDamageHitContext')
    fire = fn.pure(KML + 'EqualEqual_ByteByte', A=(ctx, 'Attribute'), B=u.ARDamageAttribute.FIRE.value)
    magic = fn.pure(KML + 'EqualEqual_ByteByte', A=(ctx, 'Attribute'), B=u.ARDamageAttribute.MAGIC.value)
    either = fn.pure(KML + 'BooleanOR', A=(fire, 'ReturnValue'), B=(magic, 'ReturnValue'))
    fn.branch((either, 'ReturnValue'))
    kind = fn.pure(KML + 'SelectInt', A=1, B=2, bPickA=(fire, 'ReturnValue'))
    setp = fn.g.add_set_member_variable_node('Prism')
    fn.run(setp)
    wire(kind, 'ReturnValue', setp, 'Prism')
    fn.v('SetPlayerMarker', Marker='N096', State=(kind, 'ReturnValue'))
    col = fn.pure(KML + 'SelectString', A='#ff9a3a', B='#a9c4ff', bPickA=(fire, 'ReturnValue'))
    fn.v('FxFlash', Location=fn.player_loc(), OffsetX=10, OffsetY=-10, RX=6, RY=6, Color=(col, 'ReturnValue'), Duration=.25)
    finish(fn)
    fn, entry = function(bp, 'OnHit', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    prism = fn.g.add_get_member_variable_node('Prism')
    has = fn.pure(KML + 'Greater_IntInt', A=(prism, 'Prism'), B=0)
    both = fn.pure(KML + 'BooleanAND', A=(hit, 'bWeapon'), B=(has, 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    sp = fn.g.add_set_member_variable_node('PendingPrism')
    fn.run(sp)
    wire(prism, 'Prism', sp, 'PendingPrism')
    clear = fn.g.add_set_member_variable_node('Prism')
    fn.run(clear)
    val(clear, 'Prism', 0)
    fn.v('SetPlayerMarker', Marker='N096', State=0)
    after = fn.v('After', Seconds=.05, Target=(hit, 'Target'), Location=fn.visual((hit, 'Target')))
    fn.delegate(after, 'Then', 'PrismBurst')
    finish(fn)

    def unreg(z):
        z.v('SetPlayerMarker', Marker='N096', State=-1)
    subscribe_all(bp, [('플레이어 피격', 'OnHurt'), ('플레이어 적중', 'OnHit')], None, unreg)


def make_n102(bp):
    # 액티브: 번갯불 연쇄 5번(처음 240px, 다음 150px), 튈 때마다 +25%(60%부터), 맞은 적 전하
    fn0, entry0 = function(bp, 'BoltStep', T_STEP)
    step = fn0.pure(KML + 'Conv_IntToDouble', InInt=(entry0, 'Step'))
    m1 = fn0.pure(KML + 'Multiply_DoubleDouble', A=(step, 'ReturnValue'), B=.25)
    m2 = fn0.pure(KML + 'Add_DoubleDouble', A=(m1, 'ReturnValue'), B=1)
    m3 = fn0.pure(KML + 'Multiply_DoubleDouble', A=(m2, 'ReturnValue'), B=.6)
    fn0.h('ApplyRelicDamage', Target=(entry0, 'Target'), Multiplier=(m3, 'ReturnValue'), Attribute='Magic', RelicId='N102', Kind='Summon')
    fn0.h('AddCharge', Target=(entry0, 'Target'), Seconds=5)
    finish(fn0)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    fn = Fn(bp, ev, execute)
    chain = fn.v('ChainBolts', Count=5, FirstRangePixels=240, NextRangePixels=150)
    fn.delegate(chain, 'OnHit', 'BoltStep')
    fn.run(end_action(fn, execute), 'then')
    tidy(ev)


def make_n119(bp):
    # 액티브: 따라오는 폭풍 5초 — 1초마다 64px 안 적에게 번개 90% + 전하. 폭풍 안(70px) 처치마다 1초 연장
    fn, entry = function(bp, 'StormTick', [])
    active = fn.h('IsTimerKeyActive', exec_=False, Key='N119.Storm')
    br = fn.branch((active, 'ReturnValue'))
    on = Fn(bp, fn.g, br, 'then'); on._hub, on._vfx, on._owner = fn.hub(), fn.vfx(), fn.owner()
    on.v('SetPlayerMarker', Marker='N119', State=1)
    cd = on.h('TryCooldown', Key='N119.Tick', Seconds=1)
    on.branch((cd, 'ReturnValue'))
    near = on.h('GetEnemiesWithin', exec_=False, Center=on.player_loc(), RadiusPixels=64)
    loop = fn.g.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    on.run(loop, 'Completed', 'Exec')
    wire(near, 'ReturnValue', loop, 'Array')
    body = Fn(bp, fn.g, loop, 'LoopBody'); body._hub, body._vfx = fn.hub(), fn.vfx()
    body.v('StormStrike', Target=(loop, 'ArrayElement'))
    body.h('ApplyRelicDamage', Target=(loop, 'ArrayElement'), Multiplier=.9, Attribute='Magic', RelicId='N119', Kind='Summon')
    body.h('AddCharge', Target=(loop, 'ArrayElement'), Seconds=5)
    off = Fn(bp, fn.g, br, 'else'); off._vfx = fn.vfx()
    off.v('SetPlayerMarker', Marker='N119', State=0)
    finish(fn)
    fn, entry = function(bp, 'OnKill', [('Hit', T_HIT)])
    hit = break_hit(fn, entry)
    active = fn.h('IsTimerKeyActive', exec_=False, Key='N119.Storm')
    d = fn.pure(KML + 'Subtract_VectorVector', A=(hit, 'Location'), B=fn.player_loc())
    dist = fn.pure(KML + 'VSizeXY', A=(d, 'ReturnValue'))
    inside = fn.pure(KML + 'Less_DoubleDouble', A=(dist, 'ReturnValue'), B=70 * 3.125)
    both = fn.pure(KML + 'BooleanAND', A=(active, 'ReturnValue'), B=(inside, 'ReturnValue'))
    fn.branch((both, 'ReturnValue'))
    fn.h('ExtendTimerKey', Key='N119.Storm', Seconds=1)
    finish(fn)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    execute = B.add_event_override(bp, 'ExecuteItemSkill', u.IntPoint(0, 1600))
    a = Fn(bp, ev, execute)
    a.h('StartTimerKey', Key='N119.Storm', Seconds=5)
    a.v('SetPlayerMarker', Marker='N119', State=1)
    a.v('Punch', Stop=.05, Shake=.15, Flash=.1, FlashColor='#cfe2ff')
    a.run(end_action(a, execute), 'then')
    tidy(ev)

    def reg(r):
        timer = action(r.g, 'AR|Item|Timer|SetItemTimerbyEvent')
        r.run(timer); val(timer, 'Time', .1); val(timer, 'bLooping', 'true')
        r.delegate(timer, 'Event', 'StormTick')

    def unreg(z):
        z.v('SetPlayerMarker', Marker='N119', State=-1)
    subscribe_all(bp, [('플레이어 처치', 'OnKill')], reg, unreg)


IDS = ['N007', 'N008', 'N009', 'N086', 'N096', 'N102', 'N119']
BUILDERS = {'N007': make_n007, 'N008': make_n008, 'N009': make_n009, 'N086': make_n086, 'N096': make_n096, 'N102': make_n102, 'N119': make_n119}
ROWS = {r['id']: r for r in E.base.ROWS if r['id'] in IDS}


def main():
    E.BUILDERS.update(BUILDERS)
    for key in IDS:
        row = ROWS[key]
        bp = E.build(row)
        E.swap_definition(row, bp)
        u.log('[relic v6] ' + key + ' ok')
    u.log('[relic v6] 번개 묶음 완료: ' + ', '.join(IDS))


main()
