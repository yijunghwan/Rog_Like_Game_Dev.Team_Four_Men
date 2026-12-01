"""Unreal Editor Python (editor closed), 2026-12-01 user '코어 소환하는거 7마리로 줄이고 아예 랜덤으로 하게'.
BP_Boss_DungeonCore Evt_NextWave: the first loop (WaveLowCounts) picks SpawnWaveKind from RandomIntegerInRange(0, 1); its Max -> 5,
so every summon is any of kind 0/1/2 (floor 1/2/3 normal) or 3/4/5 (floor 1/2/3 elite). WaveLowCounts 7 x 10, WaveHighCounts
and WaveEliteCounts 0 x 10 -> 7 fully random monsters per wave. The floor 1/2 boost (kind < 2) stays as it was.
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

bb.TAG[0] = '[CoreRandom7]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreRandom7Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
ev = G.get_graph_editor(B.find_event_graph(core))
hit = []
for n in ev.list_all_nodes():
    if n.get_class().get_name() != 'K2Node_CallFunction' or bb.title(n).splitlines()[0].replace(' ', '') != 'SpawnWaveKind':
        continue
    for q in bb.pin(n, 'Kind').list_connected_pins():
        r = q.get_owning_node()
        if 'RandomIntegerInRange' in bb.title(r).splitlines()[0].replace(' ', '') and str(bb.pin(r, 'Min').get_pin_value()) == '0':
            hit.append(r)
need(len(hit) == 1, f'low-loop random node {len(hit)}')
bb.lit(hit[0], 'Max', 5)
B.compile_blueprint(core)
c = u.get_default_object(B.generated_class(core))
c.set_editor_property('WaveLowCounts', [7] * 10)
c.set_editor_property('WaveHighCounts', [0] * 10)
c.set_editor_property('WaveEliteCounts', [0] * 10)
B.compile_blueprint(core)
need(not bb.errors(core), 'errors ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save')
u.log_warning(f'[CoreRandom7] random kind 0..5, 7 per wave, Max={bb.pin(hit[0], "Max").get_pin_value()} backup {bk}')
