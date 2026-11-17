"""Unreal Editor Python (editor closed): wolf boss skill swap (2026-11-16, user '늑대 보스 참격 날리기 없애고 돌진할 때 한 돌진에
3개씩 날리는 거로', '도약할 때 충격파 날리는 거 도약에서 내리찍기로 옮겨 넣고 도넛 모양으로 넓어지는 거를 내리찍기에서 도약에 옮겨').

BP_Boss_Wolf only, in place (backup).
  ClawFrenzy removed from Attacks + skill gate (functions stay, unused).
  StartDash override: after the capsule change -> ForLoop DashSlashCount(3): FireSlash(Attack, (i - (n-1)/2) * DashSlashSpread 20).
  LandLeap: Branch(bPhase2).then ForLoop(FireShockwave) replaced by the expanding rings:
      RingCenter = floor, RingAttack = LeapAttack, RingIndex 1, warn ring 1 (LeapLandRadius .. 2x) for RingInterval -> Evt_LeapRing.
      Evt_LeapRing: ring k = k*w .. (k+1)*w (w = LeapLandRadius; ring 0 = the normal landing hit), flash, damage if the target is
      outside the inner edge, RingIndex+1 < RingCount(3) -> warn the next ring, timer RingInterval(0.4).
  GroundSlam: windup circle radius -> SlamHitRadius(250). Evt_GroundSlam rebuilt: flash circle -> DamageCircleAt(SlamCenter,
      SlamHitRadius) -> ForLoop ShockwaveCount: FireShockwave(SlamAttack, i*360/Count) -> SlamIndex+1 < SlamHits(2)
      -> warn circle (SlamInterval 0.6) -> timer -> Evt_GroundSlam.
  Groggy cancel list += Evt_LeapRing.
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

bb.TAG[0] = '[WolfSwap]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfSwapBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
ATTACK_T = bb.pin(bb.entry_of(bb.graph(base_bp, 'FireProjectile')), 'Attack', True).get_pin_type()
VEC = bb.struct_t(u.Vector.static_struct())
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
WOLF = bb.cls_path(wolf)
need('RingCount' not in [str(v) for v in B.list_member_variable_names(wolf)], 'already built')
ev = G.get_graph_editor(B.find_event_graph(wolf))
for n, t, d, e_ in (('RingCount', bb.T('int'), 3, True), ('RingInterval', bb.T('real'), 0.4, True), ('RingIndex', bb.T('int'), 0, False),
                    ('RingCenter', VEC, '', False), ('RingAttack', ATTACK_T, '', False), ('SlamHitRadius', bb.T('real'), 250, True),
                    ('DashSlashCount', bb.T('int'), 3, True), ('DashSlashSpread', bb.T('real'), 20, True)):
    bb.add_var(wolf, ev, n, t, d, 'Wolf', editable=e_)
ev.add_custom_event_node('Evt_LeapRing')
B.compile_blueprint(wolf)


def is_exec(n):
    return 'execute' in bb.input_pins(n) or 'then' in bb.output_pins(n)


def ops(g):
    def op(name, a, b):
        n = g.pure(KML + name)
        lits = []
        for pn, v in (('A', a), ('B', b)):
            if isinstance(v, tuple):
                link(v[0], v[1], n, pn)
            elif isinstance(v, str):
                g.getv(v, n, pn)
            else:
                lits.append((pn, v))
        for pn, v in lits:
            bb.lit_later(n, pn, v)
        return (n, 'ReturnValue')
    return op


def timer(g, prev, prev_pin, event_name, time_var):
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(prev, prev_pin, tm, 'execute')
    cd = g.node(g.find_action('createevent'), False)
    B.set_create_delegate_function(cd, event_name)
    link(cd, 'OutputDelegate', tm, 'Delegate')
    g.getv(time_var, tm, 'Time')
    return tm


def downstream_remove(ed, start_nodes, keep=()):
    """remove exec nodes reachable from start_nodes' outputs + their private pure inputs."""
    keep = {k.get_name() for k in keep}
    down, stack = set(), list(start_nodes)
    while stack:
        n = stack.pop()
        for pn in bb.output_pins(n):
            for q in bb.pin(n, pn, True).list_connected_pins():
                c = q.get_owning_node()
                if c.get_name() not in down and c.get_name() not in keep and is_exec(c):
                    down.add(c.get_name())
                    stack.append(c)
    byname = {n.get_name(): n for n in ed.list_all_nodes()}
    pure, stack = set(), [byname[k] for k in down]
    while stack:
        n = stack.pop()
        for pn in bb.input_pins(n):
            for q in bb.pin(n, pn).list_connected_pins():
                c = q.get_owning_node()
                if c.get_name() in down or c.get_name() in pure or c.get_name() in keep or is_exec(c):
                    continue
                pure.add(c.get_name())
                stack.append(c)
    ed.remove_nodes([byname[k] for k in down | pure])
    return len(down), len(pure)


# ---------------------------------------------------------------- Evt_LeapRing (expanding rings)
ev = G.get_graph_editor(B.find_event_graph(wolf))
er = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_LeapRing'][0]
g = GB(ev, 0, 0)
er.set_node_pos(u.IntPoint(g.x, g.y))
op = ops(g)
kd = g.pure(KML + 'Conv_IntToDouble')
g.getv('RingIndex', kd, 'InInt')
inner = op('Multiply_DoubleDouble', (kd, 'ReturnValue'), 'LeapLandRadius')
outer = op('Add_DoubleDouble', inner, 'LeapLandRadius')
fl = bb.show_tele(g, er, 'then', WOLF, 1, location='RingCenter', radius=outer, inner=inner, duration=0.01, hold=0.2, color='orange')
iv = g.macro('IsValid')
chain(fl, iv, 'then', 'exec')
g.getv('TargetActor', iv, 'InputObject')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
dist = g.pure(KML + 'Vector_Distance2D')
link(tl, 'ReturnValue', dist, 'V1')
g.getv('RingCenter', dist, 'V2')
outside = op('GreaterEqual_DoubleDouble', (dist, 'ReturnValue'), inner)
b1 = g.branch()
link(iv, 'Is Valid', b1, 'execute')
link(outside[0], outside[1], b1, 'Condition')
dc = g.call(BASE + '.DamageCircleAt')
link(b1, 'then', dc, 'execute')
g.getv('RingAttack', dc, 'Attack')
g.getv('RingCenter', dc, 'Location')
link(outer[0], outer[1], dc, 'Radius')
inc = g.set('RingIndex')
nx = g.pure(KML + 'Add_IntInt', B=1)
g.getv('RingIndex', nx, 'A')
link(nx, 'ReturnValue', inc, 'RingIndex')
for src, pn in ((dc, 'then'), (b1, 'else'), (iv, 'Is Not Valid')):
    link(src, pn, inc, 'execute')
more = g.pure(KML + 'Less_IntInt')
g.getv('RingIndex', more, 'A')
g.getv('RingCount', more, 'B')
b2 = g.branch()
chain(inc, b2)
link(more, 'ReturnValue', b2, 'Condition')
kd2 = g.pure(KML + 'Conv_IntToDouble')
g.getv('RingIndex', kd2, 'InInt')
in2 = op('Multiply_DoubleDouble', (kd2, 'ReturnValue'), 'LeapLandRadius')
out2 = op('Add_DoubleDouble', in2, 'LeapLandRadius')
wn = bb.show_tele(g, b2, 'then', WOLF, 1, location='RingCenter', radius=out2, inner=in2, duration='RingInterval', hold=0.05, color='red')
timer(g, wn, 'then', 'Evt_LeapRing', 'RingInterval')

# ---------------------------------------------------------------- LandLeap: shockwave loop -> start rings
ll = bb.graph(wolf, 'LandLeap')
loops = [n for n in ll.list_all_nodes() if bb.title(n).splitlines()[0].strip() == 'For Loop'
         and any('FireShockwave' in bb.title(q.get_owning_node()) for q in bb.pin(n, 'LoopBody', True).list_connected_pins())]
need(len(loops) == 1, 'LandLeap shockwave loop')
lp = loops[0]
ins = list(bb.pin(lp, 'execute').list_connected_pins())
done_to = list(bb.pin(lp, 'Completed', True).list_connected_pins())
need(ins and done_to, 'shockwave loop links')
p = lp.get_node_pos()
bodies = [q.get_owning_node() for q in bb.pin(lp, 'LoopBody', True).list_connected_pins()]
downstream_remove(ll, [lp], keep=[d.get_owning_node() for d in done_to])
byname = {n.get_name(): n for n in ll.list_all_nodes()}
# remove the loop itself + its pure inputs
rem, stack = {lp.get_name()}, [lp]
while stack:
    n = stack.pop()
    for pn in bb.input_pins(n):
        for q in bb.pin(n, pn).list_connected_pins():
            c = q.get_owning_node()
            if not is_exec(c) and c.get_name() not in rem:
                rem.add(c.get_name())
                stack.append(c)
ll.remove_nodes([byname[k] for k in rem if k in byname])
g = GB(ll, p.x, p.y)
op = ops(g)
sc = g.set('RingCenter')
link(g.pure(BASE + '.GetFloorLocation', Offset=0.0), 'Location', sc, 'RingCenter')
for q in ins:
    link(q.get_owning_node(), str(q.get_pin_name()), sc, 'execute')
sa = g.set('RingAttack')
chain(sc, sa)
g.getv('LeapAttack', sa, 'RingAttack')
si = g.set('RingIndex')
lit(si, 'RingIndex', 1)
chain(sa, si)
o2 = op('Multiply_DoubleDouble', 'LeapLandRadius', 2.0)
w1 = bb.show_tele(g, si, 'then', WOLF, 1, location='RingCenter', radius=o2, inner='LeapLandRadius', duration='RingInterval', hold=0.05,
                  color='red')
tm = timer(g, w1, 'then', 'Evt_LeapRing', 'RingInterval')
for q in done_to:
    link(tm, 'then', q.get_owning_node(), str(q.get_pin_name()))

# ---------------------------------------------------------------- GroundSlam: circle + shockwaves, SlamHits times
ws = bb.graph(wolf, 'OnAttackWindupStart')
divs = [n for n in ws.list_all_nodes() if 'SafeDivide' in bb.title(n).replace(' ', '') or bb.title(n).strip().startswith('/')]
tgt = None
for n in ws.list_all_nodes():
    if 'ShowBossTele' not in bb.title(n):
        continue
    for q in bb.pin(n, 'Radius').list_connected_pins():
        src = q.get_owning_node()
        if 'SlamRadius' in str([bb.title(x.get_owning_node()) for pn in bb.input_pins(src) for x in bb.pin(src, pn).list_connected_pins()]):
            tgt = (n, src)
need(tgt, 'slam windup radius node')
bb.pin(tgt[0], 'Radius').break_pin_links()
p = tgt[0].get_node_pos()
gg = GB(ws, p.x - 300, p.y + 200)
gg.getv('SlamHitRadius', tgt[0], 'Radius')
ev = G.get_graph_editor(B.find_event_graph(wolf))
es = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_GroundSlam'][0]
log('slam removed ' + str(downstream_remove(ev, [es])))
p = es.get_node_pos()
g = GB(ev, p.x + 320, p.y)
op = ops(g)
fl = bb.show_tele(g, es, 'then', WOLF, 0, location='SlamCenter', radius='SlamHitRadius', duration=0.01, hold=0.2, color='orange')
dc = g.call(BASE + '.DamageCircleAt')
chain(fl, dc)
g.getv('SlamAttack', dc, 'Attack')
g.getv('SlamCenter', dc, 'Location')
g.getv('SlamHitRadius', dc, 'Radius')
lp = g.macro('ForLoop')
link(dc, 'then', lp, 'execute')
lit(lp, 'FirstIndex', 0)
last = op('Subtract_IntInt', 'ShockwaveCount', 1)
link(last[0], last[1], lp, 'LastIndex')
idd = g.pure(KML + 'Conv_IntToDouble')
link(lp, 'Index', idd, 'InInt')
cnt = g.pure(KML + 'Conv_IntToDouble')
g.getv('ShockwaveCount', cnt, 'InInt')
ang = op('Multiply_DoubleDouble', (idd, 'ReturnValue'), op('SafeDivide', 360.0, (cnt, 'ReturnValue')))
fs = g.call(WOLF + '.FireShockwave')
link(lp, 'LoopBody', fs, 'execute')
g.getv('SlamAttack', fs, 'Attack')
link(ang[0], ang[1], fs, 'AngleOffset')
inc = g.set('SlamIndex')
nx = g.pure(KML + 'Add_IntInt', B=1)
g.getv('SlamIndex', nx, 'A')
link(nx, 'ReturnValue', inc, 'SlamIndex')
link(lp, 'Completed', inc, 'execute')
more = g.pure(KML + 'Less_IntInt')
g.getv('SlamIndex', more, 'A')
g.getv('SlamHits', more, 'B')
b2 = g.branch()
chain(inc, b2)
link(more, 'ReturnValue', b2, 'Condition')
wn = bb.show_tele(g, b2, 'then', WOLF, 0, location='SlamCenter', radius='SlamHitRadius', duration='SlamInterval', hold=0.05,
                  color='red')
timer(g, wn, 'then', 'Evt_GroundSlam', 'SlamInterval')

# ---------------------------------------------------------------- StartDash: 3 slashes per dash
sd = bb.graph(wolf, 'StartDash')
se = bb.entry_of(sd)
tail = [n for n in sd.list_all_nodes() if 'SetCollisionResponseToChannel' in bb.title(n).replace(' ', '')]
need(len(tail) == 1, 'StartDash tail')
p = tail[0].get_node_pos()
g = GB(sd, p.x + 360, p.y)
op = ops(g)
lp = g.macro('ForLoop')
link(tail[0], 'then', lp, 'execute')
lit(lp, 'FirstIndex', 0)
last = op('Subtract_IntInt', 'DashSlashCount', 1)
link(last[0], last[1], lp, 'LastIndex')
idd = g.pure(KML + 'Conv_IntToDouble')
link(lp, 'Index', idd, 'InInt')
cnt = g.pure(KML + 'Conv_IntToDouble')
g.getv('DashSlashCount', cnt, 'InInt')
mid = op('Multiply_DoubleDouble', op('Subtract_DoubleDouble', (cnt, 'ReturnValue'), 1.0), 0.5)
ang = op('Multiply_DoubleDouble', op('Subtract_DoubleDouble', (idd, 'ReturnValue'), mid), 'DashSlashSpread')
fs = g.call(WOLF + '.FireSlash')
link(lp, 'LoopBody', fs, 'execute')
link(se, 'Attack', fs, 'Attack')
link(ang[0], ang[1], fs, 'AngleOffset')
bb.check_pending()
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors: ' + str(bb.errors(wolf)))

# ---------------------------------------------------------------- defaults: drop ClawFrenzy, cancel list
cdo = u.get_default_object(B.generated_class(wolf))
cdo.set_editor_property('Attacks', [a for a in cdo.get_editor_property('Attacks') if str(a.get_editor_property('AttackId')) != 'ClawFrenzy'])
ids = [str(x) for x in cdo.get_editor_property('SkillIds')]
if 'ClawFrenzy' in ids:
    i = ids.index('ClawFrenzy')
    for var in ('SkillIds', 'SkillFirstDelays', 'SkillLocks'):
        arr = list(cdo.get_editor_property(var))
        arr.pop(i)
        cdo.set_editor_property(var, arr)
names = [str(x) for x in cdo.get_editor_property('GroggyCancelEvents')]
if 'Evt_LeapRing' not in names:
    cdo.set_editor_property('GroggyCancelEvents', [u.Name(x) for x in names + ['Evt_LeapRing']])
cdo.set_editor_property('SlamHits', 2)
cdo.set_editor_property('SlamInterval', 0.6)
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors 2: ' + str(bb.errors(wolf)))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
u.log_warning(f"[WolfSwap] done attacks={[str(a.get_editor_property('AttackId')) for a in cdo.get_editor_property('Attacks')]} "
              f"skills={[str(x) for x in cdo.get_editor_property('SkillIds')]} shockwaves={cdo.get_editor_property('ShockwaveCount')} backup {bk}")
