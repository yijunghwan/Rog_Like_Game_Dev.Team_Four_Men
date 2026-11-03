"""Transient PIE: real goblin hitboxes/projectiles against Pawn-ignoring pixel player."""
import json,time,traceback,sys,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/BalanceThrust_20261101';sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
S={'phase':'startup','wall':time.monotonic(),'checks':[],'index':-1};cb=None;unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.WORLD)
def check(ok,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(ok),detail=str(detail)))
 if not ok:raise RuntimeError(name+': '+str(detail))
def finish(error=None):
 (O/'enemy_collision.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks']),ensure_ascii=False,indent=2),encoding='utf8')
 if cb:unreal.unregister_slate_post_tick_callback(cb)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def begin_case():
 S['index']+=1
 if S['index']>=2:
  S['p'].set_actor_location(unreal.Vector(1500,0,100),False,True);S.update(phase='npc',start=now());return
 e=S['enemies'][S['index']];p=S['p'];e.set_actor_location(unreal.Vector(0,0,100),False,True);p.set_actor_location(unreal.Vector(120,0,100),False,True);unreal.ARResourceBlueprintLibrary.restore_health(p,10000,unreal.ARSourceInfo())
 e.spawn_default_controller();check(e.get_controller() is not None,'Enemy controller '+str(S['index']));e.set_editor_property('TargetActor',p);e.set_actor_tick_enabled(False);p.set_actor_tick_enabled(False);e.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE);p.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
 S.update(enemy=e,start=now(),hp=p.get_health_component().get_current_health(),phase='windup');e.call_method('StartAttack',(0,));check(e.get_action_component().is_action_active(prop(e,'CurrentAttackHandle')),'Actual enemy attack begins '+str(S['index']))
def tick(dt):
 try:
  if time.monotonic()-S['wall']>100:raise RuntimeError('Timeout '+S['phase'])
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='startup':
   cls=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C');ps=unreal.GameplayStatics.get_all_actors_of_class(w,cls)
   enemies=[unreal.GameplayStatics.get_all_actors_of_class(w,unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/'+k+'.'+k+'_C')) for k in ['BP_Goblin','BP_Goblin_Archer']]
   if not ps or not all(enemies):return
   S.update(p=ps[0],w=w,enemies=[q[0] for q in enemies]);begin_case();return
  if S['phase']=='windup' and now()-S['start']>2:
   hp=S['p'].get_health_component().get_current_health();d=S['hp']-hp;check(abs(d-10)<.01,'Actual goblin damage '+str(S['index']),d);S['enemy'].get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL);S['enemy'].set_actor_location(unreal.Vector(5000,5000,100),False,True);begin_case();return
  if S['phase']=='npc' and now()-S['start']>.2:
   npcs=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.load_class(None,'/Game/Game/Maps/Facilities/BP_FoxFacility.BP_FoxFacility_C'));check(bool(npcs),'NPC fixture');inter=S['p'].get_interaction_component();inter.refresh_interaction_candidate();check(inter.get_current_candidate()==npcs[0],'NPC interaction candidate found',str(inter.get_current_candidate()));finish()
 except Exception:finish(traceback.format_exc())
try:
 base=unreal.load_asset('/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase')
 for n in ['TargetActor','CurrentAttackHandle']:a.B.set_blueprint_variable_instance_editable(base,n,True)
 a.compile_bp(base);unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 def spawn(path,where):return actors.spawn_actor_from_class(unreal.load_class(None,path),where)
 spawn('/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C',unreal.Vector(120,0,100))
 for i,k in enumerate(['BP_Goblin','BP_Goblin_Archer']):spawn('/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/'+k+'.'+k+'_C',unreal.Vector(i*5000,0,100))
 spawn('/Game/Game/Maps/Facilities/BP_FoxFacility.BP_FoxFacility_C',unreal.Vector(1500,0,100));cb=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
