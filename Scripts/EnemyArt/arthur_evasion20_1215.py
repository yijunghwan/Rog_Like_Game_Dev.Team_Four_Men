"""2026-12-15 user '회피율 20%로': BP_Boss_Arthur Evasion 25 -> 20."""
import shutil, time
from pathlib import Path
import unreal as u
B = u.BlueprintEditorLibrary
P = Path(u.Paths.project_dir()).resolve()
bk = P / ('Saved/ArthurEvasion20Backup_' + time.strftime('%Y%m%d_%H%M%S')); bk.mkdir(parents=True, exist_ok=True)
shutil.copy2(P / 'Content/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.uasset', bk)
path = '/Game/Game/Objects/Characters/Enemies/Blueprints/Final/BP_Boss_Arthur.BP_Boss_Arthur'
bp = u.load_asset(path)
sc = u.get_default_object(B.generated_class(bp)).get_editor_property('stats_component')
base = dict(sc.get_editor_property('BaseStats'))
old = base.get(u.ARStatType.EVASION)
base[u.ARStatType.EVASION] = 20.0
sc.set_editor_property('BaseStats', base)
B.compile_blueprint(bp)
assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
new = dict(u.get_default_object(B.generated_class(u.load_asset(path))).get_editor_property('stats_component').get_editor_property('BaseStats'))
u.log_warning(f'[ArthurEva] DONE {old} -> {new.get(u.ARStatType.EVASION)} backup {bk}')
