"""Actual 2S hit/miss plus presentation pulse lifetime and ownership in PIE."""
from pathlib import Path
import json,time,traceback
import unreal as u
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/TorchFullImpact_20261116';OUT.mkdir(exist_ok=True)
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'boot','wall':time.monotonic(),'checks':[],'samples':[]};callback=None
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','Impact.Regression')
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def prop(o,n):return o.get_editor_property(n)
def rates():return [u.ARTimeBlueprintLibrary.get_time_group_rate(S['player'],g) for g in [u.ARTimeGroup.WORLD,u.ARTimeGroup.PLAYER]]
def setrates(w,p):
 for g,v in [(u.ARTimeGroup.WORLD,w),(u.ARTimeGroup.PLAYER,p)]:u.ARTimeBlueprintLibrary.set_time_group_rate(S['player'],g,v)
def check(ok,n,d=None):
 S['checks'].append(dict(name=n,passed=bool(ok),detail=d))
 if not ok:raise RuntimeError(n+' '+str(d))
def phase(n,**kw):S.update(phase=n,real=time.monotonic(),clock=u.ARTimeBlueprintLibrary.get_time_group_seconds(S['player'],u.ARTimeGroup.PLAYER),**kw)
def age():return time.monotonic()-S['real']
def emit(owner,k=22,outcome=None,damage=1):u.WeaponReworkEditorTestLibrary.emit_presentation_test_hit(owner,k,outcome or u.ARDamageOutcome.APPLIED,damage)
def finish(error=None):
 (OUT/'play-result.json').write_text(json.dumps(dict(success=not error,error=error,checks=S['checks'],samples=S['samples']),ensure_ascii=False,indent=2,default=str),encoding='utf-8');S['phase']='done'
 if 'player'in S:setrates(1,1)
 u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>100:raise RuntimeError('Timeout '+S['phase'])
  if S['phase']=='boot':
   u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S['phase']='startup';return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=u.GameplayStatics.get_player_pawn(world,0)
   if not p:return
   S.update(player=p,world=world)
   # The saved final weapon still has SP0 by the user's balance decision.
   # Give this disposable PIE fixture positive SP; never save player/weapon DA.
   spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',u.ARStatType.SPELL_POWER);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);spec.set_editor_property('Value',50);u.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
   l=p.get_loadout_component();pending=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=l.commit_loadout_acquisition(pending.token);check(valid(rt),'Equip actual Excalibur runtime',str(status));S['runtime']=rt
   dummies=u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy);S['target']=min(dummies,key=lambda x:x.get_actor_scale3d().x);S['sources']=dummies
   for a in dummies:a.set_actor_location(u.Vector(10000,10000,100),False,False)
   S['target'].get_component_by_class(u.CapsuleComponent).set_capsule_radius(100,True)
   p.set_aim_world_location(p.get_actor_location()+u.Vector(1000,0,0));phase('settle');return
  if S['phase']=='settle':
   if age()>.6:phase('start',case=0)
   return
  if S['phase']=='start':
   for c in [S['player'].get_mana_component(),S['player'].get_stamina_component()]:c.restore(10000,SRC)
   S['runtime'].set_item_skill_cooldown('TorchLight',0);t=u.GameplayTag();t.import_text('(TagName="Input.Skill.Shift")');status,group=S['player'].get_loadout_component().handle_skill_input(t);check(status.result==u.ARRequestResult.SUCCESS,'Real Shift input '+str(S['case']),str(status));phase('charge',group=group,health=S['target'].get_health_component().get_current_health());return
  if S['phase']=='charge':
   ex=prop(S['runtime'],'Execution')
   if S['case']!=2:
    # Full charge commits automatically at 3s and destroys its charging parent.
    # Keep the target on the committed ray during the child's .24s windup.
    if valid(ex):S['aim']=prop(ex,'Aim')
    if 'aim'in S:S['target'].set_actor_location(S['player'].get_actor_location()+S['aim']*150,False,False)
   else:S['target'].set_actor_location(u.Vector(10000,10000,100),False,False)
   elapsed=u.ARTimeBlueprintLibrary.get_time_group_seconds(S['player'],u.ARTimeGroup.PLAYER)-S['clock']
   if elapsed<(1.1 if S['case']==0 else 3.1):return
   S['player'].get_loadout_component().release_skill_input(S['group']);phase('release',saw_slow=False,saw_audio=False);return
  if S['phase']=='release':
   r=rates();S['samples'].append(dict(case=S['case'],real=age(),rates=r))
   if min(r)<.9:
    check(S['case']==1,'Only full actual hit slows time',S['case']);check(all(0<v<=.031 for v in r),'Both clocks near-stop without zero',r);S['saw_slow']=True
    S['saw_audio']=S['saw_audio'] or u.WeaponReworkEditorTestLibrary.audio_cue_state(S['player'],'W09b')>0
   ex=prop(S['runtime'],'Execution')
   if valid(ex) and not prop(ex,'Finished'):return
   if age()<.65:return
   if S['case'] in [0,1]:check(S['target'].get_health_component().get_current_health()<S['health'],'Actual damage landed '+str(S['case']))
   check(S['saw_slow']==(S['case']==1),'Full hit only; normal and miss unaffected '+str(S['case']));check(all(abs(v-1)<.001 for v in rates()),'Rates restored after actual attack')
   if S['case']==1:check(S['saw_audio'],'Full burst sound continues during slow motion')
   if S['case']<2:phase('start',case=S['case']+1)
   else:phase('validation')
   return
  if S['phase']=='validation':
   a=S['sources'][0];emit(a,21);emit(a,22,u.ARDamageOutcome.EVADED);emit(a,22,damage=0);check(rates()==[1,1],'Normal/evaded/zero damage do not trigger');setrates(.4,.7);emit(a);check(all(abs(v-.03)<.001 for v in rates()),'Pulse from nondefault baseline');phase('restore',source=a);return
  if S['phase']=='restore':
   if age()<.16:return
   check(all(abs(a-b)<.001 for a,b in zip(rates(),[.4,.7])),'Restores previous rates instead of forced 1',rates());emit(S['source']);check(all(abs(a-b)<.001 for a,b in zip(rates(),[.4,.7])),'Same attack cannot retrigger after expiry');setrates(1,1);emit(S['sources'][1]);phase('repeat');return
  if S['phase']=='repeat':
   if age()<.055:return
   emit(S['sources'][2]);phase('repeat_end');return
  if S['phase']=='repeat_end':
   if age()<.06:return
   check(all(abs(v-1)<.001 for v in rates()),'Additional target does not extend active pulse');emit(S['player']);setrates(.2,.6);phase('external');return
  if S['phase']=='external':
   if age()<.16:return
   check(all(abs(a-b)<.001 for a,b in zip(rates(),[.2,.6])),'Later external time effect is preserved',rates());finish()
 except Exception:finish(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
