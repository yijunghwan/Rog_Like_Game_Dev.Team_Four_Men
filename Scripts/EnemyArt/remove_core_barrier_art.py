"""Unreal Editor Python (editor closed), 2026-11-27 user '코어 보호막은 아예 빼는게 났겠다'.
BP_Boss_DungeonCore BeginPlay SpawnBodyFX(BarrierStart / BarrierLoop) -> both flipbook pins None: the barrier actor (CoreBarrier,
still referenced by other core logic) spawns without any picture; it is destroyed on death by OnBossDeathCleanup.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, G, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[NoBarrier]'
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
sb = [n for n in ev.list_all_nodes() if bb.title(n).splitlines()[0].replace(' ', '') == 'SpawnBodyFX'
      and 'Barrier' in str(bb.pin(n, 'LoopFB').get_pin_value())]
need(len(sb) == 1, f'barrier SpawnBodyFX {len(sb)}')
for pn in ('StartFB', 'LoopFB'):
    bb.pin(sb[0], pn).set_pin_value('None')
need('Barrier' not in str(bb.pin(sb[0], 'LoopFB').get_pin_value()), 'cleared')
B.compile_blueprint(core)
need(not bb.errors(core) and u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
u.log_warning('[NoBarrier] core barrier picture removed')
