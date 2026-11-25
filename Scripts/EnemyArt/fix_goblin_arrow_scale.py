"""Unreal Editor Python (editor closed): BP_GoblinArrow ArrowSprite scale 1.2 -> 1.0 (2026-11-21, user '고블린 아처쪽 화살이 스케일이
1.2였나? 1로 해줄레?'). Only the drawing size; the hit sphere (HitRadius) is not changed."""
import shutil
import time
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/GoblinArrowScaleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_GoblinArrow.uasset', bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_GoblinArrow')
S = u.get_engine_subsystem(u.SubobjectDataSubsystem)
L = u.SubobjectDataBlueprintFunctionLibrary
n = 0
for h in S.k2_gather_subobject_data_for_blueprint(bp):
    d = L.get_data(h)
    if str(L.get_variable_name(d)) == 'ArrowSprite':
        L.get_object(d).set_editor_property('relative_scale3d', u.Vector(1.0, 1.0, 1.0))
        n += 1
assert n == 1, 'ArrowSprite'
u.BlueprintEditorLibrary.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning(f'[GoblinArrowScale] done backup {bk}')
