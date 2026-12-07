"""2026-12-07 user '아서 레이저 추적시간 조금 더 줄이고 회전배기시 이동속도 조금 높이고'.
Energy beam tracks the player for its whole active time -> BeamActive 3.0 -> 2.5 (root/skill-busy/body FX all read BeamActive).
Whirl move WhirlSpeed 315 -> 346.5 (+10%; phase 2 still x P2SpeedScale in OnPhase2Start)."""
import os, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb
from bpbuild import B, BPS, need
import unreal as u
bb.TAG[0] = '[ArthurBeamWhirl]'
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurBeamWhirlBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
ar = bb.load(BPS + 'Final/BP_Boss_Arthur'); c = u.get_default_object(B.generated_class(ar))
done = [f"BeamActive {c.get_editor_property('BeamActive')} -> 2.5", f"WhirlSpeed {c.get_editor_property('WhirlSpeed')} -> 346.5"]
c.set_editor_property('BeamActive', 2.5); c.set_editor_property('WhirlSpeed', 346.5)
B.compile_blueprint(ar); need(not bb.errors(ar), 'err'); need(u.EditorAssetLibrary.save_loaded_asset(ar, False), 'save')
u.log_warning('[ArthurBeamWhirl] DONE ' + ' | '.join(done) + f' backup {bk}')
