"""Disposable PIE regression check. No assets or levels are saved."""
import json, math, sys, time, traceback, hashlib, unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
import bp_authoring as a
OUT=P/'Saved/ExcaliburIdleA_20261016'
PATCH=json.loads((OUT/'patch.json').read_text(encoding='utf-8'))
VISUAL_FILE=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset'
VISUAL_SHA=hashlib.sha256(VISUAL_FILE.read_bytes()).hexdigest()
S={'phase':'startup','wall':time.monotonic(),'checks':0,'directions':[]}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def check(ok,label):
 if not ok:raise RuntimeError(label)
 S['checks']+=1
def prop(o,n):return o.get_editor_property(n)
def put(o,n,value):o.call_method('IdleAuditSet'+n,(value,))
def now(p):return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(p,unreal.ARTimeGroup.PLAYER)
def near(x,y):return abs(x-y)<.002
def vecnear(x,y):return all(near(getattr(x,k),getattr(y,k)) for k in ['x','y','z'])
def priority(c):return prop(c,'translucency_sort_priority')
def finish(ok):
 try:
  check(all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in PATCH['before_files'].items()),'Protected Source/Config/Content unchanged')
  check(hashlib.sha256(VISUAL_FILE.read_bytes()).hexdigest()==VISUAL_SHA,'Visual BP not saved by test')
 except Exception:S['error']=traceback.format_exc();ok=False
 result={k:v for k,v in S.items() if k in ['checks','directions','error','attack_seen','idle_return_seen']}
 result.update(success=ok,scope='Saved BP reload, transient memory-only test setters, disposable PIE native transforms and real basic input; no GPU/image QA',protected_files=len(PATCH['before_files']))
 (OUT/'test.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
 unreal.log('EXCALIBUR_IDLE_A_TEST_'+('OK' if ok else 'FAILED'))
 unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play()
 unreal.SystemLibrary.quit_editor()
def geometry(p,v):
 blade=prop(v,'Blade');hand=prop(v,'IdleGripHand');cam=p.get_top_down_camera()
 pixel=prop(v,'PixelSize')
 check(near(pixel,3.125),'Original pixel scale')
 for yaw in [0,90]:
  # Rotate this disposable player camera only, never its asset/CDO.
  cam.set_world_rotation(unreal.Rotator(pitch=-90,yaw=yaw),False,False)
  rot=cam.get_world_rotation();right=unreal.MathLibrary.get_right_vector(rot);up=unreal.MathLibrary.get_up_vector(rot)
  for deg in [-180,-135,-90,-45,0,45,90,135,37,-123,22.499,22.501,-157.499,-157.501]:
   rad=math.radians(deg)
   p.set_aim_world_location(p.get_actor_location()+right*(1000*math.cos(rad))-up*(1000*math.sin(rad)))
   put(v,'Returning',False);put(v,'PoseBlendStart',-100.)
   v.call_method('TickVisual')
   w=math.sin(math.radians(math.trunc(now(p)*8)*15));d=math.radians(deg-90)
   bx=-10-.3*w;by=6+.5*w;x=math.cos(d)*bx-math.sin(d)*by;y=math.sin(d)*bx+math.cos(d)*by
   check(vecnear(prop(v,'HandOffset'),unreal.Vector(-y,x,2)),'A grip rotation '+str((yaw,deg)))
   check(vecnear(blade.get_editor_property('relative_location'),unreal.Vector(-y*pixel,x*pixel,2*pixel)),'Blade grip position')
   blade_down=unreal.MathLibrary.get_up_vector(blade.get_world_rotation())*-1
   actual=math.degrees(math.atan2(-unreal.MathLibrary.dot_vector_vector(blade_down,up),unreal.MathLibrary.dot_vector_vector(blade_down,right)))
   expected=-60+math.degrees(.018*w)+deg-90
   check(abs((actual-expected+180)%360-180)<.002,'A sword angle '+str((yaw,deg,actual,expected)))
   front=-157.5<=deg<22.5
   check(priority(blade)==(10 if front else -1),'Directional weapon depth')
   check(priority(hand)==(11 if front else -1),'Directional hand depth')
   check(prop(hand,'visible'),'Idle hand visible')
   check(vecnear(hand.get_world_location(),blade.get_world_location()+unreal.Vector(0,0,.05)),'Separate hand pivot aligned')
   check(vecnear(hand.get_world_scale(),blade.get_world_scale()),'Separate hand scale')
   S['directions'].append({'camera_yaw':yaw,'mouse_degrees':deg,'front':front})
 cam.set_world_rotation(unreal.Rotator(pitch=-90,yaw=0),False,False)
 for kind in [1,2,3,11,12,13,14,21,31,32]:
  put(v,'MotionKind',kind);location=blade.get_world_location();rotation=blade.get_world_rotation()
  v.call_method('UpdateIdleGripHand')
  check(not prop(hand,'visible') and priority(blade)==10,'No idle hand in motion '+str(kind))
  check(vecnear(blade.get_world_location(),location) and blade.get_world_rotation()==rotation,'Attack pose untouched')
 put(v,'MotionKind',0);put(v,'Returning',True);v.call_method('UpdateIdleGripHand');check(not prop(hand,'visible'),'Hand hidden through return blend')
 put(v,'Returning',False);put(v,'EffectOnly',True);v.call_method('UpdateIdleGripHand');check(not prop(hand,'visible'),'Independent effect has no idle hand')
 put(v,'EffectOnly',False);v.call_method('TickVisual')
def tick(dt):
 try:
  if time.monotonic()-S['wall']>100:raise RuntimeError('PIE timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   players=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter)
   if not players:return
   p=players[0];S['p']=p;p.set_actor_tick_enabled(False)
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'))
   rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token)
   check(bool(rt),'Excalibur acquired '+str(status));S['rt']=rt;S['phase']='visual';return
  p=S['p'];v=prop(S['rt'],'Visual')
  if not v:return
  if S['phase']=='visual':
   geometry(p,v)
   tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.MouseLeft")')
   result,group=p.get_loadout_component().handle_skill_input(tag)
   S['attack_start']=now(p);S['phase']='attack';return
  t=now(p)-S['attack_start'];hand=prop(v,'IdleGripHand')
  if prop(v,'MotionKind')==1:
   check(bool(prop(hand,'visible'))==S['action_hand_enabled'],'Actual basic hand matches installed presentation');S['attack_seen']=True
  if S.get('attack_seen') and t>.1 and prop(v,'MotionKind')==0 and not prop(v,'Returning'):
   # TickVisual clears Returning after UpdateBlade, so hand presentation resumes
   # on the next weapon timer tick, not in the same tail of that execution.
   if 'first_returned' not in S:S['first_returned']=now(p)
   if now(p)-S['first_returned']>.06:
    check(prop(hand,'visible'),'Actual basic returns to A idle and hand');S['idle_return_seen']=True;finish(True)
 except Exception:
  S['error']=traceback.format_exc();unreal.log_error(S['error']);finish(False)
try:
 asset=a.bp('Visual');a.compile_bp(asset)
 S['action_hand_enabled']='UpdateActionGripHand' in {g.get_name() for g in a.B.list_graphs(asset)}
 check(bool(unreal.load_asset('/Game/Game/Art/Items/Weapons/Excalibur/Sprites/S_excalibur_idle_hand_4x4')),'Saved hand sprite reload')
 tex=unreal.load_asset('/Game/Game/Art/Items/Weapons/Excalibur/Textures/T_excalibur_idle_hand_4x4')
 check(prop(tex,'filter')==unreal.TextureFilter.TF_NEAREST,'Nearest hand texture')
 for name,kind in [('MotionKind','int'),('Returning','bool'),('EffectOnly','bool'),('PoseBlendStart','real')]:
  a.declare(asset,'IdleAuditSet'+name,{'Value':kind});g=a.Graph(asset,'IdleAuditSet'+name);g.set(name,g.input('Value'))
 a.compile_bp(asset)
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
 level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 floor=level.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-100))
 floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(100,100,1));floor.static_mesh_component.set_collision_profile_name('BlockAll')
 level.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Tests/Player/BP_test_Player.BP_test_Player_C'),unreal.Vector(0,0,100))
 callback=unreal.register_slate_post_tick_callback(tick)
 unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:
 (OUT/'test_setup_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc());unreal.SystemLibrary.quit_editor()
