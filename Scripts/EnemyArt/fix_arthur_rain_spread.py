"""Unreal Editor Python (editor closed): Arthur passive sword rain = about 20 swords spread over the room every 3 s (2026-11-25,
user '검의비가 지금 비슷비슷한 곳에 계속 생성되고 양이 적은데 3초에 검 개수로 20개 정도가 퍼져서 생성되게').
Excel: RainZoneCount 10, RainGridCols 5 x RainGridRows 4 (10 different cells of 20). Here: Evt_RainAuto RainZoneSwords = 2
(was random 2..3), RainAutoMin = RainAutoMax = 3; CastSwordRain cell position random 0.35..0.65 of the cell -> 0.1..0.9."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[RainSpread]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/RainSpreadBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
n_r = 0
for n in ev.list_all_nodes():
    if bb.title(n).replace(' ', '').startswith('SetRainZoneSwords'):
        s = bb.pin(n, 'RainZoneSwords').list_connected_pins()
        if s and 'Random' in bb.title(s[0].get_owning_node()):
            bb.pin(n, 'RainZoneSwords').break_pin_links()
            lit(n, 'RainZoneSwords', 2)
            n_r += 1
need(n_r == 1, 'auto rain sword count ' + str(n_r))
ed = bb.graph(art, 'CastSwordRain')
n_j = 0
for n in ed.list_all_nodes():
    if 'RandomFloatinRange' in bb.title(n).replace(' ', '') and abs(float(str(bb.pin(n, 'Min').get_pin_value()) or 0) - 0.35) < 1e-3:
        lit(n, 'Min', 0.1)
        lit(n, 'Max', 0.9)
        n_j += 1
need(n_j == 2, 'cell jitter nodes ' + str(n_j))
cdo = u.get_default_object(B.generated_class(art))
cdo.set_editor_property('RainAutoMin', 3.0)
cdo.set_editor_property('RainAutoMax', 3.0)
bb.check_pending()
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[RainSpread] swords 2 per zone, jitter 0.1-0.9, every 3 s, backup {bk}')
