"""Unreal Editor Python (editor closed), 2026-12-04 fix of wire_telegraph_art_v2_1204.py: GetActorOfClass is an exec node and was
left off the exec chain (compiler pruned it -> boss name 'None' -> no boss telegraph art). Insert it: SetVisibility(Plane, true)
-> GetActorOfClass -> art Branch."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BossTeleExec]'
bt = bb.load(BPS + 'Base/BP_BossTelegraph')
ev = G.get_graph_editor(B.find_event_graph(bt))
t = lambda n: bb.title(n).splitlines()[0].replace(' ', '')
ga = [n for n in ev.list_all_nodes() if t(n) == 'GetActorOfClass']
need(len(ga) == 1, 'GetActorOfClass')
ga = ga[0]
need(not list(bb.pin(ga, 'execute').list_connected_pins()), 'already chained')
sv = [n for n in ev.list_all_nodes() if t(n) == 'SetVisibility' and str(bb.pin(n, 'bNewVisibility').get_pin_value()).lower() == 'true']
need(len(sv) == 1, f'SetVisibility true {len(sv)}')
sv = sv[0]
nxt = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sv, 'then', True).list_connected_pins()]
need(len(nxt) == 1 and t(nxt[0][0]) == 'Branch', 'sv -> branch')
bb.pin(sv, 'then', True).break_pin_links()
link(sv, 'then', ga, 'execute')
link(ga, 'then', nxt[0][0], nxt[0][1])
B.compile_blueprint(bt)
need(not bb.errors(bt), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(bt, False), 'save')
u.log_warning('[BossTeleExec] ok')
