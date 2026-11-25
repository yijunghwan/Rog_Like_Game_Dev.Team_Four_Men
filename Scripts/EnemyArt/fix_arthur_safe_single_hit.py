"""Unreal Editor Python (editor closed): Arthur SafeBlast = one strong hit when the orb first lands (2026-11-25, user '원기옥을 맵에
처음 구체가 부딪혔을 때 한번 강하게 공격하는거로'). Values in Excel: SafeTicks 11 -> 1 (only the tick at the blast),
SafeBlast AttackPowerCoef 0.5 -> 2.0. Here: the green safe ring FX lived (SafeTicks - 1) x SafeTickInterval = 0 s -> endless loop;
its Life becomes 0.8 s (shown with the blast)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need, lit  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[SafeSingle]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/SafeSingleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
art = bb.load(BPS + 'Final/BP_Boss_Arthur')
ev = G.get_graph_editor(B.find_event_graph(art))
rings = [n for n in ev.list_all_nodes() if bb.has_pin(n, 'LoopFB') and 'SafeRingWorld' in str(bb.pin(n, 'LoopFB').get_pin_value())]
need(len(rings) == 1, 'safe ring fx ' + str(len(rings)))
bb.pin(rings[0], 'Life').break_pin_links()
lit(rings[0], 'Life', 0.8)
B.compile_blueprint(art)
need(not bb.errors(art), 'errors ' + str(bb.errors(art)))
need(u.EditorAssetLibrary.save_loaded_asset(art, False), 'save')
u.log_warning(f'[SafeSingle] ring life 0.8, backup {bk}')
