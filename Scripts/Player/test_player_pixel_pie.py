"""Disposable simulation test of the separate BP; never save its test world."""
import json,math,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/PlayerActionIntegration_20261018/Supplemental';OUT.mkdir(parents=True,exist_ok=True)
B=unreal.BlueprintEditorLibrary;BP=unreal.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel');CLS=B.generated_class(BP)
S={'phase':'startup','wall':time.monotonic(),'checks':0,'cases':[]};callback=None
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def check(ok,label):
 if not ok:raise RuntimeError(label)
 S['checks']+=1
def prop(p,name):return p.get_editor_property(name)
def refresh(p):p.call_method('UpdateBodyPresentation')
def now(p,group=unreal.ARTimeGroup.PLAYER):return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(p,group)
def motion(p):return str(prop(p,'VisualMotion'))
def action(p,group=unreal.ARTimeGroup.PLAYER):
 q=unreal.ARActionRequest();q.set_editor_property('time_group',group);h,status=p.get_action_component().try_start_action(q);check(p.get_action_component().is_action_active(h),'Real action accepted');return h
def request(p,h,name='Slash',direction=unreal.Vector(0,1,0),duration=1,loop=False):return p.call_method('RequestBodyAnimation',(unreal.Name(name),direction,duration,h,loop))
def stop(p,h):return p.call_method('StopBodyAnimation',(h,))
def finish(ok,error=None):
 if S['phase']=='done':return
 S['phase']='done'
 report={k:S[k]for k in ['checks','cases']};report.update(success=ok,error=error,scope='Saved BP reload and disposable real PIE/simulation actors, no map/asset saves; no GPU screenshot')
 (OUT/'runtime_test.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>120:raise RuntimeError('Runtime timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   actors=unreal.GameplayStatics.get_all_actors_of_class(world,CLS)
   if not actors:return
   p=actors[0];S['p']=p;p.set_actor_tick_enabled(False);p.get_component_by_class(unreal.CharacterMovementComponent).set_component_tick_enabled(False)
   p.get_component_by_class(unreal.CharacterMovementComponent).set_editor_property('velocity',unreal.Vector())
   cam=p.get_top_down_camera()
   for yaw in [0,90]:
    cam.set_world_rotation(unreal.Rotator(pitch=-90,yaw=yaw),False,False);r=cam.get_world_rotation();right=unreal.MathLibrary.get_right_vector(r);up=unreal.MathLibrary.get_up_vector(r)
    for di in range(8):
     rad=math.radians(di*45-90);v=right*math.cos(rad)-up*math.sin(rad);p.set_aim_direction(v*-1);p.add_movement_input(v,1,True);p.consume_movement_input_vector();refresh(p)
     check(motion(p)=='Idle'and prop(p,'VisualDirection')==di,'Camera-aware movement-facing idle '+str((yaw,di)))
     sprite=prop(p,'sprite');rot=sprite.get_world_rotation();check(unreal.MathLibrary.dot_vector_vector(unreal.MathLibrary.get_forward_vector(rot),right)>.999,'Body screen-right aligned');check(unreal.MathLibrary.dot_vector_vector(unreal.MathLibrary.get_up_vector(rot),up)>.999,'Body screen-up aligned')
   cam.set_world_rotation(unreal.Rotator(pitch=-90,yaw=0),False,False)
   h=action(p)
   for name in ['Slash','ReverseSlash','Thrust','Plant','Charge','Cast']:
    for di in range(8):
     r=math.radians(di*45-90);v=unreal.Vector(-math.sin(r),math.cos(r),0);check(request(p,h,name,v,1,False),'BPI accepted '+name);check(motion(p)==name and prop(p,'VisualDirection')==di and prop(p,'VisualFrame')==0,'New motion/frame '+name+str(di))
   check(not request(p,h,'Unknown'),'Unknown motion rejected');check(not request(p,h,duration=-1),'Negative duration rejected');check(not request(p,h,duration=float('nan')),'NaN duration rejected')
   h2=action(p);check(request(p,h2,'Charge',duration=.5,loop=True),'New handle request');check(not stop(p,h),'Late stop ignored');p.get_action_component().cancel_action(h,unreal.ARActionCancelReason.MANUAL);refresh(p);check(motion(p)=='Charge','Late cancellation does not stomp replacement')
   check(stop(p,h2),'Matching stop');check(p.get_action_component().is_action_active(h2),'Stop only presentation, not gameplay');p.get_action_component().end_action(h2)
   q=unreal.ARActionHandle();check(not request(p,q),'Invalid handle rejected')
   foreign=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)
   if foreign:
    fh=action(foreign[0]);check(not request(p,fh),'Foreign owner handle rejected');foreign[0].get_action_component().end_action(fh)
   p.get_component_by_class(unreal.CharacterMovementComponent).set_editor_property('velocity',unreal.Vector(100,0,0));refresh(p);check(motion(p)=='Run','Velocity starts run');p.get_component_by_class(unreal.CharacterMovementComponent).set_editor_property('velocity',unreal.Vector());refresh(p);check(motion(p)=='Idle','Stop returns idle')
   for duration in [.2,1,2]:
    for t in [0,duration*.1,duration*.3,duration*.5,duration*.8,duration]:
     f=p.call_method('BodyRollFrame',(t,duration));check(0<=f<12,'Roll mapped frame bounds');check((f<3 if t<min(.25,duration*.25)else f>=9 if t>=duration-min(.25,duration*.25)else 3<=f<=8),'Only middle roll frames repeat')
   p.set_aim_direction(unreal.Vector(0,1,0));check(p.try_start_roll(True),'Native roll accepted');check(motion(p)=='Roll','Roll started hook');rh=prop(p,'RollVisualHandle');p.get_action_component().end_action(rh);check(not prop(p,'RollVisualActive')and motion(p)!='Roll','Normal roll ended hook')
   check(p.get_roll_cooldown_remaining()>=0,'Roll cooldown remains native')
   h=action(p);request(p,h,'Charge',duration=.5,loop=True);p.set_actor_tick_enabled(True);S.update(handle=h,start=now(p),phase='advance',wall_phase=time.monotonic());S['cases'].append('8 directions x camera yaw, 48 attack requests, stale/foreign/invalid handles, locomotion, native roll end')
  elif S['phase']=='advance':
   p=S['p']
   if now(p)-S['start']<.2:return
   check(motion(p)=='Charge'and prop(p,'VisualFrame')>0,'Actual BP Tick advances frame without manual refresh');p.set_actor_tick_enabled(False);S['frozen_frame']=prop(p,'VisualFrame');check(unreal.GameplayStatics.set_game_paused(p,True),'Real world pause accepted');S.update(phase='freeze',wall_phase=time.monotonic())
  elif S['phase']=='freeze':
   p=S['p'];refresh(p);check(prop(p,'VisualFrame')==S['frozen_frame'],'Paused Player clock holds animation')
   if time.monotonic()-S['wall_phase']<.15:return
   check(unreal.GameplayStatics.set_game_paused(p,False),'World unpaused');p.get_action_component().end_action(S['handle']);refresh(p);check(not prop(p,'RequestActive'),'Normal action end clears visual')
   check(unreal.ARTimeBlueprintLibrary.set_time_group_rate(p,unreal.ARTimeGroup.PLAYER,.5),'Player half speed');h=action(p,unreal.ARTimeGroup.WORLD);check(request(p,h,'Cast',duration=1),'World-clock animation request');S.update(phase='world_clock',handle=h,start=now(p,unreal.ARTimeGroup.WORLD))
  elif S['phase']=='world_clock':
   p=S['p'];refresh(p);elapsed=now(p,unreal.ARTimeGroup.WORLD)-S['start']
   if elapsed<.2:return
   expected=min(11,int((now(p,unreal.ARTimeGroup.WORLD)-prop(p,'RequestStarted'))*12));check(prop(p,'VisualFrame')==expected,'Request follows action World clock, not Player clock');p.get_action_component().end_action(S['handle']);unreal.ARTimeBlueprintLibrary.set_time_group_rate(p,unreal.ARTimeGroup.PLAYER,1)
   h=action(p);request(p,h,'Cast');out=unreal.ARCombatBlueprintLibrary.apply_crowd_control(p,unreal.ARCrowdControlType.STUN,.3,False,unreal.ARSourceInfo());check(out[1],'Real stun applied');refresh(p);check(motion(p)=='Stagger','Stun overrides attack');check(not p.get_action_component().is_action_active(h),'Native CC cancels action');S.update(phase='stun',start=now(p));S['cases'].append('Player progression, real pause, independent action World clock, normal finish, real stun interruption')
  elif S['phase']=='stun':
   p=S['p'];refresh(p)
   if now(p)-S['start']<.4:return
   check(motion(p)=='Idle','Stun ends back to idle')
   # Repeat roll after native cooldown; root must cancel it, not grant immunity.
   check(p.try_start_roll(True),'Second native roll accepted');out=unreal.ARCombatBlueprintLibrary.apply_crowd_control(p,unreal.ARCrowdControlType.ROOT,.2,False,unreal.ARSourceInfo());check(out[1],'Real root applied');refresh(p);check(not prop(p,'RollVisualActive')and motion(p)!='Roll','Root cancels native roll visual');S.update(phase='root',start=now(p))
  elif S['phase']=='root':
   p=S['p'];refresh(p)
   if now(p)-S['start']<.25:return
   attacker=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)[0]
   req=unreal.ARCombatDamageRequest();req.set_editor_property('attacker',attacker);req.set_editor_property('target',p);req.set_editor_property('base_damage',1);req.set_editor_property('bApplyEvasion',False);req.set_editor_property('bApplyOnHitEffects',False);req.set_editor_property('bApplyGroggyDamage',False);result=unreal.ARCombatBlueprintLibrary.apply_combat_damage(p,req);check(result.get_editor_property('final_damage')>0,'Real damage applied');refresh(p);check(motion(p)=='HitCape','Damage hook shows hit')
   S.update(phase='hit',start=now(p),attacker=attacker)
  elif S['phase']=='hit':
   p=S['p'];refresh(p)
   if now(p)-S['start']<.75:return
   check(motion(p)=='Idle','Hit reaction expires')
   req=unreal.ARCombatDamageRequest();req.set_editor_property('attacker',S['attacker']);req.set_editor_property('target',p);req.set_editor_property('base_damage',999999);req.set_editor_property('bApplyEvasion',False);req.set_editor_property('bApplyOnHitEffects',False);req.set_editor_property('bApplyGroggyDamage',False);unreal.ARCombatBlueprintLibrary.apply_combat_damage(p,req);refresh(p);check(prop(p,'BodyDead')and motion(p)=='Death','Real death hook');S.update(phase='death',start=now(p))
  elif S['phase']=='death':
   p=S['p'];refresh(p)
   if now(p)-S['start']<3.1:return
   check(motion(p)=='Death'and prop(p,'VisualFrame')==35,'Death holds last frame');p.set_aim_direction(unreal.Vector(-1,0,0));p.call_method('ReceiveRollEnded',(prop(p,'RollVisualHandle'),));refresh(p);check(motion(p)=='Death'and prop(p,'VisualDirection')==0,'Common death ignores direction and old finish');check(not request(p,unreal.ARActionHandle()),'Dead pawn rejects animation request');S['cases'].append('Real root cancels roll, damage hit reaction, common death holds final pose');finish(True)
 except Exception:finish(False,traceback.format_exc())
callback=unreal.register_slate_post_tick_callback(tick)
try:
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);level.spawn_actor_from_class(CLS,unreal.Vector(800000,0,100));level.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(801000,0,100));unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
