"""GPU scene-capture of the saved BP in a disposable world, no asset/map saves."""
import json,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/PlayerPixel_20261018/GPU';OUT.mkdir(parents=True,exist_ok=True)
CLS=unreal.BlueprintEditorLibrary.generated_class(unreal.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel'))
CASES=[('Idle',i,16)for i in range(8)]+[('Slash',4,5),('Cast',3,1),('Plant',4,4),('Roll',2,5),('Death',0,35)]
S={'phase':'startup','wall':time.monotonic(),'index':0,'frames':0,'files':[]};unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def finish(ok,error=None):
 (OUT/'capture.json').write_text(json.dumps({'success':ok,'error':error,'captures':S['files'],'method':'D3D12 SceneCaptureComponent2D in a disposable simulation; saved BP, no game/map/asset saves'},indent=2),encoding='utf-8');unreal.unregister_slate_post_tick_callback(callback);unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>150:raise RuntimeError('GPU capture timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   players=unreal.GameplayStatics.get_all_actors_of_class(world,CLS)
   if not players:return
   p=players[0];p.set_actor_tick_enabled(False);p.get_component_by_class(unreal.CharacterMovementComponent).set_component_tick_enabled(False);S['p']=p
   actor=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D)[0];actor.set_actor_location(p.get_actor_location()+unreal.Vector(0,0,500),False,False)
   c=actor.get_component_by_class(unreal.SceneCaptureComponent2D);S['capture']=c
   rt=unreal.RenderingLibrary.create_render_target2d(world,512,512,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.02,.03,.04,1),False,False);S['target']=rt
   for k,v in dict(texture_target=rt,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=160,capture_every_frame=False,capture_on_movement=False,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():c.set_editor_property(k,v)
   c.show_only_actor_components(p,False)
   flags=[]
   for name in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
    f=unreal.EngineShowFlagsSetting();f.set_editor_property('show_flag_name',name);f.set_editor_property('enabled',False);flags.append(f)
   c.set_editor_property('show_flag_settings',flags);S['phase']='draw'
  elif S['phase']=='draw':
   motion,di,frame=CASES[S['index']];S['p'].call_method('DrawBodyFrame',(unreal.Name(motion),di,frame));S.update(phase='capture',frames=0)
  elif S['phase']=='capture':
   S['frames']+=1
   if S['frames']<3:return
   S['capture'].capture_scene();S.update(phase='export',frames=0)
  elif S['phase']=='export':
   S['frames']+=1
   if S['frames']<3:return
   motion,di,frame=CASES[S['index']];filename=f'{motion}_{di}_{frame+1:02}.png';unreal.RenderingLibrary.export_render_target(world,S['target'],str(OUT),filename)
   if not(OUT/filename).exists():raise RuntimeError('Missing render '+filename)
   S['files'].append({'file':filename,'motion':motion,'directionIndex':di,'frame':frame+1});S['index']+=1
   if S['index']==len(CASES):finish(True)
   else:S['phase']='draw'
 except Exception:finish(False,traceback.format_exc())
callback=unreal.register_slate_post_tick_callback(tick)
try:
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);level.spawn_actor_from_class(CLS,unreal.Vector(800000,0,100));level.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(800000,0,600),unreal.Rotator(pitch=-90,yaw=0));unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
