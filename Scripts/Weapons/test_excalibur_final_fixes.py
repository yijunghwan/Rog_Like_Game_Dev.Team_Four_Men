"""Reloaded native combat regression in a disposable PIE. Instrumentation is never saved."""
import hashlib,json,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_FinalFixes_20261023'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;S=dict(phase='startup',wall=time.monotonic(),checks=[],cases=[],i=-1);callback=None
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def check(ok,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def stat(actor,kind,value):
 for _ in range(8):
  delta=value-actor.get_stats_component().get_final_stat(kind)
  if abs(delta)<.0001:return
  m=unreal.ARStatModifierSpec();m.set_editor_property('stat_type',kind);m.set_editor_property('value',delta);m.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor,m)
def query(key):return unreal.ARStatsBlueprintLibrary.get_stat_modifiers_by_source(S['p'],unreal.ARModifierSourceCategory.WEAPON,key).stack_count
def acquire():
 l=S['p'].get_loadout_component();pending=l.begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=l.commit_loadout_acquisition(pending.token);check(rt is not None,'Acquire',str(status));S['rt']=rt
def replace_weapon():
 l=S['p'].get_loadout_component();pending=l.begin_loadout_acquisition(unreal.load_asset('/Game/Game/Tests/Weapons/Excalibur/DA_ReplacementFixture'));other,status=l.commit_loadout_acquisition(pending.token);check(other is not None and not S['rt'].is_registered(),'Weapon unequipped by native replacement',str(status))
def next_case():
 S['i']+=1
 if S['i']==4:growth();finish();return
 name=['Standing','LateEntryExit','CancelBeforeBurst','DropAfterBurst'][S['i']];p=S['p'];p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL);rt=S['rt'];rt.call_method('ClearCombo')
 for n in ['Sources','Times','Attrs','Values']:S['fx'].set_editor_property('Audit'+n,[])
 S['fx'].call_method('FinalAuditClear',args=(S['e'],));S['e'].set_actor_location(p.get_actor_location()+unreal.Vector(500 if name=='LateEntryExit'else 80,0,0),False,True);p.set_aim_world_location(p.get_actor_location()+unreal.Vector(1000,0,0))
 rt.set_editor_property('Combo',3);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',3);rt.set_item_skill_cooldown('KnightSwordsmanship',0)
 unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo())
 tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.MouseRight")');status,_=p.get_loadout_component().handle_skill_input(tag);check(status.result==unreal.ARRequestResult.SUCCESS,'Native input '+name,str(status))
 S.update(start=now(),phase='combat',entered=None,left=None,cancelled=False,dropped=False);S['cases'].append(dict(name=name,counts=[],field=[]))
def growth():
 if not S['rt'].is_registered():acquire()
 rt=S['rt'];p=S['p'];kinds=['ATTACK_POWER','SPELL_POWER','MAX_MANA','MAX_STAMINA','PHYSICAL_DEFENSE','FIRE_DEFENSE','MAGIC_DEFENSE'];delta=[1,1,1,.5,.5,.5,.5];get=lambda:[p.get_stats_component().get_final_stat(getattr(unreal.ARStatType,k))for k in kinds]
 start=get();check(query('Excalibur.Avalon.Count')==0,'Fresh growth counter')
 for _ in range(3):rt.call_method('RecordAvalonKill')
 unreal.ARResourceBlueprintLibrary.restore_mana(p,10000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo());mana=p.get_mana_component().get_current();stamina=p.get_stamina_component().get_current();rt.call_method('RecordAvalonKill')
 check(abs(p.get_mana_component().get_current()-mana)<.001 and abs(p.get_stamina_component().get_current()-stamina)<.001,'Kill preserves filled current mana/stamina',dict(before=[mana,stamina],after=[p.get_mana_component().get_current(),p.get_stamina_component().get_current()]))
 check(all(abs(v-(b+4*d))<.001 for v,b,d in zip(get(),start,delta)),'Four independent increments',get());check(query('Excalibur.Avalon.Growth')==28,'Seven independent modifiers per kill')
 for _ in range(96):rt.call_method('RecordAvalonKill')
 check(query('Excalibur.Avalon.Count')==100 and query('Excalibur.Avalon.Growth')==700,'Exactly 100 kills / 700 growth records');check(query('Excalibur.Avalon.Maximum')==1,'100-kill reward exactly once')
 final=get();check(all(abs(v-(b+100*d))<.001 for v,b,d in zip(final,start,delta)),'All seven stat totals at cap',final)
 for _ in range(3):rt.call_method('RecordAvalonKill')
 check(get()==final and query('Excalibur.Avalon.Count')==100 and query('Excalibur.Avalon.Maximum')==1,'Over-cap kills add no stats or rewards')
 replace_weapon();check(query('Excalibur.Avalon.Growth')==700 and query('Excalibur.Avalon.Count')==100,'Permanent growth survives drop')
 S['growth']=dict(start=start,at100=final,records=700,maxReward=1,resourcesPreserved=True)
def finish(error=None):
 try:check(all((P/k).exists()and sha(P/k)==v for k,v in before.items()),'No asset/common/map writes during test')
 except Exception:error=(error or'')+traceback.format_exc()
 (OUT/'gameplay.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],cases=S['cases'],growth=S.get('growth'),scope='Saved BP reload/compile, actual native skill input in disposable PIE; no user map/OS keyboard or Shipping verification'),ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>200:raise RuntimeError('Timeout '+S['phase'])
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='startup':
   S.update(p=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARPlayerCharacter)[0],e=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARBaseEnemy)[0],fx=unreal.GameplayStatics.get_all_actors_of_class(w,PROBE)[0]);S['fx'].set_editor_property('Player',S['p']);S['fx'].call_method('FinalAuditBind')
   for actor in [S['p'],S['e']]:actor.set_actor_tick_enabled(False);actor.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
   for actor,kind,v in [(S['p'],unreal.ARStatType.ATTACK_SPEED,100),(S['p'],unreal.ARStatType.ATTACK_POWER,20),(S['p'],unreal.ARStatType.SPELL_POWER,30),(S['p'],unreal.ARStatType.RANGE,100),(S['e'],unreal.ARStatType.MAX_HEALTH,100000)]:stat(actor,kind,v)
   unreal.ARResourceBlueprintLibrary.restore_health(S['e'],100000,unreal.ARSourceInfo());acquire();next_case();return
  if S['phase']!='combat':return
  row=S['cases'][-1];t=now()-S['start'];rt=S['rt'];fx=S['fx'];name=row['name']
  if name=='LateEntryExit':
   if t>=2.05 and S['entered']is None:S['e'].set_actor_location(S['p'].get_actor_location()+unreal.Vector(200,0,0),False,True);S['entered']=t
   if t>=2.65 and S['left']is None:S['e'].set_actor_location(S['p'].get_actor_location()+unreal.Vector(500,0,0),False,True);S['left']=t
  if name=='CancelBeforeBurst'and t>=1 and not S['cancelled']:prop(rt,'Execution').call_method('CancelExecution');S['cancelled']=True
  if name=='DropAfterBurst'and t>=2.1 and not S['dropped']:
   replace_weapon();S['dropped']=True
  row['counts'].append(dict(t=t,count=fx.call_method('FinalAuditCount',args=(S['e'],))))
  for f in unreal.GameplayStatics.get_all_actors_of_class(w,a.cls('GroundField')):row['field'].append(dict(t=t,phase=prop(f,'Phase')))
  if t<7:return
  damage=[dict(source=str(s),t=tm-S['start'],attribute=att,damage=v)for s,tm,att,v in zip(prop(fx,'AuditSources'),prop(fx,'AuditTimes'),prop(fx,'AuditAttrs'),prop(fx,'AuditValues'))];row.update(damage=damage,entered=S['entered'],left=S['left']);burn=[r for r in damage if r['source']=='Excalibur.Burn'];primary=[r for r in damage if r['source']=='Excalibur.Main'and r['attribute']==0];burst=[r for r in damage if r['source']=='Excalibur.Main'and r['attribute']==2]
  check(not any(r['source']=='Excalibur.Ground'for r in damage),'No field direct damage '+name);check(all(c['count']<=1 for c in row['counts']),'Never duplicate burn instances '+name)
  check(not any(r['attribute']==1 and r['t']<1.49 for r in damage),'No pre-burst fire '+name)
  if name=='CancelBeforeBurst':check(len(primary)==1 and .49<primary[0]['t']<.63 and not burn and not burst,'Cancel leaves .5 physical plant only')
  elif name=='LateEntryExit':
   check(not primary and not burst,'Late entrant missed both direct hits');check(burn and S['entered']+.24<=burn[0]['t']<=S['entered']+.55,'Quarter-second detection plus first DOT interval',burn[:1]);check(len(burn)>=8,'Burn continues after leaving field',burn[-2:])
  else:
   check(len(primary)==1 and .49<primary[0]['t']<.63 and len(burst)==1 and 1.49<burst[0]['t']<1.65,'Original physical/magic timings '+name)
   check(burn and all(r['attribute']==1 and r['damage']>0 for r in burn),'Fire DOT remains active '+name)
   check(all(.20<b['t']-a0['t']<.30 for a0,b in zip(burn,burn[1:])),'No missing/duplicate quarter-second ticks '+name,[r['t']for r in burn])
   if name=='Standing':check(len(burn)==20,'Continuous field plus burn tail gives 20 ticks',dict(count=len(burn),first=burn[0],last=burn[-1]))
  next_case()
 except Exception:finish(traceback.format_exc())
try:
 for role in ['Runtime','Attack','Visual','GroundField','OwnerEffects','MagicSword']:a.compile_bp(a.bp(role));check(True,'Reload compile '+role)
 for n in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),n,True)
 a.compile_bp(a.bp('Runtime'));probe_path='/Game/__ExcaliburFinalAudit_Unsaved';a.need(not a.A.does_asset_exist(probe_path),'Probe path unused');a.need(a.B.create_blueprint_asset_with_parent(probe_path,unreal.Actor),'Unsaved observer');fx=unreal.load_asset(probe_path);a.variable(fx,'Player',unreal.ARPlayerCharacter.static_class(),editable=True)
 for n,k in [('Sources','array:name'),('Times','array:real'),('Attrs','array:int'),('Values','array:real')]:a.variable(fx,'Audit'+n,k,editable=True)
 a.declare(fx,'FinalAuditDamage',{'Subject':'Actor','Result':'ARCombatDamageResult'});a.declare(fx,'FinalAuditBind');a.declare(fx,'FinalAuditCount',{'Target':'Actor'},{'Count':'int'});a.declare(fx,'FinalAuditClear',{'Target':'Actor'});a.compile_bp(fx)
 g=a.Graph(fx,'FinalAuditDamage');r=g.split('ARCombatDamageResult',g.input('Result'));ctx=g.split('ARDamageHitContext',r('HitContext'));src=g.split('ARSourceInfo',ctx('SourceSnapshot'));g.branch(g.same(ctx('Attacker'),g.owner()));g.branch(g.math('EqualEqual_ByteByte',A=r('Outcome'),B=2))
 for n,v in [('Sources',src('SourceId')),('Times',g.now()),('Attrs',g.math('Conv_ByteToInt',InByte=ctx('Attribute'))),('Values',r('FinalDamage'))]:g.array_add(g.get('Audit'+n),v)
 g=a.Graph(fx,'FinalAuditBind');a.subscribe(g,'OnDamageReceived','FinalAuditDamage')
 for fn in ['FinalAuditCount','FinalAuditClear']:
  g=a.Graph(fx,fn);path=next(s for s in g.ed.list_available_nodes([])if s.endswith('|GetARCombatSubsystem'));sub=a.V(g.action(path))
  if fn.endswith('Count'):g.result(Count=a.V(g.api('ARCombatSubsystem.GetActiveDamageOverTimeCount',self=sub,Target=g.input('Target'))))
  else:g.api('ARCombatSubsystem.RemoveDamageOverTimeBySource',self=sub,Target=g.input('Target'),Category='Weapon',SourceId='Excalibur.Burn',DotName='Excalibur.Burn')
 a.compile_bp(fx);PROBE=a.B.generated_class(fx);unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);actors.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(80,0,100));actors.spawn_actor_from_class(PROBE,unreal.Vector(0,0,100));callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
