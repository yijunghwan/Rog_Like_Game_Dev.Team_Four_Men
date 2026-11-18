"""Cold-load only: check the actual saved graph/defaults after migration."""
from pathlib import Path
import json,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/PassiveCapacity_20261117'
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor
R={'success':False,'players':[]}
try:
    for path in ['/Game/Game/Objects/Characters/Player/BP_Player_Pixel','/Game/Game/Tests/Player/BP_test_Player']:
        bp=unreal.load_asset(path);assert bp,path
        assert B.compile_blueprint(bp),path
        cdo=unreal.get_default_object(B.generated_class(bp))
        cap=cdo.get_max_passive_relic_count()
        R['players'].append({'path':path,'capacity':cap,'base':cdo.get_stats_component().get_base_stat(unreal.ARStatType.MAX_PASSIVE_RELIC_COUNT)})
        assert cap==3,(path,cap)
    # Despite its name this legacy asset is a game mode, not a player pawn.
    assert B.compile_blueprint(unreal.load_asset('/Game/Game/Tests/Blueprints/BP_TestPlayer'))
    bp=unreal.load_asset('/Game/Game/Maps/System/BP_RoomManager');assert B.compile_blueprint(bp)
    cdo=unreal.get_default_object(B.generated_class(bp))
    assert cdo.get_editor_property('층당_추가_패시브칸')==2
    assert cdo.get_editor_property('마지막_처리_층')==0
    ed=G.get_graph_editor_by_name(bp,'패시브칸_층변경처리');assert ed and len(ed.list_nodes_with_errors())==0
    R['function_nodes']=len(ed.list_all_nodes())
    style=unreal.load_asset('/Game/Game/UI/Styles/DA_RunUIStyle')
    assert str(dict(style.get_editor_property('stat_names'))[unreal.ARStatType.MAX_PASSIVE_RELIC_COUNT])=='최대 패시브 유물 수'
    assert len(dict(style.get_editor_property('stat_descriptions')))>=55
    R['success']=True
finally:
    (O/'cold-validation.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
