"""Transient PIE: saved pixel player, sealed equip, goblin hits, and pawn/wall collision."""
import json,time,traceback,sys,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/BalanceThrust_20261101';sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
S={'phase':'startup','wall':time.monotonic(),'checks':[],'hits':[]};callback=None;unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def check(ok,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(ok),detail=str(detail)))
 if not ok:raise RuntimeError(name+': '+str(detail))
def stat(actor,name):return actor.get_stats_component().get_final_stat(getattr(unreal.ARStatType,name))
def finish(err=None):
 r={k:v for k,v in S.items() if k in ['checks','hits','phase']};r.update(success=err is None,error=err);(O/'gameplay.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>110:raise RuntimeError('Timeout '+S['phase'])
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='startup':
   pc=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C');ps=unreal.GameplayStatics.get_all_actors_of_class(w,pc)
   gc=unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin.BP_Goblin_C');es=unreal.GameplayStatics.get_all_actors_of_class(w,gc)
   if not ps or not es:return
   p,e=ps[0],es[0];S.update(p=p,e=e);p.set_actor_tick_enabled(False);e.set_actor_tick_enabled(False)
   for actor in [p,e]:actor.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
   for n,v in [('MAX_HEALTH',100),('MAX_MANA',100),('MAX_STAMINA',100),('ATTACK_POWER',0),('SPELL_POWER',0),('ATTACK_SPEED',100),('STAGGER_RESISTANCE',50),('MANA_RECOVERY_PER_SECOND',1)]:check(abs(stat(p,n)-v)<.001,'Player '+n,stat(p,n))
   check(abs(stat(e,'MAX_HEALTH')-110)<.001 and abs(stat(e,'STAGGER_RESISTANCE')-5)<.001,'Goblin stats',(stat(e,'MAX_HEALTH'),stat(e,'STAGGER_RESISTANCE')))
   pcaps=p.get_component_by_class(unreal.CapsuleComponent);check('IGNORE' in str(pcaps.get_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN)),'Pawn response ignore');check('BLOCK' in str(pcaps.get_collision_response_to_channel(unreal.CollisionChannel.ECC_WORLD_STATIC)),'World static response block')
   e.set_actor_location(unreal.Vector(100,0,100),False,True);p.set_actor_location(unreal.Vector(0,0,100),False,True);p.set_actor_location(unreal.Vector(100,0,100),True,False);check(abs(p.get_actor_location().x-100)<1,'Player crosses goblin capsule',p.get_actor_location())
   p.set_actor_location(unreal.Vector(250,0,100),False,True);p.set_actor_location(unreal.Vector(550,0,100),True,False);check(p.get_actor_location().x<400,'Player is blocked by world-static wall',p.get_actor_location());p.set_actor_location(unreal.Vector(0,0,100),False,True)
   da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/SealedCaliburn/DA/DA_SealedCaliburn');pending=p.get_loadout_component().begin_loadout_acquisition(da);rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);check(rt is not None and rt.is_registered(),'Equip sealed weapon',status);S['rt']=rt
   for n,v in [('ATTACK_POWER',50),('SPELL_POWER',50),('ATTACK_SPEED',140)]:check(abs(stat(p,n)-v)<.001,'Equipped '+n,stat(p,n))
   e.set_actor_location(unreal.Vector(80,0,100),False,True);p.set_aim_world_location(e.get_actor_location());S.update(phase='attack',next=now()+.3,count=0);return
  if S['phase']=='attack' and now()>=S['next']:
   e=S['e'];p=S['p'];rt=S['rt'];hp=e.get_health_component().get_current_health()
   if hp<=0:check(2<=S['count']<=3,'Goblin defeated in 2-3 hits',S['hits']);finish();return
   if S['count']>=4:check(False,'Goblin defeated in 2-3 hits',S['hits'])
   rt.set_item_skill_cooldown('BasicAttack',0);tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.MouseLeft")');result,_=p.get_loadout_component().handle_skill_input(tag);check(result.result==unreal.ARRequestResult.SUCCESS,'Basic attack accepted',result.result)
   ex=prop(rt,'Execution');S.update(phase='hitwait',pre=hp,start=now(),ex=ex,wait=float(prop(ex,'HitAt'))/float(prop(ex,'TimeScale'))+.15);return
  if S['phase']=='hitwait' and now()-S['start']>S['wait']:
   e=S['e'];health=e.get_health_component() if unreal.SystemLibrary.is_valid(e) else None;hp=health.get_current_health() if health else 0;stagger=e.get_stagger_component() if health else None;S['count']+=1;S['hits'].append(dict(index=S['count'],before=S['pre'],after=hp,staggered=stagger.is_staggered() if stagger else False,base=prop(S['ex'],'StageBaseStagger')))
   check(abs(prop(S['ex'],'StageBaseStagger')-10)<.001,'Sealed base stagger snapshot',prop(S['ex'],'StageBaseStagger'));check(hp<S['pre'],'Goblin actually damaged',S['hits'][-1])
   if hp<=0:check(2<=S['count']<=3,'Goblin defeated in 2-3 hits',S['hits']);finish();return
   S.update(phase='attack',next=now()+.4)
 except Exception:finish(traceback.format_exc())
try:
 atk=a.bp('Attack');a.B.set_blueprint_variable_instance_editable(atk,'StageBaseStagger',True);a.compile_bp(atk)
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 actors.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C'),unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin.BP_Goblin_C'),unreal.Vector(100,0,100));wall=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(400,0,100));wall.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));wall.static_mesh_component.set_collision_profile_name('BlockAll');wall.set_actor_scale3d(unreal.Vector(.2,4,4))
 callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
