"""Unreal Editor Python (editor closed): dungeon core has no phase-2 groggy (2026-11-15, user '코어는 2페이즈 그로기 빼줘').
BP_Boss_DungeonCore CDO Phase2HpRatio = 0 -> BP_BossBase's check (alive and HP / Max <= ratio) never passes. The gauge
groggy is already off for the core (MaxGroggy 0). Backup first."""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/CoreNoPhase2Backup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.uasset', bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.BP_Boss_DungeonCore')
cdo = u.get_default_object(B.generated_class(bp))
old = cdo.get_editor_property('Phase2HpRatio')
cdo.set_editor_property('Phase2HpRatio', 0.0)
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning(f"[CoreP2] Phase2HpRatio {old} -> {cdo.get_editor_property('Phase2HpRatio')}")
