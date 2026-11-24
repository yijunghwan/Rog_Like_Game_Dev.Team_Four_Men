"""PIE: rendered hit component axes, random bounds, real hits, disabled walking audio."""
from pathlib import Path
import unreal as u
import time,math,json,traceback
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/HitAnglesFootsteps_20261116';OUT.mkdir(exist_ok=True)
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'boot','wall':time.monotonic(),'checks':[],'angles':[]};callback=None
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','HitAngle.Regression')
RULES={1:90,2:90,3:0,11:0,12:90,13:90}
def check(ok,n,d=None):
 S['checks'].append(dict(name=n,passed=bool(ok),detail=d))
 if not ok:raise RuntimeError(n+' '+str(d))
def valid(a):return a is not None and u.SystemLibrary.is_valid(a)
def prop(a,n):return a.get_editor_property(n)
def phase(n,**kw):S.update(phase=n,real=time.monotonic(),**kw)
def age():return time.monotonic()-S['real']
def effects():return u.GameplayStatics.get_all_actors_of_class(S['world'],u.ARCombatSpriteEffect)
def clear():
 for a in effects():a.destroy_actor()
def books():return [(a,c) for a in effects() for c in a.get_components_by_class(u.PaperFlipbookComponent) if c.get_flipbook()]
def heading(c):
 f=c.get_forward_vector();return math.degrees(math.atan2(f.y,f.x))
def delta(a,b):return (a-b+180)%360-180
def emit(kind,angle,outcome=None,damage=1):
 rad=math.radians(angle);u.WeaponReworkEditorTestLibrary.emit_directed_presentation_test_hit(S['player'],kind,outcome or u.ARDamageOutcome.APPLIED,damage,u.Vector(math.cos(rad),math.sin(rad),0))
def rates():return [u.ARTimeBlueprintLibrary.get_time_group_rate(S['player'],g) for g in [u.ARTimeGroup.WORLD,u.ARTimeGroup.PLAYER]]
def foot():return max(u.WeaponReworkEditorTestLibrary.audio_cue_state(S['player'],n) for n in ['P01-1','P01-2'])
def finish(error=None):
 if 'profile'in S:
  S['profile'].set_editor_property('footstep_sounds',False);S['profile'].set_editor_property('cut_angle_random_range',30)
 if 'player'in S:
  for g in [u.ARTimeGroup.WORLD,u.ARTimeGroup.PLAYER]:u.ARTimeBlueprintLibrary.set_time_group_rate(S['player'],g,1)
 (OUT/'play-result.json').write_text(json.dumps(dict(success=not error,error=error,checks=S['checks'],angles=S['angles']),ensure_ascii=False,indent=2,default=str),encoding='utf-8');S['phase']='done';u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>120:raise RuntimeError('Timeout '+S['phase'])
  if S['phase']=='boot':
   u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S['phase']='startup';return
  w=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not w:return
  if S['phase']=='startup':
   p=u.GameplayStatics.get_player_pawn(w,0)
   if not p:return
   S.update(player=p,world=w,profile=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation'))
   check(not prop(S['profile'],'footstep_sounds'),'Saved profile defaults to footsteps disabled');check(abs(prop(S['profile'],'cut_angle_random_range')-30)<.001,'Configured jitter +/-30 degrees')
   l=p.get_loadout_component();pending=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=l.commit_loadout_acquisition(pending.token);check(valid(rt),'Actual weapon equipped');S['runtime']=rt
   for st in [u.ARStatType.ATTACK_POWER,u.ARStatType.SPELL_POWER]:
    spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',st);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);spec.set_editor_property('Value',50);u.ARStatsBlueprintLibrary.apply_stat_modifier(p,spec)
   ds=u.GameplayStatics.get_all_actors_of_class(w,u.ARCombatTestDummy);S['dummy']=min(ds,key=lambda a:a.get_actor_scale3d().x)
   for a in ds:a.set_actor_location(u.Vector(10000,10000,100),False,False)
   S['dummy'].get_component_by_class(u.CapsuleComponent).set_capsule_radius(100,True);phase('settle');return
  if S['phase']=='settle':
   if age()>.6:phase('matrix',kind_index=0)
   return
  if S['phase']=='matrix':
   kinds=list(RULES);kind=kinds[S['kind_index']];all_errors=[]
   for aim in range(0,360,45):
    for _ in range(12):
     clear();emit(kind,aim);b=books();check(bool(b),'Rendered hit exists')
     angle=heading(b[0][1]);err=delta(angle,aim+RULES[kind]);all_errors.append(err);S['angles'].append(dict(kind=kind,aim=aim,angle=angle,error=err))
   check(all(abs(e)<=30.001 for e in all_errors),'Eight directions stay within requested axis +/-30: '+str(kind),[min(all_errors),max(all_errors)]);check(min(all_errors)<-5 and max(all_errors)>5,'Angles vary on both sides: '+str(kind));clear()
   S['kind_index']+=1
   if S['kind_index']>=len(kinds):phase('edge')
   return
  if S['phase']=='edge':
   for kind in [14]:
    clear();emit(kind,35);b=books();check(bool(b),'Non-cut effect exists '+str(kind));check(abs(delta(heading(b[0][1]),35))<.001,'Plant/burst orientation unchanged '+str(kind))
   clear();emit(1,0,u.ARDamageOutcome.EVADED);emit(1,0,damage=0);check(not books(),'Evaded and zero-damage emit no hit')
   S['profile'].set_editor_property('cut_angle_random_range',0);emit(3,45);check(abs(delta(heading(books()[0][1]),45))<.001,'Zero jitter remains editable');S['profile'].set_editor_property('cut_angle_random_range',30);clear();phase('walk',start_position=S['player'].get_actor_location(),heard=False);return
  if S['phase']=='walk':
   S['player'].add_movement_input(u.Vector(1,0,0),1,False);S['heard']=S['heard'] or foot()>0
   if age()<.9:return
   moved=S['player'].get_actor_location()-S['start_position'];check(moved.x*moved.x+moved.y*moved.y>10000,'Player actually walked beyond footstep spacing');check(not S['heard'],'No footsteps generated while disabled');S['profile'].set_editor_property('footstep_sounds',True);phase('reenable',heard=False);return
  if S['phase']=='reenable':
   S['player'].add_movement_input(u.Vector(1,0,0),1,False);S['heard']=S['heard'] or foot()>0
   if age()<.8:return
   check(S['heard'],'Designer toggle can reenable footsteps');S['profile'].set_editor_property('footstep_sounds',False);clear();phase('real_start',case=0);return
  if S['phase']=='real_start':
   p=S['player'];p.set_aim_world_location(p.get_actor_location()+u.Vector(0,1000,0));rt=S['runtime'];skill='BasicAttack' if S['case']==0 else 'KnightSwordsmanship';rt.set_item_skill_cooldown(skill,0)
   if S['case']:u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,0)
   for c in [p.get_mana_component(),p.get_stamina_component()]:c.restore(10000,SRC)
   t=u.GameplayTag();t.import_text('(TagName="Input.Skill.'+('MouseLeft' if S['case']==0 else 'MouseRight')+'")');status,group=p.get_loadout_component().handle_skill_input(t);check(status.result==u.ARRequestResult.SUCCESS,'Actual input '+skill,str(status));phase('real_hit',captured=False);return
  if S['phase']=='real_hit':
   ex=prop(S['runtime'],'Execution')
   if valid(ex):
    aim=prop(ex,'Aim');S['dummy'].set_actor_location(S['player'].get_actor_location()+aim*140,False,False)
    expected='FB_Hit_silver' if S['case']==0 else 'FB_Hit_gold';b=[(a,c) for a,c in books() if c.get_flipbook().get_name()==expected]
    if b and not S['captured']:
     err=delta(heading(b[0][1]),math.degrees(math.atan2(aim.y,aim.x))+(90 if S['case']==0 else 0));check(abs(err)<=30.001,'Actual successful hit follows slash/thrust rule '+str(S['case']),err);S['captured']=True;S['shot_at']=time.monotonic()
    if S['captured'] and not S.get('shot_done',False) and time.monotonic()-S['shot_at']>.04:
     path=str(OUT/('actual_slash.png' if S['case']==0 else 'actual_thrust.png'));u.SystemLibrary.execute_console_command(w,'HighResShot 1280x720 filename="'+path+'"',u.GameplayStatics.get_player_controller(w,0));S['shot_done']=True
    if not prop(ex,'Finished'):return
   check(S['captured'],'Real hit event produced a visible cut '+str(S['case']))
   if S['case']==0:clear();phase('real_start',case=1,shot_done=False)
   else:clear();phase('before_slow')
   return
  if S['phase']=='before_slow':
   if age()<.5:return
   check(all(abs(v-1)<.001 for v in rates()),'Normal baseline before slow motion');emit(22,0);check(all(abs(v-.03)<.001 for v in rates()),'Existing full-2S slow motion retained');phase('slow_restore');return
  if S['phase']=='slow_restore':
   if age()<.2:return
   if not all(abs(v-1)<.001 for v in rates()) and age()<1:return
   check(all(abs(v-1)<.001 for v in rates()),'Full-2S slow motion still restores',rates());finish()
 except Exception:finish(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
