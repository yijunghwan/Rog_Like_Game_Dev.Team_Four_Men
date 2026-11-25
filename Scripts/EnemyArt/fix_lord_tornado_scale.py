"""Unreal Editor Python (editor closed): lord tornado picture scale for the 2026-11-19 redraw (visible half width 192.2 cm,
was 205 cm) -> 250 / 192.2 = 1.30 so the drawing covers the 250 cm damage radius again (was 1.22). BP_Tornado BeginPlay SetVisual
Scale pin only; damage / pull unchanged."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[LordTornadoScale]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/LordTornadoScaleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_Tornado.uasset', bk)
tor = bb.load(BPS + 'Base/BP_Tornado')
ev = G.get_graph_editor(B.find_event_graph(tor))
sv = [n for n in ev.list_all_nodes() if 'SetVisual' in bb.title(n).replace(' ', '') and bb.has_pin(n, 'Scale')]
need(len(sv) == 1, 'SetVisual node')
bb.lit(sv[0], 'Scale', 1.3)
B.compile_blueprint(tor)
need(not bb.errors(tor), 'errors ' + str(bb.errors(tor)))
need(u.EditorAssetLibrary.save_loaded_asset(tor, False), 'save')
u.log_warning(f'[LordTornadoScale] done Scale 1.22 -> 1.3 backup {bk}')
