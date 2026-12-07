"""2026-12-07 user '4550으로' (after asking wolf dash speed): BP_Boss_Wolf DashSpeed 4400 -> 4550."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfDash4550Backup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
w = bb.load(BPS + 'Ch1/BP_Boss_Wolf'); c = u.get_default_object(B.generated_class(w))
old = c.get_editor_property('DashSpeed'); c.set_editor_property('DashSpeed', 4550.0)
B.compile_blueprint(w); need(not bb.errors(w), 'err'); need(u.EditorAssetLibrary.save_loaded_asset(w, False), 'save')
u.log_warning(f'[WolfDash4550] DONE DashSpeed {old} -> 4550 backup {bk}')
