"""Unreal Editor Python (editor closed): core wave composition, 7-8 monsters per wave (2026-11-15, user '몬스터 수도 7, 8마리 정도').
Sets only the BP_Boss_DungeonCore CDO arrays WaveLowCounts / WaveHighCounts / WaveEliteCounts (backup first)."""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
src = P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset'
bk = P / ('Saved/CoreWaveCountBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(src, bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.BP_Boss_DungeonCore')
cdo = u.get_default_object(B.generated_class(bp))
#                                  W1 W2 W3 W4 W5 W6 W7 W8 W9 W10
cdo.set_editor_property('WaveLowCounts',   [7, 8, 6, 5, 4, 3, 2, 0, 0, 0])
cdo.set_editor_property('WaveHighCounts',  [0, 0, 2, 2, 3, 3, 3, 3, 0, 0])
cdo.set_editor_property('WaveEliteCounts', [0, 0, 0, 1, 1, 2, 3, 4, 7, 8])
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning('[WaveCount] ' + str([list(cdo.get_editor_property(n)) for n in ('WaveLowCounts', 'WaveHighCounts', 'WaveEliteCounts')]))
