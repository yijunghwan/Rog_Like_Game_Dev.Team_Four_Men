"""Actual PIE regression for the four user-reported presentation faults.
Wait for RUN_FEEDBACK while the saved BP patch is applied. No assets saved here.
"""
from pathlib import Path
import unreal as u
import json,time,math,traceback
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/PresentationFeedback_20261116';OUT.mkdir(exist_ok=True)
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'wait','wall':time.monotonic(),'checks':[],'index':0};callback=None
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','Presentation.FeedbackTest')
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def now():return u.ARTimeBlueprintLibrary.get_time_group_seconds(S['player'],u.ARTimeGroup.PLAYER)
def phase(n,**kw):S.update(phase=n,start=now(),real=time.monotonic(),**kw)
def check(ok,n,detail=None):
 S['checks'].append(dict(name=n,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(n+' '+str(detail))
def tag(n):t=u.GameplayTag();t.import_text('(TagName="Input.Skill.'+n+'")');return t
def press(n):
 status,group=S['player'].get_loadout_component().handle_skill_input(tag(n));check(status.result==u.ARRequestResult.SUCCESS,'Input '+n,str(status));return group
def fill():
 S['player'].get_mana_component().restore(10000,SRC);S['player'].get_stamina_component().restore(10000,SRC)
def playing(id):return u.WeaponReworkEditorTestLibrary.audio_cue_state(S['player'],id)
def finish(error=None):
 (OUT/'play-result.json').write_text(json.dumps(dict(success=not error,error=error,checks=S['checks']),ensure_ascii=False,indent=2,default=str),encoding='utf-8');S['phase']='done'
 if 'world'in S:u.GameplayStatics.set_game_paused(S['world'],False)
 u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if S['phase']=='done':return
  if S['phase']=='wait':
   if not (OUT/'RUN_FEEDBACK').exists():return
   (OUT/'RUN_FEEDBACK').unlink();u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S.update(phase='startup',wall=time.monotonic());return
  if time.monotonic()-S['wall']>180:raise RuntimeError('Timeout '+S['phase'])
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   player=u.GameplayStatics.get_player_pawn(world,0)
   if not player:return
   S.update(player=player,world=world);l=player.get_loadout_component();pending=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=l.commit_loadout_acquisition(pending.token);check(valid(rt),'Equip actual runtime',str(status));S['runtime']=rt
   for d in u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy):d.destroy_actor()
   spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',u.ARStatType.ATTACK_SPEED);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);spec.set_editor_property('Value',100-player.get_stats_component().get_final_stat(u.ARStatType.ATTACK_SPEED));u.ARStatsBlueprintLibrary.apply_stat_modifier(player,spec)
   sounds=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation').get_editor_property('sounds');check(sounds['P01-1'].get_editor_property('sound')==sounds['P01-2'].get_editor_property('sound'),'No synthetic alternating footstep');check(sounds['P01-1'].get_editor_property('volume')<=.2,'Quiet footstep level')
   phase('settle');return
  if S['phase']=='settle':
   if now()-S['start']>.6:phase('direction')
   return
  if S['phase']=='direction':
   if S['index']>=8:phase('walk',walk_start=S['player'].get_actor_location());return
   angle=math.radians(S['index']*45);p=S['player'];p.set_aim_world_location(p.get_actor_location()+u.Vector(math.cos(angle)*1000,math.sin(angle)*1000,0));fill();S['runtime'].set_item_skill_cooldown('KnightSwordsmanship',0);u.WeaponReworkEditorTestLibrary.prepare_knight_form(S['runtime'],0);press('MouseRight');phase('wind',execution=prop(S['runtime'],'Execution'));return
  if S['phase']=='wind':
   ex=S['execution']
   if prop(ex,'Phase')<1:return
   books=[c for a in u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatSpriteEffect) for c in a.get_components_by_class(u.PaperFlipbookComponent) if c.get_flipbook() and c.get_flipbook().get_name()=='FB_Wind_1S']
   check(bool(books),'New wind present '+str(S['index']));raw=prop(ex,'Aim');length=math.sqrt(raw.x*raw.x+raw.y*raw.y+raw.z*raw.z);aim=u.Vector(raw.x/length,raw.y/length,raw.z/length);f=books[-1].get_forward_vector();check(u.MathLibrary.dot_vector_vector(f,aim)>.999,'Wind follows committed aim '+str(S['index']),dict(forward=str(f),aim=str(aim)))
   cls=u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.BP_Excalibur_Visual_C');old=[a for a in u.GameplayStatics.get_all_actors_of_class(world,cls) if prop(a,'DetachedWind')];check(not old,'No old detached wind generated '+str(S['index']),len(old));
   if S['index'] in [0,2,4]:u.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+str(OUT/('direction_'+str(S['index']*45)+'.png'))+'"',u.GameplayStatics.get_player_controller(world,0))
   phase('wind_wait');return
  if S['phase']=='wind_wait':
   ex=S['execution']
   if valid(ex) and not prop(ex,'Finished'):return
   if now()-S['start']<.5:return
   S['index']+=1;phase('direction');return
  if S['phase']=='walk':
   S['player'].add_movement_input(u.Vector(1,0,0),1,False)
   if now()-S['start']<.8:return
   delta=S['player'].get_actor_location()-S['walk_start'];check(delta.x*delta.x+delta.y*delta.y>2500,'Actual walking movement');check(playing('P01-1')>0 or playing('P01-2')>0,'Footstep actually plays while walking');phase('charge',charge_case=0);return
  if S['phase']=='charge':
   fill();S['runtime'].set_item_skill_cooldown('TorchLight',0);S['group']=press('Shift');phase('charging');return
  if S['phase']=='charging':
   if now()-S['start']<.15:return
   check(playing('W07b'),'Charge sound actually starts '+str(S['charge_case']))
   if S['charge_case']==0:S['player'].get_loadout_component().release_skill_input(S['group'])
   else:S['player'].get_loadout_component().cancel_skill_input(S['group'])
   phase('charge_stopped');return
  if S['phase']=='charge_stopped':
   if now()-S['start']<.2:return
   check(not playing('W07b'),'Charge sound stops on release/cancel '+str(S['charge_case']))
   if S['charge_case']==0:phase('charge_wait',charge_case=1)
   else:phase('ui')
   return
  if S['phase']=='charge_wait':
   ex=prop(S['runtime'],'Execution')
   if valid(ex) and not prop(ex,'Finished'):return
   if now()-S['start']<1.3:return
   phase('charge');return
  if S['phase']=='ui':
   status=S['player'].get_ui_manager_component().open_screen(u.ARUIScreen.INVENTORY,None);root=S['player'].get_component_by_class(u.ARRunUIComponent).get_root();check(valid(root),'Actual inventory root opened',str(status));u.GameplayStatics.set_game_paused(world,True);check(u.GameplayStatics.is_game_paused(world),'World remains paused');check(u.WeaponReworkEditorTestLibrary.click_run_ui(root),'Actual UI dispatch');state=playing('UI.Click');check(state==2,'Click plays as UI audio while paused',state)
   reward=u.ARResolvedReward();before=S['player'].get_acquisition_component().get_money();result=S['player'].get_acquisition_component().execute_reward(reward,1,u.GuidLibrary.new_guid());check(result.status.result==u.ARRequestResult.SUCCESS,'Real paused gold spend',str(result));check(abs(S['player'].get_acquisition_component().get_money()-(before-1))<.01,'Gold actually spent');state=playing('R06');check(state==2,'Spend plays as UI audio while paused',state);phase('ui_wait');return
  if S['phase']=='ui_wait':
   if time.monotonic()-S['real']<.1:return
   check(u.GameplayStatics.is_game_paused(world),'Audio does not unpause world');finish()
 except Exception:finish(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
