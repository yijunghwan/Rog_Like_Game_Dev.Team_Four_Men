"""Unreal Editor Python (editor closed): BP_Boss_OrkLord earth magic = shotgun toward the player (2026-11-15, user
'오크의 토속성은 플레이어 타겟팅한 방향 쪽으로 샷건처럼 일정 각도 내 무작위로 발사되게').
In place (backup): PrepEarth Entry -> AimAtTarget -> (existing), RandomFloatInRange(0, 360) -> (-EarthSpread/2, +EarthSpread/2).
New var EarthSpread 60 (category OrkLord). Same change is in setup_ork_lord.py for rebuilds.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, KML, BPS, log, need, link, GB  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[EarthShotgun]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/OrkEarthBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch2/BP_Boss_OrkLord.uasset', bk)
base_bp = bb.load(BPS + 'Base/BP_EnemyBase')
BASE = bb.cls_path(base_bp)
lord = bb.load(BPS + 'Ch2/BP_Boss_OrkLord')
ev = G.get_graph_editor(B.find_event_graph(lord))
need('EarthSpread' not in [str(v) for v in B.list_member_variable_names(lord)], 'already built')
bb.add_var(lord, ev, 'EarthSpread', bb.T('real'), 60, 'OrkLord', editable=True)
B.compile_blueprint(lord)
ed = bb.graph(lord, 'PrepEarth')
entry = bb.entry_of(ed)
nxt = list(bb.pin(entry, 'then', True).list_connected_pins())
need(len(nxt) == 1, 'PrepEarth first node')
g = GB(ed, entry.get_node_pos().x + 100, entry.get_node_pos().y - 250)
am = g.call(BASE + '.AimAtTarget')
bb.pin(entry, 'then', True).break_pin_links()
link(entry, 'then', am, 'execute')
link(am, 'then', nxt[0].get_owning_node(), str(nxt[0].get_pin_name()))
rnd = [n for n in ed.list_all_nodes() if 'RandomFloatinRange' in bb.title(n).replace(' ', '') or 'RandomFloatInRange' in bb.title(n).replace(' ', '')]
need(len(rnd) == 1, 'random angle node: ' + str([bb.title(n) for n in ed.list_all_nodes()]))
rnd = rnd[0]
half = g.pure(KML + 'Multiply_DoubleDouble', B=0.5)
g.getv('EarthSpread', half, 'A')
neg = g.pure(KML + 'Multiply_DoubleDouble', B=-1.0)
link(half, 'ReturnValue', neg, 'A')
link(neg, 'ReturnValue', rnd, 'Min')
link(half, 'ReturnValue', rnd, 'Max')
bb.check_pending()
B.compile_blueprint(lord)
err = bb.errors(lord)
need(not err, 'compile errors: ' + str(err))
need(u.EditorAssetLibrary.save_loaded_asset(lord, False), 'save')
log('done')
