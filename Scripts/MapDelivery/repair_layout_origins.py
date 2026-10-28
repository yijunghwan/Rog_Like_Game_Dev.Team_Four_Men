"""Update attachment edges only in the three authored example layouts; keep local transforms and DAs."""
import json
from pathlib import Path
import unreal

report=[]
B,G=unreal.BlueprintEditorLibrary,unreal.BlueprintGraphEditor
sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
lib=unreal.SubobjectDataBlueprintFunctionLibrary
for name in ['Common','Boss','Checkpoint']:
    path='/Game/Game/Maps/Layouts/BP_Layout_'+name
    bp=unreal.load_asset(path)
    assert bp,path
    before={str(lib.get_variable_name(lib.get_data(h))) for h in sub.k2_gather_subobject_data_for_blueprint(bp)}
    assert unreal.ARMapAuthoringLibrary.attach_layout_markers_to_origin(bp),path
    assert B.compile_blueprint(bp),path
    after={str(lib.get_variable_name(lib.get_data(h))) for h in sub.k2_gather_subobject_data_for_blueprint(bp)}
    assert before<=after,'All original components must survive'
    assert unreal.EditorAssetLibrary.save_loaded_asset(bp,False),path
    report.append({'path':path,'preserved_components':len(before)})
out=Path(unreal.Paths.project_saved_dir())/'MapImplementation_20261027'
(out/'layout_origin_repair.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('MAP_LAYOUT_ORIGINS_SAVED 3')
