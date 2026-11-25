"""Unreal Editor Python (editor closed): Arthur, 2026-11-25 user requests.
 1 '아서 레이저가 시작 피벗을 아서 손 높이까지는 와야할거 같아': BP_ArthurBeam VisLift / VisForward (cm, art only - the damage
   line stays at Origin): BeamVis location = Origin + (VisLift along screen-up = world +X) + Dir x VisForward (+ half length when
   centred). SetBeamVisOffset(Lift, Forward) called after the energy beam's SetBeamArt with the review composite placement
   (body centre 44 px up, beam 35 px in front -> 137.5 / 109 cm); the emitter FX moved to the same hand height.
 2 '회전 베기할 때 ... 각 벨 때마다 오크 공격처럼 전진 ... 이동거리가 좀 길게': Evt_WhirlHit after the damage ->
   LaunchCharacter(self, toward the player x WhirlLungeSpeed 2400, XY override) (one lunge per slash); the old steady walk
   WhirlSpeed is set to 0 in Excel.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[Fix1125j]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/Fix1125jBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for r in ('Final/BP_ArthurBeam', 'Final/BP_Boss_Arthur'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{r}.uasset', bk)
ACT = '/Script/Engine.Actor.'
done = []


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def finish(bp, rel):
    bb.check_pending()
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors ' + str(bb.errors(bp)))
    need(A.save_loaded_asset(bp, False), 'save ' + rel)


# 1 beam art offset
beam = bb.load(BPS + 'Final/BP_ArthurBeam')
BEAM = bb.cls_path(beam)
ev = G.get_graph_editor(B.find_event_graph(beam))
need('VisLift' not in [str(v) for v in B.list_member_variable_names(beam)], 'already built')
REAL = bb.T('real')
bb.add_var(beam, ev, 'VisLift', REAL, 0.0, 'Beam', editable=True)
bb.add_var(beam, ev, 'VisForward', REAL, 0.0, 'Beam', editable=True)
bb.new_function(beam, 'SetBeamVisOffset', (('Lift', REAL), ('Forward', REAL)))
B.compile_blueprint(beam)
ed = bb.graph(beam, 'SetBeamVisOffset')
g = GB(ed, 0, 0)
e = g._place(bb.entry_of(ed), True)
s1 = g.set('VisLift')
link(e, 'Lift', s1, 'VisLift')
chain(e, s1)
s2 = g.set('VisForward')
link(e, 'Forward', s2, 'VisForward')
chain(s1, s2)
ev = G.get_graph_editor(B.find_event_graph(beam))
wl = [n for n in ev.list_all_nodes() if 'SetWorldLocation' in t(n) and any('BeamVis' in t(q.get_owning_node()) for q in bb.pin(n, 'self').list_connected_pins())]
need(len(wl) == 1, 'BeamVis location')
src = bb.pin(wl[0], 'NewLocation').list_connected_pins()[0]
bb.pin(wl[0], 'NewLocation').break_pin_links()
g = GB(ev, wl[0].get_node_pos().x - 400, wl[0].get_node_pos().y + 300)
lift = g.pure(KML + 'MakeVector', Y=0.0, Z=0.0)
g.getv('VisLift', lift, 'X')
fw = g.pure(KML + 'Multiply_VectorFloat')
g.getv('Dir', fw, 'A')
g.getv('VisForward', fw, 'B')
a1 = g.pure(KML + 'Add_VectorVector')
link(src.get_owning_node(), str(src.get_pin_name()), a1, 'A')
link(lift, 'ReturnValue', a1, 'B')
a2 = g.pure(KML + 'Add_VectorVector')
link(a1, 'ReturnValue', a2, 'A')
link(fw, 'ReturnValue', a2, 'B')
link(a2, 'ReturnValue', wl[0], 'NewLocation')
finish(beam, 'arthur beam')
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ed = bb.graph(art, 'CastEnergyBeam')
sb = [n for n in ed.list_all_nodes() if t(n) == 'SetBeamArt']
need(len(sb) == 1, 'energy SetBeamArt')
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sb[0], 'then', True).list_connected_pins()]
bb.pin(sb[0], 'then', True).break_pin_links()
g = GB(ed, sb[0].get_node_pos().x + 320, sb[0].get_node_pos().y - 300)
so = g.call(BEAM + '.SetBeamVisOffset', Lift=44 * 3.125, Forward=35 * 3.125)
tgt = bb.pin(sb[0], 'self').list_connected_pins()[0]
link(tgt.get_owning_node(), str(tgt.get_pin_name()), so, 'self')
chain(sb[0], so)
for n, pn in nxt:
    link(so, 'then', n, pn)
for n in ed.list_all_nodes():
    if 'SpawnBodyFX' in t(n) and 'BeamEmitter' in str(bb.pin(n, 'LoopFB').get_pin_value()):
        lit(n, 'OffsetY', 44 * 3.125)
done.append('energy beam art from the hand')

# 2 whirl lunge per slash
ev = G.get_graph_editor(B.find_event_graph(art))
if 'WhirlLungeSpeed' not in [str(v) for v in B.list_member_variable_names(art)]:
    bb.add_var(art, ev, 'WhirlLungeSpeed', REAL, 2400.0, 'Arthur', editable=True)
    B.compile_blueprint(art)
    ev = G.get_graph_editor(B.find_event_graph(art))
wh = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_CustomEvent' and bb.title(n).splitlines()[0].strip() == 'Evt_WhirlHit']
need(len(wh) == 1, 'Evt_WhirlHit')
dcs = []
todo, seen = [wh[0]], set()
while todo:
    x = todo.pop()
    if x.get_path_name() in seen:
        continue
    seen.add(x.get_path_name())
    if 'DamageCircleAt' in t(x):
        dcs.append(x)
    for q in (bb.pin(x, 'then', True).list_connected_pins() if x.find_output_pin('then').is_valid() else []):
        todo.append(q.get_owning_node())
need(len(dcs) == 1, 'whirl damage')
dc = dcs[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(dc, 'then', True).list_connected_pins()]
bb.pin(dc, 'then', True).break_pin_links()
g = GB(ev, dc.get_node_pos().x + 320, dc.get_node_pos().y - 400)
iv = g.macro('IsValid')
chain(dc, iv, 'then', 'exec')
g.getv('TargetActor', iv, 'InputObject')
me = g.pure(ACT + 'K2_GetActorLocation')
link(g.self_(), 'self', me, 'self')
pl = g.pure(ACT + 'K2_GetActorLocation')
g.getv('TargetActor', pl, 'self')
d = g.pure(KML + 'Subtract_VectorVector')
link(pl, 'ReturnValue', d, 'A')
link(me, 'ReturnValue', d, 'B')
bv = g.pure(KML + 'BreakVector')
link(d, 'ReturnValue', bv, 'InVec')
flat = g.pure(KML + 'MakeVector', Z=0.0)
link(bv, 'X', flat, 'X')
link(bv, 'Y', flat, 'Y')
nm = g.pure(KML + 'Normal')
link(flat, 'ReturnValue', nm, 'A')
sc = g.pure(KML + 'Multiply_VectorFloat')
link(nm, 'ReturnValue', sc, 'A')
g.getv('WhirlLungeSpeed', sc, 'B')
la = g.call('/Script/Engine.Character.LaunchCharacter', bXYOverride=True, bZOverride=False)
link(g.self_(), 'self', la, 'self')
link(sc, 'ReturnValue', la, 'LaunchVelocity')
link(iv, 'Is Valid', la, 'execute')
j = g.branch()
lit(j, 'Condition', True)
link(la, 'then', j, 'execute')
link(iv, 'Is Not Valid', j, 'execute')
for n, pn in nxt:
    link(j, 'then', n, pn)
finish(art, 'arthur')
done.append('whirl lunge per slash')
u.log_warning('[Fix1125j] ' + ' | '.join(done) + f' backup {bk}')
