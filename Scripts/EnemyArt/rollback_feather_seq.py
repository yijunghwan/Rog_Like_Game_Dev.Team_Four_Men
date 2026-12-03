"""Unreal Editor Python (editor closed), 2026-11-26 user '이기어검은 한번에 날라가는거로 롤백하자'.
Undo the 11-25 one-by-one firing (fix_1125e_feather_seq_marks.py part 1): Evt_FeatherShot's 'more left' branch set a timer
(FeatherShotGap 0.08 s) for the next sword -> now it calls Evt_FeatherShot directly, so every ring sword fires in the same
frame like before. FeatherShotGap stays unused.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[FeatherAll]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/FeatherAllBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
ar = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(ar))
tm = [n for n in ev.list_all_nodes() if 'SetTimerbyEvent' in bb.title(n).replace(' ', '')
      and any(bb.title(q.get_owning_node()).splitlines()[0].strip() == 'Evt_FeatherShot' for q in bb.pin(n, 'Delegate').list_connected_pins())]
need(len(tm) == 1, f'feather timer {len(tm)}')
tm = tm[0]
src = [(q.get_owning_node(), str(q.get_pin_name())) for q in bb.pin(tm, 'execute').list_connected_pins()]
need(len(src) == 1 and not bb.pin(tm, 'then', True).list_connected_pins(), 'timer wiring')
p = tm.get_node_pos()
ev.remove_nodes([tm])
g = GB(ev, p.x, p.y)
c = g.call(bb.cls_path(ar) + '.Evt_FeatherShot')
link(src[0][0], src[0][1], c, 'execute')
B.compile_blueprint(ar)
need(not bb.errors(ar), 'errors ' + str(bb.errors(ar)))
need(u.EditorAssetLibrary.save_loaded_asset(ar, False), 'save')
u.log_warning(f'[FeatherAll] feathers fire together again, backup {bk}')
