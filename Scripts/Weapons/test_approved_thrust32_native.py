"""Reloaded BP + disposable PIE. Never saves the player, maps or instrumentation."""
import hashlib,json,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_Thrust32_20261025'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest();before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
S=dict(phase='startup',wall=time.monotonic(),checks=[],cases=[],i=-1);callback=None
CASES=[dict(name=name,speed=speed,mode=mode,combo=combo)for speed in [100,200,300]for name,mode,combo in [('A','MouseLeft',0),('AA','MouseLeft',1),('AAA','MouseLeft',2),('1S','MouseRight',0),('A1S','MouseRight',1),('AA1S','MouseRight',2)]]+[dict(name='Overlap',speed=1000,mode='MouseLeft',combo=0),dict(name='Cancel',speed=300,mode='MouseRight',combo=0),dict(name='Drop',speed=300,mode='MouseRight',combo=0),dict(name='Death',speed=300,mode='MouseRight',combo=0)]
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def valid(o):return bool(o and unreal.SystemLibrary.is_valid(o))
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def check(ok,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def set_speed(value):
 p=S['p']
 for _ in range(8):
  delta=value-p.get_stats_component().get_final_stat(unreal.ARStatType.ATTACK_SPEED)
  if abs(delta)<.0001:return
  spec=unreal.ARStatModifierSpec();spec.set_editor_property('stat_type',unreal.ARStatType.ATTACK_SPEED);spec.set_editor_property('value',delta);spec.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
def acquire():
 pending=S['p'].get_loadout_component().begin_loadout_acquisition(unreal.load_asset(a.ROOT+'/DA/DA_Excalibur'));rt,status=S['p'].get_loadout_component().commit_loadout_acquisition(pending.token);check(rt is not None,'Acquire',str(status));S['rt']=rt
def input_mode(mode):
 tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+mode+'")');status,_=S['p'].get_loadout_component().handle_skill_input(tag);return status.result==unreal.ARRequestResult.SUCCESS
def winds(world):return [o for o in unreal.GameplayStatics.get_all_actors_of_class(world,a.cls('Visual'))if valid(o)and prop(o,'DetachedWind')]
def next_case():
 S['i']+=1
 if S['i']>=len(CASES):finish();return
 c=CASES[S['i']];p=S['p'];p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
 if not S['rt'].is_registered():acquire()
 for o in winds(S['w']):o.destroy_actor()
 rt=S['rt'];rt.call_method('ClearCombo');rt.set_editor_property('Combo',c['combo']);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',3);rt.set_item_skill_cooldown('KnightSwordsmanship',0);set_speed(c['speed']);unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo());p.set_aim_world_location(p.get_actor_location()+unreal.Vector(1000,0,0))
 check(input_mode(c['mode']),'Native input '+c['name']+' '+str(c['speed']));ex=prop(rt,'Execution');check(valid(ex),'Execution created');
 if c['name']in ['AAA','1S']:check(abs(prop(ex,'Radius')-200)<.001 and abs(prop(ex,'Width')-75)<.001,'Approved range '+c['name'],dict(radius=prop(ex,'Radius'),width=prop(ex,'Width'),rangeStat=p.get_stats_component().get_final_stat(unreal.ARStatType.RANGE)))
 S.update(start=now(),action_end=prop(ex,'EndTime')/prop(ex,'TimeScale'),phase='case',triggered=False,seen=set(),audited=set(),last_input=now(),max_winds=0);S['cases'].append(dict(**c,rows=[],actors={},end=S['action_end']))
def frame_audit(o):
 n=o.get_name()
 if n in S['audited']:return
 S['audited'].add(n);saved=prop(o,'WindStart');clock=now();rate=prop(o,'WindRate');unit=prop(o,'WindUnit');peak=prop(o,'WindPeak');frames=prop(o,'WindFrames');peakAt=peak*unit/rate;first_a1s=bool(prop(o,'WindFirstA1S'));hold=.08 if first_a1s else .1;fade=.03 if first_a1s else max(.04,unit/rate)
 for age,expected,stage in [(max(0,peakAt*.5),None,0),(peakAt+.001,peak,1),(peakAt+hold-.001,peak,1),(peakAt+hold+.001,peak+1,2)]:
  o.call_method('Write_WindStart',args=(clock-age,));o.call_method('TickApprovedThrust'if prop(o,'ApprovedThrust')else'TickDetachedWind');check(prop(o,'WindStage')==stage and(expected is None or prop(o,'WindFrame')==expected),'Native phase '+n+' '+str(age),dict(stage=prop(o,'WindStage'),frame=prop(o,'WindFrame'),age=prop(o,'WindAge'),start=prop(o,'WindStart'),now=clock,duration=prop(o,'WindDuration'),player=str(prop(o,'Player')),runtime=str(prop(o,'Runtime')),sourceVisual=str(prop(o,'WindSourceVisual')),valid=valid(o),rate=rate,unit=unit,peak=peak,frames=frames))
 check(abs(prop(o,'WindDuration')-(peakAt+hold+(frames-peak-1)*fade))<.0001,'Native independent lifetime '+n)
 o.call_method('Write_WindStart',args=(saved,));o.call_method('TickDetachedWind')
def finish(error=None):
 try:check(all((P/k).exists()and sha(P/k)==v for k,v in before.items()),'No saved asset/source/config changes during test')
 except Exception:error=(error or'')+traceback.format_exc()
 (OUT/'native.json').write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],cases=S['cases']),ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if time.monotonic()-S['wall']>240:raise RuntimeError('Timeout '+S['phase'])
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter)[0];enemy=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy)[0];enemy.set_actor_tick_enabled(False);S.update(p=p,w=world,enemy=enemy);p.set_actor_tick_enabled(False);p.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE);acquire()
   spec=unreal.ARStatModifierSpec();spec.set_editor_property('stat_type',unreal.ARStatType.RANGE);spec.set_editor_property('value',100-p.get_stats_component().get_final_stat(unreal.ARStatType.RANGE));spec.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
   next_case();return
  if S['phase']!='case':return
  c=CASES[S['i']];row=S['cases'][-1];t=now()-S['start'];active=winds(world);S['max_winds']=max(S['max_winds'],len(active));row['rows'].append(dict(t=t,count=len(active)))
  for o in active:
   frame_audit(o);n=o.get_name();S['seen'].add(n);sprite=prop(o,'WindSpriteMode');trail=prop(o,'ApprovedCoreFront'if prop(o,'ApprovedThrust')else'ThrustWind'if sprite else'Trail');clip=trail.get_sprite()if sprite else trail.get_flipbook();row['actors'].setdefault(n,[]).append(dict(t=t,age=prop(o,'WindAge'),stage=prop(o,'WindStage'),frame=prop(o,'WindFrame'),frames=prop(o,'WindFrames'),rate=prop(o,'WindRate'),material=trail.get_material(0).get_path_name(),clip=clip.get_path_name()if clip else None))
  if c['name']=='Overlap'and t<1 and now()-S['last_input']>.025:input_mode('MouseLeft');S['last_input']=now()
  if c['name']in ['Cancel','Drop','Death']and active and not S['triggered']:
   S['triggered']=True;S['trigger_time']=t
   if c['name']=='Cancel':S['p'].get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
   elif c['name']=='Drop':pending=S['p'].get_loadout_component().begin_loadout_acquisition(unreal.load_asset('/Game/Game/Tests/Weapons/Excalibur/DA_ReplacementFixture'));S['p'].get_loadout_component().commit_loadout_acquisition(pending.token)
   else:
    r=unreal.ARCombatDamageRequest();r.set_editor_property('attacker',S['enemy']);r.set_editor_property('target',S['p']);r.set_editor_property('attribute',unreal.ARDamageAttribute.VOID);r.set_editor_property('base_damage',100000);r.set_editor_property('bIgnoreShield',True);r.set_editor_property('bGuaranteedHit',True);r.set_editor_property('bCanCrit',False);result=unreal.ARCombatBlueprintLibrary.apply_combat_damage(S['p'],r);check(S['p'].get_health_component().is_dead(),'Native lethal damage',str(result))
  limit=2 if c['name']=='Overlap'else S['action_end']+.7
  if c['name']in ['Cancel','Drop','Death']and S['triggered']:limit=S['trigger_time']+.2
  if t<limit:return
  check(bool(S['seen']),'Actual wind emitted '+c['name']+' '+str(c['speed']));check(not active,'No stranded wind '+c['name'],len(active));check(all('/M_Excalibur_PixelExposureStable.'in sample['material']for values in row['actors'].values()for sample in values),'Stable material '+c['name'])
  if c['name']=='Overlap':check(S['max_winds']>=2,'Overlapping independently alive winds at AS1000',S['max_winds'])
  if c['name']in ['Cancel','Drop','Death']:check(S['triggered'],'Cleanup trigger '+c['name'])
  row['max_winds']=S['max_winds'];next_case()
 except Exception:finish(traceback.format_exc())
try:
 check((OUT/'patch.json').exists(),'Saved patch receipt required')
 for role in ['Visual','Attack','Runtime']:a.compile_bp(a.bp(role));check(True,'Reload compile '+role)
 # Editor property writes rerun construction and clear runtime object refs.
 # A transient ordinary BP setter tests timing without editor reconstruction.
 a.external_setters(a.bp('Visual'),['WindStart'])
 for n in ['Combo','ComboDeadline','Charges']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),n,True)
 a.compile_bp(a.bp('Runtime'));unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);actors.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(0,0,100));actors.spawn_actor_from_class(unreal.ARBaseEnemy,unreal.Vector(10000,0,100));callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
