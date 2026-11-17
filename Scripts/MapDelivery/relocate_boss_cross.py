"""Relocate only the seven owned boss-map assets into existing Tests folders."""
from pathlib import Path
import hashlib
import json
import runpy
import shutil
import traceback
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
OUT = P / 'Saved/BossCrossTest_20261117'
OLD = '/Game/Game/Maps/Tests/BossCross'
NEW = '/Game/Game/Tests'
names = ['L_BossCrossTest', 'DA_Floor_BossCrossTest', 'BP_Layout_BossCenter'] + [
    'DA_Room_BossTest_' + name for name in ('Wolf', 'OrkLord', 'DungeonCore', 'Arthur')]
mapping = {OLD + '/' + name: NEW + ('/Maps/' if name.startswith('L_') else
    '/Blueprints/' if name.startswith('BP_') else '/Data/') + name for name in names}
E = u.EditorAssetLibrary
report = {'success': False, 'mapping': mapping, 'removed': []}
backup = OUT / 'BeforeRelocation'
backup.mkdir(parents=True, exist_ok=True)

def disk(package):
    return P / 'Content' / (package.removeprefix('/Game/') +
        ('.umap' if package.rsplit('/', 1)[1].startswith('L_') else '.uasset'))

excluded = {disk(package) for package in [*mapping, *mapping.values()]}
def fingerprint():
    return {str(path.relative_to(P)): hashlib.sha256(path.read_bytes()).hexdigest()
        for folder in ('Content', 'Source', 'Config') for path in (P / folder).rglob('*')
        if path.is_file() and path not in excluded}

before = fingerprint()
try:
    # Prove the old directory is exactly the owned test content before removal.
    old_disk = (P / 'Content/Game/Maps/Tests/BossCross').resolve()
    assert old_disk.is_relative_to(P / 'Content/Game/Maps/Tests')
    actual_files = {path.resolve() for path in old_disk.rglob('*') if path.is_file()}
    assert actual_files <= {disk(package).resolve() for package in mapping}, actual_files
    for old in mapping:
        source = disk(old)
        target = backup / source.relative_to(P)
        if source.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copy2(source, target)
            assert target.exists()
    for name in ('create.json', 'test.json', 'test-execution.json', 'final-report.json'):
        if (OUT / name).exists() and not (backup / name).exists():
            shutil.copy2(OUT / name, backup / name)
    # Reuse the same authoring recipe at the corrected package paths, with all
    # references assigned directly. No redirector or original BP change is needed.
    runpy.run_path(str(Path(__file__).with_name('create_boss_cross.py')), run_name='__main__')
    registry = u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous(['/Game/Game/Tests', OLD], True)
    registry.scan_files_synchronous([str(disk(package)) for package in mapping.values()], True)
    options = u.AssetRegistryDependencyOptions(include_soft_package_references=True,
        include_hard_package_references=True, include_searchable_names=False,
        include_soft_management_references=False, include_hard_management_references=False)
    for new in mapping.values():
        assert E.does_asset_exist(new), new
        assert not [str(dep) for dep in (registry.get_dependencies(new, options) or [])
                    if str(dep).startswith(OLD + '/')], new
    old_packages = set(mapping)
    for old in mapping:
        outside = [str(ref) for ref in (registry.get_referencers(old, options) or [])
                   if str(ref) not in old_packages]
        assert not outside, (old, outside)
    # Explicit owned files only; do not recursively delete the map directory.
    for old in mapping:
        if E.does_asset_exist(old):
            assert E.delete_asset(old), old
            report['removed'].append(old)
        # UE's World deletion can remove the registry object but leave its umap.
        # Remove only this backed-up, byte-identical, unreferenced owned file.
        remaining = disk(old).resolve()
        if remaining.exists():
            saved = backup / remaining.relative_to(P)
            assert remaining.parent == old_disk and saved.is_file(), remaining
            assert hashlib.sha256(remaining.read_bytes()).digest() == hashlib.sha256(saved.read_bytes()).digest()
            remaining.unlink()
            report.setdefault('backed_up_package_cleanup', []).append(old)
        assert not disk(old).exists(), old
    owned_path = OUT / 'owned-assets.json'
    owned = set(json.loads(owned_path.read_text(encoding='utf-8')))
    owned.difference_update(mapping)
    owned.update(mapping.values())
    owned_path.write_text(json.dumps(sorted(owned), indent=2), encoding='utf-8')
    assert fingerprint() == before, 'An unrelated game file changed'
    report.update(success=True, new_map=NEW + '/Maps/L_BossCrossTest',
        protected_existing_files=len(before), unrelated_files_unchanged=True,
        old_dependencies=0, external_referencers=0)
except Exception:
    report['error'] = traceback.format_exc()
finally:
    (OUT / 'relocate.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if not report['success']:
        raise RuntimeError(report['error'])
