"""Unreal Editor Python (editor closed): BP_Boss_DungeonCore BeginPlay - put GetCurrentLevelName on the exec line
(it is impure; unconnected it was pruned and read as '', so test maps were never detected and the waves always ran).
Parent: BeginPlay -> GetCurrentLevelName -> Branch(TestMapNames contains). In place (backup)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, log, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CoreLevelName]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreLevelNameBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
lv = [n for n in ev.list_all_nodes() if 'GetCurrentLevelName' in bb.title(n).replace(' ', '')]
par = [n for n in ev.list_all_nodes() if bb.title(n) == 'Parent: BeginPlay']
need(len(lv) == 1 and len(par) == 1, 'nodes')
lv, par = lv[0], par[0]
nxt = bb.pin(par, 'then', True).list_connected_pins()
need(len(nxt) == 1 and 'Branch' in bb.title(nxt[0].get_owning_node()), 'Parent -> Branch')
br = nxt[0].get_owning_node()
bb.pin(par, 'then', True).break_pin_links()
link(par, 'then', lv, 'execute')
link(lv, 'then', br, 'execute')
B.compile_blueprint(core)
need(not bb.errors(core), 'errors: ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
log('done')
