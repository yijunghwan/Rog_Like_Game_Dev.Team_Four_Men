"""Unreal Editor Python (editor closed), 2026-11-27 user '액터도 그냥 없애' (core barrier).
BP_Boss_DungeonCore BeginPlay: SpawnBodyFX(barrier) -> Set CoreBarrier removed (BeginPlay -> Parent: BeginPlay directly).
Every other use of CoreBarrier is listed; uses that are not guarded by IsValid are reported (script stops) instead of guessed.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[NoBarrierActor]'
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
uses = []
for gr in B.list_graphs(core):
    ed = G.get_graph_editor(gr)
    for n in ed.list_all_nodes():
        if bb.title(n).splitlines()[0].replace(' ', '') == 'GetCoreBarrier':
            for pn in bb.output_pins(n):
                for q in bb.pin(n, pn, True).list_connected_pins():
                    uses.append((gr.get_name(), bb.title(q.get_owning_node()).splitlines()[0], str(q.get_pin_name())))
u.log_warning('[NoBarrierActor] uses: ' + str(uses))
guarded = {x[0] for x in uses if x[1].replace(' ', '') == 'IsValid'}
bad = [x for x in uses if not (x[1].replace(' ', '') == 'IsValid' or (x[1].replace(' ', '') == 'DestroyActor' and x[0] in guarded))]
need(not bad, 'unguarded uses ' + str(bad))
ev = G.get_graph_editor(B.find_event_graph(core))
sb = [n for n in ev.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'SpawnBodyFX'
      and any('CoreBarrier' in bb.title(q.get_owning_node()) for q in bb.pin(n, 'then', True).list_connected_pins())]
need(len(sb) == 1, 'barrier spawn')
sb = sb[0]
setn = [q.get_owning_node() for q in bb.pin(sb, 'then', True).list_connected_pins()][0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(sb, 'execute').list_connected_pins()]
dst = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(setn, 'then', True).list_connected_pins()]
ev.remove_nodes([sb, setn])
for o, op in src:
    for d, dp in dst:
        link(o, op, d, dp)
B.compile_blueprint(core)
need(not bb.errors(core) and u.EditorAssetLibrary.save_loaded_asset(core, False), 'save ' + str(bb.errors(core)))
u.log_warning('[NoBarrierActor] barrier spawn removed')
