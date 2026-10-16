"""Saved-BP real inputs + OnDamageHit events; transient diagnostics, no saves."""
import sys,json,time,traceback,hashlib,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'));import bp_authoring as a
OUT=P/'Saved/ExcaliburRoundOnHit_20261016';OUT.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
before={str(p):sha(p) for base in ['Source','Config','Content'] for p in (P/base).rglob('*') if p.is_file()};before[str(P/'VERSION')]=sha(P/'VERSION')
S={'phase':'startup','wall':time.monotonic(),'checks':[],'inputs':[],'knights':set()};unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def check(ok,label,detail=None):
 S['checks'].append({'name':label,'passed':bool(ok),'detail':detail})
 if not ok:raise RuntimeError(label+' '+str(detail))
def prop(o,k):return o.get_editor_property(k)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def put(o,k,v):o.call_method('RoundAuditSet'+k,(v,))
def press(key,success=True):
 tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+key+'")');r,_=S['p'].get_loadout_component().handle_skill_input(tag)
 S['inputs'].append({'key':key,'result':str(r.result)});check((r.result==unreal.ARRequestResult.SUCCESS)==success,'Input '+key+' expected '+str(success));return r
def phase(name):S.update(phase=name,start=now())
def finish(ok):
 try:check(all(sha(Path(p))==h for p,h in before.items()),'No saved game file changes')
 except Exception:S['error']=traceback.format_exc();ok=False
 report={k:v for k,v in S.items() if k in ['checks','inputs','error','onhits','king','charge_samples','round_fixture']};report.update(success=ok,hit_knights=sorted(S['knights']),protected_files=len(before),method='Native NullRHI PIE real inputs and OnDamageHit delegate; transient native ARPlayerCharacter fixture, no saved assets')
 (OUT/'runtime.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');unreal.log('EXCALIBUR_ROUND_ONHIT_TEST_'+('OK' if ok else 'FAILED'));unreal.unregister_slate_post_tick_callback(callback);unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>120:raise RuntimeError('Timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   players=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter);enemies=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)
   if not players or not enemies:return
   p,e=players[0],enemies[0];S.update(p=p,e=e)
   for actor in [p,e]:actor.set_actor_tick_enabled(False);actor.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
   for actor,stat,value in [(p,unreal.ARStatType.ATTACK_SPEED,100),(p,unreal.ARStatType.ATTACK_POWER,20),(p,unreal.ARStatType.SPELL_POWER,30),(p,unreal.ARStatType.RANGE,100),(p,unreal.ARStatType.COOLDOWN_REDUCTION,0),(p,unreal.ARStatType.MAX_MANA,1000),(e,unreal.ARStatType.MAX_HEALTH,100000)]:
    spec=unreal.ARStatModifierSpec();spec.set_editor_property('stat_type',stat);spec.set_editor_property('value',value-actor.get_stats_component().get_final_stat(stat));spec.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor,spec)
   unreal.ARResourceBlueprintLibrary.restore_health(e,100000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_mana(p,1000,unreal.ARSourceInfo())
   e.set_actor_location(p.get_actor_location()+unreal.Vector(80,0,0),False,False);p.set_aim_world_location(e.get_actor_location())
   pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,_=p.get_loadout_component().commit_loadout_acquisition(pending.token);S['rt']=rt;S['fx']=prop(rt,'Effects');S['fx'].call_method('RoundAuditBind')
   put(rt,'InheritanceUses',0);put(rt,'Charges',1);press('X',False);check(prop(rt,'Charges')==1,'Failed X does not refill');put(rt,'Charges',0);put(rt,'ChargeDeadline',now()+100);rt.call_method('GrantInheritanceUses',(1,));press('X');phase('inherit');return
  rt,fx=S['rt'],S['fx'];t=now()-S['start']
  if S['phase']=='inherit' and t>.48:
   check(prop(fx,'Inherited'),'Initial inheritance active');check(prop(rt,'Charges')==3,'Initial X fills three charges');check(9.5<prop(rt,'ChargeDeadline')-now()<=10,'Full charge deadline refreshed');press('MouseRight');check(prop(rt,'Charges')==2,'Real skill1 consumes one charge');phase('skill');return
  if S['phase']=='skill' and t>1.8:
   S['e'].set_actor_location(S['p'].get_actor_location()+unreal.Vector(80,0,0),False,False);S['p'].set_aim_world_location(S['e'].get_actor_location());S['deadline_before_recast']=prop(rt,'ChargeDeadline');press('X');S['attack']=prop(rt,'Execution');phase('round');check(prop(rt,'Charges')==2,'Recast does not refill');check(prop(rt,'ChargeDeadline')==S['deadline_before_recast'],'Recast preserves recharge progress');return
  if S['phase']=='round':
   ex=S['attack']
   if unreal.SystemLibrary.is_valid(ex):
    for child in prop(ex,'RoundChildren'):
     if unreal.SystemLibrary.is_valid(child) and prop(child,'KnightStaged'):
      req=prop(child,'Prototype')
      if prop(child,'KnightIndex') not in S.setdefault('checked_knights',set()):check(prop(req,'bApplyOnHitEffects'),'Staged knight enables OnHit');S['checked_knights'].add(prop(child,'KnightIndex'))
      if S['e'] in prop(child,'AlreadyHit'):S['knights'].add(prop(child,'KnightIndex'))
    S['round_fixture']={'player':str(S['p'].get_actor_location()),'enemy':str(S['e'].get_actor_location()),'round_center':str(prop(ex,'RoundCenter'))}
    if prop(ex,'KingsFired') and not S.get('king'):
     req=prop(ex,'Prototype');S['king']={'ap':prop(req,'AttackPowerCoefficient'),'sp':prop(req,'SpellPowerCoefficient'),'onhit':prop(req,'bApplyOnHitEffects'),'critical':prop(req,'bGuaranteedCritical'),'ignore_shield':prop(req,'bIgnoreShield')};check(S['king']=={'ap':6,'sp':6,'onhit':True,'critical':True,'ignore_shield':True},'Saved King request 6/6 + flags',S['king'])
   if t>5.9:
    names=list(prop(fx,'RoundAuditSources'));values=list(prop(fx,'RoundAuditValues'));crits=list(prop(fx,'RoundAuditCrit'));flags=list(prop(fx,'RoundAuditFlags'));S['onhits']=[{'source':str(n),'damage':v,'critical':c,'onhit':b} for n,v,c,b in zip(names,values,crits,flags) if str(n) in ['Excalibur.Round','Excalibur.King']]
    check(len(S['knights'])==12,'All twelve knights hit',sorted(S['knights']));check(sum(r['source']=='Excalibur.Round' for r in S['onhits'])==12,'Twelve real knight OnDamageHit callbacks');check(sum(r['source']=='Excalibur.King' for r in S['onhits'])==1,'One real King OnDamageHit callback');check(all(r['onhit'] for r in S['onhits']),'All thirteen OnHit flags true')
    check(not prop(fx,'Inherited'),'Round ends inheritance');check(prop(fx,'RecoilDeadline')>now(),'Recoil active');check(prop(rt,'Charges')==0,'Recoil starts at zero charges');check(9.5<prop(rt,'ChargeDeadline')-now()<=10,'Recoil resets recharge from now')
    put(rt,'Charges',1);old=prop(fx,'RecoilDeadline');fx.call_method('EndInheritance',(True,));check(prop(rt,'Charges')==1 and prop(fx,'RecoilDeadline')==old,'Duplicate end does not reset again')
    fx.call_method('ActivateInheritance');put(rt,'Charges',2);fx.call_method('EndInheritance',(False,));check(prop(rt,'Charges')==2,'No-recoil cleanup does not zero charges')
    fx.call_method('ActivateInheritance');put(rt,'Charges',2);put(fx,'InheritanceDeadline',now()-.1);phase('expire');return
  if S['phase']=='expire' and t>.1:
   check(not prop(fx,'Inherited') and prop(rt,'Charges')==0,'Natural expiry starts recoil at zero');spec=unreal.ARStatModifierSpec();spec.set_editor_property('stat_type',unreal.ARStatType.COOLDOWN_REDUCTION);spec.set_editor_property('value',40);spec.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(S['p'],spec)
   rt.call_method('SetLiberationSkillCharges',(0,));check(abs(prop(rt,'ChargeDeadline')-now()-6)<.03,'Charge cooldown respects existing 40 percent CDR cap');phase('recharge');return
  if S['phase']=='recharge':
   if t<5.8:check(prop(rt,'Charges')==0,'No premature recharge')
   if t>6.2:check(prop(rt,'Charges')==1,'Natural charge recovery resumes during recoil');finish(True)
 except Exception:S['error']=traceback.format_exc();unreal.log_error(S['error']);finish(False)
try:
 for role,fields in [('Runtime',{'Charges':'int','ChargeDeadline':'real','InheritanceUses':'int'}),('OwnerEffects',{'InheritanceDeadline':'real'})]:
  obj=a.bp(role)
  for name,kind in fields.items():a.declare(obj,'RoundAuditSet'+name,{'Value':kind})
  a.compile_bp(obj)
  for name in fields:g=a.Graph(obj,'RoundAuditSet'+name);g.set(name,g.input('Value'))
  a.compile_bp(obj)
 obj=a.bp('OwnerEffects')
 for name,kind in [('RoundAuditSources','array:name'),('RoundAuditValues','array:real'),('RoundAuditCrit','array:bool'),('RoundAuditFlags','array:bool')]:a.variable(obj,name,kind)
 a.declare(obj,'RoundAuditHit',{'Subject':'Actor','Result':'ARCombatDamageResult'});a.declare(obj,'RoundAuditBind');a.compile_bp(obj)
 g=a.Graph(obj,'RoundAuditHit');result=g.split('ARCombatDamageResult',g.input('Result'));context=g.split('ARDamageHitContext',result('HitContext'));source=g.split('ARSourceInfo',context('SourceSnapshot'));g.branch(g.same(g.input('Subject'),g.owner()));g.array_add(g.get('RoundAuditSources'),source('SourceId'));g.array_add(g.get('RoundAuditValues'),result('FinalDamage'));g.array_add(g.get('RoundAuditCrit'),result('bCritical'));g.array_add(g.get('RoundAuditFlags'),result('bOnHitEffectsTriggered'))
 g=a.Graph(obj,'RoundAuditBind');a.subscribe(g,'OnDamageHit','RoundAuditHit');a.compile_bp(obj)
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
 floor=actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-100));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(100,100,1));floor.static_mesh_component.set_collision_profile_name('BlockAll')
 actors.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(80,0,100))
 callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:
 (OUT/'setup_error.txt').write_text(traceback.format_exc(),encoding='utf8');unreal.log_error(traceback.format_exc());unreal.SystemLibrary.quit_editor()
