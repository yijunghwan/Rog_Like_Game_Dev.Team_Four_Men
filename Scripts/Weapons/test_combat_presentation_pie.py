"""Real PIE using native loadout input and real combat damage; transient fixtures only.
Waits for Saved/WeaponRework063_20261115/RUN_PIE after MCP finishes graph edits.
"""
from pathlib import Path
import json,time,traceback,math
import unreal as u
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/WeaponRework063_20261115'
u.EditorPythonScripting.set_keep_python_script_alive(True)
S=dict(phase='wait_marker',wall=time.monotonic(),checks=[],cases=[],index=0);callback=None
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','Presentation.Test')
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def check(ok,label,detail=None):
 S['checks'].append(dict(name=label,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(label+' '+str(detail))
def now():return u.ARTimeBlueprintLibrary.get_time_group_seconds(S['player'],u.ARTimeGroup.PLAYER)
def phase(name,**kw):S.update(phase=name,start=now() if 'player'in S else 0,**kw)
def tag(name):
 t=u.GameplayTag();t.import_text('(TagName="'+name+'")');return t
def resources():
 p=S['player'];return[p.get_mana_component().get_current(),p.get_stamina_component().get_current()]
def set_resources(mana,stamina):
 p=S['player']
 for comp,amount in [(p.get_mana_component(),mana),(p.get_stamina_component(),stamina)]:
  comp.restore(10000,SRC)
  if comp.get_current()>amount:comp.try_consume(comp.get_current()-amount,SRC)
def boolean(result):
 if isinstance(result,bool):return result
 return next(x for x in result if isinstance(x,bool))
def equip(name):
 p=S['player'];loadout=p.get_loadout_component();definition=u.load_asset(f'/Game/Game/Objects/Items/Weapons/{name}/DA/DA_{name}')
 preview=loadout.begin_loadout_acquisition(definition);runtime,status=loadout.commit_loadout_acquisition(preview.token)
 check(valid(runtime) and runtime.is_registered(),'Native acquisition '+name,str(status));S.update(runtime=runtime,weapon=name)
def finish(error=None):
 S['phase']='done'
 (OUT/'pie-result.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],cases=S['cases'],assetsSaved=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8')
 if callback:u.unregister_slate_post_tick_callback(callback)
 u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def request():return S['player'].get_loadout_component().handle_skill_input(tag('Input.Skill.MouseRight'))
def tick(dt):
 try:
  if S['phase']=='done':return
  if S['phase']=='wait_marker':
   if not (OUT/'RUN_PIE').exists():return
   (OUT/'RUN_PIE').unlink();u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S.update(phase='startup',wall=time.monotonic());return
  if time.monotonic()-S['wall']>240:raise RuntimeError('Timeout '+S['phase'])
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=u.GameplayStatics.get_player_pawn(world,0)
   if not p:return
   S.update(player=p,world=world);stats=p.get_stats_component()
   for attr in [u.ARStatType.MANA_RECOVERY_PER_SECOND,u.ARStatType.STAMINA_RECOVERY_PER_SECOND]:
    spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',attr);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);spec.set_editor_property('Value',-stats.get_base_stat(attr));u.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
   p.set_aim_world_location(p.get_actor_location()+u.Vector(1000,0,0))
   check(p.get_component_by_class(u.ARPlayerFeedbackComponent) is not None,'Player audio observer installed')
   equip('SealedCaliburn');phase('settle');return
  if S['phase']=='settle':
   if now()-S['start']<.3:return
   S['todo']=[dict(weapon=w,stage=i,mana=m,stamina=st,success=ok) for w in ['SealedCaliburn','Caliburn','Excalibur'] for i in range(4) for m,st,ok in [(19 if i<3 else 29,1,False),(20 if i<3 else 30,0,False),(20 if i<3 else 30,1,True)]]
   phase('case');return
  if S['phase']=='case':
   if S['index']>=len(S['todo']):phase('damage',damage_index=0);return
   case=S['todo'][S['index']]
   if S['weapon']!=case['weapon']:equip(case['weapon'])
   rt=S['runtime'];rt.set_item_skill_cooldown('KnightSwordsmanship',0)
   check(u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,case['stage']),'Prepare transient combo fixture '+str(S['index']))
   set_resources(case['mana'],case['stamina']);before=resources()
   for _ in range(10):eligible=u.WeaponReworkEditorTestLibrary.can_use_knight(rt)
   check(eligible==case['success'],'Pure eligibility '+str(S['index']),str(case));check(resources()==before,'Eligibility does not consume '+str(S['index']))
   status,group=request();accepted=status.result==u.ARRequestResult.SUCCESS
   check(accepted==case['success'],'Native input approval '+str(S['index']),str(status))
   after=resources();expected=[0,0] if case['success'] else before
   check(all(abs(a-b)<.001 for a,b in zip(after,expected)),'Exact one-time MP/ST cost '+str(S['index']),dict(before=before,after=after,expected=expected))
   if accepted:
    ex=prop(rt,'Execution');check(valid(ex),'Attack spawned '+str(S['index']));kind=prop(ex,'Kind');check(kind==[11,13,12,14][case['stage']],'Full pattern swap '+str(S['index']),kind)
    S['cases'].append(dict(case,kind=kind,after=after));phase('wait_action',execution=ex)
   else:S['cases'].append(dict(case,after=after));S['index']+=1
   return
  if S['phase']=='wait_action':
   ex=S['execution']
   if valid(ex) and not prop(ex,'Finished'):return
   if now()-S['start']<.15:return
   S['index']+=1;phase('case');return
  if S['phase']=='damage':
   if S['damage_index']>=8:phase('death_number');return
   dummy=S.get('dummy')
   if not valid(dummy):
    dummy=min(u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy),key=lambda a:a.get_actor_scale3d().x)
    S['dummy']=dummy
   index=S['damage_index'];request_damage=u.ARCombatDamageRequest()
   for k,v in dict(Attacker=S['player'],Target=dummy,BaseDamage=37.,bGuaranteedHit=True,bApplyEvasion=False,bCanCrit=index>=4,bGuaranteedCritical=index>=4,bApplyAmplification=False,bIgnoreDefense=True,bApplyOnHitEffects=False,DamageName='None').items():request_damage.set_editor_property(k,v)
   request_damage.set_editor_property('Attribute',[u.ARDamageAttribute.PHYSICAL,u.ARDamageAttribute.MAGIC,u.ARDamageAttribute.FIRE,u.ARDamageAttribute.VOID][index%4])
   result=u.ARCombatBlueprintLibrary.apply_combat_damage(world,request_damage)
   check(result.outcome==u.ARDamageOutcome.APPLIED,'Resolved attribute/critical hit '+str(index),str(result))
   effects=u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatSpriteEffect);check(len(effects)>0,'Enemy-side numeric effect emitted '+str(index));S['damage_index']+=1;phase('damage_wait');return
  if S['phase']=='damage_wait':
   if now()-S['start']>.12:phase('damage')
   return
  if S['phase']=='death_number':
   before={e.get_path_name() for e in u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatSpriteEffect)};dummy=S['dummy'];q=u.ARCombatDamageRequest()
   for k,v in dict(Attacker=S['player'],Target=dummy,BaseDamage=1000000.,bGuaranteedHit=True,bApplyEvasion=False,bCanCrit=False,bApplyAmplification=False,bIgnoreDefense=True,bApplyOnHitEffects=False).items():q.set_editor_property(k,v)
   r=u.ARCombatBlueprintLibrary.apply_combat_damage(world,q);check(prop(r,'bKilledTarget'),'Killing result applied')
   numbers=[e for e in u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatSpriteEffect) if e.get_path_name() not in before];check(bool(numbers),'Killing damage emitted independent number');dummy.destroy_actor();phase('death_number_wait',last_numbers=numbers);return
  if S['phase']=='death_number_wait':
   elapsed=now()-S['start']
   if elapsed<.12:check(all(valid(e) for e in S['last_numbers']),'Killing number survives target destruction');return
   if elapsed<1.15:return
   check(all(not valid(e) for e in S['last_numbers']),'Killing number expires by own clock');finish()
 except Exception:finish(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
