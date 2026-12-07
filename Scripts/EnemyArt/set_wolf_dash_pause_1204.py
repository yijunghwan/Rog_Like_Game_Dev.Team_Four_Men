"""Unreal Editor Python (headless), 2026-12-04 user '돌진 사이 텀을 1초 쯤으로' -> '돌진 사이 멈춤은 0.07로', '도약 선딜 0.7로'.
Attacks Leap WindupSeconds 1.0 (boss_windup_min1_1204.py, was 0.48) -> 0.7.
BP_Boss_Wolf DashPause 0.02 -> 0.07 (StopDash -> Evt_ArmDashResume timer = the pause between the DashChainCount dashes; the aim line
shows for the same time, same short time)."""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfDashPauseBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
bp = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
c = u.get_default_object(B.generated_class(bp))
old = c.get_editor_property('DashPause')
c.set_editor_property('DashPause', 0.07)
atk = list(c.get_editor_property('Attacks'))
lw = []
for a in atk:
    if str(a.get_editor_property('AttackId')) == 'Leap':
        lw.append(round(a.get_editor_property('WindupSeconds'), 3))
        a.set_editor_property('WindupSeconds', 0.7)
need(len(lw) == 1, 'Leap attacks ' + str(lw))
c.set_editor_property('Attacks', atk)
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(u.EditorAssetLibrary.save_loaded_asset(bp, False), 'save')
u.log_warning(f'[WolfDashPause] DONE DashPause {old} -> 0.07, Leap windup {lw[0]} -> 0.7, backup {bk}')
