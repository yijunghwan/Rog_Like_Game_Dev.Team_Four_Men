"""Unreal Editor Python (editor closed): dungeon core waves summon 6-7 enemies each (2026-11-24, user '코어의 소환 수도 6~ 7으로').
Was 7-8 per wave (WaveLowCounts / WaveHighCounts / WaveEliteCounts). The same mix is kept (low -> high -> elite over the waves);
each wave loses low enemies first: totals 6, 7, 7, 7, 7, 7, 7, 7, 7, 7.
2026-11-25 user '몬스터 소환은 8~7개로 올리고' -> back to the earlier 7-8 mix (totals 7, 8, 8, 8, 8, 8, 8, 8, 7, 8)."""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreWaveCountBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore')
cdo = u.get_default_object(B.generated_class(bp))
LOW = [7, 8, 6, 5, 4, 3, 2, 0, 0, 0]
HIGH = [0, 0, 2, 2, 3, 3, 3, 3, 0, 0]
ELITE = [0, 0, 0, 1, 1, 2, 3, 4, 7, 8]
before = [list(cdo.get_editor_property(k)) for k in ('WaveLowCounts', 'WaveHighCounts', 'WaveEliteCounts')]
cdo.set_editor_property('WaveLowCounts', LOW)
cdo.set_editor_property('WaveHighCounts', HIGH)
cdo.set_editor_property('WaveEliteCounts', ELITE)
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
tot = [a + b + c for a, b, c in zip(LOW, HIGH, ELITE)]
u.log_warning(f'[CoreWaveCount] before {before} -> totals {tot} backup {bk}')
