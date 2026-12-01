"""Unreal Editor Python (editor closed), 2026-11-26 user '검의비 검 꽂힌게 시간 지나면 사라지는데 … 부수기 전까지는 계속 유지'.
Undo the 11-25 soak fix (fix_soak_findings_1125.py part 2): BP_ArthurRainSword Evt_Land end -> Set Timer by Event(Evt_RainExpire,
RainSwordLife) removed, so a landed sword stays until it is destroyed. Bundle followers still break with their leader
(Evt_DecorWatch). Evt_RainExpire / RainSwordLife stay unused in the BP.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[RainKeep]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/RainKeepBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_ArthurRainSword.uasset', bk)
rs = bb.load(BPS + 'Final/BP_ArthurRainSword')
ev = G.get_graph_editor(B.find_event_graph(rs))
tm = [n for n in ev.list_all_nodes() if 'SetTimerbyEvent' in bb.title(n).replace(' ', '')
      and any('Evt_RainExpire' in bb.title(q.get_owning_node()) for q in bb.pin(n, 'Delegate').list_connected_pins())]
need(len(tm) == 1, f'expire timer count {len(tm)}')
need(not bb.pin(tm[0], 'then', True).list_connected_pins(), 'expire timer is not the chain end')
pure = [q.get_owning_node() for q in bb.pin(tm[0], 'Time').list_connected_pins()]
ev.remove_nodes(tm + [n for n in pure if not n.find_output_pin('then').is_valid()])
B.compile_blueprint(rs)
need(not bb.errors(rs), 'errors ' + str(bb.errors(rs)))
need(u.EditorAssetLibrary.save_loaded_asset(rs, False), 'save')
u.log_warning(f'[RainKeep] expire timer removed, backup {bk}')
