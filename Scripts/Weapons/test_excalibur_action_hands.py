"""Reload saved BP; disposable PIE phase matrix and real skill inputs. Never save."""
import json, math, sys, time, traceback, hashlib, unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
import bp_authoring as a
OUT=P/'Saved/ExcaliburHands_20261016';PATCH=json.loads((OUT/'patch.json').read_text(encoding='utf-8'))
TARGET=P/PATCH['changed_asset'];TARGET_SHA=hashlib.sha256(TARGET.read_bytes()).hexdigest()
S={'phase':'startup','wall':time.monotonic(),'checks':0,'matrix_samples':0,'actual':{},'inputs':[]}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def check(ok,label):
 if not ok:raise RuntimeError(label)
 S['checks']+=1
def prop(o,n):return o.get_editor_property(n)
def put(o,n,v):o.call_method('HandsAuditSet'+n,(v,))
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def vnear(x,y):return max(abs(getattr(x,k)-getattr(y,k)) for k in ['x','y','z'])<.002
def rnear(x,y):return max(abs((getattr(x,k)-getattr(y,k)+180)%360-180) for k in ['pitch','yaw','roll'])<.002
def held(kind,t):return t>=0 and (kind in [1,2,3,11,12,13,21,31] or kind==14 and t<.6 or kind==32 and t<3.25)
def finish(ok):
 try:
  check(all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in PATCH['protected_files'].items()),'Protected files unchanged')
  check(hashlib.sha256(TARGET.read_bytes()).hexdigest()==TARGET_SHA,'Test did not save BP')
 except Exception:S['error']=traceback.format_exc();ok=False
 result={k:v for k,v in S.items() if k in ['checks','matrix_samples','actual','inputs','error','idle_samples']}
 result.update(success=ok,protected_files=len(PATCH['protected_files']),tested_visual_sha256=TARGET_SHA,scope='Native NullRHI PIE transforms; matrix of all player weapon motions and real basic/AAA1S/2S/Inheritance/Round inputs. No GPU QA or asset save.')
 (OUT/'test.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');unreal.log('EXCALIBUR_ACTION_HANDS_TEST_'+('OK' if ok else 'FAILED'))
 unreal.unregister_slate_post_tick_callback(callback);unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def matrix(v,ex):
 blade=prop(v,'Blade');hand=prop(v,'IdleGripHand')
 cases={1:[0,.2,.8],2:[0,.2,.8],3:[0,.8,1.2],11:[0,.8,1.01],12:[0,.23,.43,.9],13:[0,.21,.4,.8],14:[0,.4,.599,.6,.601,1.4,1.5,1.8],21:[0,.4,1,2,2.7,3],31:[0,.1,.299],32:[0,1,3.249,3.25,3.5,4.42,5.3,5.7],40:[0]}
 for angle in range(0,360,45):
  v.set_actor_rotation(unreal.Rotator(yaw=angle),False)
  for kind,times in cases.items():
   put(ex,'Kind',kind)
   for t in times:
    put(v,'MotionKind',kind);put(v,'MotionTime',t);put(v,'Returning',False);put(v,'PoseBlendStart',-100.)
    v.call_method('SetMotion',(kind,t));v.call_method('UpdateBlade')
    expected=held(kind,t) and prop(blade,'visible')
    check(prop(hand,'visible')==expected,'Phase contact '+str((angle,kind,t,expected)))
    if expected:
     check(vnear(hand.get_world_location(),blade.get_world_location()+unreal.Vector(0,0,.05)),'Grip pivot')
     check(rnear(hand.get_world_rotation(),blade.get_world_rotation()),'Grip rotation')
     check(vnear(hand.get_world_scale(),blade.get_world_scale()),'Grip scale')
     check(prop(hand,'translucency_sort_priority')==11,'Hand over blade')
    position=blade.get_world_location();rotation=blade.get_world_rotation();scale=blade.get_world_scale()
    v.call_method('UpdateActionGripHand')
    check(vnear(blade.get_world_location(),position) and rnear(blade.get_world_rotation(),rotation) and vnear(blade.get_world_scale(),scale),'No changes to weapon pose')
    S['matrix_samples']+=1
 put(ex,'Kind',1);put(v,'MotionKind',1);put(v,'MotionTime',.2);put(v,'Returning',False)
 for guard in ['EffectOnly','Returning']:
  put(v,guard,True);v.call_method('UpdateActionGripHand');check(not prop(hand,'visible'),'Hide '+guard);put(v,guard,False)
 put(ex,'Finished',True);v.call_method('UpdateActionGripHand');check(not prop(hand,'visible'),'Finished execution hidden');put(ex,'Finished',False)
 blade.set_visibility(False,False);v.call_method('UpdateActionGripHand');check(not prop(hand,'visible'),'Hidden blade has no hand');blade.set_visibility(True,False)
 v.call_method('UpdateActionGripHand');check(prop(hand,'visible'),'Recovery after guards')
 v.call_method('BeginReturn');check(not prop(hand,'visible'),'Immediate return cleanup');put(v,'Returning',False)
 # Approved A idle remains the same graph; exercise its final composition too.
 p=S['p'];cam=p.get_top_down_camera();rotation=cam.get_world_rotation();right=unreal.MathLibrary.get_right_vector(rotation);up=unreal.MathLibrary.get_up_vector(rotation)
 for degrees in range(-180,180,45):
  r=math.radians(degrees);p.set_aim_world_location(p.get_actor_location()+right*(1000*math.cos(r))-up*(1000*math.sin(r)))
  v.set_actor_rotation(unreal.Rotator(yaw=rotation.yaw),False);put(v,'MotionKind',0);v.call_method('ResetIdle');v.call_method('UpdateBlade')
  w=math.sin(math.radians(math.trunc(now()*8)*15));d=math.radians(degrees-90);bx=-10-.3*w;by=6+.5*w
  x=math.cos(d)*bx-math.sin(d)*by;y=math.sin(d)*bx+math.cos(d)*by
  check(vnear(prop(v,'HandOffset'),unreal.Vector(-y,x,2)),'Approved A grip unchanged')
  check(prop(hand,'visible'),'Approved idle hand stays visible')
  check(prop(hand,'translucency_sort_priority')==(11 if -157.5<=degrees<22.5 else -1),'Approved idle depth unchanged')
 S['idle_samples']=8
 put(v,'MotionKind',1);put(ex,'Kind',1);put(v,'Returning',False);put(v,'PoseBlendStart',-100.)
 p.set_aim_world_location(p.get_actor_location()+unreal.Vector(1000,0,0));v.call_method('TickVisual')
def start(label,key,combo=0):
 rt=S['rt'];put(rt,'Combo',combo);put(rt,'ComboDeadline',now()+10);put(rt,'Charges',3)
 for name in ['BasicAttack','KnightSwordsmanship','TorchLight','Liberation']:rt.set_item_skill_cooldown(name,0)
 tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+key+'")')
 result,group=S['p'].get_loadout_component().handle_skill_input(tag)
 S['inputs'].append({'label':label,'result':str(result.result)});S.update(phase=label,start=now(),return_seen=None)
def tick(dt):
 try:
  if time.monotonic()-S['wall']>120:raise RuntimeError('Timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   players=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter)
   if not players:return
   p=players[0];S['p']=p;p.set_actor_tick_enabled(False)
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'))
   rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);check(bool(rt),'Acquire Excalibur '+str(status));S['rt']=rt;S['phase']='ready';return
  rt=S['rt'];v=prop(rt,'Visual')
  if not v:return
  if S['phase']=='ready':start('basic','MouseLeft');return
  kind=prop(v,'MotionKind');t=prop(v,'MotionTime');hand=prop(v,'IdleGripHand');ex=prop(v,'Execution');phase=S['phase']
  if phase=='basic' and kind==1 and ex and not S.get('matrix_done'):
   matrix(v,ex);S['matrix_done']=True
  kinds={'basic':1,'AAA1S':14,'torch':21,'inherit':31,'round':32}
  if kind==kinds[phase] and ex and not prop(ex,'Finished') and not prop(v,'Returning'):
   expected=held(kind,t) and prop(prop(v,'Blade'),'visible')
   check(prop(hand,'visible')==expected,'Real '+phase+' contact '+str(t))
   entry=S['actual'].setdefault(phase,{'held':False,'released':False})
   entry['held' if expected else 'released']=True
  if phase in S['actual'] and kind==0 and not prop(v,'Returning'):
   if S['return_seen'] is None:S['return_seen']=now()
   if now()-S['return_seen']>.06:
    check(prop(hand,'visible'),'Real '+phase+' idle return')
    S['actual'][phase]['idle_return']=True
    if phase=='basic':start('AAA1S','MouseRight',3)
    elif phase=='AAA1S':start('torch','Shift')
    elif phase=='torch':rt.call_method('GrantInheritanceUses',(1,));start('inherit','X')
    elif phase=='inherit':start('round','X')
    else:
     check(S['actual']['AAA1S']['held'] and S['actual']['AAA1S']['released'],'Real AAA1S release covered')
     check(S['actual']['round']['held'] and S['actual']['round']['released'],'Real round release covered')
     finish(True)
 except Exception:S['error']=traceback.format_exc();unreal.log_error(S['error']);finish(False)
try:
 for role,fields in [('Visual',{'MotionKind':'int','MotionTime':'real','Returning':'bool','EffectOnly':'bool','PoseBlendStart':'real'}),('Runtime',{'Combo':'int','ComboDeadline':'real','Charges':'int'}),('Attack',{'Kind':'int','Finished':'bool'})]:
  asset=a.bp(role);a.compile_bp(asset);names={g.get_name() for g in a.B.list_graphs(asset)}
  for name,kind in fields.items():
   fn='HandsAuditSet'+name
   if fn not in names:
    ed=a.G.create_and_edit_function_graph(asset,fn);ed.add_graph_input_parameter('Value',a.type_of(kind))
   g=a.Graph(asset,fn);g.set(name,g.input('Value'))
  a.compile_bp(asset)
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 floor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-100));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(100,100,1));floor.static_mesh_component.set_collision_profile_name('BlockAll')
 actors.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Tests/Player/BP_test_Player.BP_test_Player_C'),unreal.Vector(0,0,100))
 callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:
 (OUT/'test_setup_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc());unreal.SystemLibrary.quit_editor()
