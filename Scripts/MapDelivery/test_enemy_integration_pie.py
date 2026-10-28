import json,time,traceback
from pathlib import Path
import unreal
OUT=Path(unreal.Paths.project_saved_dir())/'EnemyMerge_20261028'
OUT.mkdir(parents=True,exist_ok=True)
S={'phase':'waiting','start':time.monotonic(),'checks':[],'cases':[],'deadline':0};level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ROOT='/Game/Game/Objects/Characters/Enemies/Blueprints/'
PATHS=['Ch1/BP_Blue_Slime','Ch1/BP_Goblin','Ch1/BP_Goblin_Archer','Ch1/BP_Wolf','Ch2/BP_Green_Slime','Ch2/BP_Ork','Ch2/BP_Ork_Archer','Ch2/BP_Ork_Shaman','Ch3/BP_purple_Slime','Ch3/BP_StoneGolem','Ch3/BP_Golem_Archer','Ch3/BP_GiantStoneGolem']
CLASSES=[unreal.load_class(None,ROOT+x+'.'+x.split('/')[-1]+'_C') for x in PATHS]
def prop(o,n):return o.get_editor_property(n)
def ck(ok,name,detail=None):
 S['checks'].append({'ok':bool(ok),'name':name,'detail':str(detail) if detail is not None else None})
 if not ok:unreal.log_warning('ENEMY_AUDIT_FAILED '+name+' '+str(detail))
def active():return [a for a in unreal.GameplayStatics.get_all_actors_of_class(S['w'],unreal.ARBaseEnemy) if not a.get_health_component().is_dead()]
def enc():return S['r'].get_current_host().get_owner().get_component_by_class(unreal.ARMapEncounterComponent)
def heal():unreal.ARResourceBlueprintLibrary.restore_health(S['p'],1000000.,unreal.ARSourceInfo())
def kill(a):
 a.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
 req=unreal.ARCombatDamageRequest()
 for k,v in [('Attacker',S['p']),('Target',a),('BaseDamage',1000000.),('bGuaranteedHit',True),('bApplyEvasion',False),('bIgnoreDefense',True),('bIgnoreShield',True),('bCanCrit',False),('bApplyOnHitEffects',False),('bApplyGroggyDamage',False)]:req.set_editor_property(k,v)
 unreal.ARCombatBlueprintLibrary.apply_combat_damage(S['w'],req)
def hazards():
 return [a for a in unreal.GameplayStatics.get_all_actors_of_class(S['w'],unreal.Actor) if a.get_class().get_path_name().startswith(ROOT+'Base/') and not isinstance(a,unreal.ARBaseEnemy)]
def suite():
 r=S['r'];p=S['p']
 ck(unreal.ARMapBlueprintLibrary.track_enemy_effect(p,p) and unreal.SystemLibrary.is_valid(p),'Actor without room context remains unchanged')
 for _ in range(100):
  if r.get_current_host() and not r.is_busy():break
  yield .1
 coord=r.get_context().room_key.coord;layout=r.get_layout();other=next(v.coord for v in layout.rooms if v.coord!=coord);delta=(other.x-coord.x,other.y-coord.y);direction=[(0,1),(0,-1),(-1,0),(1,0)].index(delta)
 ck(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'Enter enemy integration room')
 for _ in range(100):
  if not r.is_busy():break
  yield .05
 for i,(path,cls) in enumerate(zip(PATHS,CLASSES)):
  for _ in range(150):
   if active() and active()[0].get_class()==cls:break
   yield .05
  enemies=active();ck(len(enemies)==1 and enemies[0].get_class()==cls,'Managed spawn '+path)
  if not enemies or enemies[0].get_class()!=cls:raise RuntimeError('Wrong or missing wave '+path+' '+str(prop(enc(),'LastFailure')))
  a=enemies[0];a.set_actor_tick_enabled(False);a.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately();ck(prop(a,'TargetActor')==p,'Acquired target '+path)
  ck(a.get_health_component().get_current_health()>0,'Positive initial health '+path)
  ck(enc().is_door_locked(),'Combat doors locked '+path)
  context=unreal.ARMapBlueprintLibrary.get_actor_map_context(a);ck(str(context.source_logical_id)!='None','Original room context '+path)
  attacks=list(prop(a,'Attacks'));row={'enemy':path,'attacks':len(attacks),'health':a.get_health_component().get_current_health(),'power':a.get_stats_component().get_final_stat(unreal.ARStatType.ATTACK_POWER)};S['cases'].append(row)
  ck(bool(attacks),'Attack data '+path)
  for index in range(len(attacks)):
   heal();a.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL);ck(prop(a,'TargetActor')==p,'Acquired target '+path);a.call_method('StartAttack',args=(index,));yield .08
   handle=prop(a,'CurrentAttackHandle');started=a.get_action_component().is_action_active(handle);ck(started,'Attack starts '+path+' '+str(index))
   # Timers run normally; suppress only the content decision Tick to prevent random extra attacks.
   for _ in range(70):
    if not a.get_action_component().is_action_active(handle):break
    heal();yield .1
   ck(not a.get_action_component().is_action_active(handle),'Attack ends '+path+' '+str(index))
   if a.get_health_component().is_dead():raise RuntimeError('Enemy unexpectedly died')
  if path.endswith('BP_Ork_Shaman'):
   # Probe the actual saved circular-damage function at the center and outside.
   ck(prop(a,'TargetActor')==p,'Acquired target '+path);heal();yield .5;before=p.get_health_component().get_current_health();a.call_method('DamageCircleAt',args=(attacks[0],p.get_actor_location(),100.));inside=before-p.get_health_component().get_current_health();heal();yield .5;before=p.get_health_component().get_current_health();a.call_method('DamageCircleAt',args=(attacks[0],p.get_actor_location()+unreal.Vector(500,0,0),100.));outside=before-p.get_health_component().get_current_health();row['circle']={'inside':inside,'outside':outside};ck(inside>0 and outside==0,'Circular damage stays inside radius',row['circle'])
  if i==len(PATHS)-1:
   a.call_method('SpawnGroundZone',args=(p.get_actor_location()+unreal.Vector(700,700,0),200.,30.,0.,.5,unreal.Name('MergeCleanup'),unreal.ARDamageAttribute.MAGIC,unreal.LinearColor(1,0,0,1),False,0.));yield .05;ck(bool(hazards()),'Actual enemy long-lived ground zone spawned')
  heal();a.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL);yield .1;kill(a);yield .2
  ck(not unreal.SystemLibrary.is_valid(a) or a.get_health_component().is_dead(),'Damage/death pipeline '+path)
 for _ in range(60):
  if enc().get_encounter_state()==unreal.ARMapRoomState.CLEARED:break
  yield .1
 ck(enc().get_encounter_state()==unreal.ARMapRoomState.CLEARED and not enc().is_door_locked(),'All real enemy waves clear and doors open')
 S['hazards_after_clear']=[x.get_class().get_path_name() for x in hazards()];ck(not hazards(),'Enemy attack residue cleaned at clear',S['hazards_after_clear'])
 ck(r.request_adjacent_room(r.get_context().room_instance_id,direction^1).accepted,'Leave real enemy room')
 for _ in range(100):
  if not r.is_busy():break
  yield .05
 S['hazards_after_exit']=[x.get_class().get_path_name() for x in hazards()];ck(not hazards(),'No previous enemy hazards in next room',S['hazards_after_exit'])
def finish(error=None):
 if S['phase']=='ending':return
 S.update(phase='ending',error=error);level.editor_request_end_play()
def tick(dt):
 if S.get('busy'):return
 if S['phase']=='ending':
  if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
   S['success']=not S.get('error') and all(x['ok'] for x in S['checks']);(OUT/'enemies.json').write_text(json.dumps({k:v for k,v in S.items() if k in ('success','error','checks','cases','hazards_after_clear','hazards_after_exit')},ensure_ascii=False,indent=2),encoding='utf8');unreal.unregister_slate_post_tick_callback(callback);unreal.SystemLibrary.quit_editor()
  return
 S['busy']=True
 try:
  if time.monotonic()-S['start']>220:raise RuntimeError('Timeout')
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='waiting':
   p=unreal.GameplayStatics.get_player_character(w,0);m=unreal.GameplayStatics.get_all_actors_of_class(w,S['manager_class'])
   if not p or not m:return
   S.update(w=w,p=p,r=m[0].get_component_by_class(unreal.ARMapRuntimeComponent),phase='testing',suite=suite())
  if time.monotonic()<S['deadline']:return
  S['deadline']=time.monotonic()+next(S['suite'])
 except StopIteration:finish()
 except Exception:finish(traceback.format_exc())
 finally:S['busy']=False
try:
 unreal.EditorLoadingAndSavingUtils.load_map('/Game/Game/Maps/Main/LevelTestXY');S['manager_class']=unreal.load_class(None,'/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C');w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world();m=unreal.GameplayStatics.get_all_actors_of_class(w,S['manager_class'])[0];r=m.get_component_by_class(unreal.ARMapRuntimeComponent);floor=unreal.ARMapRuntimeTestLibrary.make_contract_floor();room=prop(prop(floor,'Groups')[0],'Candidates')[0].room
 rules=[];waves=[]
 for i,cls in enumerate(CLASSES):
  if not cls:raise RuntimeError('Missing enemy class '+PATHS[i])
  rule=unreal.ARMapSpawnRule();rule.set_editor_property('RuleId','Enemy_'+str(i));rule.set_editor_property('MarkerIds',['Enemy_01']);candidate=unreal.ARMapEnemyCandidate();candidate.set_editor_property('EnemyClass',cls);rule.set_editor_property('Candidates',[candidate]);rules.append(rule)
  wave=unreal.ARMapWaveDefinition();wave.set_editor_property('WaveId','Wave_'+str(i));wave.set_editor_property('SpawnRuleIds',['Enemy_'+str(i)])
  if i:wave.set_editor_property('StartCondition',unreal.ARMapWaveStart.PREVIOUS_WAVE);wave.set_editor_property('PreviousWaveId','Wave_'+str(i-1))
  waves.append(wave)
 room.set_editor_property('SpawnRules',rules);room.set_editor_property('Quotas',[]);room.set_editor_property('Waves',waves);r.set_editor_property('InitialFloor',floor)
 callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True);level.editor_request_begin_play()
except:
 (OUT/'enemies.json').write_text(json.dumps({'success':False,'error':traceback.format_exc()},ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
