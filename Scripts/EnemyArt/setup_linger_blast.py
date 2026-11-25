"""Unreal Editor Python (editor closed): blasts that stay and hurt on contact (2026-11-17, user '사용 즉시 사라지는 게 아니고
남아서 부딪히면 데미지 닳게' (Arthur sword rain), '코어의 맵에 소환되는 레이저도').

New Base/BP_LingerBlast = copy of Ch3/BP_CoreBlast (the shared one stays): after Delay the first DamageCircleAt as before,
then instead of destroying: orange BP_BossTelegraph circle for Linger s, SetLifeSpan(Linger), looping timer LingerInterval ->
Evt_LingerTick -> Core.DamageCircleAt(BlastAttack, here, Radius). Linger 2.0 / LingerInterval 0.5 (exposed).
BP_Boss_Arthur ZoneLineEx: spawn BP_CoreBlast -> BP_LingerBlast, Linger <- RainLinger (2.0).
BP_Boss_DungeonCore CastDrop: DamageCircleAt per point -> SpawnActor BP_LingerBlast (Delay 0.01, Radius DropRadius,
Linger DropLinger 2.0) -> TrackSpawnedEffect. (Line lasers: LineLaserActive raised in the balance sheet.)
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[LingerBlast]'
P = Path(u.Paths.project_dir()).resolve()
E = u.EditorAssetLibrary
bk = P / ('Saved/LingerBlastBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
for rel in ('Final/BP_Boss_Arthur', 'Ch3/BP_Boss_DungeonCore'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))
TELE = B.generated_class(bb.load(BPS + 'Base/BP_BossTelegraph'))
LB = BPS + 'Base/BP_LingerBlast'
need(not E.does_asset_exist(LB), 'already built')

# ================================================================ BP_LingerBlast
need(E.duplicate_asset(BPS + 'Ch3/BP_CoreBlast', LB), 'duplicate')
lb = bb.load(LB)
ev = G.get_graph_editor(B.find_event_graph(lb))
bb.add_var(lb, ev, 'Linger', bb.T('real'), 2.0, 'LingerBlast', editable=True, expose=True)
bb.add_var(lb, ev, 'LingerInterval', bb.T('real'), 0.5, 'LingerBlast', editable=True, expose=True)
ev.add_custom_event_node('Evt_LingerTick')
B.compile_blueprint(lb)
ev = G.get_graph_editor(B.find_event_graph(lb))
dcs = [n for n in ev.list_all_nodes() if 'DamageCircleAt' in bb.title(n).replace(' ', '')]
need(len(dcs) == 1, 'blast DamageCircleAt')
dc = dcs[0]
de = [q.get_owning_node() for q in bb.pin(dc, 'then', True).list_connected_pins()]
need(len(de) == 1 and 'Destroy' in bb.title(de[0]), 'destroy after damage')
ev.remove_nodes(de)
p = dc.get_node_pos()
g = GB(ev, p.x + 320, p.y)
loc = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', loc, 'self')
zl = g.pure(KML + 'Add_VectorVector', B='0,0,-10')
link(loc, 'ReturnValue', zl, 'A')
tp = g.spawn(TELE)
link(dc, 'then', tp, 'execute')
mt = g.pure(KML + 'MakeTransform')
link(zl, 'ReturnValue', mt, 'Location')
link(mt, 'ReturnValue', tp, 'SpawnTransform')
lit(tp, 'CollisionHandlingOverride', 'AlwaysSpawn')
lit(tp, 'Shape', 0)
lit(tp, 'HalfAngle', 0.0)
g.getv('Radius', tp, 'Radius')
g.getv('Linger', tp, 'Duration')
lit(tp, 'Hold', 0.0)
lit(tp, 'TeleColor', bb.TELE_COLORS['orange'])
ls = g.call('/Script/Engine.Actor.SetLifeSpan')
chain(tp, ls)
link(g.self_(), 'self', ls, 'self')
g.getv('Linger', ls, 'InLifespan')
tm = g.call(KSL + 'K2_SetTimerDelegate', bLooping=True)
chain(ls, tm)
cd = g.node(g.find_action('createevent'), False)
B.set_create_delegate_function(cd, 'Evt_LingerTick')
link(cd, 'OutputDelegate', tm, 'Delegate')
g.getv('LingerInterval', tm, 'Time')
et = [x for x in ev.list_all_nodes() if bb.title(x).splitlines()[0].strip() == 'Evt_LingerTick'][0]
g.row(0, p.y + 600)
g._place(et, True)
iv = g.macro('IsValid')
chain(et, iv, 'then', 'exec')
g.getv('Core', iv, 'InputObject')
d2 = g.call(BASE + '.DamageCircleAt')
link(iv, 'Is Valid', d2, 'execute')
g.getv('Core', d2, 'self')
g.getv('BlastAttack', d2, 'Attack')
l2 = g.pure('/Script/Engine.Actor.K2_GetActorLocation')
link(g.self_(), 'self', l2, 'self')
link(l2, 'ReturnValue', d2, 'Location')
g.getv('Radius', d2, 'Radius')
bb.check_pending()
B.compile_blueprint(lb)
need(not bb.errors(lb), 'linger blast errors ' + str(bb.errors(lb)))
need(E.save_loaded_asset(lb, False), 'save linger blast')
LB_CLS = B.generated_class(lb)


def swap_spawn(ed, old, new_cls):
    """replace a SpawnActor node by one of new_cls with the same links."""
    p = old.get_node_pos()
    g = GB(ed, p.x, p.y)
    new = g.spawn(new_cls)
    new.set_node_pos(p)
    for pn in bb.input_pins(old):
        if pn == 'Class':
            continue
        for q in bb.pin(old, pn).list_connected_pins():
            if bb.has_pin(new, pn):
                link(q.get_owning_node(), str(q.get_pin_name()), new, pn)
    for pn in bb.output_pins(old):
        for q in bb.pin(old, pn, True).list_connected_pins():
            link(new, pn, q.get_owning_node(), str(q.get_pin_name()))
    lit(new, 'CollisionHandlingOverride', 'AlwaysSpawn')
    ed.remove_nodes([old])
    return new, g


# ================================================================ Arthur ZoneLineEx
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
bb.add_var(art, ev, 'RainLinger', bb.T('real'), 2.0, 'Arthur', editable=True)
B.compile_blueprint(art)
ed = bb.graph(art, 'ZoneLineEx')
olds = [n for n in ed.list_all_nodes() if 'SpawnActor' in bb.title(n).replace(' ', '') and 'CoreBlast' in bb.title(n).replace(' ', '')]
need(len(olds) == 1, 'Arthur ZoneLineEx spawn: ' + str([bb.title(n) for n in ed.list_all_nodes() if 'Spawn' in bb.title(n)]))
new, g = swap_spawn(ed, olds[0], LB_CLS)
g.getv('RainLinger', new, 'Linger')
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'arthur errors ' + str(bb.errors(art)))
need(E.save_loaded_asset(art, False), 'save arthur')

# ================================================================ Core CastDrop
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
bb.add_var(core, ev, 'DropLinger', bb.T('real'), 2.0, 'Core', editable=True)
B.compile_blueprint(core)
ed = bb.graph(core, 'CastDrop')
e = bb.entry_of(ed)
dcs = [n for n in ed.list_all_nodes() if 'DamageCircleAt' in bb.title(n).replace(' ', '')]
need(len(dcs) == 1, 'CastDrop DamageCircleAt')
dc = dcs[0]
ins = list(bb.pin(dc, 'execute').list_connected_pins())
loc_src = bb.pin(dc, 'Location').list_connected_pins()[0]
p = dc.get_node_pos()
g = GB(ed, p.x, p.y)
sp = g.spawn(LB_CLS)
for q in ins:
    link(q.get_owning_node(), str(q.get_pin_name()), sp, 'execute')
mt = g.pure(KML + 'MakeTransform')
link(loc_src.get_owning_node(), str(loc_src.get_pin_name()), mt, 'Location')
link(mt, 'ReturnValue', sp, 'SpawnTransform')
lit(sp, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', sp, 'Core')
link(e, 'Attack', sp, 'BlastAttack')
g.getv('DropRadius', sp, 'Radius')
lit(sp, 'Delay', 0.01)
g.getv('DropLinger', sp, 'Linger')
tr = g.call(bb.TRACK)
chain(sp, tr)
link(g.self_(), 'self', tr, 'Source')
link(sp, 'ReturnValue', tr, 'Effect')
ed.remove_nodes([dc])
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(E.save_loaded_asset(core, False), 'save core')
u.log_warning(f'[LingerBlast] done, backup {bk}')
