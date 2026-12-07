"""Unreal Editor Python (editor closed), 2026-12-03: BP_EnemyTelegraphLineFan is a child of BP_EnemyTelegraphLine; its BeginPlay was
only 'Parent: BeginPlay', which import_wire_telegraph_art.py cut off while adding a second art branch (the parent already spawns the
arrow art). Remove the fan's own art branch nodes, its EndPlay override and its own Art* variables, link BeginPlay -> Parent again.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[TeleFanFix]'
bp = bb.load(BPS + 'Base/BP_EnemyTelegraphLineFan')
ev = G.get_graph_editor(B.find_event_graph(bp))
nodes = ev.list_all_nodes()
beg = [n for n in nodes if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in bb.title(n).replace(' ', '')][0]
par = [n for n in nodes if n.get_class().get_name() == 'K2Node_CallParentFunction' and 'BeginPlay' in bb.title(n).replace(' ', '')][0]
kill, todo = [], [q.get_owning_node() for q in bb.pin(beg, 'then', True).list_connected_pins()]
ends = [n for n in nodes if n.get_class().get_name() == 'K2Node_Event' and 'EndPlay' in bb.title(n).replace(' ', '')]
todo += ends
seen = set()
while todo:
    x = todo.pop()
    if x.get_path_name() in seen or x == par:
        continue
    seen.add(x.get_path_name())
    kill.append(x)
    for pn in bb.output_pins(x):
        for q in bb.pin(x, pn, True).list_connected_pins():
            todo.append(q.get_owning_node())
    for pn in bb.input_pins(x):
        for q in bb.pin(x, pn).list_connected_pins():
            o = q.get_owning_node()
            if not o.find_input_pin('execute').is_valid() and o.get_class().get_name() != 'K2Node_Event':
                todo.append(o)
ev.remove_nodes(kill)
link(beg, 'then', par, 'execute')
own = [str(v) for v in B.list_member_variable_names(bp)]
removed = []
for v in ('ArtFB', 'ArtActor', 'ArtMaxWidth'):
    if v in own:
        B.remove_member_variable(bp, v) if hasattr(B, 'remove_member_variable') else B.remove_unused_variables(bp)
        removed.append(v)
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
u.log_warning(f'[TeleFanFix] removed {len(kill)} nodes, vars {removed}, BeginPlay -> Parent')
