"""Unreal Editor Python (editor closed): wolf boss ground slam = expanding shockwave rings (2026-11-15, user sketch
'늑대 내리찍기가 이런 느낌으로 충격이 퍼지게': warn small circle -> hit it + warn next ring -> hit that + warn next -> hit outer).

BP_Boss_Wolf only, in place (backup).
  ring width w = SlamRadius / SlamHits (SlamHits = number of rings), ring k = distance k*w .. (k+1)*w from SlamCenter.
  Windup telegraph (OnAttackWindupStart GroundSlam circle): radius SlamRadius -> w (= ring 0).
  CastGroundSlam: SlamCenter = GetFloorLocation, SlamAttack, SlamIndex 0 -> Evt_GroundSlam.
  Evt_GroundSlam (rebuilt): k = SlamIndex -> flash ring k (orange, 0.2 s) -> Branch(dist(Target, center) >= k*w)
     -> DamageCircleAt(center, (k+1)*w) -> SlamIndex+1 -> Branch(SlamIndex < SlamHits)
     -> warn ring SlamIndex (red, Duration SlamInterval) -> timer SlamInterval -> Evt_GroundSlam.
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

bb.TAG[0] = '[WolfSlamWave]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfSlamWaveBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
WOLF = bb.cls_path(wolf)
need('SlamCenter' not in [str(v) for v in B.list_member_variable_names(wolf)], 'already built')
VEC = bb.struct_t(u.Vector.static_struct())
ev = G.get_graph_editor(B.find_event_graph(wolf))
bb.add_var(wolf, ev, 'SlamCenter', VEC, '', 'Wolf', editable=False)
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


# ---------------------------------------------------------------- windup circle = ring 0
ws = bb.graph(wolf, 'OnAttackWindupStart')
gets = [n for n in ws.list_all_nodes() if 'SlamRadius' in bb.title(n).replace(' ', '') and not bb.input_pins(n)]
u.log_warning('[WSW] windup gets ' + str([bb.title(n) for n in ws.list_all_nodes() if 'Slam' in bb.title(n)]))
need(gets, 'windup Get SlamRadius')
done_w = []
for gnode in gets:
    targets = [q for pp in gnode.list_all_pins() for q in pp.list_connected_pins()]
    desc = [bb.title(q.get_owning_node()).splitlines()[0] + '.' + str(q.get_pin_name()) for q in targets]
    u.log_warning('[WSW] getter -> ' + str(desc))
    if not targets or not all('Tele' in d and d.endswith('.Radius') for d in desc):
        continue
    p = gnode.get_node_pos()
    g = GB(ws, p.x, p.y + 120)
    op = ops(g)
    hd = g.pure(KML + 'Conv_IntToDouble')
    g.getv('SlamHits', hd, 'InInt')
    w0 = op('SafeDivide', 'SlamRadius', (hd, 'ReturnValue'))
    bb.pin(gnode, bb.output_pins(gnode)[0], True).break_pin_links()
    for q in targets:
        link(w0[0], w0[1], q.get_owning_node(), str(q.get_pin_name()))
    ws.remove_nodes([gnode])
    done_w += desc
need(done_w, 'no telegraph radius getter')

# ---------------------------------------------------------------- CastGroundSlam: remember the center
cg = bb.graph(wolf, 'CastGroundSlam')
ce = bb.entry_of(cg)
nxt = list(bb.pin(ce, 'then', True).list_connected_pins())
need(len(nxt) == 1, 'CastGroundSlam chain')
p = ce.get_node_pos()
g = GB(cg, p.x + 100, p.y - 300)
sc = g.set('SlamCenter')
link(g.pure(BASE + '.GetFloorLocation', Offset=0.0), 'Location', sc, 'SlamCenter')
bb.pin(ce, 'then', True).break_pin_links()
link(ce, 'then', sc, 'execute')
link(sc, 'then', nxt[0].get_owning_node(), str(nxt[0].get_pin_name()))

# ---------------------------------------------------------------- Evt_GroundSlam rebuilt
ev = G.get_graph_editor(B.find_event_graph(wolf))
evn = [n for n in ev.list_all_nodes() if bb.title(n).splitlines()[0].strip() == 'Evt_GroundSlam']
need(len(evn) == 1, 'Evt_GroundSlam')
evn = evn[0]
down, stack = set(), [evn]
while stack:
    n = stack.pop()
    for pn in bb.output_pins(n):
        for q in bb.pin(n, pn, True).list_connected_pins():
            c = q.get_owning_node()
            if c.get_name() not in down and c.get_name() != evn.get_name() and is_exec(c):
                down.add(c.get_name())
                stack.append(c)
byname = {n.get_name(): n for n in ev.list_all_nodes()}
pure, stack = set(), [byname[k] for k in down]
while stack:
    n = stack.pop()
    for pn in bb.input_pins(n):
        for q in bb.pin(n, pn).list_connected_pins():
            c = q.get_owning_node()
            if c.get_name() in down or c.get_name() in pure or is_exec(c) or c.get_name() == evn.get_name():
                continue
            pure.add(c.get_name())
            stack.append(c)
log(f'removing {len(down)} exec + {len(pure)} pure nodes after Evt_GroundSlam')
ev.remove_nodes([byname[k] for k in down | pure])
p = evn.get_node_pos()
g = GB(ev, p.x + 320, p.y)
op = ops(g)
hd = g.pure(KML + 'Conv_IntToDouble')
g.getv('SlamHits', hd, 'InInt')
w = op('SafeDivide', 'SlamRadius', (hd, 'ReturnValue'))
kd = g.pure(KML + 'Conv_IntToDouble')
g.getv('SlamIndex', kd, 'InInt')
inner = op('Multiply_DoubleDouble', (kd, 'ReturnValue'), w)
outer = op('Add_DoubleDouble', inner, w)
fl = bb.show_tele(g, evn, 'then', WOLF, 1, location='SlamCenter', radius=outer, inner=inner, duration=0.01, hold=0.2,
                  color='orange')
iv = g.macro('IsValid')
chain(fl, iv, 'then', 'exec')
g.getv('TargetActor', iv, 'InputObject')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
dist = g.pure(KML + 'Vector_Distance2D')
link(tl, 'ReturnValue', dist, 'V1')
g.getv('SlamCenter', dist, 'V2')
outside = op('GreaterEqual_DoubleDouble', (dist, 'ReturnValue'), inner)
b1 = g.branch()
link(iv, 'Is Valid', b1, 'execute')
link(outside[0], outside[1], b1, 'Condition')
dc = g.call(BASE + '.DamageCircleAt')
link(b1, 'then', dc, 'execute')
g.getv('SlamAttack', dc, 'Attack')
g.getv('SlamCenter', dc, 'Location')
link(outer[0], outer[1], dc, 'Radius')
inc = g.set('SlamIndex')
nx = g.pure(KML + 'Add_IntInt', B=1)
g.getv('SlamIndex', nx, 'A')
link(nx, 'ReturnValue', inc, 'SlamIndex')
for src, pn in ((dc, 'then'), (b1, 'else'), (iv, 'Is Not Valid')):
    link(src, pn, inc, 'execute')
more = g.pure(KML + 'Less_IntInt')
g.getv('SlamIndex', more, 'A')
g.getv('SlamHits', more, 'B')
b2 = g.branch()
chain(inc, b2)
link(more, 'ReturnValue', b2, 'Condition')
kd2 = g.pure(KML + 'Conv_IntToDouble')
g.getv('SlamIndex', kd2, 'InInt')
in2 = op('Multiply_DoubleDouble', (kd2, 'ReturnValue'), w)
out2 = op('Add_DoubleDouble', in2, w)
wn = bb.show_tele(g, b2, 'then', WOLF, 1, location='SlamCenter', radius=out2, inner=in2, duration='SlamInterval', hold=0.05,
                  color='red')
tm = g.call(KSL + 'K2_SetTimerDelegate')
chain(wn, tm)
cd = g.node(g.find_action('createevent'), False)
B.set_create_delegate_function(cd, 'Evt_GroundSlam')
link(cd, 'OutputDelegate', tm, 'Delegate')
g.getv('SlamInterval', tm, 'Time')
bb.check_pending()
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors: ' + str(bb.errors(wolf)))
cdo = u.get_default_object(B.generated_class(wolf))
cdo.set_editor_property('SlamHits', 3)
cdo.set_editor_property('SlamInterval', 0.5)
B.compile_blueprint(wolf)
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
u.log_warning(f"[WolfSlamWave] done SlamRadius {cdo.get_editor_property('SlamRadius')} rings 3 interval 0.5, backup {bk}")
