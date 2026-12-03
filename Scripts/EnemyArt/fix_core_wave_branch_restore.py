"""Unreal Editor Python (editor closed), 2026-11-28 correction of fix_core_damageable_mixed_waves.py.
The BeginPlay Branch I forced to true is the test-map check (level name in TestMapNames -> no waves, no invulnerability);
forcing it switched the waves off everywhere. Restore: Condition <- the Contains node again. Remove the invulnerability on the
normal path only: Branch.else -> straight to the node after 'Set InvulHandle' (ApplyStatModifier / Set InvulHandle bypassed).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreBranchFix]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreBranchFixBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)


def t(n):
    return bb.title(n).splitlines()[0].replace(' ', '')


core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
nodes = ev.list_all_nodes()
inv = [n for n in nodes if t(n) == 'SetInvulHandle']
need(len(inv) == 1, 'Set InvulHandle')
inv = inv[0]
ap = [q.get_owning_node() for q in bb.pin(inv, 'execute').list_connected_pins()]
need(len(ap) == 1 and t(ap[0]) == 'ApplyStatModifier', 'ApplyStatModifier before Set InvulHandle')
ap = ap[0]
br = [q.get_owning_node() for q in bb.pin(ap, 'execute').list_connected_pins()]
need(len(br) == 1 and t(br[0]) == 'Branch', 'Branch before ApplyStatModifier')
br = br[0]
after = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(inv, 'then', True).list_connected_pins()]
need(after, 'node after Set InvulHandle')
contains = [n for n in nodes if 'Contains' in t(n) and not bb.pin(n, 'ReturnValue', True).list_connected_pins()]
need(len(contains) == 1, f'free Contains node {len(contains)}')
link(contains[0], 'ReturnValue', br, 'Condition')
bb.pin(br, 'else', True).break_pin_links()
for o, op in after:
    link(br, 'else', o, op)
B.compile_blueprint(core)
need(not bb.errors(core), 'errors ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
u.log_warning(f'[CoreBranchFix] test-map branch restored, invulnerability bypassed, backup {bk}')
