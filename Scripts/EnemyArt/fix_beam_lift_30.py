"""Unreal Editor Python (editor closed), 2026-11-28: slash storm pictures (warning lines + sword marks) still vanished in renders at
z 20.2 (floor tiles sit around there; other floor effects draw at z 21..25 and are visible). BP_ArthurBeam Tick: Origin + (0,0,16)
-> Origin + (0,0,30) (beam picture at z ~34, still under the character sprites at z ~74)."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BeamLift30]'
bm = bb.load(BPS + 'Final/BP_ArthurBeam')
ev = G.get_graph_editor(B.find_event_graph(bm))
adds = [n for n in ev.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'vector+vector'
        and not bb.pin(n, 'B').list_connected_pins()
        and any('Origin' in bb.title(q.get_owning_node()) for q in bb.pin(n, 'A').list_connected_pins())]
need(len(adds) == 1, 'origin + lift')
old = str(bb.pin(adds[0], 'B').get_pin_value())
lit(adds[0], 'B', '0,0,30')
B.compile_blueprint(bm)
need(not bb.errors(bm) and u.EditorAssetLibrary.save_loaded_asset(bm, False), 'save')
u.log_warning(f'[BeamLift30] {old} -> 0,0,30')
