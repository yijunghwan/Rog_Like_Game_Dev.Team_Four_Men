"""Read-only release load/compile audit. Never saves assets or adjusts user values."""
from pathlib import Path
import json,os,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/Release060Final_20261104';O.mkdir(exist_ok=True)
print('\n'.join((P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]))
report={'success':False,'assets':[]}
try:
    for relative in json.loads((O/'pending-assets.json').read_text(encoding='utf-8')):
        path='/Game/'+str(Path(relative).with_suffix('')).replace('\\','/').removeprefix('Content/')
        asset=unreal.load_asset(path);assert asset,path
        if isinstance(asset,unreal.Blueprint):
            unreal.BlueprintEditorLibrary.compile_blueprint(asset)
            assert 'ERROR' not in str(asset.get_editor_property('Status')).upper(),path
        report['assets'].append({'path':path,'class':asset.get_class().get_name()})
    cls=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C');cdo=unreal.get_default_object(cls)
    report['player_base_stats']={str(k):float(v) for k,v in cdo.get_stats_component().get_editor_property('BaseStats').items()}
    report['player_run_ui_enabled']=bool(cdo.get_component_by_class(unreal.ARRunUIComponent).get_editor_property('enabled'))
    report['catalog_errors']=[str(x) for x in unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()]
    assert not report['catalog_errors'],report['catalog_errors']
    report['success']=True
except Exception:
    report['error']=traceback.format_exc();unreal.log_error(report['error'])
finally:
    (O/'saved-assets.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
