"""Independent /Game/MAPS workspace. Original packages/level are never saved."""
import json,hashlib,traceback
from pathlib import Path
import unreal
ROOT='/Game/MAPS'
OUT=Path(unreal.Paths.project_saved_dir())/'MapMovement_20261027';OUT.mkdir(exist_ok=True)
E=unreal.EditorAssetLibrary;B=unreal.BlueprintEditorLibrary
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
report={'mapping':{},'saved':[]}
try:
    assert not E.does_asset_exist('/Game/Game/Maps/Main/LevelTestXY'),'Historical copy tool retired. Current assets are under Content/Game/Maps; use create_room_runtime.py only when intentionally recreating examples.'
    for src in ['/Game/Map','/Game/Game/Maps']:
        for path in E.list_assets(src,True,False):
            package=path.split('.')[0]
            destination=ROOT+package[len(src):]
            report['mapping'][package]=destination
    report['mapping']['/Game/Game/Tests/Blueprints/BP_TestPlayer']=ROOT+'/System/BP_MapGameMode'
    assert len(set(report['mapping'].values()))==len(report['mapping'])
    existing=[dst for dst in report['mapping'].values() if E.does_asset_exist(dst)]
    prior={}
    if existing:
        prior=json.loads((OUT/'workspace_creation.json').read_text(encoding='utf8'))
        assert prior['mapping']==report['mapping'] and len(existing)==len(report['mapping']),'Existing destinations are not this operation\'s complete copied set'
        report['copy_result']='Resume existing copied set; no overwrites'
    else:
        copied=unreal.ARMapAuthoringLibrary.copy_map_packages(report['mapping'])
        report['copy_result']=str(copied)
    assert all(E.does_asset_exist(dst) for dst in report['mapping'].values()),'Copy did not produce all assets'
    blueprints=[]
    for dst in report['mapping'].values():
        asset=unreal.load_asset(dst);assert asset,dst
        if isinstance(asset,unreal.Blueprint):blueprints.append(asset)
    for bp in blueprints:
        B.compile_blueprint(bp)
        assert bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,bp.get_path_name()
    if not prior.get('tile_defaults_restored'):
        assert unreal.ARMapAuthoringLibrary.restore_copied_map_tile_defaults(),'Copied tile component overrides were not restored'
        bp=unreal.load_asset(ROOT+'/BP_RoomBase_XY');B.compile_blueprint(bp)
        assert bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE
    report['tile_defaults_restored']=True
    assert E.save_directory(ROOT,False,True)
    report['blueprints']=len(blueprints)
    # The copied package graph must be self contained for map-owned assets.
    registry=unreal.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([ROOT],True)
    opts=unreal.AssetRegistryDependencyOptions(include_soft_package_references=True,include_hard_package_references=True,include_searchable_names=False,include_soft_management_references=False,include_hard_management_references=False)
    outside=[]
    for dst in report['mapping'].values():
        for dep in registry.get_dependencies(dst,opts) or []:
            if str(dep).startswith('/Game/Map/') or str(dep).startswith('/Game/Game/Maps/'):
                outside.append((dst,str(dep)))
    report['old_map_dependencies']=outside
    assert not outside,'Some copied references still use old map roots: '+str(outside[:6])
    is_new_level=not E.does_asset_exist(ROOT+'/LevelTestXY')
    if is_new_level:assert level.new_level(ROOT+'/LevelTestXY',False)
    else:assert level.load_level(ROOT+'/LevelTestXY')
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    if is_new_level:
        gm=unreal.load_class(None,ROOT+'/System/BP_MapGameMode.BP_MapGameMode_C');assert gm
        world.get_world_settings().set_editor_property('default_game_mode',gm)
        manager=actors.spawn_actor_from_class(unreal.load_class(None,ROOT+'/BP_RoomManager.BP_RoomManager_C'),unreal.Vector(0,0,0))
        assert manager;manager.set_actor_label('MAPS_RoomManager')
        runtime=manager.get_component_by_class(unreal.ARMapRuntimeComponent)
        runtime.set_editor_property('InitialFloor',unreal.load_asset(ROOT+'/Data/Floors/DA_Floor_Example_01'))
        start=actors.spawn_actor_from_class(unreal.PlayerStart,unreal.Vector(0,0,250));assert start
        start.set_actor_label('MAPS_PlayerStart')
        bounds=actors.spawn_actor_from_class(unreal.NavMeshBoundsVolume,unreal.Vector(0,0,0));assert bounds
        bounds.set_actor_label('MAPS_NavigationBounds')
        _,extent=bounds.get_actor_bounds(False)
        assert extent.x>0 and extent.y>0,'Navigation volume brush is empty'
        bounds.set_actor_scale3d(unreal.Vector(1600/extent.x,1600/extent.y,500/max(extent.z,1)))
        navs=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.RecastNavMesh)
        if not navs:navs=[actors.spawn_actor_from_class(unreal.RecastNavMesh,unreal.Vector(0,0,0))]
        assert navs[0];navs[0].set_editor_property('runtime_generation',unreal.RuntimeGenerationType.DYNAMIC)
    # Original LevelTestXY uses these movable lights. Missing lights render lit floor
    # tiles black even though collision/movement tests pass. Preserve existing tuning.
    labels={a.get_actor_label() for a in actors.get_all_level_actors()}
    lighting_added=False
    if 'MAPS_DirectionalLight' not in labels:
        light=actors.spawn_actor_from_class(unreal.DirectionalLight,unreal.Vector(0,0,0))
        light.set_actor_label('MAPS_DirectionalLight')
        light.set_actor_rotation(unreal.Rotator(-16.285559,43.731944,112.360672),False)
        component=light.get_component_by_class(unreal.DirectionalLightComponent)
        component.set_editor_property('mobility',unreal.ComponentMobility.MOVABLE)
        component.set_editor_property('intensity',2.0)
        component.set_editor_property('use_temperature',True)
        lighting_added=True
    if 'MAPS_SkyLight' not in labels:
        sky=actors.spawn_actor_from_class(unreal.SkyLight,unreal.Vector(0,0,0))
        sky.set_actor_label('MAPS_SkyLight')
        component=sky.get_component_by_class(unreal.SkyLightComponent)
        component.set_editor_property('mobility',unreal.ComponentMobility.MOVABLE)
        component.set_editor_property('intensity',1.0)
        # There is no sky atmosphere in this indoor scene; realtime capture warns
        # and yields black. Static scene capture keeps the intended dark exterior.
        component.set_editor_property('real_time_capture',False)
        lighting_added=True
    if not prior.get('scene_lighting_complete'):
        sky=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='MAPS_SkyLight')
        sky.get_component_by_class(unreal.SkyLightComponent).set_editor_property('real_time_capture',False)
        lighting_added=True
    report['scene_lighting_complete']=True
    if is_new_level or lighting_added:assert level.save_current_level()
    report['level']=ROOT+'/LevelTestXY'
    report['actors']=[a.get_actor_label() for a in actors.get_all_level_actors()]
    # Original package bytes must match the verified pre-operation backup.
    backup=json.loads((OUT/'backup.json').read_text(encoding='utf8'))
    manifest=json.loads((Path(backup['root'])/'manifest.json').read_text(encoding='utf8'))
    project=Path(unreal.Paths.project_dir())
    changed=[rel for rel,digest in manifest.items() if rel.startswith('Content/') and hashlib.sha256((project/rel).read_bytes()).hexdigest()!=digest]
    assert not changed,'Original packages changed: '+str(changed)
    report.update(success=True,original_packages_unchanged=True)
    unreal.log('MAPS_WORKSPACE_OK packages='+str(len(report['mapping'])))
except Exception:
    report.update(success=False,error=traceback.format_exc());unreal.log_error(report['error'])
finally:
    (OUT/'workspace_creation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    unreal.SystemLibrary.quit_editor()
