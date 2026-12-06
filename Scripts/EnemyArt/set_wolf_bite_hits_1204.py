"""Unreal Editor Python (headless), 2026-12-04 user '물기 횟수를 줄여서 맞춤'.
Wolf leader Bite = StartCombo(Hits = bPhase2 ? ComboHitsP2 : ComboHitsP1, Interval 0.6). The combo timer is an action timer, so it
is cancelled when the attack recovery (0.8 s, Scaled) ends: hits land at 0.12 + 0.6k -> only 2 of 5 landed, the final bite (sound
'ComboFinal' = WolfLeader_FinalBite) never came. ComboHitsP1 / ComboHitsP2 -> 2 (lands 0.12 and 0.72 < 0.8, the second is final).
"""
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpbuild as bb  # noqa: E402
from bpbuild import B, BPS, need  # noqa: E402
import unreal as u  # noqa: E402

bb.TAG[0] = '[WolfBiteHits]'
A = u.EditorAssetLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/WolfBiteHitsBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Boss_Wolf.uasset', bk)
bp = bb.load(BPS + 'Ch1/BP_Boss_Wolf')
c = u.get_default_object(B.generated_class(bp))
old = (c.get_editor_property('ComboHitsP1'), c.get_editor_property('ComboHitsP2'))
c.set_editor_property('ComboHitsP1', 2)
c.set_editor_property('ComboHitsP2', 2)
B.compile_blueprint(bp)
need(not bb.errors(bp), 'errors ' + str(bb.errors(bp)))
need(A.save_loaded_asset(bp, False), 'save')
c = u.get_default_object(B.generated_class(bb.load(BPS + 'Ch1/BP_Boss_Wolf')))
u.log_warning(f'[WolfBiteHits] DONE {old} -> {(c.get_editor_property("ComboHitsP1"), c.get_editor_property("ComboHitsP2"))} backup {bk}')
