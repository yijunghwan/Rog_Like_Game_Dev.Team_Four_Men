"""Unreal Editor Python (editor closed), 2026-12-03 correction of import_wire_telegraph_art.py: its chain_end() returned the
BeginPlay event itself (has_pin checks inputs only), so BeginPlay -> art Branch replaced the original chain (CreateDynamicMaterialInstance
... ) and MID stayed None (PIE: Accessed None MID in Tick). Fix per telegraph actor: BeginPlay -> old first node (no exec input) ->
... old end -> the art Branch.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[TeleBeginFix]'
done = []
for rel in ('Base/BP_EnemyTelegraph', 'Base/BP_EnemyTelegraphLine', 'Base/BP_EnemyTelegraphLineFan'):
    bp = bb.load(BPS + rel)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    nodes = ev.list_all_nodes()
    beg = [n for n in nodes if n.get_class().get_name() == 'K2Node_Event' and 'BeginPlay' in bb.title(n).replace(' ', '')][0]
    art = [q.get_owning_node() for q in bb.pin(beg, 'then', True).list_connected_pins()]
    need(len(art) == 1 and bb.title(art[0]).startswith('Branch'), rel + ' art branch after BeginPlay')
    art = art[0]
    orphan = [n for n in nodes if n.find_input_pin('execute').is_valid() and not n.find_input_pin('execute').list_connected_pins()
              and n.get_class().get_name() != 'K2Node_Event' and n != art
              and ('CreateDynamicMaterialInstance' in bb.title(n).replace(' ', '') or 'SetActorRotation' in bb.title(n).replace(' ', ''))]
    need(len(orphan) == 1, rel + f' old first node {[bb.title(o) for o in orphan]}')
    x = orphan[0]
    while True:
        op = x.find_output_pin('then')
        nx = [q.get_owning_node() for q in op.list_connected_pins()] if op.is_valid() else []
        if not nx:
            break
        x = nx[0]
    link(beg, 'then', orphan[0], 'execute')
    link(x, 'then', art, 'execute')
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors')
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
    done.append(f'{rel}: {bb.title(orphan[0]).splitlines()[0]} .. {bb.title(x).splitlines()[0]} -> art')
u.log_warning('[TeleBeginFix] ' + ' | '.join(done))
