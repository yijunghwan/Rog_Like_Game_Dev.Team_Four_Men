"""Unreal Editor Python (editor closed), 2026-11-26 user '슬라임 장판 같이 장판기가 틱 데미지간 간격을 좀 더 길게'.
Floor zone damage tick 0.5 s -> 1.0 s: BP_Green_Slime / BP_purple_Slime SpawnGroundZone DamageInterval literal; the orc lord curse
pool uses CurseInterval (Excel 보스세부, set to 1.0 there). Damage per tick unchanged.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[ZoneTick]'
done = []
for rel in ('Ch2/BP_Green_Slime', 'Ch3/BP_purple_Slime'):
    bp = bb.load(BPS + rel)
    ev = G.get_graph_editor(B.find_event_graph(bp))
    cs = [n for n in ev.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'SpawnGroundZone']
    need(len(cs) == 1, rel)
    lit(cs[0], 'DamageInterval', 1.0)
    B.compile_blueprint(bp)
    need(not bb.errors(bp), rel + ' errors')
    need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save ' + rel)
    done.append(rel)
u.log_warning('[ZoneTick] 1.0 s: ' + ' '.join(done))
