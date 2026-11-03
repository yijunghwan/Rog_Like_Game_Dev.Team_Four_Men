"""Read-only load audit for the 0.6.0 UI/weapon assets and user floor settings."""
from pathlib import Path
import hashlib,json,os,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/AcquisitionUI_20261102'
R={'success':False,'assets':[]}
try:
    paths=['/Game/Game/UI/Styles/DA_RunUIStyle','/Game/Game/UI/Widgets/WBP_RunHUD','/Game/Game/UI/Widgets/WBP_RunUIRoot',
           '/Game/Game/Objects/Characters/Player/BP_Player_Pixel','/Game/Game/Maps/Data/Floors/DA_Floor_Example_01']
    paths += ['/Game/Game/Objects/Items/Weapons/'+family+'/DA/DA_'+family for family in ('SealedCaliburn','Caliburn','Excalibur')]
    for path in paths:
        asset=unreal.load_asset(path);assert asset,path
        rel=path.replace('/Game/','Content/')+'.uasset';data=(P/rel).read_bytes()
        R['assets'].append({'path':path,'class':asset.get_class().get_name(),'size':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    floor=unreal.load_asset(paths[4])
    R['floor']={'id':str(floor.get_editor_property('floor_id')),'rooms':floor.get_editor_property('total_room_count'),
        'start_room':str(floor.get_editor_property('start_room')),'next_floor':str(floor.get_editor_property('next_floor')),
        'checkpoint':str(floor.get_editor_property('checkpoint_room')),'generation':str(floor.get_editor_property('generation')),
        'groups':[str(x) for x in floor.get_editor_property('groups')],'requirements':[str(x) for x in floor.get_editor_property('requirements')]}
    R['catalog_errors']=[str(x) for x in unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()]
    assert not R['catalog_errors'],R['catalog_errors']
    R['success']=True
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    (O/(os.environ.get('AR_UI_RUN_NAME','Release060Assets')+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
