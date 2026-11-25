"""Unreal Editor Python (editor closed): wolf boss bleed = every dash hit, no chance (2026-11-17, user '늑대 출혈도 확률이 아닌
돌진에 확정으로'). BP_Boss_Wolf only, in place (backup): Evt_Bleed condition RandomBoolWithWeight(BleedChance) -> Get bDashing
(BleedChance stays as an unused value)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[BleedDash]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfBleedDashBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
wolf = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
ev = G.get_graph_editor(B.find_event_graph(wolf))
rnd = [n for n in ev.list_all_nodes() if 'RandomBool' in bb.title(n).replace(' ', '')
       and any('BleedChance' in bb.title(q.get_owning_node()).replace(' ', '') for q in bb.pin(n, 'Weight').list_connected_pins())]
need(len(rnd) == 1, 'bleed RandomBoolWithWeight')
rnd = rnd[0]
tgts = list(bb.pin(rnd, 'ReturnValue', True).list_connected_pins())
gets = [q.get_owning_node() for q in bb.pin(rnd, 'Weight').list_connected_pins()]
p = rnd.get_node_pos()
g = GB(ev, p.x + 220, p.y - 160)
dash = g.get('bDashing')
dash.set_node_pos(p)
for q in tgts:
    link(dash, 'bDashing', q.get_owning_node(), str(q.get_pin_name()))
ev.remove_nodes([rnd] + gets)
B.compile_blueprint(wolf)
need(not bb.errors(wolf), 'errors ' + str(bb.errors(wolf)))
need(u.EditorAssetLibrary.save_loaded_asset(wolf, False), 'save')
u.log_warning(f'[BleedDash] done, backup {bk}')
