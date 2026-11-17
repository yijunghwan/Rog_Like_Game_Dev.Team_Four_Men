"""Real LMB/RMB commands, charge/royal presentation, cancel and loop cleanup."""
from pathlib import Path
import json,time,traceback
import unreal as u
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/WeaponRework063_20261115';SHOTS=OUT/'Screens';SHOTS.mkdir(exist_ok=True)
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'wait_marker','wall':time.monotonic(),'checks':[],'case':0};callback=None
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','Presentation.IntegrationTest')
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def now():return u.ARTimeBlueprintLibrary.get_time_group_seconds(S['player'],u.ARTimeGroup.PLAYER)
def phase(n,**kw):S.update(phase=n,start=now(),**kw)
def check(ok,n,detail=None):
 S['checks'].append(dict(name=n,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(n+' '+str(detail))
def tag(n):t=u.GameplayTag();t.import_text('(TagName="Input.Skill.'+n+'")');return t
def press(n,ok=True):
 status,group=S['player'].get_loadout_component().handle_skill_input(tag(n))
 if ok:check(status.result==u.ARRequestResult.SUCCESS,'Real input '+n,str(status))
 return group
def resources(m=80,s=80):
 for c,v in [(S['player'].get_mana_component(),m),(S['player'].get_stamina_component(),s)]:
  c.restore(10000,SRC)
  if c.get_current()>v:c.try_consume(c.get_current()-v,SRC)
def shot(n):u.SystemLibrary.execute_console_command(S['world'],'HighResShot 1280x720 filename="'+str(SHOTS/(n+'.png'))+'"',u.GameplayStatics.get_player_controller(S['world'],0))
def effect_names():
 return [c.get_flipbook().get_name() for a in u.GameplayStatics.get_all_actors_of_class(S['world'],u.ARCombatSpriteEffect) for c in a.get_components_by_class(u.PaperFlipbookComponent) if c.get_flipbook()]
def finish(error=None):
 (OUT/'integration-result.json').write_text(json.dumps(dict(success=not error,error=error,checks=S['checks'],charge_trace=S.get('charge_trace')),ensure_ascii=False,indent=2,default=str),encoding='utf-8');S['phase']='done';u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def ex_done():
 ex=prop(S['runtime'],'Execution');return not valid(ex) or prop(ex,'Finished')
def tick(dt):
 try:
  if S['phase']=='done':return
  if S['phase']=='wait_marker':
   if not (OUT/'RUN_EXTENDED').exists():return
   (OUT/'RUN_EXTENDED').unlink();u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S.update(phase='startup',wall=time.monotonic());return
  if time.monotonic()-S['wall']>240:raise RuntimeError('Integration timeout '+S['phase'])
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   player=u.GameplayStatics.get_player_pawn(world,0)
   if not player:return
   S.update(player=player,world=world);l=player.get_loadout_component();preview=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=l.commit_loadout_acquisition(preview.token);check(valid(rt),'Equip Excalibur',str(status));S['runtime']=rt
   for st in [u.ARStatType.MANA_RECOVERY_PER_SECOND,u.ARStatType.STAMINA_RECOVERY_PER_SECOND]:
    spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',st);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);spec.set_editor_property('Value',-player.get_stats_component().get_base_stat(st));u.ARStatsBlueprintLibrary.apply_stat_modifier(player,spec)
   dummies=u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy);S['dummy']=min(dummies,key=lambda a:a.get_actor_scale3d().x)
   for other in dummies:
    if other!=S['dummy']:other.destroy_actor()
   S['dummy'].set_actor_location(u.Vector(240,0,100),False,False);player.set_aim_world_location(player.get_actor_location()+u.Vector(1000,0,0));phase('settle');return
  if S['phase']=='settle':
   if now()-S['start']>.7:phase('combo_start')
   return
  if S['phase']=='combo_start':
   if S['case']>=4:phase('magic_start');return
   rt=S['runtime'];rt.call_method('ClearCombo');resources();S['remaining']=S['case'];phase('basic_next');return
  if S['phase']=='basic_next':
   if S['remaining']:
    S['runtime'].set_item_skill_cooldown('BasicAttack',0);press('MouseLeft');S['remaining']-=1;phase('basic_wait');return
   S['runtime'].set_item_skill_cooldown('KnightSwordsmanship',0);resources();before=S['player'].get_mana_component().get_current();press('MouseRight');ex=prop(S['runtime'],'Execution');check(prop(ex,'Kind')==[11,13,12,14][S['case']],'Actual LMB chain selects swapped form '+str(S['case']),prop(ex,'Kind'));check(abs(before-S['player'].get_mana_component().get_current()-(30 if S['case']==3 else 20))<.001,'Actual command pays correct mana');phase('skill_wait');return
  if S['phase']=='basic_wait':
   if ex_done():phase('basic_next')
   return
  if S['phase']=='skill_wait':
   if ex_done():S['case']+=1;phase('combo_start')
   return
  if S['phase']=='magic_start':
   # An orbiting sword launches from its own offset. Use a broad test target so
   # a legitimate miss cannot be confused with a failed recovery event.
   S['dummy'].get_component_by_class(u.CapsuleComponent).set_capsule_radius(120,True);S['dummy'].set_actor_location(S['player'].get_actor_location()+u.Vector(450,0,0),False,False);resources(20,30);phase('magic_orbit');return
  if S['phase']=='magic_orbit':
   if now()-S['start']<.45:return
   check(abs(S['player'].get_mana_component().get_current()-20)<.01 and abs(S['player'].get_stamina_component().get_current()-30)<.01,'Orbit does not restore resources');S['runtime'].set_item_skill_cooldown('SwordThrow',0);press('Q');phase('magic_flight',flight_targeted=False);return
  if S['phase']=='magic_flight':
   if not S['flight_targeted']:
    # Aim comes from the real cursor/launch slot; put the disposable broad target
    # on that actual projectile rather than assuming a fixed world-X ray.
    cls=u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_MagicSword.BP_Excalibur_MagicSword_C')
    flying=[a for a in u.GameplayStatics.get_all_actors_of_class(world,cls) if prop(a,'Flying')]
    if flying:S['dummy'].set_actor_location(flying[0].get_actor_location(),False,False);S['flight_targeted']=True
   if now()-S['start']<.9:return
   values=[S['player'].get_mana_component().get_current(),S['player'].get_stamina_component().get_current()];check(abs(values[0]-30)<.01 and abs(values[1]-45)<.01,'Flying sword first actual hit restores exactly MP10/ST15',values);shot('magic_flight');phase('cancel_start');return
  if S['phase']=='cancel_start':
   rt=S['runtime'];rt.set_item_skill_cooldown('KnightSwordsmanship',0);u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,0);resources();press('MouseRight');S['cancelled']=prop(rt,'Execution');S['player'].get_action_component().cancel_all_actions(u.ARActionCancelReason.STUN);phase('cancel_wait');return
  if S['phase']=='cancel_wait':
   if now()-S['start']<.25:return
   check(not valid(S['cancelled']) or prop(S['cancelled'],'Finished'),'Stun cancels execution and pending wind');phase('torch_start',torch_case=0);return
  if S['phase']=='torch_start':
   resources();rt=S['runtime'];rt.set_item_skill_cooldown('TorchLight',0);S['group']=press('Shift');phase('torch_charge');return
  if S['phase']=='torch_charge':
   full=S['torch_case']==1
   if full and now()-S['start']>2.8:S.setdefault('charge_trace',[]).append(dict(age=now()-S['start'],effects=effect_names(),execution=str(prop(S['runtime'],'Execution'))))
   if now()-S['start']<(3.1 if full else 1.1):return
   S['player'].get_loadout_component().release_skill_input(S['group']);phase('torch_release',captured=False);return
  if S['phase']=='torch_release':
   if now()-S['start']<.12:return
   if not S['captured']:
    expected='FB_Phase_TorchFull' if S['torch_case'] else 'FB_Phase_TorchBurst';check(expected in effect_names(),'Actual 2S phase effect '+expected,effect_names());shot('torch_full' if S['torch_case'] else 'torch_normal');S['captured']=True
   if not ex_done():return
   check(True,'2S release completed '+str(S['torch_case']))
   if S['torch_case']==0:phase('torch_start',torch_case=1)
   else:phase('royal_start')
   return
  if S['phase']=='royal_start':
   S['player'].set_aim_world_location(S['player'].get_actor_location()+u.Vector(150,0,0));S['dummy'].set_actor_location(S['player'].get_actor_location()+u.Vector(150,0,0),False,False);S['runtime'].call_method('GrantInheritanceUses',(1,));S['runtime'].set_item_skill_cooldown('Liberation',0);press('X');phase('royal_cast',captured=False);return
  if S['phase']=='royal_cast':
   if not S['captured'] and now()-S['start']>.8:shot('inheritance_cast');S['captured']=True
   if not ex_done():return
   check(True,'Inheritance cast completes');phase('royal_recast');return
  if S['phase']=='royal_recast':
   S['runtime'].set_item_skill_cooldown('Liberation',0);press('X');phase('royal_wait',captured=False,king_at=None);return
  if S['phase']=='royal_wait':
   ex=prop(S['runtime'],'Execution')
   if valid(ex) and prop(ex,'KingsFired') and S['king_at'] is None:S['king_at']=now()
   if not S['captured'] and S['king_at'] is not None and now()-S['king_at']>.10:
    check('FB_Phase_King' in effect_names(),'King actual ground phase is emitted',effect_names());shot('round_king');S['captured']=True
   if not ex_done():return
   check(True,'Round table finishes');phase('audio_start');return
  if S['phase']=='audio_start':
   feedback=S['player'].get_component_by_class(u.ARPlayerFeedbackComponent);feedback.play_cue('W14');phase('audio_playing',audio=feedback);return
  if S['phase']=='audio_playing':
   if now()-S['start']<.1:return
   check(any(a.is_playing() for a in S['player'].get_components_by_class(u.AudioComponent)),'Retained loop actually plays');S['audio'].stop_all_cues();phase('audio_stopped');return
  if S['phase']=='audio_stopped':
   if now()-S['start']<.3:return
   check(not any(a.is_playing() and a.get_editor_property('sound')==u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation').get_editor_property('sounds')['W14'].get_editor_property('sound') for a in S['player'].get_components_by_class(u.AudioComponent)),'Loop fades and stops');finish()
 except Exception:finish(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
