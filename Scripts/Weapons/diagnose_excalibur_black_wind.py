"""Read-only transient native 1S layer isolation and per-frame material/color audit."""
import ast,hashlib,json,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();MODE='A1S'if '-AuditA1S'in unreal.SystemLibrary.get_command_line()else('AA1S'if '-AuditAA1S'in unreal.SystemLibrary.get_command_line()else('A'if '-AuditBasic'in unreal.SystemLibrary.get_command_line()else'1S'));COMPARE='-CompareMaterial'in unreal.SystemLibrary.get_command_line();OUT=P/'Saved/Excalibur_BlackWindAudit_20261023'/(MODE+'_Compare'if COMPARE else MODE);OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
if '-FinalFixVerification'in unreal.SystemLibrary.get_command_line():
 OUT=P/'Saved/Excalibur_FinalFixes_20261023'/('GPU_'+MODE);OUT.mkdir(parents=True,exist_ok=True);a.OUT=OUT
CLS=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C');TIMES=([.17,.24,.32,.40,.48,.56,.64]if MODE=='A'else([.22,.28,.34,.40,.46,.52,.58,.64,.72,.80]if MODE=='A1S'else([.20,.26,.32,.38,.44,.50,.56,.62]if MODE=='AA1S'else[.71,.77,.83,.89,.95,1.01,1.07,1.13])));GROUPS=['all','wind','body'];S=dict(phase='startup',wall=time.monotonic(),index=0,group=0,rows=[]);callback=None
if COMPARE:TIMES=[.46,.50,.56];GROUPS=['all','wind','wind_stable','trail_only','second_only','body']
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def component(c):
 color=prop(c,'sprite_color');fb=c.get_flipbook()if isinstance(c,unreal.PaperFlipbookComponent)else None;frame=c.get_playback_position_in_frames()if fb else None;sprite=fb.get_sprite_at_frame(frame)if fb else(c.get_sprite()if isinstance(c,unreal.PaperSpriteComponent)else None);material=c.get_material(0)
 return dict(name=c.get_name(),visible=c.is_visible(),color=[color.r,color.g,color.b,color.a],material=material.get_path_name()if material else None,clip=fb.get_path_name()if fb else None,frame=frame,sprite=sprite.get_path_name()if sprite else None,texture=prop(sprite,'source_texture').get_path_name()if sprite else None,scale=str(c.get_world_scale()),sort=prop(c,'translucency_sort_priority'))
def finish(error=None):
 changed=[k for k,v in before.items()if not(P/k).exists()or sha(P/k)!=v];(OUT/'report.json').write_text(json.dumps(dict(success=error is None,error=error,mode=MODE,rows=S['rows'],filesUnchanged=not changed,changed=changed,scope='Disposable native input; same frozen time rendered as full/wind-only/body-only; no saved asset writes'),ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def select_group(world):
 c=S['capture'];c.clear_show_only_components();group=GROUPS[S['group']]
 for part,material in S.get('material_backup',[]):part.set_material(0,material)
 S['material_backup']=[]
 for f in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.StaticMeshActor):c.show_only_actor_components(f,False)
 if group in ['all','body']:c.show_only_actor_components(S['p'],False)
 if group=='all':
  for role in ['Visual','Attack','GroundField','MagicSword']:
   for actor in unreal.GameplayStatics.get_all_actors_of_class(world,a.cls(role)):c.show_only_actor_components(actor,False)
 if group in ['wind','wind_stable','trail_only','second_only']:
  for x in unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('Visual')):
   if prop(x,'EffectOnly'):continue
   for name in ['Trail','SecondTrail','ThrustWind','AA1SSlash',*[f'RetreatPath{i}'for i in range(4)]]:
    part=prop(x,name)
    if group=='trail_only'and name!='Trail':continue
    if group=='second_only'and name!='SecondTrail':continue
    if part.is_visible():
     if group=='wind_stable':S['material_backup'].append((part,part.get_material(0)));part.set_material(0,unreal.load_asset(a.ART+'/Materials/M_Excalibur_PixelExposureStable'))
     c.show_only_component(part)
 c.capture_scene();S.update(phase='export',renders=0)
def tick(dt):
 try:
  if time.monotonic()-S['wall']>150:raise RuntimeError('Timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=unreal.GameplayStatics.get_all_actors_of_class(world,CLS)[0];S['p']=p;p.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);a.need(rt is not None,str(status));S['rt']=rt;rt.set_editor_property('Charges',3);rt.set_editor_property('Combo',1 if MODE=='A1S'else(2 if MODE=='AA1S'else 0));rt.set_editor_property('ComboDeadline',now()+10)
   cam=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D)[0];cam.set_actor_location(p.get_actor_location()+unreal.Vector(0,0,1500),False,True);c=cam.get_component_by_class(unreal.SceneCaptureComponent2D);target=unreal.RenderingLibrary.create_render_target2d(world,512,512,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.045,.055,.065,1),False,False)
   for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=700,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=True,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():c.set_editor_property(k,v)
   flags=[]
   for name in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
    f=unreal.EngineShowFlagsSetting();f.set_editor_property('show_flag_name',name);f.set_editor_property('enabled',False);flags.append(f)
   c.set_editor_property('show_flag_settings',flags);S.update(capture=c,target=target)
   p.set_aim_world_location(p.get_actor_location()+unreal.Vector(-1000,0,0));tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+('MouseLeft'if MODE=='A'else'MouseRight')+'")');status,_=p.get_loadout_component().handle_skill_input(tag);a.need(status.result==unreal.ARRequestResult.SUCCESS,str(status));S.update(start=now(),phase='wait')
  elif S['phase']=='wait':
   t=now()-S['start']
   if t<TIMES[S['index']]:return
   row=dict(t=t,player=[component(c)for c in S['p'].get_components_by_class(unreal.PaperFlipbookComponent)],visual=[])
   v=prop(S['rt'],'Visual')
   for name in ['Trail','SecondTrail','ThrustWind','AA1SSlash','Blade']:
    c=prop(v,name);row['visual'].append(component(c))
   S['rows'].append(row);unreal.GameplayStatics.set_game_paused(world,True);S['group']=0;select_group(world)
  elif S['phase']=='export':
   S['renders']+=1
   if S['renders']<4:return
   name=f'{S["index"]:02}_{GROUPS[S["group"]]}.png';unreal.RenderingLibrary.export_render_target(world,S['target'],str(OUT),name);S['rows'][-1].setdefault('captures',{})[GROUPS[S['group']]]=name;S['group']+=1
   if S['group']<len(GROUPS):select_group(world)
   else:
    unreal.GameplayStatics.set_game_paused(world,False);S['index']+=1
    if S['index']==len(TIMES):finish()
    else:S['phase']='wait'
 except Exception:finish(traceback.format_exc())
try:
 for n in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),n,True)
 a.compile_bp(a.bp('Runtime'));unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);fixture=actors.spawn_actor_from_class(CLS,unreal.Vector(0,0,100));h=fixture.get_component_by_class(unreal.CapsuleComponent).get_scaled_capsule_half_height();floor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-h-51));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.static_mesh_component.set_collision_profile_name('BlockAll');floor.set_actor_scale3d(unreal.Vector(100,100,1))
 M=unreal.MaterialEditingLibrary;mat=unreal.new_object(unreal.Material);mat.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT);color=M.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector,0,0);color.set_editor_property('constant',unreal.LinearColor(.10,.13,.15,1));M.connect_material_property(color,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR);M.recompile_material(mat);floor.static_mesh_component.set_material(0,mat)
 actors.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1600),unreal.Rotator(pitch=-90,yaw=0));callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
