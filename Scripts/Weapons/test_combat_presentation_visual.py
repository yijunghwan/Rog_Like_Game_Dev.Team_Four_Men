"""Actual PIE screen captures and timing checks. Does not save game assets."""
from pathlib import Path
import json,time,math,traceback
import unreal as u
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/WeaponRework063_20261115';SHOTS=OUT/'Screens';SHOTS.mkdir(exist_ok=True)
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'boot','wall':time.monotonic(),'index':0,'checks':[],'shots':[]};callback=None
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','Presentation.VisualTest')
def p(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def now():return u.ARTimeBlueprintLibrary.get_time_group_seconds(S['player'],u.ARTimeGroup.PLAYER)
def tag(n):t=u.GameplayTag();t.import_text('(TagName="'+n+'")');return t
def check(ok,n,detail=None):
 S['checks'].append(dict(name=n,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(n+' '+str(detail))
def phase(n,**kw):S.update(phase=n,start=now(),**kw)
def finish(error=None):
 (OUT/'visual-result.json').write_text(json.dumps(dict(success=not error,error=error,checks=S['checks'],shots=S['shots']),ensure_ascii=False,indent=2,default=str),encoding='utf-8')
 S['phase']='done';u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def shot(name):
 file=str(SHOTS/(name+'.png'));u.SystemLibrary.execute_console_command(S['world'],'HighResShot 1280x720 filename="'+file+'"',u.GameplayStatics.get_player_controller(S['world'],0));S['shots'].append(file)
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>300:raise RuntimeError('Visual timeout '+S['phase'])
  if S['phase']=='boot':
   u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S['phase']='startup';return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   player=u.GameplayStatics.get_player_pawn(world,0)
   if not player:return
   S.update(world=world,player=player);loadout=player.get_loadout_component();definition=u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur');preview=loadout.begin_loadout_acquisition(definition);rt,status=loadout.commit_loadout_acquisition(preview.token);check(valid(rt),'Equip Excalibur for actual render',str(status));S['runtime']=rt
   dummies=u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy);dummy=min(dummies,key=lambda a:a.get_actor_scale3d().x)
   for other in dummies:
    if other!=dummy:other.destroy_actor()
   dummy.set_actor_location(u.Vector(240,0,100),False,False);S['dummy']=dummy
   S['cases']=[(stage,direction,100) for stage in [0,1,2,3] for direction in [0,45,90,135,180,225,270,315]]+[(i,0,speed) for speed in [200,300] for i in range(4)]
   phase('settle');return
  if S['phase']=='settle':
   if now()-S['start']>1:phase('case')
   return
  if S['phase']=='case':
   if S['index']>=len(S['cases']):finish();return
   stage,direction,speed=S['cases'][S['index']];player=S['player'];rt=S['runtime'];stats=player.get_stats_component()
   spec=u.ARStatModifierSpec();spec.set_editor_property('StatType',u.ARStatType.ATTACK_SPEED);spec.set_editor_property('Operation',u.ARStatModifierOperation.PERMANENT_FLAT);spec.set_editor_property('Value',speed-stats.get_final_stat(u.ARStatType.ATTACK_SPEED));u.ARStatsBlueprintLibrary.apply_stat_modifier(player,spec)
   player.set_actor_location(u.Vector(0,0,100),False,False);aim=u.Vector(math.cos(math.radians(direction)),math.sin(math.radians(direction)),0);player.set_aim_world_location(player.get_actor_location()+aim*1000)
   S['dummy'].set_actor_location(u.Vector(aim.x*240,aim.y*240,100),False,False)
   player.get_mana_component().restore(10000,SRC);player.get_stamina_component().restore(10000,SRC);rt.set_item_skill_cooldown('KnightSwordsmanship',0);u.WeaponReworkEditorTestLibrary.prepare_knight_form(rt,stage)
   status,_=player.get_loadout_component().handle_skill_input(tag('Input.Skill.MouseRight'));check(status.result==u.ARRequestResult.SUCCESS,'Visual input '+str(S['index']),str(status));ex=p(rt,'Execution');S['kind']=p(ex,'Kind');S['case']=dict(stage=stage,direction=direction,speed=speed)
   phase('wind',execution=ex,wind_started=None);return
  if S['phase']=='wind':
   ex=S['execution']
   if not valid(ex):raise RuntimeError('No visible execution '+str(S['case']))
   if p(ex,'Phase')<1:return
   if S['wind_started'] is None:S['wind_started']=now()
   if now()-S['wind_started']<.065:return
   effects=u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatSpriteEffect);check(bool(effects),'Visible effect actor '+str(S['index']))
   S['checks'].append(dict(name='Timing '+str(S['index']),passed=True,detail=dict(S['case'],kind=S['kind'],hit_at=p(ex,'HitAt'),scale=p(ex,'TimeScale'),effects=len(effects))))
   shot('form'+str(S['case']['stage'])+'_dir'+str(S['case']['direction'])+'_as'+str(S['case']['speed']));phase('wait');return
  if S['phase']=='wait':
   ex=S['execution']
   if valid(ex) and not p(ex,'Finished'):return
   if now()-S['start']<.35:return
   S['index']+=1;phase('case')
 except Exception:finish(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
