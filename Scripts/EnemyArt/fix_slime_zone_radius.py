"""Unreal Editor Python (editor closed), 2026-12-01 user '보이는 이펙트에 비해 넓은 범위를 때리는 때 … 이펙트에 범위 맞춰'.
PIE measurement (test_boss_soak_pie.py HB_AUDIT, Saved/BossSoak/hb1, hb2): every mob melee picture reaches at least the hit radius
(goblin 120 vs ~128, wolf 172 vs ~189, orc 206 vs ~265, golem 204 vs ~261, giant golem 288 vs ~371, shaman lightning 422 vs ~575);
the green / purple slime puddle hit radius 100 is larger than the drawn puddle (loop picture half size ~79 x 89).
BP_Green_Slime / BP_purple_Slime SpawnGroundZone Radius 100 -> 85.
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SlimeZone]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SlimeZoneBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
done = []
for rel in ('Ch2/BP_Green_Slime', 'Ch3/BP_purple_Slime'):
    shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
    bp = bb.load(BPS + rel)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    zs = [n for n in ev.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'SpawnGroundZone']
    need(len(zs) == 1, rel + ' zone call')
    need(str(bb.pin(zs[0], 'Radius').get_pin_value()).startswith('100'), rel + ' radius ' + str(bb.pin(zs[0], 'Radius').get_pin_value()))
    lit(zs[0], 'Radius', 85.0)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors')
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
    done.append(rel)
u.log_warning('[SlimeZone] radius 85: ' + ', '.join(done) + f' backup {bk}')
