"""Whole AAA1S composition, not isolated on-target hit sprites. No assets saved."""
import hashlib,json,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SSpreadAudit_20261021';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
CLS=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C')
POST=(P/'Saved/AAA1SSpreadFix_20261021/patch.json').exists();OUT=OUT/('After'if POST else'Before');OUT.mkdir(exist_ok=True)
TIMES=[.45,.70,1.45,1.53,1.68,1.90,2.20,2.70]
if '-AAAEarthCapture'in unreal.SystemLibrary.get_command_line():
 OUT=P/('Saved/AAA1SEarthRework_20261021/GPUFinal'if '-AAAEarthFinal'in unreal.SystemLibrary.get_command_line()else'Saved/AAA1SEarthRework_20261021/GPU');OUT.mkdir(parents=True,exist_ok=True)
 if '-AAAEarthLayers'in unreal.SystemLibrary.get_command_line():OUT=P/'Saved/AAA1SEarthRework_20261021/GPULayers';OUT.mkdir(parents=True,exist_ok=True)
 TIMES=[.45,.70,.95,1.30,1.60,1.90,2.20,4.40,4.70]
S={'phase':'startup','wall':time.monotonic(),'index':0,'captures':[]};callback=None
SUBTLE=True
if SUBTLE:
 OUT=P/'Saved/Excalibur_HTMLApply_20261023/GPU';OUT.mkdir(parents=True,exist_ok=True)
 TIMES=[.45,.70,.95,1.30,1.60,1.90,2.20,4.40,4.70]
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def component(c):
 fb=c.get_flipbook()if isinstance(c,unreal.PaperFlipbookComponent)else None
 return dict(visible=c.is_visible(),rotation=str(c.get_world_rotation()),location=str(c.get_world_location()),scale=str(c.get_world_scale()),flipbook=fb.get_name()if fb else None,frame=c.get_playback_position_in_frames()if fb else None,sort=prop(c,'translucency_sort_priority'))
def finish(error=None):
 report=dict(success=error is None,error=error,captures=S['captures'],assetsSaved=False,protectedFiles=len(before),filesUnchanged=all((P/k).exists()and sha(P/k)==v for k,v in before.items()),method='Full player/weapon/all spawned effects composition, controlled top-down D3D12 simulation; not user map')
 (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>180:raise RuntimeError('Timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=unreal.GameplayStatics.get_all_actors_of_class(world,CLS)[0];e=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)[0];S.update(p=p,e=e)
   e.set_actor_tick_enabled(False);e.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE);e.set_actor_location(p.get_actor_location()+unreal.Vector(-80,0,0),False,True)
   mod=unreal.ARStatModifierSpec();mod.set_editor_property('stat_type',unreal.ARStatType.MAX_HEALTH);mod.set_editor_property('value',100000);mod.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(e,mod);unreal.ARResourceBlueprintLibrary.restore_health(e,100000,unreal.ARSourceInfo())
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);S['rt']=rt
   if not rt:raise RuntimeError('Acquire '+str(status))
   rt.set_editor_property('Combo',3);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',3)
   camera=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D)[0];c=camera.get_component_by_class(unreal.SceneCaptureComponent2D)
   camera.set_actor_location(p.get_actor_location()+unreal.Vector(0,0,1500),False,True)
   target=unreal.RenderingLibrary.create_render_target2d(world,768,768,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.045,.055,.065,1),False,False)
   for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=1000,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=True,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():c.set_editor_property(k,v)
   flags=[]
   for name in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
    f=unreal.EngineShowFlagsSetting();f.set_editor_property('show_flag_name',name);f.set_editor_property('enabled',False);flags.append(f)
   c.set_editor_property('show_flag_settings',flags);S.update(camera=camera,capture=c,target=target)
   p.set_aim_world_location(e.get_actor_location());tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.MouseRight")');status,_=p.get_loadout_component().handle_skill_input(tag)
   if status.result!=unreal.ARRequestResult.SUCCESS:raise RuntimeError('AAA1S '+str(status))
   S.update(phase='wait',start=now())
  elif S['phase']=='wait':
   t=now()-S['start']
   if t<TIMES[S['index']]:return
   S['capture'].clear_show_only_components();S['capture'].show_only_actor_components(S['p'],False)
   if SUBTLE:
    for ground in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.StaticMeshActor):S['capture'].show_only_actor_components(ground,False)
   row=dict(time=t,body=str(prop(S['p'],'VisualMotion')),fields=[],effects=[],weapon=component(prop(prop(S['rt'],'Visual'),'Trail')))
   row['heat']=prop(prop(S['rt'],'Visual'),'Heat')
   for role in ['Visual','Attack','GroundField','MagicSword']:
    for actor in unreal.GameplayStatics.get_all_actors_of_class(world,a.cls(role)):
     S['capture'].show_only_actor_components(actor,False)
     if role=='GroundField':
      row['fields'].append(component(prop(actor,'FieldVisual')))
      if '-AAAEarthCapture'in unreal.SystemLibrary.get_command_line()or SUBTLE:row['heatedGround']=dict(radius=prop(actor,'Radius'),**component(prop(actor,'AAAGroundSurface')))
     if role=='Visual'and not prop(actor,'EffectOnly'):row['approvedComponents']={name:component(prop(actor,name))for name in ['HTMLCharge','HTMLWind','HTMLCracks']}
     if role=='Visual'and prop(actor,'EffectOnly'):row['effects'].append(dict(kind=prop(actor,'EffectKind'),**component(prop(actor,'Trail'))))
   S['row']=row;unreal.GameplayStatics.set_game_paused(world,True);S['capture'].capture_scene();S.update(phase='export',renders=0)
  elif S['phase']=='export':
   S['renders']+=1
   if S['renders']<4:return
   filename=f'aaa_{S["index"]:02}_{S["row"]["time"]:.2f}.png';unreal.RenderingLibrary.export_render_target(world,S['target'],str(OUT),filename);S['row']['file']=filename;S['captures'].append(S['row'])
   unreal.GameplayStatics.set_game_paused(world,False);S['index']+=1
   if S['index']==len(TIMES):finish()
   else:S['phase']='wait'
 except Exception:finish(traceback.format_exc())
try:
 graphs={}
 for role,names in [('Attack',['StartSecondHit','UpdateVisual']),('GroundField',['UpdateFieldVisuals']),('Visual',['InitializeEffect'])]:
  bp=a.bp(role);graphs[role]={}
  for name in names:
   graphs[role][name]=[dict(name=n.get_name(),title=str(n.get_node_title()),pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[v.get_owning_node().get_name()+'.'+str(v.get_pin_name())for v in p.list_connected_pins()])for p in n.list_all_pins()])for n in a.G.get_graph_editor_by_name(bp,name).list_all_nodes()]
 (OUT/'graphs.json').write_text(json.dumps(graphs,ensure_ascii=False,indent=2),encoding='utf-8')
 bp=a.bp('Runtime')
 for name in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(bp,name,True)
 a.compile_bp(bp)
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 floor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-50));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(100,100,1))
 if SUBTLE:
  M=unreal.MaterialEditingLibrary;preview=unreal.new_object(unreal.Material);preview.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
  pos=M.create_material_expression(preview,unreal.MaterialExpressionWorldPosition,0,0);checker=M.create_material_expression(preview,unreal.MaterialExpressionCustom,0,0)
  item=unreal.CustomInput();item.set_editor_property('input_name','WP');checker.set_editor_property('inputs',[item]);checker.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT3)
  checker.set_editor_property('code','float t=fmod(abs(floor(WP.x/50.0)+floor(WP.y/50.0)),2.0);return lerp(float3(.11,.13,.12),float3(.16,.18,.17),t);')
  M.connect_material_expressions(pos,'',checker,'WP');M.connect_material_property(checker,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR);M.recompile_material(preview);floor.static_mesh_component.set_material(0,preview)
 actors.spawn_actor_from_class(CLS,unreal.Vector(0,0,98));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(-80,0,98));actors.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1598),unreal.Rotator(pitch=-90,yaw=0))
 callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
