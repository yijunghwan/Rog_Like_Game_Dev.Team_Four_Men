"""Create an isolated, editor-only authoring level and copies. Never overwrite assets."""
import json, traceback
from pathlib import Path
import unreal

root='/Game/Game/Maps/Authoring'
out=Path(unreal.Paths.project_saved_dir())/'MapVisualAuthoring_20261028'
out.mkdir(exist_ok=True)
E=unreal.EditorAssetLibrary
B=unreal.BlueprintEditorLibrary
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
paths={'host':root+'/BP_Room_VisualExample','layout':root+'/BP_Layout_VisualExample','room':root+'/DA_Room_VisualExample','level':root+'/L_RoomAuthoring'}
result={'paths':paths,'created':[]}
try:
    occupied=[v for v in paths.values() if E.does_asset_exist(v)]
    if occupied: raise RuntimeError('대상 에셋이 이미 존재하여 덮어쓰지 않습니다: '+str(occupied))
    E.make_directory(root)
    tools=unreal.AssetToolsHelpers.get_asset_tools()
    def child(name,parent):
        source=E.load_asset(parent);assert source
        factory=unreal.BlueprintFactory();factory.set_editor_property('parent_class',B.generated_class(source))
        result=tools.create_asset(name,root,None,factory);assert result
        return result
    host=child('BP_Room_VisualExample','/Game/Game/Maps/Rooms/BP_RoomBase_XY')
    layout=child('BP_Layout_VisualExample','/Game/Game/Maps/Layouts/BP_Layout_Start')
    room=E.duplicate_asset('/Game/Game/Maps/Data/Rooms/DA_Room_Start_01',paths['room']);assert room
    result['created'] += [paths['host'],paths['layout'],paths['room']]
    for bp in (host,layout):
        B.compile_blueprint(bp)
        assert bp.get_editor_property('status') == unreal.BlueprintStatus.BS_UP_TO_DATE
        assert E.save_loaded_asset(bp,False)
    room.set_editor_property('VariantId','VisualExample_01')
    room.set_editor_property('DisplayName','시각 제작 예제 시작방')
    room.set_editor_property('RoomHostClass',B.generated_class(host))
    room.set_editor_property('LayoutClass',B.generated_class(layout))
    assert E.save_loaded_asset(room,False)
    assert level.new_level(paths['level'],False)
    tool=actors.spawn_actor_from_class(unreal.ARMapVisualWorkbench,unreal.Vector(0,0,0));assert tool
    tool.set_actor_label('방 제작 도구')
    tool.set_editor_property('RoomDefinition',room)
    sun=actors.spawn_actor_from_class(unreal.DirectionalLight,unreal.Vector(0,0,0));assert sun
    sun.set_actor_label('제작 화면 조명')
    sun.set_actor_rotation(unreal.Rotator(-50,30,0),False)
    sky=actors.spawn_actor_from_class(unreal.SkyLight,unreal.Vector(0,0,0));assert sky
    sky.set_actor_label('제작 화면 하늘 조명')
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    assert unreal.EditorLoadingAndSavingUtils.save_map(world,paths['level'])
    result['created'].append(paths['level']);result['success']=True
except Exception:
    result['success']=False;result['error']=traceback.format_exc()
finally:
    (out/'create_example.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    unreal.log('MAP_VISUAL_EXAMPLE '+str(result))
    unreal.SystemLibrary.quit_editor()
