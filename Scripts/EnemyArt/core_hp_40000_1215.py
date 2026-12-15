"""2026-12-15 user '던전코어 체력 40000으로': BP_Boss_DungeonCore MaxHealth 30000 -> 40000 (rest unchanged)."""
import shutil, time
from pathlib import Path
import unreal as u
B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
rel = 'Ch3/BP_Boss_DungeonCore'
bk = P / ('Saved/CoreHp40000Backup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / f'Content/Game/Objects/Characters/Enemies/Blueprints/{rel}.uasset', bk)
path = '/Game/Game/Objects/Characters/Enemies/Blueprints/Ch3/BP_Boss_DungeonCore.BP_Boss_DungeonCore'
bp = u.load_asset(path)
sc = u.get_default_object(B.generated_class(bp)).get_editor_property('stats_component')
base = dict(sc.get_editor_property('BaseStats'))
old = base.get(u.ARStatType.MAX_HEALTH)
base[u.ARStatType.MAX_HEALTH] = 40000.0
sc.set_editor_property('BaseStats', base)
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
new = dict(u.get_default_object(B.generated_class(u.load_asset(path))).get_editor_property('stats_component').get_editor_property('BaseStats'))
u.log_warning(f'[CoreHp] DONE {old} -> {new.get(u.ARStatType.MAX_HEALTH)} def {new.get(u.ARStatType.PHYSICAL_DEFENSE)}/{new.get(u.ARStatType.MAGIC_DEFENSE)} backup {bk}')
