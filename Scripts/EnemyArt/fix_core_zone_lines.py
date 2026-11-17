"""Unreal Editor Python (editor closed): (re)build BP_Boss_DungeonCore ZoneBlast from core_zone_lines.py in place (backup):
removes the old Evt_ZoneWave body, builds ZoneLineEx / ZoneShapeWave / BP_CoreBlast and the 5 patterns, sets the shapes."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, KSL, BPS, log, need, link, chain, GB  # noqa: E402
from core_zone_lines import build_zone_lines, set_zone_shapes  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ZoneLines]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreZoneLinesBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
bb.types()
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
CORE = bb.cls_path(core)
BASE = bb.cls_path(bb.load(BPS + 'Base/BP_EnemyBase'))


def evg(bp):
    return G.get_graph_editor(B.find_event_graph(bp))


def event(bp, name, y):
    n = [x for x in evg(bp).list_all_nodes() if bb.title(x).startswith(name)][0]
    g = GB(evg(bp), 0, y)
    g._place(n, True)
    return g, n


def body(bp, name):
    ed = bb.graph(bp, name)
    g = GB(ed, 0, 0)
    return ed, g, g._place(bb.entry_of(ed), True)


def repeat_timer(g, after, index_var, limit, event_node, interval_var, after_pin='then'):
    inc = g.set(index_var)
    chain(after, inc, after_pin)
    ai = g.pure(KML + 'Add_IntInt', B=1)
    g.getv(index_var, ai, 'A')
    link(ai, 'ReturnValue', inc, index_var)
    lt = g.pure(KML + 'Less_IntInt')
    g.getv(index_var, lt, 'A')
    if isinstance(limit, str):
        g.getv(limit, lt, 'B')
    else:
        link(limit[0], limit[1], lt, 'B')
    br = g.branch()
    chain(inc, br)
    link(lt, 'ReturnValue', br, 'Condition')
    tm = g.call(KSL + 'K2_SetTimerDelegate')
    link(br, 'then', tm, 'execute')
    link(event_node, 'OutputDelegate', tm, 'Delegate')
    g.getv(interval_var, tm, 'Time')
    return br


# remove everything wired to Evt_ZoneWave (stop at other events)
ev = evg(core)
start = [n for n in ev.list_all_nodes() if bb.title(n).startswith('Evt_ZoneWave')][0]
seen, todo = set(), [start]
keep = {start.get_name()}
while todo:
    n = todo.pop()
    for p in n.list_all_pins():
        for q in p.list_connected_pins():
            o = q.get_owning_node()
            if o.get_name() in seen or o.get_name() in keep:
                continue
            if o.get_class().get_name() in ('K2Node_CustomEvent', 'K2Node_Event'):
                continue
            seen.add(o.get_name())
            todo.append(o)
dead = [n for n in ev.list_all_nodes() if n.get_name() in seen]
log(f'removing {len(dead)} old ZoneWave nodes')
ev.remove_nodes(dead)
for p in start.list_all_pins():
    p.break_pin_links()
B.compile_blueprint(core)
ATTACK_T = bb.pin(bb.entry_of(bb.graph(bb.load(BPS + 'Base/BP_EnemyBase'), 'FireProjectile')), 'Attack', True).get_pin_type()
build_zone_lines(core, CORE, BASE, evg, event, body, repeat_timer, ATTACK_T)
# 5 patterns now (shape / sweep / safe / pinch / march)
for n in bb.graph(core, 'CastZoneBlast').list_all_nodes():
    if 'RandomInteger' in bb.title(n).replace(' ', '') and str(n.find_input_pin('Max').get_pin_value()) == '3':
        bb.lit(n, 'Max', 4)
bb.check_pending()
B.compile_blueprint(core)
cdo = u.get_default_object(B.generated_class(core))
cdo.set_editor_property('ZoneRadius', 110.0)
B.compile_blueprint(core)
set_zone_shapes(core)
err = bb.errors(core)
need(not err, 'errors: ' + str(err))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
log('done')
