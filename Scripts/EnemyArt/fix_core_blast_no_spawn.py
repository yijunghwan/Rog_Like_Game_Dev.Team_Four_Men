"""Unreal Editor Python (editor closed), 2026-11-28 (core zone blast hitch, part 2).
PIE hitch dump: 118..130 BP_CoreBlast dots explode in the same frame and each one spawned 2 BP_EnemyLoopFX (impact ring +
eruption) and destroyed itself -> 236..260 spawns + 130 destroys in one frame (~200 ms).
BP_CoreBlast now owns the two pictures: components RingVis / EruptVis (PaperFlipbookComponent, same placement as the LoopFX
picture: relative rotation (0,90,-90), no collision, no flipbook until the blast). Evt_Blast: instead of the two SpawnActor
nodes -> per picture SetRelativeScale3D(Radius x the same factor the LoopFX spawn used) -> SetFlipbook -> SetLooping false ->
PlayFromStart; the damage call stays; instead of Destroy Actor -> SetLifeSpan(longest picture length + random 0..0.25 s) so the
dots of one wave are removed over several frames. Looks / timing / damage unchanged.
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

bb.TAG[0] = '[CoreBlastNoSpawn]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/CoreBlastNoSpawnBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_CoreBlast.uasset', bk)
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SD = u.SubobjectDataBlueprintFunctionLibrary
PFC = '/Script/Paper2D.PaperFlipbookComponent.'


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


def comps(bp):
    m = {}
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        o = SD.get_object(SD.get_data(h))
        if o:
            m.setdefault(o.get_name().replace('_GEN_VARIABLE', ''), (h, o))
    return m


cb = bb.load(BPS + 'Ch3/BP_CoreBlast')
m = comps(cb)
need('RingVis' not in m, 'already built')
root = [k for k, (h, o) in m.items() if isinstance(o, u.SceneComponent) and not isinstance(o, u.PaperFlipbookComponent)]
need(root, 'root')
for name in ('RingVis', 'EruptVis'):
    h, fail = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=m[root[0]][0], new_class=u.PaperFlipbookComponent, blueprint_context=cb))
    need(not str(fail), name + str(fail))
    sub.rename_subobject(h, u.Text(name))
for name in ('RingVis', 'EruptVis'):
    c = comps(cb)[name][1]
    c.set_editor_property('relative_rotation', u.Rotator(roll=-90, pitch=0, yaw=90))
    c.set_editor_property('source_flipbook', None)
    try:
        c.set_collision_profile_name('NoCollision')
    except Exception:
        pass
B.compile_blueprint(cb)
ev = G.get_graph_editor(B.find_event_graph(cb))
nodes = ev.list_all_nodes()
spawns = [n for n in nodes if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
need(len(spawns) == 2, 'two LoopFX spawns')
info = []
for s in spawns:
    fb = bb.pin(s, 'StartFB').get_pin_value()
    sc = bb.pin(s, 'FXScale').list_connected_pins()[0].get_owning_node()
    k = float(str(bb.pin(sc, 'B').get_pin_value()))
    info.append(('RingVis' if 'Ring' in str(fb) else 'EruptVis', fb, k))
need({i[0] for i in info} == {'RingVis', 'EruptVis'}, 'ring / eruption ' + str(info))
# exec chain: IsValid.IsValid -> spawn A -> spawn B -> DamageCircleAt -> Destroy
iv = [n for n in nodes if t(n) == 'IsValid']
need(len(iv) == 1, 'IsValid')
iv = iv[0]
dmg = [n for n in nodes if t(n) == 'DamageCircleAt']
need(len(dmg) == 1, 'damage')
dmg = dmg[0]
dst = [q.get_owning_node() for q in bb.pin(dmg, 'then', True).list_connected_pins()]
need(len(dst) == 1 and t(dst[0]) == 'DestroyActor', 'destroy after damage')
dst = dst[0]
mts = [q.get_owning_node() for s in spawns for q in bb.pin(s, 'SpawnTransform').list_connected_pins()]
scs = [q.get_owning_node() for s in spawns for q in bb.pin(s, 'FXScale').list_connected_pins()]
bb.pin(iv, 'Is Valid', True).break_pin_links()
ev.remove_nodes(spawns + mts + scs)
g = GB(ev, iv.get_node_pos().x + 400, iv.get_node_pos().y + 600)
prev, prev_pin = iv, 'Is Valid'
lens = []
for name, fb, k in info:
    mul = g.pure(KML + 'Multiply_DoubleDouble')
    g.getv('Radius', mul, 'A')
    bb.lit_later(mul, 'B', k)
    mv = g.pure(KML + 'MakeVector')
    for ax in ('X', 'Y', 'Z'):
        link(mul, 'ReturnValue', mv, ax)
    rs = g.call('/Script/Engine.SceneComponent.SetRelativeScale3D')
    g.getv(name, rs, 'self')
    link(mv, 'ReturnValue', rs, 'NewScale3D')
    link(prev, prev_pin, rs, 'execute')
    sf = g.call(PFC + 'SetFlipbook')
    g.getv(name, sf, 'self')
    lit(sf, 'NewFlipbook', fb)
    chain(rs, sf)
    lp = g.call(PFC + 'SetLooping', bNewLooping=False)
    g.getv(name, lp, 'self')
    chain(sf, lp)
    pl = g.call(PFC + 'PlayFromStart')
    g.getv(name, pl, 'self')
    chain(lp, pl)
    gl = g.pure(PFC + 'GetFlipbookLength')
    g.getv(name, gl, 'self')
    lens.append(gl)
    prev, prev_pin = pl, 'then'
link(prev, prev_pin, dmg, 'execute')
ev.remove_nodes([dst])
g = GB(ev, dmg.get_node_pos().x + 400, dmg.get_node_pos().y)
mx = g.pure(KML + 'FMax')
link(lens[0], 'ReturnValue', mx, 'A')
link(lens[1], 'ReturnValue', mx, 'B')
jit = g.pure(KML + 'RandomFloatInRange', Min=0.0, Max=0.25)
ad = g.pure(KML + 'Add_DoubleDouble')
link(mx, 'ReturnValue', ad, 'A')
link(jit, 'ReturnValue', ad, 'B')
ls = g.call('/Script/Engine.Actor.SetLifeSpan')
link(ad, 'ReturnValue', ls, 'InLifespan')
chain(dmg, ls)
bb.check_pending()
B.compile_blueprint(cb)
need(not bb.errors(cb), 'errors ' + str(bb.errors(cb)))
need(A.save_loaded_asset(cb, False), 'save')
u.log_warning(f'[CoreBlastNoSpawn] pictures on the blast actor {info}, backup {bk}')
