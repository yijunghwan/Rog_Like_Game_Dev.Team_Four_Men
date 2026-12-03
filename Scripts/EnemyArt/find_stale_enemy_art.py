"""Unreal Editor Python (editor closed), 2026-11-28: map every enemy Texture2D (/Game/Game/Art/Characters/Enemies) to its import
source file (AssetImportData). Writes Saved/EnemyArtAudit/tex_sources.json {package: source path}; compare_stale_enemy_art.py then
flags sources newer than the .uasset (art redrawn after the last import).
"""
import json
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
out = P / 'Saved/EnemyArtAudit'
out.mkdir(parents=True, exist_ok=True)
AR = u.AssetRegistryHelpers.get_asset_registry()
flt = u.ARFilter(package_paths=['/Game/Game/Art/Characters/Enemies'], class_paths=[u.TopLevelAssetPath('/Script/Engine', 'Texture2D')],
                 recursive_paths=True)
m = {}
for ad in AR.get_assets(flt):
    iad = ad.get_asset().get_editor_property('asset_import_data')
    files = iad.extract_filenames() if iad else []
    m[str(ad.package_name)] = files[0] if files else ''
(out / 'tex_sources.json').write_text(json.dumps(m, ensure_ascii=False, indent=0), encoding='utf-8')
u.log_warning(f'[TexSources] {len(m)}')
