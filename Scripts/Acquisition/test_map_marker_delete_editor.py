"""Exercise real editor workbench against owned fixtures. No original gameplay asset saves."""
from pathlib import Path
import hashlib,json,os,traceback,unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/MapMarkerDelete_20261103';O.mkdir(exist_ok=True)
ROOT='/Game/Game/Maps/Layouts/__DeleteTest_20261103'
E=unreal.EditorAssetLibrary;B=unreal.BlueprintEditorLibrary;A=unreal.ARMapAuthoringLibrary
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
R={'success':False,'checks':[],'owned':[]}
sources=['Content/Game/Maps/Data/Rooms/DA_Room_Start_01.uasset','Content/Game/Maps/Layouts/BP_Layout_Start.uasset','Content/Game/Maps/Layouts/BP_Layout_Common.uasset','Content/Game/Maps/Main/LevelTestXY.umap']
before={f:hashlib.sha256((P/f).read_bytes()).hexdigest() for f in sources}
def ck(value,name):
    R['checks'].append({'name':name,'ok':bool(value)});assert value,name
def valid(a):return a and unreal.SystemLibrary.is_valid(a)
def make(name,parent):
    path=ROOT+'/'+name;assert not E.does_asset_exist(path),path
    factory=unreal.BlueprintFactory();factory.set_editor_property('parent_class',parent)
    bp=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,ROOT,unreal.Blueprint,factory);assert bp;R['owned'].append(path)
    B.compile_blueprint(bp);return bp
def save(bp):
    B.compile_blueprint(bp);assert bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE
    assert E.save_loaded_asset(bp,False)
def points(a):return {str(c.get_editor_property('MarkerId')) for c in a.get_components_by_class(unreal.ARMapSpawnPointComponent)}
def placements(a):return {str(c.get_editor_property('PlacementId')) for c in a.get_components_by_class(unreal.ARMapPlacementComponent)}
def delete(tool,key,placement=False):
    tool.set_editor_property('SelectId',key);tool.set_editor_property('bSelectPlacement',placement);tool.delete_selected_id()
try:
    assert not E.does_directory_exist(ROOT),'Test fixture folder exists; preserve it and inspect previous run.'
    parent=make('BP_Layout_DeleteParent',unreal.ARMapLayoutActor)
    for key,x in [('Keep',-150),('Delete',150)]:
        marker=A.ensure_map_component(parent,unreal.ARMapSpawnPointComponent,'Point_'+key)
        marker.set_editor_property('MarkerId',key);marker.set_editor_property('relative_location',unreal.Vector(x,100,15))
        obj=A.ensure_map_component(parent,unreal.ARMapPlacementComponent,'Placement_'+key)
        for k,v in {'PlacementId':key,'ActorClass':unreal.TargetPoint,'relative_location':unreal.Vector(x,-100,15)}.items():obj.set_editor_property(k,v)
    B.compile_blueprint(parent);ck(A.attach_layout_markers_to_origin(parent),'배치 원점 유지');save(parent)
    parent_hash=hashlib.sha256((P/'Content/Game/Maps/Layouts/__DeleteTest_20261103/BP_Layout_DeleteParent.uasset').read_bytes()).hexdigest()
    child=make('BP_Layout_DeleteChild',B.generated_class(parent));save(child)
    room=E.duplicate_asset('/Game/Game/Maps/Data/Rooms/DA_Room_Start_01',ROOT+'/DA_Room_DeleteTest');assert room;R['owned'].append(ROOT+'/DA_Room_DeleteTest')
    room.set_editor_property('LayoutClass',B.generated_class(child));room.set_editor_property('VariantId','DeleteTest');assert E.save_loaded_asset(room,False)
    author_map=ROOT+'/L_AuthorDeleteTest';assert level.new_level(author_map,False);R['owned'].append(author_map)
    tool=actors.spawn_actor_from_class(unreal.ARMapVisualWorkbench,unreal.Vector());tool.set_editor_property('RoomDefinition',room);tool.build_preview()
    ck(valid(tool.get_preview_layout()),'실제 편집용 방 미리보기 생성')
    ck(points(tool.get_preview_layout())=={'Keep','Delete'} and placements(tool.get_preview_layout())=={'Keep','Delete'},'상속된 소환점/객체 모두 표시')
    keep=tool.get_spawn_handle('Keep').get_actor_transform()
    tool.set_editor_property('NewMarkerId','NewPending');tool.set_editor_property('NewRuleId','None');tool.add_spawn_point()
    ck(valid(tool.get_spawn_handle('NewPending')),'저장 전 추가한 소환점')
    delete(tool,'NewPending');ck(not valid(tool.get_spawn_handle('NewPending')),'추가 직후 소환점 삭제')
    tool.build_preview();ck(points(tool.get_preview_layout())=={'Keep','Delete'},'저장 전 다시 열기로 변경 취소')
    delete(tool,'Delete')
    ck(points(tool.get_preview_layout())=={'Keep'},'상속 소환점 제외')
    ck(placements(tool.get_preview_layout())=={'Keep','Delete'},'같은 ID 객체 배치와 구분')
    ck(tool.get_spawn_handle('Keep').get_actor_transform()==keep,'다른 소환점 위치 유지')
    tool.build_preview();ck(points(tool.get_preview_layout())=={'Keep','Delete'},'상속 소환점 삭제도 저장 전 취소 가능')
    # Keep a pending movement while deleting another item.
    moved=unreal.Vector(-220,140,15);tool.get_spawn_handle('Keep').set_actor_location(moved,False,False)
    delete(tool,'Delete');delete(tool,'Delete',True)
    ck(not valid(tool.get_spawn_handle('Delete')) and not valid(tool.get_placement_handle('Delete')),'표시점 및 객체 미리보기 제거')
    before_ids=list(tool.get_preview_layout().get_editor_property('ExcludedSpawnPointIds'))
    delete(tool,'Missing');ck(list(tool.get_preview_layout().get_editor_property('ExcludedSpawnPointIds'))==before_ids,'없는 ID 삭제는 무변경')
    actors.set_selected_level_actors([tool]);tool.save_layout()
    ck('저장했습니다' in str(tool.get_editor_property('Status')),'기존 배치 저장 버튼 성공')
    ck(points(tool.get_preview_layout())=={'Keep'} and placements(tool.get_preview_layout())=={'Keep'},'저장 후 새 미리보기에서 삭제 유지')
    ck(tool.get_spawn_handle('Keep').get_actor_location().distance(moved)<.01,'삭제와 함께 다른 항목 이동 저장')
    child_cdo=unreal.get_default_object(B.generated_class(child))
    ck([str(x) for x in child_cdo.get_editor_property('ExcludedSpawnPointIds')]==['Delete'],'자식 BP 제외 ID 저장')
    parent_actor=actors.spawn_actor_from_class(B.generated_class(parent),unreal.Vector(2000,0,0))
    ck(points(parent_actor)=={'Keep','Delete'} and placements(parent_actor)=={'Keep','Delete'},'부모 BP 실행 인스턴스는 원래 배치 유지')
    ck(hashlib.sha256((P/'Content/Game/Maps/Layouts/__DeleteTest_20261103/BP_Layout_DeleteParent.uasset').read_bytes()).hexdigest()==parent_hash,'부모 BP 파일 해시 동일')
    actors.destroy_actor(parent_actor)
    # Restore saved exclusions using editable child defaults, then delete once more for the PIE fixture.
    child_cdo.set_editor_property('ExcludedSpawnPointIds',[]);child_cdo.set_editor_property('ExcludedPlacementIds',[]);save(child)
    tool.build_preview();ck(points(tool.get_preview_layout())=={'Keep','Delete'} and placements(tool.get_preview_layout())=={'Keep','Delete'},'제외 목록 해제로 저장된 상속 항목 복원')
    delete(tool,'Delete');delete(tool,'Delete',True);tool.save_layout()
    ck(points(tool.get_preview_layout())=={'Keep'},'복원 후 재삭제/저장')
    tool.clear_preview();actors.destroy_actor(tool)
    floor=E.duplicate_asset('/Game/Game/Maps/Rewards/Examples/DA_Floor_ChestPreview',ROOT+'/DA_Floor_DeleteTest');assert floor;R['owned'].append(ROOT+'/DA_Floor_DeleteTest')
    floor.set_editor_property('StartRoom',room);floor.set_editor_property('NextFloor',floor);assert E.save_loaded_asset(floor,False)
    game_map=ROOT+'/L_RuntimeDeleteTest';assert level.new_level_from_template(game_map,'/Game/Game/Maps/Main/LevelTestXY');R['owned'].append(game_map)
    managers=[a for a in actors.get_all_level_actors() if a.get_component_by_class(unreal.ARMapRuntimeComponent)]
    ck(len(managers)==1,'격리 실행 맵 관리자 하나')
    managers[0].get_component_by_class(unreal.ARMapRuntimeComponent).set_editor_property('InitialFloor',floor)
    ck(level.save_current_level(),'격리 실행 맵만 저장');R.update(success=True,runtime_map=game_map)
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
finally:
    R['originals_unchanged']=all(hashlib.sha256((P/f).read_bytes()).hexdigest()==h for f,h in before.items())
    R['success']=R['success'] and R['originals_unchanged'];R['source_hashes']=before
    (O/'editor-result.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
