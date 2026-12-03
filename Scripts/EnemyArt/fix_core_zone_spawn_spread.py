"""Unreal Editor Python (editor closed), 2026-11-28 user '코어 구역 폭발부터 고쳐줘' (hitch fix).
PIE hitch dump: BP_Boss_DungeonCore ZoneLineEx spawned, for every dot of a line in the same frame, a BP_BossTelegraph
(ShowBossTele) + a BP_CoreBlast (+ effect tracking) -> 150..250 ms frames per zone wave.
Now ZoneLineEx only queues each dot: ZQLoc (location) / ZQDue (game time of its blast = now + its delay). Event Tick drains at
most ZQPerFrame (12) dots per frame from the end of the queue: remaining = max(ZQDue - now, 0.05) -> ShowBossTele(loc, ZoneRadius,
remaining, hold 0.12, same orange) -> SpawnActor BP_CoreBlast (Core self, ZoneAttack, ZoneRadius, Delay remaining) ->
TrackEnemyEffect -> RemoveIndex both arrays. Blast timing stays exact (absolute due time); later dots' warnings appear a few
frames later at most. Patterns / counts / damage unchanged.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, ARR, BPS, TRACK, need, link, lit, chain, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreZoneSpread]'
P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
bk = P / ('Saved/CoreZoneSpreadBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
ev = G.get_graph_editor(B.find_event_graph(core))
need('ZQLoc' not in [str(v) for v in B.list_member_variable_names(core)], 'already built')
VEC = bb.struct_t(u.Vector.static_struct())
bb.add_var(core, ev, 'ZQLoc', B.get_array_type(VEC), '', 'Core', editable=False)
bb.add_var(core, ev, 'ZQDue', B.get_array_type(bb.T('real')), '', 'Core', editable=False)
bb.add_var(core, ev, 'ZQN', bb.T('int'), 0, 'Core', editable=False)
bb.add_var(core, ev, 'ZQPerFrame', bb.T('int'), 12, 'Core', editable=True)
B.compile_blueprint(core)

# ---- ZoneLineEx: queue instead of spawning
ed = bb.graph(core, 'ZoneLineEx')
tele = [n for n in ed.list_all_nodes() if t(n) == 'ShowBossTele']
need(len(tele) == 1, 'ShowBossTele in ZoneLineEx')
tele = tele[0]
sp = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass']
need(len(sp) == 1, 'CoreBlast spawn')
sp = sp[0]
cls_val = bb.pin(sp, 'Class').get_pin_value()
loc_src = bb.pin(tele, 'Location').list_connected_pins()
dly_src = bb.pin(sp, 'Delay').list_connected_pins()
need(loc_src and dly_src, 'location / delay sources')
loc_src, dly_src = loc_src[0], dly_src[0]
body_src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tele, 'execute').list_connected_pins()]
track = [q.get_owning_node() for q in bb.pin(sp, 'then', True).list_connected_pins()]
mt = [q.get_owning_node() for q in bb.pin(sp, 'SpawnTransform').list_connected_pins()]
ed.remove_nodes([tele, sp] + track + mt)
g = GB(ed, 1400, 600)
a1 = g.call(ARR + 'Array_Add')
g.getv('ZQLoc', a1, 'TargetArray')
link(loc_src.get_owning_node(), str(loc_src.get_pin_name()), a1, 'NewItem')
for o, op in body_src:
    link(o, op, a1, 'execute')
now = g.pure(KSL + 'GetGameTimeInSeconds')
due = g.pure(KML + 'Add_DoubleDouble')
link(now, 'ReturnValue', due, 'A')
link(dly_src.get_owning_node(), str(dly_src.get_pin_name()), due, 'B')
a2 = g.call(ARR + 'Array_Add')
g.getv('ZQDue', a2, 'TargetArray')
link(due, 'ReturnValue', a2, 'NewItem')
chain(a1, a2)
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'ZoneLineEx errors ' + str(bb.errors(core)))

# ---- Event Tick: drain
ev = G.get_graph_editor(B.find_event_graph(core))
tk = [n for n in ev.list_all_nodes() if n.get_class().get_name() == 'K2Node_Event' and 'Tick' in t(n)]
if tk:
    tk = tk[0]
    x = tk
    while True:
        nx = [q.get_owning_node() for q in bb.pin(x, 'then', True).list_connected_pins()] if x.find_output_pin('then').is_valid() else []
        if not nx:
            break
        x = nx[0]
    tail = (x, 'then')
else:
    tk = B.add_event_override(core, 'ReceiveTick', u.IntPoint(0, 64000))
    need(tk, 'tick')
    tail = (tk, 'then')
g = GB(ev, tk.get_node_pos().x + 400, tk.get_node_pos().y + 1200)
ln = g.pure(ARR + 'Array_Length')
g.getv('ZQLoc', ln, 'TargetArray')
mn = g.pure(KML + 'Min')
link(ln, 'ReturnValue', mn, 'A')
g.getv('ZQPerFrame', mn, 'B')
sn = g.set('ZQN')
link(mn, 'ReturnValue', sn, 'ZQN')
link(tail[0], tail[1], sn, 'execute')
last = g.pure(KML + 'Subtract_IntInt', B=1)
g.getv('ZQN', last, 'A')
fl = g.macro('ForLoop')
lit(fl, 'FirstIndex', 0)
link(last, 'ReturnValue', fl, 'LastIndex')
chain(sn, fl, 'then', 'execute') if fl.find_input_pin('execute').is_valid() else link(sn, 'then', fl, 'Exec')


def last_index(arr):
    l2 = g.pure(ARR + 'Array_Length')
    g.getv(arr, l2, 'TargetArray')
    s2 = g.pure(KML + 'Subtract_IntInt', B=1)
    link(l2, 'ReturnValue', s2, 'A')
    return s2


iloc = last_index('ZQLoc')
gl = g.pure(ARR + 'Array_Get')
g.getv('ZQLoc', gl, 'TargetArray')
link(iloc, 'ReturnValue', gl, 'Index')
idue = last_index('ZQDue')
gd = g.pure(ARR + 'Array_Get')
g.getv('ZQDue', gd, 'TargetArray')
link(idue, 'ReturnValue', gd, 'Index')
now = g.pure(KSL + 'GetGameTimeInSeconds')
rem = g.pure(KML + 'Subtract_DoubleDouble')
link(gd, bb.output_pins(gd)[0], rem, 'A')
link(now, 'ReturnValue', rem, 'B')
mx = g.pure(KML + 'FMax', B=0.05)
link(rem, 'ReturnValue', mx, 'A')
loc_out = bb.output_pins(gl)[0]
st = g.call(CORE + '.ShowBossTele', Hold=0.12)
link(gl, loc_out, st, 'Location')
g.getv('ZoneRadius', st, 'Radius')
link(mx, 'ReturnValue', st, 'Duration')
lit(st, 'TeleColor', '(R=1.0,G=0.5,B=0.1,A=1.0)')
link(fl, 'LoopBody', st, 'execute')
spn = g.spawn(cls_val)
mtf = g.pure(KML + 'MakeTransform')
link(gl, loc_out, mtf, 'Location')
link(mtf, 'ReturnValue', spn, 'SpawnTransform')
lit(spn, 'CollisionHandlingOverride', 'AlwaysSpawn')
link(g.self_(), 'self', spn, 'Core')
g.getv('ZoneAttack', spn, 'BlastAttack')
g.getv('ZoneRadius', spn, 'Radius')
link(mx, 'ReturnValue', spn, 'Delay')
chain(st, spn)
tr = g.call(TRACK)
link(g.self_(), 'self', tr, 'Source')
link(spn, 'ReturnValue', tr, 'Effect')
chain(spn, tr)
r1 = g.call(ARR + 'Array_Remove')
g.getv('ZQLoc', r1, 'TargetArray')
link(iloc, 'ReturnValue', r1, 'IndexToRemove')
chain(tr, r1)
r2 = g.call(ARR + 'Array_Remove')
g.getv('ZQDue', r2, 'TargetArray')
link(idue, 'ReturnValue', r2, 'IndexToRemove')
chain(r1, r2)
bb.check_pending()
B.compile_blueprint(core)
need(not bb.errors(core), 'errors ' + str(bb.errors(core)))
need(A.save_loaded_asset(core, False), 'save')
u.log_warning(f'[CoreZoneSpread] zone dots queued, {12} per frame, backup {bk}')
