"""Unreal Editor Python (editor closed): BP_ArthurCrescent construction script never called its parent (BP_WolfSlash /
BP_EnemyProjectile: HitRadius -> collision sphere ...). Found by the 2026-11-24 audit ('Parent: Construction Script' unlinked).
Entry -> Parent: Construction Script -> the existing chain (FlightVis facing, old mesh hidden)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[CrescentUCS]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CrescentUCSBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurCrescent.uasset', bk)
cr = bb.load(BPS + 'Final/BP_ArthurCrescent')
ed = bb.graph(cr, 'UserConstructionScript')
en = bb.entry_of(ed)
par = [n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction']
need(len(par) == 1, 'parent call')
par = par[0]
need(not bb.pin(par, 'execute').list_connected_pins(), 'parent already linked')
old = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(en, 'then', True).list_connected_pins()]
bb.pin(en, 'then', True).break_pin_links()
link(en, 'then', par, 'execute')
for n, pn in old:
    link(par, 'then', n, pn)
B.compile_blueprint(cr)
need(not bb.errors(cr), 'errors ' + str(bb.errors(cr)))
need(u.EditorAssetLibrary.save_loaded_asset(cr, False), 'save')
u.log_warning(f'[CrescentUCS] done backup {bk}')
