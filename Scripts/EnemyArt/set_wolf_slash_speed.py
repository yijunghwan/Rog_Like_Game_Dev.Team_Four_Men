"""Unreal Editor Python (editor closed): BP_WolfSlash (werewolf claw slash / shockwave projectile, used only by BP_Boss_Wolf)
default speed x1.4 (2026-11-15, user '모든 보스 투사체 속도 증가'). Backup first."""
import shutil
import time
from pathlib import Path
import unreal as u

B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfSlashSpeedBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Base/BP_WolfSlash.uasset', bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_WolfSlash.BP_WolfSlash')
cdo = u.get_default_object(B.generated_class(bp))
old = float(cdo.get_editor_property('speed'))
cdo.set_editor_property('speed', round(old * 1.4))
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log_warning(f"[WolfSlash] speed {old} -> {cdo.get_editor_property('speed')}, MaxDistance {cdo.get_editor_property('MaxDistance')}")
