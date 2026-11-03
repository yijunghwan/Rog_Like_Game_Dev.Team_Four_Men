"""Native combat/input in a disposable PIE; no fixture or game package is saved."""
import json,sys,time,traceback,hashlib
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Lightning45_20261029'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;S=dict(phase='startup',wall=time.monotonic(),checks=[],cases=[],i=-1);callback=None
before={str(q.relative_to(P)):hashlib.sha256(q.read_bytes()).hexdigest() for root in ['Content','Source','Config'] for q in (P/root).rglob('*') if q.is_file()}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
CASES=[('A',0,1,1),('AA',1,1,1),('AAA',2,1,1),('1S',0,3,1),('A1S',1,6,1),('AA1S',2,3,1),('AAA1S',3,3,1),('A-multi',0,2,2),('1S-multi',0,6,2),('A1S-multi',1,12,2),('Miss1S',0,12,0)]
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def check(ok,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(ok),detail=str(detail)))
 if not ok:raise RuntimeError(name+' '+str(detail))
def phase(name):S.update(phase=name,start=now())
def put(o,n,v):o.set_editor_property(n,v)
def count():return prop(S['rt'],'Lightning')
def setcount(v):S['rt'].call_method('SetLightningStacks',(v,))
def stat(actor,key,value):
 for _ in range(10):
  delta=value-actor.get_stats_component().get_final_stat(key)
  if abs(delta)<.0001:return
  q=unreal.ARStatModifierSpec();q.set_editor_property('stat_type',key);q.set_editor_property('value',delta);q.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor,q)
def input(key):
 t=unreal.GameplayTag();t.import_text('(TagName="Input.Skill.'+key+'")');status,group=S['p'].get_loadout_component().handle_skill_input(t);check(status.result==unreal.ARRequestResult.SUCCESS,'Native input '+key,status.result);return group
def restore():
 p=S['p'];p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
 unreal.ARResourceBlueprintLibrary.restore_mana(p,10000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_health(p,100000,unreal.ARSourceInfo())
def acquire():
 p=S['p'];pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);check(rt is not None and rt.is_registered(),'Native Excalibur equip',status);S.update(rt=rt,fx=prop(rt,'Effects'))
def damage(attacker,target,source='Test.Incoming',attribute=unreal.ARDamageAttribute.PHYSICAL,onhit=False,evasion=False):
 q=unreal.ARCombatDamageRequest()
 for n,v in dict(attacker=attacker,target=target,base_damage=10,attribute=attribute,bApplyOnHitEffects=onhit,bApplyEvasion=evasion,bApplyGroggyDamage=False,bIgnoreDefense=True,bIgnoreDamageNameInterval=True).items():q.set_editor_property(n,v)
 src=unreal.ARSourceInfo();src.set_editor_property('category',unreal.ARModifierSourceCategory.WEAPON);src.set_editor_property('source_id',source);q.set_editor_property('source',src)
 return unreal.ARCombatBlueprintLibrary.apply_combat_damage(target,q)
def move_enemies(n):
 p=S['p'];base=p.get_actor_location()
 for i,e in enumerate(S['enemies']):e.set_actor_location(base+unreal.Vector(80,30*i,0) if i<n else base+unreal.Vector(6000,1000*i,0),False,True)
 p.set_aim_world_location(base+unreal.Vector(1000,0,0))
def next_case():
 S['i']+=1
 if S['i']>=len(CASES):tiers();start_cap();return
 restore();p=S['p'];rt=S['rt'];setcount(0);stat(p,unreal.ARStatType.ATTACK_SPEED,100);name,combo,wanted,targets=CASES[S['i']]
 move_enemies(targets);rt.call_method('ClearCombo');put(rt,'Combo',combo);put(rt,'ComboDeadline',now()+100);put(rt,'Charges',3)
 for k in ['BasicAttack','KnightSwordsmanship']:rt.set_item_skill_cooldown(k,0)
 if name=='Miss1S':setcount(12)
 put(rt,'LightningDeadline',now()+100);old=prop(rt,'LightningDeadline');S.update(old_deadline=old,wanted=wanted,plant_checked=False,burst_checked=False)
 input('MouseLeft' if name in ['A','AA','AAA','A-multi'] else 'MouseRight');check(count()==(12 if name=='Miss1S' else 0),'Skill use alone grants no stacks '+name,count());check(prop(rt,'LightningDeadline')==old,'Skill use alone does not refresh '+name)
 S['cases'].append(dict(name=name,expected=wanted,targets=targets));phase('case')
 if name=='Miss1S':
  # Real on-hit callbacks, while a primary skill execution is active, must reject
  # these secondary sources and the AAA1S Magic-burst signature.
  for source,attr in [('OtherRelic.Main',unreal.ARDamageAttribute.PHYSICAL),('Excalibur.MagicSword',unreal.ARDamageAttribute.MAGIC),('Excalibur.Torch',unreal.ARDamageAttribute.FIRE),('Excalibur.Ground',unreal.ARDamageAttribute.MAGIC),('Excalibur.Burn',unreal.ARDamageAttribute.FIRE),('Excalibur.Round',unreal.ARDamageAttribute.VOID),('Excalibur.Main',unreal.ARDamageAttribute.MAGIC)]:
   damage(p,S['enemies'][0],source,attr,True);check(count()==12 and prop(rt,'LightningDeadline')==old,'Excluded on-hit source '+source+'/'+str(attr),count())
def tiers():
 p=S['p'];setcount(0);base={k:p.get_stats_component().get_final_stat(getattr(unreal.ARStatType,k)) for k in ['ATTACK_SPEED','MOVE_SPEED','OVERALL_DAMAGE_AMPLIFICATION','DEFENSE_PENETRATION']}
 for n in [0,14,15,29,30,44,45]:
  setcount(n);pen=40 if n>=45 else 30 if n>=30 else 20 if n>=15 else 0
  for key,wanted in [('ATTACK_SPEED',base['ATTACK_SPEED']*(1+n*.01)),('MOVE_SPEED',base['MOVE_SPEED']*(1+n*.01)),('OVERALL_DAMAGE_AMPLIFICATION',base['OVERALL_DAMAGE_AMPLIFICATION']+n),('DEFENSE_PENETRATION',base['DEFENSE_PENETRATION']+pen)]:
   value=p.get_stats_component().get_final_stat(getattr(unreal.ARStatType,key));check(abs(value-wanted)<.02,'Tier '+str(n)+' '+key,value)
 setcount(999);check(count()==45,'Upper clamp45');check(unreal.ARStatsBlueprintLibrary.get_stat_modifiers_by_source(p,unreal.ARModifierSourceCategory.WEAPON,'Excalibur.Lightning.Count').stack_count==45,'Displayed counter45');setcount(-5);check(count()==0,'Lower clamp0')
def start_cap():
 restore();rt=S['rt'];rt.call_method('ClearCombo');put(rt,'Combo',0);rt.set_item_skill_cooldown('BasicAttack',0);setcount(45);move_enemies(1);put(rt,'LightningDeadline',now()+2);S['cap_old']=prop(rt,'LightningDeadline');input('MouseLeft');phase('cap')
def received():
 restore();p=S['p'];e=S['enemies'][0];move_enemies(0);put(S['rt'],'LightningDeadline',now()+100)
 setcount(45);result=damage(e,p);check(prop(result,'HealthDamage')>0 and count()==36,'Real health hit removes9',count())
 setcount(5);damage(e,p);check(count()==0,'Health hit clamps at0',count())
 setcount(45);shield=unreal.ARShieldSpec();shield.set_editor_property('amount',100);handle,ok=p.get_health_component().apply_shield(shield);check(ok,'Fixture shield applied');result=damage(e,p);check(prop(result,'ShieldDamage')>0 and prop(result,'HealthDamage')==0 and count()==45,'Shield-only damage preserves stacks');p.get_health_component().clear_shields()
 for guarantee,evasion in [('bGuaranteeInvulnerability',False),('bGuaranteeEvasion',True)]:
  m=unreal.ARStatModifierSpec();m.set_editor_property('stat_type',unreal.ARStatType.OVERALL_DAMAGE_REDUCTION if guarantee=='bGuaranteeInvulnerability' else unreal.ARStatType.EVASION);m.set_editor_property('value',0);m.set_editor_property('duration',-1);m.set_editor_property(guarantee,True);h,ok=unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,m);check(ok,'Fixture '+guarantee)
  hp=p.get_health_component().get_current_health();damage(e,p,evasion=evasion);check(p.get_health_component().get_current_health()==hp and count()==45,'No stack loss under '+guarantee);unreal.ARStatsBlueprintLibrary.remove_stat_modifier(p,h)
 setcount(45);damage(e,p);damage(e,p,attribute=unreal.ARDamageAttribute.FIRE);check(count()==27,'Separate damaging components each remove9',count())
 restore();S['rt'].call_method('GrantInheritanceUses',(1,));input('X');phase('inheritance')
def finish(error=None):
 if S['phase']=='done':return
 try:check(all(hashlib.sha256((P/q).read_bytes()).hexdigest()==h for q,h in before.items()),'No game/source/config files saved by test')
 except Exception:error=(error or'')+traceback.format_exc()
 S['phase']='done';(OUT/'gameplay.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],cases=S['cases']),ensure_ascii=False,indent=2),encoding='utf8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 if S.get('p'):unreal.ARTimeBlueprintLibrary.set_time_group_rate(S['p'],unreal.ARTimeGroup.WORLD,1)
 unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play();S['shutdown_start']=time.monotonic()
 def shutdown(dt):
  if time.monotonic()-S['shutdown_start']<.6:return
  unreal.unregister_slate_post_tick_callback(S['shutdown']);unreal.SystemLibrary.quit_editor()
 S['shutdown']=unreal.register_slate_post_tick_callback(shutdown)
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>220:raise RuntimeError('Timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter)[0];enemies=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy);S.update(p=p,enemies=enemies)
   for actor in [p]+list(enemies):actor.set_actor_tick_enabled(False);actor.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
   for actor in [p]+list(enemies):stat(actor,unreal.ARStatType.MAX_HEALTH,100000);stat(actor,unreal.ARStatType.EVASION,0);unreal.ARResourceBlueprintLibrary.restore_health(actor,100000,unreal.ARSourceInfo())
   for key,value in [(unreal.ARStatType.ATTACK_SPEED,100),(unreal.ARStatType.ATTACK_POWER,20),(unreal.ARStatType.SPELL_POWER,30),(unreal.ARStatType.RANGE,100),(unreal.ARStatType.MAX_MANA,1000)]:stat(p,key,value)
   acquire();next_case();return
  t=now()-S['start'];rt=S['rt'];p=S['p']
  if S['phase']=='case':
   name=CASES[S['i']][0]
   if name=='AAA1S':
    if t>.72 and not S['plant_checked']:check(count()==3,'AAA1S plant gains3 before burst',count());S['plant_hp']=S['enemies'][0].get_health_component().get_current_health();S['plant_checked']=True
    if t>1.8 and not S['burst_checked']:check(count()==3,'AAA1S burst does not gain stacks',count());check(S['enemies'][0].get_health_component().get_current_health()<S['plant_hp'],'Real burst/secondary damage occurred');S['burst_checked']=True
    if t<6.8:return
   elif t<2:return
   check(count()==S['wanted'],'Real hit stacks '+name,count());S['cases'][-1]['actual']=count()
   if name=='Miss1S':check(prop(rt,'LightningDeadline')==S['old_deadline'],'Miss and excluded on-hits never refresh')
   next_case();return
  if S['phase']=='cap' and t>.6:
   check(count()==45,'Cap hit remains45');check(prop(rt,'LightningDeadline')>S['cap_old']+7,'Cap hit refreshes10 seconds',prop(rt,'LightningDeadline')-now());S['expiry']=prop(rt,'LightningDeadline');move_enemies(0)
   unreal.ARTimeBlueprintLibrary.set_time_group_rate(p,unreal.ARTimeGroup.WORLD,.2);S['decay_start']=now();S['world_start']=unreal.ARTimeBlueprintLibrary.get_time_group_seconds(p,unreal.ARTimeGroup.WORLD);phase('decay');return
  if S['phase']=='decay':
   if now()<S['expiry']+.15:return
   check(count()==30,'Actual10 Player seconds removes15',count());check(9.7<prop(rt,'LightningDeadline')-now()<=10,'Next decay is10 Player seconds');world_elapsed=unreal.ARTimeBlueprintLibrary.get_time_group_seconds(p,unreal.ARTimeGroup.WORLD)-S['world_start'];check(world_elapsed<3,'Decay uses Player clock under slow World',world_elapsed);unreal.ARTimeBlueprintLibrary.set_time_group_rate(p,unreal.ARTimeGroup.WORLD,1)
   put(rt,'LightningDeadline',now()-.01);rt.call_method('TickWeapon');check(count()==15,'Second decay removes15');rt.call_method('TickWeapon');check(count()==15,'No repeat decay before next deadline');put(rt,'LightningDeadline',now()-.01);rt.call_method('TickWeapon');check(count()==0,'Third decay clamps0');received();return
  if S['phase']=='inheritance' and t>1.7:
   check(prop(S['fx'],'Inherited') and count()==45,'Native X fixes stacks45',count());check(abs(p.get_stats_component().get_final_stat(unreal.ARStatType.DEFENSE_PENETRATION)-50)<.01,'Inheritance penetration remains50')
   damage(S['enemies'][0],p);check(count()==45,'Inheritance ignores health-hit loss');put(rt,'LightningDeadline',now()-.01);rt.call_method('TickWeapon');check(count()==45,'Inheritance ignores decay');input('X');phase('round');return
  if S['phase']=='round':
   if t<5.9:return
   check(not prop(S['fx'],'Inherited') and count()==0,'Round completion ends inheritance and resets stacks');check(abs(unreal.ARTimeBlueprintLibrary.get_time_group_rate(p,unreal.ARTimeGroup.WORLD)-1)<.001,'Round restores World rate')
   setcount(45);old=rt;pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset('/Game/Game/Tests/Weapons/Excalibur/DA_ReplacementFixture'));other,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);check(other is not None and not old.is_registered(),'Native replacement unequips Excalibur');check(prop(old,'Lightning')==0,'Unequip clears stacks');check(unreal.ARStatsBlueprintLibrary.get_stat_modifiers_by_source(p,unreal.ARModifierSourceCategory.WEAPON,'Excalibur.Lightning.Count').stack_count==0,'Unequip removes displayed counter');acquire();check(count()==0,'Reacquire starts at0');finish();return
 except Exception:finish(traceback.format_exc())
try:
 rt=a.bp('Runtime')
 for name in ['Combo','ComboDeadline','Charges','LightningDeadline']:a.B.set_blueprint_variable_instance_editable(rt,name,True)
 for role in ['Runtime','OwnerEffects','Attack','MagicSword','GroundField']:a.compile_bp(a.bp(role));check(True,'Reload compile '+role)
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);actors.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(80,0,100));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(6000,1000,100));callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
