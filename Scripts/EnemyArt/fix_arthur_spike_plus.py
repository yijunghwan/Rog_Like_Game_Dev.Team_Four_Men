"""Unreal Editor Python (editor closed): Arthur sword spike = + shape of circles (2026-11-16, user '검 솟구치게 하는 거는 원을 +자로
연결해서 범위 좀 넓게').

BP_Boss_Arthur only, in place (backup). Re-run after setup_boss_addons.py.
  New function SpikePlus(Center) -> Points: center + SpikeArmCount (2) circles in each of +X, -X, +Y, -Y, SpikeArmStep (270) apart.
  Evt_SpikeMark: the single circle warning -> ForEach SpikePlus(player position) ShowBossTele circle (SpikeRadius, SpikeWarn).
  Evt_SpikeHit: the single DamageCircleAt -> ForEach SpikePlus(mark): target within SpikeRadius of any circle -> bSpikeInside
               -> after the loop DamageCircleAt(target position) once -> the old repeat.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, ARR, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SpikePlus]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SpikePlusBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
VEC = bb.struct_t(u.Vector.static_struct())
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ART = bb.cls_path(art)
need(not G.get_graph_editor_by_name(art, 'SpikePlus'), 'already built')
ev = G.get_graph_editor(B.find_event_graph(art))
for n, t, d, e_ in (('SpikeArmCount', bb.T('int'), 2, True), ('SpikeArmStep', bb.T('real'), 270, True),
                    ('SpikePlusPts', B.get_array_type(VEC), '', False), ('bSpikeInside', bb.T('bool'), 'false', False)):
    bb.add_var(art, ev, n, t, d, 'Arthur', editable=e_)
bb.new_function(art, 'SpikePlus', (('Center', VEC),), (('Points', B.get_array_type(VEC)),))
B.compile_blueprint(art)

# ---------------------------------------------------------------- SpikePlus
ed = bb.graph(art, 'SpikePlus')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
cl = g.call(ARR + 'Array_Clear')
chain(e, cl)
g.getv('SpikePlusPts', cl, 'TargetArray')
a0 = g.call(ARR + 'Array_Add')
chain(cl, a0)
g.getv('SpikePlusPts', a0, 'TargetArray')
link(e, 'Center', a0, 'NewItem')
lp = g.macro('ForLoop')
link(a0, 'then', lp, 'execute')
lit(lp, 'FirstIndex', 1)
g.getv('SpikeArmCount', lp, 'LastIndex')
kd = g.pure(KML + 'Conv_IntToDouble')
link(lp, 'Index', kd, 'InInt')
dist = g.pure(KML + 'Multiply_DoubleDouble')
link(kd, 'ReturnValue', dist, 'A')
g.getv('SpikeArmStep', dist, 'B')
prev = (lp, 'LoopBody')
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    dv = g.pure(KML + 'MakeVector', X=float(dx), Y=float(dy), Z=0.0)
    off = g.pure(KML + 'Multiply_VectorFloat')
    link(dv, 'ReturnValue', off, 'A')
    link(dist, 'ReturnValue', off, 'B')
    pt = g.pure(KML + 'Add_VectorVector')
    link(e, 'Center', pt, 'A')
    link(off, 'ReturnValue', pt, 'B')
    ad = g.call(ARR + 'Array_Add')
    link(prev[0], prev[1], ad, 'execute')
    g.getv('SpikePlusPts', ad, 'TargetArray')
    link(pt, 'ReturnValue', ad, 'NewItem')
    prev = (ad, 'then')
ret = g._place(bb.result_of(ed), True)
link(lp, 'Completed', ret, 'execute')
g.getv('SpikePlusPts', ret, 'Points')
B.compile_blueprint(art)


def by_radius(ed, kind):
    out = []
    for n in ed.list_all_nodes():
        if kind not in bb.title(n).replace(' ', ''):
            continue
        srcs = [bb.title(q.get_owning_node()) for q in bb.pin(n, 'Radius').list_connected_pins()]
        if any('SpikeRadius' in s.replace(' ', '') for s in srcs):
            out.append(n)
    return out


ev = G.get_graph_editor(B.find_event_graph(art))
# ---------------------------------------------------------------- Evt_SpikeMark: + warnings
te = by_radius(ev, 'ShowBossTele')
need(len(te) == 1, 'spike telegraph')
te = te[0]
ins = list(bb.pin(te, 'execute').list_connected_pins())
outs = list(bb.pin(te, 'then', True).list_connected_pins())
loc_src = bb.pin(te, 'Location').list_connected_pins()[0]
p = te.get_node_pos()
g = GB(ev, p.x, p.y + 500)
sp = g.call(ART + '.SpikePlus')
for q in ins:
    link(q.get_owning_node(), str(q.get_pin_name()), sp, 'execute')
link(loc_src.get_owning_node(), str(loc_src.get_pin_name()), sp, 'Center')
fe = g.macro('ForEachLoop')
chain(sp, fe, 'then', 'Exec')
link(sp, 'Points', fe, 'Array')
bb.pin(te, 'execute').break_pin_links()
bb.pin(te, 'Location').break_pin_links()
link(fe, 'LoopBody', te, 'execute')
link(fe, 'Array Element', te, 'Location')
bb.pin(te, 'then', True).break_pin_links()
for q in outs:
    link(fe, 'Completed', q.get_owning_node(), str(q.get_pin_name()))

# ---------------------------------------------------------------- Evt_SpikeHit: inside any circle -> one hit
dc = by_radius(ev, 'DamageCircleAt')
need(len(dc) == 1, 'spike damage')
dc = dc[0]
ins = list(bb.pin(dc, 'execute').list_connected_pins())
outs = list(bb.pin(dc, 'then', True).list_connected_pins())
loc_src = bb.pin(dc, 'Location').list_connected_pins()[0]
p = dc.get_node_pos()
g = GB(ev, p.x, p.y + 500)
f0 = g.set('bSpikeInside')
lit(f0, 'bSpikeInside', False)
for q in ins:
    link(q.get_owning_node(), str(q.get_pin_name()), f0, 'execute')
sp = g.call(ART + '.SpikePlus')
chain(f0, sp)
link(loc_src.get_owning_node(), str(loc_src.get_pin_name()), sp, 'Center')
fe = g.macro('ForEachLoop')
chain(sp, fe, 'then', 'Exec')
link(sp, 'Points', fe, 'Array')
iv = g.macro('IsValid')
link(fe, 'LoopBody', iv, 'exec')
g.getv('TargetActor', iv, 'InputObject')
tl = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl, 'self')
d2 = g.pure(KML + 'Vector_Distance2D')
link(tl, 'ReturnValue', d2, 'V1')
link(fe, 'Array Element', d2, 'V2')
le = g.pure(KML + 'LessEqual_DoubleDouble')
link(d2, 'ReturnValue', le, 'A')
g.getv('SpikeRadius', le, 'B')
b1 = g.branch()
link(iv, 'Is Valid', b1, 'execute')
link(le, 'ReturnValue', b1, 'Condition')
f1 = g.set('bSpikeInside')
lit(f1, 'bSpikeInside', True)
link(b1, 'then', f1, 'execute')
b2 = g.branch()
link(fe, 'Completed', b2, 'execute')
g.getv('bSpikeInside', b2, 'Condition')
bb.pin(dc, 'execute').break_pin_links()
bb.pin(dc, 'Location').break_pin_links()
link(b2, 'then', dc, 'execute')
tl2 = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
g.getv('TargetActor', tl2, 'self')
link(tl2, 'ReturnValue', dc, 'Location')
for q in outs:
    link(b2, 'else', q.get_owning_node(), str(q.get_pin_name()))
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors: ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[SpikePlus] done, backup {bk}')
