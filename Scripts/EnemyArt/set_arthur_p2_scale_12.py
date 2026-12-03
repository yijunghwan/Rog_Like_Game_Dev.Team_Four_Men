"""Unreal Editor Python (editor closed), 2026-11-28 user '아서 2페이즈일 때 1.5배 하지마' -> '1.2배로'.
BP_Boss_Arthur defaults: P2CountScale 1.5 -> 1.2 (counts / repeats in phase 2), P2AttackSpeedPercent 50 -> 20 (attack speed 150 % ->
120 %: windups / recoveries / telegraph times). Then '속도 간격은 1배로': P2SpeedScale 1.3 -> 1.0, P2TimeScale 0.7 -> 1.0.
"""
import shutil
import time
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurP2ScaleBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur')
c = u.get_default_object(u.BlueprintEditorLibrary.generated_class(bp))
before = tuple(c.get_editor_property(k) for k in ('P2CountScale', 'P2AttackSpeedPercent', 'P2SpeedScale', 'P2TimeScale'))
c.set_editor_property('P2CountScale', 1.2)
c.set_editor_property('P2AttackSpeedPercent', 20.0)
c.set_editor_property('P2SpeedScale', 1.0)
c.set_editor_property('P2TimeScale', 1.0)
u.BlueprintEditorLibrary.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
c = u.get_default_object(u.BlueprintEditorLibrary.generated_class(u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur')))
u.log_warning(f'[P2Scale] before {before} after ({c.get_editor_property("P2CountScale")}, {c.get_editor_property("P2AttackSpeedPercent")}) '
              f'speed {c.get_editor_property("P2SpeedScale")} time {c.get_editor_property("P2TimeScale")} backup {bk}')
