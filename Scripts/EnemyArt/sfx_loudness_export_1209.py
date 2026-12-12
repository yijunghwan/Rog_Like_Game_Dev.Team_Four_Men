"""2026-12-09 user '몬스터들 사운드도 다른 사운드랑 밸런스 맞춰줘': export every SFX SoundWave (enemy + player/weapon/relic/shared)
to WAV under Saved/SfxLoud and write meta.json (path, volume, sound class, duration). Read-only for assets."""
import json
from pathlib import Path
import unreal as u
P = Path(u.Paths.project_dir()).resolve()
OUT = P / 'Saved/SfxLoud'; OUT.mkdir(parents=True, exist_ok=True)
ROOTS = ['/Game/Game/Audio', '/Game/Game/Objects/Items/Relics/Presentation/Audio', '/Game/Game/Objects/Items/Weapons',
         '/Game/Game/Art/Shared/Audio', '/Game/Game/Art/Characters/Player/Audio']
meta = {}
ar = u.AssetRegistryHelpers.get_asset_registry()
for r in ROOTS:
    for ad in ar.get_assets_by_path(r, recursive=True):
        if str(ad.asset_class_path.asset_name) != 'SoundWave':
            continue
        pkg = str(ad.package_name)
        if '/Audio/Bosses/' in pkg:
            continue
        sw = ad.get_asset()
        f = OUT / (pkg.strip('/').replace('/', '__') + '.wav')
        t = u.AssetExportTask(); t.object = sw; t.filename = str(f); t.automated = True; t.prompt = False; t.replace_identical = True
        ok = u.Exporter.run_asset_export_task(t)
        sc = sw.get_editor_property('sound_class_object')
        meta[pkg] = {'wav': f.name, 'ok': bool(ok), 'volume': sw.get_editor_property('volume'),
                     'class': sc.get_path_name() if sc else None, 'dur': sw.get_editor_property('duration')}
for nm in ('/Game/Game/Audio/SC_Master', '/Game/Game/Audio/SC_Music', '/Game/Game/Audio/Enemies/SC_Monster'):
    sc = u.load_asset(nm)
    p = sc.get_editor_property('properties')
    meta['#' + nm] = {'volume': p.get_editor_property('volume'),
                      'parent': sc.get_editor_property('parent_class').get_path_name() if sc.get_editor_property('parent_class') else None}
(OUT / 'meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding='utf-8')
u.log_warning(f'[SfxLoud] DONE {len(meta)} entries, failed {[k for k, v in meta.items() if v.get("ok") is False]}')
