"""Unreal Editor Python (editor closed): dungeon core bullet skills get several shapes and more repeats (2026-11-15, user
'탄막류는 좀 여러 형태로', '여러 형태에 반복 많게').

BP_Boss_DungeonCore only, in place (backup). Bullets still use BP_EnemyBase.FireAtAngle (angle relative to AttackDirection).
Concentric (Evt_ConcRing, ConcRings rings): every ring picks ConcVariant
  0 full ring (rotated by ConcStagger per ring)   1 ring with a gap of ConcGap bullets that moves each ring
  2 double ring: full ring + half-step ring at BulletSlowSpeed   3 flower: even bullets fast, odd bullets slow
Spiral (Evt_SpiralShot, SpiralShots shots): CastSpiral picks SpiralVariant
  0 two arms   1 four arms   2 counter-rotating (two arms each way)   3 three arms that turn back halfway
Radial -> barrage (CastRadial -> Evt_RadialWave, RadialWaves waves RadialInterval apart): every wave picks RadialVariant
  0 full circle (random offset)   1 aimed fan toward the player (FanCount within FanSpread)
  2 cross: 4 directions x 3 speeds   3 scatter: RadialCount random angles with random speeds (60-100 %)
More repeats: ConcRings 5 -> 8, SpiralShots 54 -> 90 (set here; also in the sheet).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, log, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreBullets]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreBulletsBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
ev = G.get_graph_editor(B.find_event_graph(core))
need('ConcVariant' not in [str(v) for v in B.list_member_variable_names(core)], 'already built')
INT, REAL = bb.T('int'), bb.T('real')
for n, t, d, e_ in (('ConcVariant', INT, 0, False), ('ConcGap', INT, 4, True), ('BulletSlowSpeed', REAL, 380, True),
                    ('SpiralVariant', INT, 0, False), ('RadialWaves', INT, 4, True), ('RadialInterval', REAL, 0.6, True),
                    ('RadialWave', INT, 0, False), ('RadialVariant', INT, 0, False), ('FanCount', INT, 9, True),
                    ('FanSpread', REAL, 70, True)):
    bb.add_var(core, ev, n, t, d, 'Core', editable=e_)
ev.add_custom_event_node('Evt_RadialWave')
B.compile_blueprint(core)
ev = G.get_graph_editor(B.find_event_graph(core))


def node_named(name):
    return [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == name][0]


def clear_event(name):
    start = node_named(name)
    seen, todo = set(), [start]
    while todo:
        n = todo.pop()
        for p in n.list_all_pins():
            for q in p.list_connected_pins():
                o = q.get_owning_node()
                if o.get_name() in seen or o.get_name() == start.get_name():
                    continue
                if o.get_class().get_name() in ('K2Node_CustomEvent', 'K2Node_Event'):
                    continue
                seen.add(o.get_name())
                todo.append(o)
    ev.remove_nodes([n for n in ev.list_all_nodes() if n.get_name() in seen])
    for p in start.list_all_pins():
        p.break_pin_links()
    return start


def fire(g, prev, prev_pin, angle, speed='BulletSpeed'):
    fa = g.call(BASE + '.FireAtAngle')
    link(prev, prev_pin, fa, 'execute')
    g.getv('CoreAttack', fa, 'Attack')
    if isinstance(speed, tuple):
        link(speed[0], speed[1], fa, 'Speed')
    else:
        g.getv(speed, fa, 'Speed')
    g.getv('BulletMaxDistance', fa, 'MaxDistance')
    g.getv('BulletHeight', fa, 'Height')
    link(angle[0], angle[1], fa, 'AngleOffset')
    return fa


def rand_set(g, prev, prev_pin, var, mx):
    s = g.set(var)
    link(prev, prev_pin, s, 'execute')
    link(g.pure(KML + 'RandomIntegerInRange', Min=0, Max=mx), 'ReturnValue', s, var)
    return s


def repeat(g, after, after_pin, idx, limit, event, interval):
    inc = g.set(idx)
    link(after, after_pin, inc, 'execute')
    ai = g.pure(KML + 'Add_IntInt', B=1)
    g.getv(idx, ai, 'A')
    link(ai, 'ReturnValue', inc, idx)
    lt = g.pure(KML + 'Less_IntInt')
    g.getv(idx, lt, 'A')
    g.getv(limit, lt, 'B')
    br = g.branch()
    chain(inc, br)
    link(lt, 'ReturnValue', br, 'Condition')
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(br, 'then', tm, 'execute')
    link(event, 'OutputDelegate', tm, 'Delegate')
    g.getv(interval, tm, 'Time')


def f(g, op, a, b):
    n = g.pure(KML + op)
    lits = []
    for pn, v in (('A', a), ('B', b)):
        if isinstance(v, tuple):
            link(v[0], v[1], n, pn)
        elif isinstance(v, str):
            g.getv(v, n, pn)
        else:
            lits.append((pn, v))
    for pn, v in lits:   # wildcard operators take literals only after a typed pin is linked
        bb.lit_later(n, pn, v)
    return (n, 'ReturnValue')


def to_d(g, src):
    c = g.pure(KML + 'Conv_IntToDouble')
    if isinstance(src, str):
        g.getv(src, c, 'InInt')
    else:
        link(src[0], src[1], c, 'InInt')
    return (c, 'ReturnValue')


def join(g, ends):
    j = g.branch()
    lit(j, 'Condition', True)
    for n, p in ends:
        link(n, p, j, 'execute')
    return j


# ---------------------------------------------------------------- Concentric
ring = clear_event('Evt_ConcRing')
g = GB(ev, 0, 0)
g._place(ring, True)
sv = rand_set(g, ring, 'then', 'ConcVariant', 3)
step = f(g, 'SafeDivide', 360.0, to_d(g, 'ConcCount'))
rot = f(g, 'Multiply_DoubleDouble', to_d(g, 'ConcIndex'), 'ConcStagger')
ends = []


def v_full(br, out):
    lp = bb.counted_loop(g, 'ConcCount', br, out)
    ang = f(g, 'Add_DoubleDouble', f(g, 'Multiply_DoubleDouble', to_d(g, (lp, 'Index')), step), rot)
    fire(g, lp, 'LoopBody', ang)
    ends.append((lp, 'Completed'))


def v_gap(br, out):
    lp = bb.counted_loop(g, 'ConcCount', br, out)
    start = f(g, 'Percent_IntInt', f(g, 'Multiply_IntInt', 'ConcIndex', 3), 'ConcCount')
    rel = f(g, 'Percent_IntInt', f(g, 'Add_IntInt', f(g, 'Subtract_IntInt', (lp, 'Index'), start), 'ConcCount'), 'ConcCount')
    keep = f(g, 'GreaterEqual_IntInt', rel, 'ConcGap')
    b = g.branch()
    link(lp, 'LoopBody', b, 'execute')
    link(keep[0], keep[1], b, 'Condition')
    ang = f(g, 'Add_DoubleDouble', f(g, 'Multiply_DoubleDouble', to_d(g, (lp, 'Index')), step), rot)
    fire(g, b, 'then', ang)
    ends.append((lp, 'Completed'))


def v_double(br, out):
    lp = bb.counted_loop(g, 'ConcCount', br, out)
    base = f(g, 'Add_DoubleDouble', f(g, 'Multiply_DoubleDouble', to_d(g, (lp, 'Index')), step), rot)
    a = fire(g, lp, 'LoopBody', base)
    half = f(g, 'Add_DoubleDouble', base, f(g, 'Multiply_DoubleDouble', step, 0.5))
    fire(g, a, 'then', half, 'BulletSlowSpeed')
    ends.append((lp, 'Completed'))


def v_flower(br, out):
    lp = bb.counted_loop(g, 'ConcCount', br, out)
    even = f(g, 'EqualEqual_IntInt', f(g, 'Percent_IntInt', (lp, 'Index'), 2), 0)
    spd = g.pure(KML + 'SelectFloat')
    g.getv('BulletSpeed', spd, 'A')
    g.getv('BulletSlowSpeed', spd, 'B')
    link(even[0], even[1], spd, 'bPickA')
    ang = f(g, 'Add_DoubleDouble', f(g, 'Multiply_DoubleDouble', to_d(g, (lp, 'Index')), step), rot)
    fire(g, lp, 'LoopBody', ang, (spd, 'ReturnValue'))
    ends.append((lp, 'Completed'))


head, _ = bb.int_dispatch(g, lambda: g.get('ConcVariant'), 'ConcVariant', [v_full, v_gap, v_double, v_flower])
chain(sv, head)
repeat(g, join(g, ends), 'then', 'ConcIndex', 'ConcRings', ring, 'ConcInterval')

# ---------------------------------------------------------------- Spiral
ed = bb.graph(core, 'CastSpiral')
sset = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_VariableSet' and 'SpiralShot' in bb.title(n)]
need(len(sset) == 1, 'CastSpiral SpiralShot set')
nxt = list(bb.pin(sset[0], 'then', True).list_connected_pins())
gc = GB(ed, sset[0].get_node_pos().x, sset[0].get_node_pos().y + 300)
bb.pin(sset[0], 'then', True).break_pin_links()
rv = rand_set(gc, sset[0], 'then', 'SpiralVariant', 3)
for q in nxt:
    link(rv, 'then', q.get_owning_node(), str(q.get_pin_name()))

shot = clear_event('Evt_SpiralShot')
g = GB(ev, 0, 1600)
g._place(shot, True)
v = g.get('SpiralVariant')
a4 = f(g, 'EqualEqual_IntInt', (v, 'SpiralVariant'), 1)
a3 = f(g, 'EqualEqual_IntInt', (v, 'SpiralVariant'), 3)
s1 = g.pure(KML + 'SelectInt', A=4, B=2)
link(a4[0], a4[1], s1, 'bPickA')
s2 = g.pure(KML + 'SelectInt', A=3)
link(s1, 'ReturnValue', s2, 'B')
link(a3[0], a3[1], s2, 'bPickA')
narms = (s2, 'ReturnValue')
half = f(g, 'Divide_IntInt', 'SpiralShots', 2)
back = f(g, 'Subtract_IntInt', f(g, 'Multiply_IntInt', half, 2), 'SpiralShot')
zig = g.pure(KML + 'SelectInt')
g.getv('SpiralShot', zig, 'A')
link(back[0], back[1], zig, 'B')
link(f(g, 'Less_IntInt', 'SpiralShot', half)[0], 'ReturnValue', zig, 'bPickA')
shot_i = g.pure(KML + 'SelectInt')
link(zig, 'ReturnValue', shot_i, 'A')
g.getv('SpiralShot', shot_i, 'B')
link(a3[0], a3[1], shot_i, 'bPickA')
base = f(g, 'Multiply_DoubleDouble', to_d(g, (shot_i, 'ReturnValue')), 'SpiralStep')
lp = g.macro('ForLoop')
chain(shot, lp)
lit(lp, 'FirstIndex', 0)
link(*f(g, 'Subtract_IntInt', narms, 1), lp, 'LastIndex')
armang = f(g, 'Multiply_DoubleDouble', to_d(g, (lp, 'Index')), f(g, 'SafeDivide', 360.0, to_d(g, narms)))
fa1 = fire(g, lp, 'LoopBody', f(g, 'Add_DoubleDouble', base, armang))
counter = f(g, 'EqualEqual_IntInt', 'SpiralVariant', 2)
cb = g.branch()
chain(fa1, cb)
link(counter[0], counter[1], cb, 'Condition')
mirror = f(g, 'Add_DoubleDouble', f(g, 'Multiply_DoubleDouble', base, -1.0), armang)
fire(g, cb, 'then', mirror)
repeat(g, lp, 'Completed', 'SpiralShot', 'SpiralShots', shot, 'SpiralInterval')

# ---------------------------------------------------------------- Radial -> barrage waves
ed = bb.graph(core, 'CastRadial')
entry = bb.entry_of(ed)
keep = {entry.get_name()}
ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_name() not in keep and n.get_class().get_name() != 'K2Node_FunctionResult'])
gc = GB(ed, 0, 0)
gc._place(entry, True)
sa = gc.set('CoreAttack')
chain(entry, sa)
link(entry, 'Attack', sa, 'CoreAttack')
sw = gc.set('RadialWave')
lit(sw, 'RadialWave', 0)
chain(sa, sw)
chain(sw, gc.call(CORE + '.Evt_RadialWave'))

rw = node_named('Evt_RadialWave')
g = GB(ev, 0, 3200)
g._place(rw, True)
sv = rand_set(g, rw, 'then', 'RadialVariant', 3)
rends = []


def r_circle(br, out):
    off = g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0)
    lp = bb.counted_loop(g, 'RadialCount', br, out)
    ang = bb.evenly(g, lp, 'Index', 'RadialCount', off)
    fire(g, lp, 'LoopBody', (ang, 'ReturnValue'))
    rends.append((lp, 'Completed'))


def r_fan(br, out):
    am = g.call(BASE + '.AimAtTarget')
    link(br, out, am, 'execute')
    lp = bb.counted_loop(g, 'FanCount', am)
    t = f(g, 'SafeDivide', to_d(g, (lp, 'Index')), to_d(g, f(g, 'Subtract_IntInt', 'FanCount', 1)))
    ang = f(g, 'Multiply_DoubleDouble', f(g, 'Subtract_DoubleDouble', t, 0.5), 'FanSpread')
    fire(g, lp, 'LoopBody', ang)
    rends.append((lp, 'Completed'))


def r_cross(br, out):
    rr = g.pure(KML + 'RandomIntegerInRange', Min=0, Max=1)
    off = f(g, 'Multiply_DoubleDouble', to_d(g, (rr, 'ReturnValue')), 45.0)
    lp = g.macro('ForLoop')
    link(br, out, lp, 'execute')
    lit(lp, 'FirstIndex', 0)
    lit(lp, 'LastIndex', 11)
    dir4 = f(g, 'Add_DoubleDouble', f(g, 'Multiply_DoubleDouble', to_d(g, f(g, 'Percent_IntInt', (lp, 'Index'), 4)), 90.0), off)
    tier = to_d(g, f(g, 'Divide_IntInt', (lp, 'Index'), 4))
    spd = f(g, 'Multiply_DoubleDouble', 'BulletSpeed', f(g, 'Subtract_DoubleDouble', 1.0, f(g, 'Multiply_DoubleDouble', tier, 0.2)))
    fire(g, lp, 'LoopBody', dir4, spd)
    rends.append((lp, 'Completed'))


def r_scatter(br, out):
    lp = bb.counted_loop(g, 'RadialCount', br, out)
    ang = (g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=360.0), 'ReturnValue')
    spd = f(g, 'Multiply_DoubleDouble', 'BulletSpeed', (g.pure(KML + 'RandomFloatInRange', Min=0.6, Max=1.0), 'ReturnValue'))
    fire(g, lp, 'LoopBody', ang, spd)
    rends.append((lp, 'Completed'))


head, _ = bb.int_dispatch(g, lambda: g.get('RadialVariant'), 'RadialVariant', [r_circle, r_fan, r_cross, r_scatter])
chain(sv, head)
repeat(g, join(g, rends), 'then', 'RadialWave', 'RadialWaves', rw, 'RadialInterval')
bb.check_pending()

B.compile_blueprint(core)
cdo = u.get_default_object(B.generated_class(core))
cdo.set_editor_property('ConcRings', 8)
cdo.set_editor_property('SpiralShots', 90)
gce = list(cdo.get_editor_property('GroggyCancelEvents'))
if u.Name('Evt_RadialWave') not in gce:
    cdo.set_editor_property('GroggyCancelEvents', gce + [u.Name('Evt_RadialWave')])
B.compile_blueprint(core)
need(not bb.errors(core), 'errors: ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
log('done')
