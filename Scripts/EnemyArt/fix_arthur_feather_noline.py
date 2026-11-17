"""Unreal Editor Python (editor closed): remove the aim lines of Arthur's flying swords (2026-11-15, user '이기어검은 전조 선 없애줘').
BP_Boss_Arthur in place (backup): in Evt_FeatherAim the ShowBossTele before the hovering-sword spawn is bypassed and deleted.
Same change is in setup_arthur.py."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, log, need, link  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[FeatherLine]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/FeatherLineBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
hits = []
for n in ev.list_all_nodes():
    if 'ShowBossTele' not in bb.title(n).replace(' ', ''):
        continue
    nxt = [q.get_owning_node() for q in bb.pin(n, 'then', True).list_connected_pins()]
    if any('SpawnActor' in bb.title(x).replace(' ', '') and 'Sword' in bb.title(x).replace(' ', '') for x in nxt):
        hits.append(n)
need(len(hits) == 1, 'feather aim telegraph: ' + str(len(hits)))
tele = hits[0]
prev = bb.pin(tele, 'execute').list_connected_pins()
nxt = bb.pin(tele, 'then', True).list_connected_pins()
need(len(prev) == 1 and len(nxt) == 1, 'single in/out')
pn, pp = prev[0].get_owning_node(), str(prev[0].get_pin_name())
nn, np_ = nxt[0].get_owning_node(), str(nxt[0].get_pin_name())
ev.remove_nodes([tele])
link(pn, pp, nn, np_)
B.compile_blueprint(art)
need(not bb.errors(art), 'errors: ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
log('done')
