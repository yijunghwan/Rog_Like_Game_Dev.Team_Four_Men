"""2026-12-09 user '아서 스텟 던전 코어보다 살짝 높게 조정해줘 방어력은 60 정도로'.
Core: HP 20000, phys/magic def 100 (fire 0). Arthur: HP 8000 -> 22000 (core x1.1), phys/magic def 20 -> 60, fire 0 kept,
max groggy = HP/3 (boss rule since 12-04) 2667 -> 7333. Attack power 100 and the rest unchanged."""
import shutil, time
from pathlib import Path
import unreal as u
B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
rel = 'Final/BP_Boss_Arthur'
bk = P / ('Saved/ArthurStatsBackup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
bp = u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel + '.BP_Boss_Arthur')
cdo = u.get_default_object(B.generated_class(bp))
sc = cdo.get_editor_property('stats_component')
base = dict(sc.get_editor_property('BaseStats'))
S = u.ARStatType
old = {k: base.get(k) for k in (S.MAX_HEALTH, S.PHYSICAL_DEFENSE, S.MAGIC_DEFENSE, S.FIRE_DEFENSE, S.MAX_GROGGY)}
assert abs(old[S.MAX_HEALTH] - 8000) < 1, old
base[S.MAX_HEALTH] = 22000.0
base[S.PHYSICAL_DEFENSE] = 60.0
base[S.MAGIC_DEFENSE] = 60.0
base[S.MAX_GROGGY] = 7333.0
sc.set_editor_property('BaseStats', base)
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
new = dict(u.get_default_object(B.generated_class(u.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/' + rel + '.BP_Boss_Arthur'))).get_editor_property('stats_component').get_editor_property('BaseStats'))
u.log_warning('[ArthurStats] DONE old ' + str({str(k): v for k, v in old.items()}) + ' new ' + str({str(k): new.get(k) for k in old}) + f' backup {bk}')
