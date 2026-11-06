"""Reload and compile the saved UI assets; never regenerates their Designer trees."""
from pathlib import Path
import json,os,sys,unreal as u
sys.path.insert(0,str(Path(u.Paths.project_dir())/'Scripts/Acquisition'))
import build_designer_views as templates

report=[]
for key,(path,parent,_) in templates.PARTS.items():
    assert path.startswith('/Game/Game/UI/'),path
    asset=u.load_asset(path)
    assert asset is not None,path
    u.BlueprintEditorLibrary.compile_blueprint(asset)
    status=asset.get_editor_property('status')
    assert status==u.BlueprintStatus.BS_UP_TO_DATE,(path,str(status))
    assert u.EditorAssetLibrary.save_loaded_asset(asset),(path,'save')
    cls=u.load_class(None,path+'.'+path.rsplit('/',1)[1]+'_C')
    assert cls is not None,(path,'class')
    report.append(dict(key=key,path=path,status=str(status)))
theme=u.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle')
assert theme.get_editor_property('use_designer_views')
configured={str(k) for k in theme.get_editor_property('designer_parts')}
expected={str(k) for k in templates.PARTS}
assert expected.issubset(configured),(len(report),len(configured),sorted(expected-configured))
out=Path(u.Paths.project_saved_dir())/'AcquisitionUI_20261102'/(os.environ.get('AR_UI_RUN_NAME','DesignerCompile')+'-result.json')
out.write_text(json.dumps(dict(success=True,checks=[dict(name=row['path'],ok=True) for row in report],assets=report,configured_parts=sorted(configured),extra_parts=sorted(configured-expected)),ensure_ascii=False,indent=2),encoding='utf-8')
