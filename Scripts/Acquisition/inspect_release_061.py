"""Read-only load/compile audit of the exact 0.6.1 candidate assets; never saves packages."""
from pathlib import Path
import hashlib, json, os, traceback
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
O = P / 'Saved/AcquisitionUI_20261102'
R = dict(success=False, checks=[], assets=[], weapon_settings={}, saved_packages=0)

def check(value, label):
    R['checks'].append(dict(name=label, ok=bool(value)))
    assert value, label

try:
    candidates = json.loads((P/'Scripts/Acquisition/release_061_assets.json').read_text(encoding='utf-8'))
    hashes = {rel: hashlib.sha256((P/rel).read_bytes()).hexdigest() for rel in candidates}
    for rel in candidates:
        check(rel.startswith('Content/') and rel.endswith('.uasset'), rel)
        path = '/Game/' + rel[len('Content/'):-len('.uasset')]
        asset = u.load_asset(path)
        check(asset is not None, 'load ' + path)
        row = dict(path=path, asset_class=asset.get_class().get_name(), sha256=hashes[rel])
        if isinstance(asset, u.Blueprint):
            u.BlueprintEditorLibrary.compile_blueprint(asset)
            status = asset.get_editor_property('status')
            check(status in (u.BlueprintStatus.BS_UP_TO_DATE, u.BlueprintStatus.BS_UP_TO_DATE_WITH_WARNINGS), 'compile ' + path)
            row['status'] = str(status)
            if path.endswith('/BP_Excalibur_W'):
                default = u.get_default_object(u.BlueprintEditorLibrary.generated_class(asset))
                R['weapon_settings']['ComboGrace'] = default.get_editor_property('ComboGrace')
        if path.endswith(('/DA_Excalibur', '/DA_SealedCaliburn')):
            R['weapon_settings'][path] = {'description': str(asset.get_editor_property('detailed_description')),
                'skills': [str(x) for x in asset.get_editor_property('skill_definitions')]}
        R['assets'].append(row)
    errors = [str(x) for x in u.ARItemCatalogBlueprintLibrary.validate_item_catalog()]
    R['catalog_errors'] = errors
    check(not errors, 'item catalog valid')
    for rel, digest in hashes.items():
        check(hashlib.sha256((P/rel).read_bytes()).hexdigest() == digest, 'unchanged on disk ' + rel)
    R['success'] = True
except Exception:
    R['error'] = traceback.format_exc()
    u.log_error(R['error'])
finally:
    (O/(os.environ.get('AR_UI_RUN_NAME','Release061Assets')+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    u.EditorPythonScripting.set_keep_python_script_alive(False)
