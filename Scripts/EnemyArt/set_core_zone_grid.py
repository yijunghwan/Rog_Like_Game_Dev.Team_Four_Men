"""Unreal Editor Python (editor closed): core zone blast lines 5 -> 9 (2026-11-21, user '맵 크기는 넓어지면서 각 폭발 간의
간격 즉 안전지대도 같이 넓어졌는데 폭발 칸을 더 늘려'). Room 41 x 23 m: 5 lines = 8.2 m / 4.6 m apart, 9 lines = 4.6 m / 2.6 m
(the old square arena had 4.8 m). The shape patterns (ZoneShapeRows / Cols / Diag) are rebuilt for the new count.
Env ZONE_GRID overrides the count."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
from core_zone_lines import set_zone_shapes  # noqa: E402
import unreal as u  # noqa: E402

N = int(os.environ.get('ZONE_GRID', '9'))
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreZoneGridBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
core = bb.load(BPS + 'Ch3/BP_Boss_DungeonCore')
cdo = u.get_default_object(B.generated_class(core))
old = cdo.get_editor_property('ZoneGrid')
cdo.set_editor_property('ZoneGrid', N)
set_zone_shapes(core)
B.compile_blueprint(core)
need(not bb.errors(core), 'core errors ' + str(bb.errors(core)))
need(u.EditorAssetLibrary.save_loaded_asset(core, False), 'save core')
rows = cdo.get_editor_property('ZoneShapeRows')
u.log_warning(f'[CoreZoneGrid] ZoneGrid {old} -> {N}, shapes {len(rows)}, row length {len(str(rows[0]))} backup {bk}')
