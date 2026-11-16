"""Editor-only fixture and opt-in player audio installation, no production enemy edits."""
import json,traceback
from pathlib import Path
import unreal as u
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/WeaponRework063_20261115'
E=u.EditorAssetLibrary;B=u.BlueprintEditorLibrary;T=u.AssetToolsHelpers.get_asset_tools()
ROOT='/Game/Game/Tests/Blueprints'
try:
    player=u.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel');assert player
    sub=u.get_engine_subsystem(u.SubobjectDataSubsystem);lib=u.SubobjectDataBlueprintFunctionLibrary
    handles=sub.k2_gather_subobject_data_for_blueprint(player)
    matches=[lib.get_associated_object(lib.get_data(h)) for h in handles if str(lib.get_variable_name(lib.get_data(h)))=='CombatFeedback']
    if not matches:
        h,error=sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=handles[0],new_class=u.ARPlayerFeedbackComponent,blueprint_context=player));assert not str(error),error
        assert sub.rename_subobject(h,'CombatFeedback')
        component=lib.get_associated_object(lib.get_data(h))
    else:component=matches[0]
    component.set_editor_property('profile',u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation'))
    B.compile_blueprint(player);assert E.save_loaded_asset(player,False)
    mode=E.load_asset(ROOT+'/BP_CombatPresentationMode')
    if not mode:mode=E.duplicate_asset('/Game/Game/Tests/Blueprints/BP_TestPlayer',ROOT+'/BP_CombatPresentationMode')
    assert mode
    B.compile_blueprint(mode);u.get_default_object(B.generated_class(mode)).set_editor_property('default_pawn_class',B.generated_class(player));assert E.save_loaded_asset(mode,False)
    level=u.get_editor_subsystem(u.LevelEditorSubsystem);actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    path='/Game/Game/Tests/Maps/L_CombatPresentation'
    if E.does_asset_exist(path):level.load_level(path)
    else:
        assert level.new_level(path)
        world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world();world.get_world_settings().set_editor_property('default_game_mode',B.generated_class(mode))
        mat=T.create_asset('M_TestFloor','/Game/Game/Tests/Assets/Materials',u.Material,u.MaterialFactoryNew())
        mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
        c=u.MaterialEditingLibrary.create_material_expression(mat,u.MaterialExpressionConstant3Vector);c.set_editor_property('constant',u.LinearColor(.11,.13,.15,1));u.MaterialEditingLibrary.connect_material_property(c,'',u.MaterialProperty.MP_EMISSIVE_COLOR);u.MaterialEditingLibrary.recompile_material(mat);E.save_loaded_asset(mat,False)
        floor=actors.spawn_actor_from_class(u.StaticMeshActor,u.Vector(0,0,-10));floor.set_actor_label('Test_Floor');mesh=floor.get_component_by_class(u.StaticMeshComponent);mesh.set_static_mesh(u.load_asset('/Engine/BasicShapes/Cube'));mesh.set_material(0,mat);floor.set_actor_scale3d(u.Vector(35,35,.2))
        start=actors.spawn_actor_from_class(u.PlayerStart,u.Vector(0,0,100));start.set_actor_label('Test_PlayerStart')
        dummy=B.generated_class(u.load_asset('/Game/Game/Tests/Blueprints/BP_CombatTestDummy'))
        for i,scale in enumerate([1,4,6]):
            a=actors.spawn_actor_from_class(dummy,u.Vector((i-1)*600,600,100));a.set_actor_label('Dummy_'+str(scale)+'x');a.set_actor_scale3d(u.Vector(scale,scale,scale))
        for i,name in enumerate(['SealedCaliburn','Caliburn','Excalibur']):
            cls=B.generated_class(u.load_asset(f'/Game/Game/Objects/Items/Weapons/{name}/BP_{name}_Pickup'))
            a=actors.spawn_actor_from_class(cls,u.Vector((i-1)*180,-160,30));a.set_actor_label('Pickup_'+name)
        assert level.save_current_level()
    (OUT/'fixture-result.json').write_text(json.dumps(dict(success=True,level=path,player_audio_installed=True,production_enemy_classes_modified=False)),encoding='utf-8')
except Exception:
    (OUT/'fixture-error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
