"""Reuse the established disposable D3D12 composition fixture, never its save paths."""
import ast,json,sys,time,hashlib,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();BASE=P/'Saved/Excalibur_BalanceVFX_20261023';GOLD='-BalanceGold'in unreal.SystemLibrary.get_command_line();OUT=BASE/('GPUGold'if GOLD else'GPU');OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
CLS=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C');SUBTLE=True;TIMES=[.45,.53,.70,.86,1.10,1.48,1.56,1.72,2.00,2.70,3.20,4.40,4.70]if not GOLD else[.72,.92,1.05,1.15,1.35,1.75]
S=dict(phase='startup',wall=time.monotonic(),index=0,captures=[]);callback=None
source=(P/'Scripts/Weapons/capture_excalibur_html_approved.py').read_text(encoding='utf-8');tree=ast.parse(source)
if GOLD:
 source=source.replace("rt.set_editor_property('Combo',3)","rt.set_editor_property('Combo',0)");tree=ast.parse(source)
# Only function definitions. The prior script's top-level setup/paths never run.
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef)],type_ignores=[]),'<capture fixture functions>','exec'))
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
 for n in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),n,True)
 a.compile_bp(a.bp('Runtime'))
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 fixture=actors.spawn_actor_from_class(CLS,unreal.Vector(0,0,100));h=fixture.get_component_by_class(unreal.CapsuleComponent).get_scaled_capsule_half_height()
 floor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-h-51));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.static_mesh_component.set_collision_profile_name('BlockAll');floor.set_actor_scale3d(unreal.Vector(100,100,1))
 M=unreal.MaterialEditingLibrary;preview=unreal.new_object(unreal.Material);preview.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
 pos=M.create_material_expression(preview,unreal.MaterialExpressionWorldPosition,0,0);checker=M.create_material_expression(preview,unreal.MaterialExpressionCustom,0,0);item=unreal.CustomInput();item.set_editor_property('input_name','WP');checker.set_editor_property('inputs',[item]);checker.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT3);checker.set_editor_property('code','float t=fmod(abs(floor(WP.x/50.0)+floor(WP.y/50.0)),2.0);return lerp(float3(.11,.13,.12),float3(.16,.18,.17),t);');M.connect_material_expressions(pos,'',checker,'WP');M.connect_material_property(checker,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR);M.recompile_material(preview);floor.static_mesh_component.set_material(0,preview)
 actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(-80,0,100));actors.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1600),unreal.Rotator(pitch=-90,yaw=0));callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
