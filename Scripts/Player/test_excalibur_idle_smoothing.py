"""PIE timing fixture: actor ticks are disabled to control aim; ResetIdle is called manually.
Attack acceptance uses the real loadout, with explicit visual/body updates.
Normal live ticking and movement are separately verified by movement_regression.py.
"""
import math,time,json,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/ExcaliburIdleSmoothing_20261029';O.mkdir(parents=True,exist_ok=True)
B=unreal.BlueprintEditorLibrary;EX='/Game/Game/Objects/Items/Weapons/Excalibur'
CLS=B.generated_class(unreal.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel'));GM=B.generated_class(unreal.load_asset('/Game/Game/Tests/Blueprints/BP_TestPlayer'))
S={'phase':'startup','wall':time.monotonic(),'checks':[],'samples':[]};cb=None
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def check(x,label,detail=None):
 S['checks'].append(dict(name=label,passed=bool(x),detail=detail))
 if not x:raise RuntimeError(label+' '+str(detail))
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def state(phase):S.update(phase=phase,start=now())
def delta(a,b):return (b-a+180)%360-180
def aim(deg):
 p=S['p'];r=p.get_top_down_camera().get_world_rotation();right=unreal.MathLibrary.get_right_vector(r);up=unreal.MathLibrary.get_up_vector(r);a=math.radians(deg);v=right*math.cos(a)-up*math.sin(a);p.set_aim_world_location(p.get_actor_location()+v*1000);S['v'].call_method('ResetIdle');return v
def tag(key):
 t=unreal.GameplayTag();t.import_text('(TagName="Input.Skill.'+key+'")');return t
def finish(error=None):
 if S['phase']=='done':return
 S['phase']='done';(O/'smoothing_pie.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],samples=S['samples'],assetsSaved=False),ensure_ascii=False,indent=2),encoding='utf8')
 if cb:unreal.unregister_slate_post_tick_callback(cb)
 unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>120:raise RuntimeError('timeout '+S['phase'])
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='startup':
   p=unreal.GameplayStatics.get_player_pawn(w,0)
   if not p:return
   S['p']=p;p.set_actor_tick_enabled(False);p.get_top_down_camera().set_world_rotation(unreal.Rotator(pitch=-90,yaw=0),False,True)
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(EX+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);check(rt is not None,'equip');S.update(rt=rt,v=prop(rt,'Visual'));S['v'].set_actor_tick_enabled(False);state('baseline');return
  p=S['p'];v=S['v'];elapsed=now()-S['start']
  if S['phase']=='baseline':
   aim(0)
   if elapsed<.4:return
   check(abs(delta(prop(v,'IdleSmoothAngle'),0))<1,'initial direction',[prop(v,'IdleSmoothAngle'),prop(v,'IdleTurnSpeed'),prop(v,'IdleSmoothTime'),prop(v,'IdleSmoothReady'),now(),str(prop(v,'BodyIdleFacing')),str(p.get_aim_direction())]);state('turn');return
  if S['phase']=='turn':
   aim(170);a=prop(v,'IdleSmoothAngle');S['samples'].append(dict(phase='turn',time=elapsed,angle=a))
   if .03<elapsed<.11 and not S.get('middle'):
    check(3<a<160,'turn passes through intermediate direction',a);check(bool(prop(v,'IdleGripFront'))==(-157.5<=a<22.5),'depth layer follows displayed angle',a);frame=int(now()*8);wave=math.sin(math.radians(frame*15));ang=math.radians(a-90);x=-10-.3*wave;y=6+.5*wave;rx=math.cos(ang)*x-math.sin(ang)*y;ry=math.sin(ang)*x+math.cos(ang)*y;hand=prop(v,'HandOffset');check(abs(hand.x+ry)<.002 and abs(hand.y-rx)<.002,'grip position follows displayed angle',[hand.x,hand.y]);S['middle']=True
   if elapsed<.3:return
   check(S.get('middle',False),'intermediate captured');check(abs(delta(a,170))<2,'turn converges',a);state('wrap');return
  if S['phase']=='wrap':
   aim(-170);a=prop(v,'IdleSmoothAngle');S['samples'].append(dict(phase='wrap',time=elapsed,angle=a))
   check(abs(delta(170,a))<25,'wrap takes shortest path',a)
   if elapsed<.2:return
   check(abs(delta(a,-170))<2,'wrap converges',a);state('interrupt');return
  if S['phase']=='interrupt':
   target=aim(0)
   if elapsed<.035:return
   a=prop(v,'IdleSmoothAngle');check(abs(delta(a,0))>5,'attack starts during transition',a)
   status,group=p.get_loadout_component().handle_skill_input(tag('MouseLeft'));check(status.result==unreal.ARRequestResult.SUCCESS,'attack accepted',str(status));ex=prop(S['rt'],'Execution');check((prop(ex,'Aim')-target).length()<.01,'attack direction immediately matches aim',[str(prop(ex,'Aim')),str(target)]);S['attackAim']=target;state('attack');return
  if S['phase']=='attack':
   if elapsed<.08:return
   p.call_method('UpdateBodyPresentation');v.call_method('TickVisual');check(bool(prop(p,'RequestActive')),'body attack request remains active');check((prop(p,'RequestDirection')-S['attackAim']).length()<.01,'body and attack direction agree');check(prop(v,'MotionKind')==1,'actual sword uses attack motion',prop(v,'MotionKind'));state('return');return
  if S['phase']=='return':
   aim(-90)
   if elapsed<1.8:return
   check(abs(delta(prop(v,'IdleSmoothAngle'),-90))<2,'returns and settles after attack',prop(v,'IdleSmoothAngle'));finish()
 except Exception:finish(traceback.format_exc())
try:
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);ed=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 floor=ed.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-50));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(1000,1000,1));ed.spawn_actor_from_class(unreal.PlayerStart,unreal.Vector(0,0,98));world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world();unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WorldSettings)[0].set_editor_property('default_game_mode',GM);unreal.SystemLibrary.execute_console_command(world,'t.MaxFPS 60');cb=unreal.register_slate_post_tick_callback(tick);unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()
except Exception:finish(traceback.format_exc())
