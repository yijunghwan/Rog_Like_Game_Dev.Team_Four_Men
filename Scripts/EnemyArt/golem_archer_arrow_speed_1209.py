"""2026-12-09 user '골렘 궁수 투사체 속도 조금만 느리게': BP_Golem_Archer ArrowSpeed 1250 -> 1125 (x0.9)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
bb.TAG[0] = '[GolemArrowSpeed]'
P = Path(u.Paths.project_dir()).resolve()
REL = 'Ch3/BP_Golem_Archer'
bk = P / ('Saved/GolemArrowSpeedBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{REL}.uasset', bk)
bp = bb.load(BPS + REL)
cdo = u.get_default_object(bp.generated_class())
old = cdo.get_editor_property('ArrowSpeed')
need(abs(old - 1250) < 0.01, 'ArrowSpeed now ' + str(old))
cdo.set_editor_property('ArrowSpeed', 1125.0)
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors')
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
u.log_warning(f'[GolemArrowSpeed] DONE ArrowSpeed {old} -> {u.get_default_object(bp.generated_class()).get_editor_property("ArrowSpeed")} backup {bk}')
