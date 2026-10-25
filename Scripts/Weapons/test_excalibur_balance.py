"""Disposable native input/gameplay fixture. Never saves maps, BPs or common code."""
import json,sys,time,traceback,hashlib
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_BalanceVFX_20261023'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;S=dict(phase='startup',wall=time.monotonic(),checks=[],cases=[],i=-1);callback=None
if '-FinalFixVerification'in unreal.SystemLibrary.get_command_line():
 OUT=P/'Saved/Excalibur_FinalFixes_20261023/BalanceRegression';OUT.mkdir(parents=True,exist_ok=True);a.OUT=OUT
if '-WindLifecycleRegression'in unreal.SystemLibrary.get_command_line():
 OUT=P/'Saved/Excalibur_WindLifecycle_20261024/BalanceRegression';OUT.mkdir(parents=True,exist_ok=True);a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
CASES=[('A',0,100),('AA',1,100),('AAA',2,100),('1S',0,100),('1S',0,200),('A1S',1,100),('AA1S',2,100),('AAA1S',3,100),('2Snormal',0,100),('2Scancel',0,100),('2Sfull',0,100),('2Sdrop',0,100)]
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
def cooldown():
 r=S['p'].get_loadout_component().get_remembered_item_skill_cooldown(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'),'TorchLight');return float(r[-2])
def acquire():
 load=S['p'].get_loadout_component();pending=load.begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=load.commit_loadout_acquisition(pending.token);check(rt is not None,'Acquire',str(status));S.update(rt=rt,fx=prop(rt,'Effects'));S['fx'].call_method('HitPresentationAuditBind')
def next_case():
 S['i']+=1
 if S['i']>=len(CASES):finish();return
 p=S['p'];p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL);S['rt'].call_method('ClearCombo')
 name,combo,speed=CASES[S['i']];stat(p,unreal.ARStatType.ATTACK_SPEED,speed);stat(p,unreal.ARStatType.COOLDOWN_REDUCTION,25 if name=='2Scancel'else 0)
 p.set_actor_location(unreal.Vector(0,0,0),False,True);S['e'].set_actor_location(unreal.Vector(80,0,0),False,True);p.set_aim_world_location(unreal.Vector(1000,0,0))
 rt=S['rt'];rt.set_editor_property('Combo',combo);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',3)
 for skill in ['BasicAttack','KnightSwordsmanship','TorchLight']:rt.set_item_skill_cooldown(skill,0)
 unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_mana(p,10000,unreal.ARSourceInfo())
 tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+('MouseLeft'if name in ['A','AA','AAA']else 'Shift'if name.startswith('2S')else'MouseRight')+'")')
 S['damageIndex']=len(prop(S['fx'],'HitAuditSources'));status,group=p.get_loadout_component().handle_skill_input(tag);S['group']=group;check(status.result==unreal.ARRequestResult.SUCCESS,'Input '+name,str(status))
 ex=prop(rt,'Execution');check(ex is not None,'Execution '+name);S.update(ex=ex,start=now(),phase='case',released=False,cancelled=False,dropped=False)
 row=dict(name=name,speed=speed,kind=prop(ex,'Kind'),radius=prop(ex,'Radius'),end=prop(ex,'EndTime'),hit=prop(ex,'HitAt'),until=prop(ex,'HitUntil'),gold=[],samples=[],damage=[]);S['cases'].append(row)
 if name in ['A','AA','A1S','AA1S']:check(abs(row['radius']-250)<.001,'250cm '+name,row['radius'])
 if name in ['AAA','1S']:
  check(abs(row['end']-1.2)<.001 and abs(row['hit']-.7)<.001 and abs(row['until']-.9)<.001,'Timing '+name,row)
  check(abs(prop(ex,'TimeScale')-speed/100)<.001,'Speed snapshot '+name,dict(scale=prop(ex,'TimeScale'),stat=p.get_stats_component().get_final_stat(unreal.ARStatType.ATTACK_SPEED),start=prop(ex,'StartTime'),now=now()))
 if name=='AAA1S':check(abs(row['hit']-.5)<.001 and abs(row['radius']-125)<.001,'AAA1S plant .5/125')
def finish(error=None):
 try:check(all((P/k).exists()and sha(P/k)==v for k,v in before.items()),'No saved game/common/map changes')
 except Exception:error=(error or'')+traceback.format_exc()
 (OUT/'gameplay.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],cases=S['cases'],scope='Native skill input in disposable PIE; 2S release/cancel callback invoked on actual action; no OS keys or user map/Shipping'),ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>220:raise RuntimeError('Fixture timeout '+S['phase'])
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='startup':
   S.update(p=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARPlayerCharacter)[0],e=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARBaseEnemy)[0])
   for actor in [S['p'],S['e']]:actor.set_actor_tick_enabled(False);actor.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
   for actor,kind,value in [(S['p'],unreal.ARStatType.ATTACK_POWER,20),(S['p'],unreal.ARStatType.SPELL_POWER,30),(S['p'],unreal.ARStatType.RANGE,100),(S['e'],unreal.ARStatType.MAX_HEALTH,100000)]:stat(actor,kind,value)
   unreal.ARResourceBlueprintLibrary.restore_health(S['e'],100000,unreal.ARSourceInfo());acquire();next_case();return
  if S['phase']!='case':return
  row=S['cases'][-1];name=row['name'];t=now()-S['start'];ex=S['ex'];rt=S['rt'];cd=cooldown();row['samples'].append(dict(t=t,cooldown=cd,pending=prop(rt,'TorchCooldownPending'),finished=prop(ex,'Finished')))
  for x in unreal.GameplayStatics.get_all_actors_of_class(w,a.cls('Visual')):
   if prop(x,'EffectOnly')and 17<=prop(x,'EffectKind')<=20:
    c=prop(x,'Trail');row['gold'].append(dict(t=t,kind=prop(x,'EffectKind'),visible=c.is_visible(),frame=c.get_playback_position_in_frames(),clip=c.get_flipbook().get_name(),scale=prop(x,'EffectPlaybackScale'),spatialScale=c.get_world_scale().x,origin=str(x.get_actor_location())))
  fx=S['fx'];start=S['damageIndex'];row['damage']=[dict(source=str(s),t=tm-S['start'],attribute=attr,damage=d)for s,tm,attr,d in zip(list(prop(fx,'HitAuditSources'))[start:],list(prop(fx,'HitAuditTimes'))[start:],list(prop(fx,'HitAuditAttributes'))[start:],list(prop(fx,'HitAuditDamages'))[start:])]
  if name=='AAA1S':
   v=prop(rt,'Visual');row.setdefault('html',[]).append(dict(t=t,charge=prop(v,'HTMLCharge').is_visible(),wind=prop(v,'HTMLWind').is_visible(),cracks=prop(v,'HTMLCracks').is_visible()))
   if t<6.7:return
   primary=[d for d in row['damage']if d['source']=='Excalibur.Main'and d['attribute']==0];burst=[d for d in row['damage']if d['source']=='Excalibur.Main'and d['attribute']==2];burn=[d for d in row['damage']if d['source']=='Excalibur.Burn']
   check(len(primary)==1 and .49<primary[0]['t']<.62 and primary[0]['damage']>0,'Plant actual physical .5 (existing prior-hit buffs allowed)',primary)
   check(len(burst)==1 and 1.49<burst[0]['t']<1.62 and burst[0]['damage']>0,'Burst actual1.5 magic',burst)
   check(burn and burn[0]['t']>1.7 and all(d['attribute']==1 and d['damage']>0 for d in burn),'Burn only after burst; unchanged attribute',burn[:2]);check(not any(d['source']=='Excalibur.Ground'for d in row['damage']),'No direct field damage')
   check(any(.5<h['t']<.65 and h['charge']and h['wind']and h['cracks']for h in row['html']),'New preheat layers start .5');next_case();return
  if name.startswith('2S'):
   row.setdefault('fullRadii',[]).extend(prop(x,'Radius')for x in unreal.GameplayStatics.get_all_actors_of_class(w,a.cls('Attack'))if prop(x,'Kind')==22)
   if .3<t<.7:check(cd>19.9 if name!='2Scancel'else cd>14.9,'Charge does not count cooldown down '+name,cd)
   if t>=.8 and name=='2Snormal'and not S['released']:S['p'].get_loadout_component().release_skill_input(S['group']);S['released']=True;row['release']=t
   if t>=.8 and name=='2Scancel'and not S['cancelled']:S['p'].get_loadout_component().cancel_skill_input(S['group']);S['cancelled']=True;row['cancel']=t
   if t>=3.10 and name=='2Sdrop'and not S['dropped']:
    pending=S['p'].get_loadout_component().begin_loadout_acquisition(unreal.load_asset('/Game/Game/Tests/Weapons/Excalibur/DA_ReplacementFixture'));other,status=S['p'].get_loadout_component().commit_loadout_acquisition(pending.token);check(other is not None and not rt.is_registered(),'Drop after full commit');S['dropped']=True
   if t<(4 if name in ['2Sfull','2Sdrop']else 1.6):return
   if name=='2Scancel':check(14.0<cd<14.5,'Cancellation starts20s/CDR25 cooldown',cd)
   elif name=='2Snormal':check(19.0<cd<19.5,'Normal release starts cooldown',cd)
   else:
    check(19.0<cd<19.5,'Full actual3.24 starts cooldown incl drop',cd)
    check(row['fullRadii']and all(abs(r-400)<.001 for r in row['fullRadii']),'Full2S actual400cm')
   if name=='2Sdrop':acquire()
   next_case();return
  if t<1.8:return
  primary=[d for d in row['damage']if d['source']=='Excalibur.Main'and d['attribute']==0]
  if name in ['AAA','1S']:
   wanted=26 if name=='AAA' else 40;check(primary and abs(primary[0]['damage']-wanted)<.01,'Actual AP coefficient '+name,primary)
   check(abs(primary[0]['t']-.7/(row['speed']/100))<.10,'Actual hit time '+name,primary[0]['t'])
  if name in ['1S','A1S','AA1S']:
   check(row['gold']and any(d['visible']and d['frame']>0 for d in row['gold']),'Independent animated gold '+name)
   check(all(abs(d['spatialScale']-row['radius']/80)<.001 for d in row['gold']),'Gold matches wind scale '+name)
  next_case()
 except Exception:finish(traceback.format_exc())
try:
 for role in ['Runtime','Attack','Visual','GroundField','OwnerEffects']:a.compile_bp(a.bp(role));check(True,'Reload compile '+role)
 for n in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),n,True)
 a.compile_bp(a.bp('Runtime'))
 fx=a.bp('OwnerEffects')
 for n,k in [('HitAuditSources','array:name'),('HitAuditTimes','array:real'),('HitAuditAttributes','array:int'),('HitAuditDamages','array:real')]:a.variable(fx,n,k)
 a.declare(fx,'HitPresentationAuditDamage',{'Subject':'Actor','Result':'ARCombatDamageResult'});a.declare(fx,'HitPresentationAuditBind');a.compile_bp(fx)
 g=a.Graph(fx,'HitPresentationAuditDamage');r=g.split('ARCombatDamageResult',g.input('Result'));ctx=g.split('ARDamageHitContext',r('HitContext'));src=g.split('ARSourceInfo',ctx('SourceSnapshot'));g.branch(g.same(ctx('Attacker'),g.owner()));g.branch(g.math('EqualEqual_ByteByte',A=r('Outcome'),B=2))
 for n,v in [('HitAuditSources',src('SourceId')),('HitAuditTimes',g.now()),('HitAuditAttributes',g.math('Conv_ByteToInt',InByte=ctx('Attribute'))),('HitAuditDamages',r('FinalDamage'))]:g.array_add(g.get(n),v)
 g=a.Graph(fx,'HitPresentationAuditBind');a.subscribe(g,'OnDamageReceived','HitPresentationAuditDamage');a.compile_bp(fx)
 unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);actors.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(80,0,100));callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
