"""Read-only saved-asset audit + actual AAA1S PIE captures; no gameplay assets saved."""
from pathlib import Path
import unreal as u
import math,time,json,traceback
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/AAAFieldOrientationAudit_20261116';OUT.mkdir(exist_ok=True)
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'boot','wall':time.monotonic(),'checks':[],'cases':[],'index':0};callback=None
SRC=u.ARSourceInfo();SRC.set_editor_property('SourceId','Orientation.Audit')
TIMES=[(.65,'plant'),(1.65,'eruption'),(3.0,'field')]
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def now():return u.ARTimeBlueprintLibrary.get_time_group_seconds(S['player'],u.ARTimeGroup.PLAYER)
def phase(n,**kw):S.update(phase=n,real=time.monotonic(),**kw)
def check(ok,n,d=None):
 S['checks'].append(dict(name=n,passed=bool(ok),detail=d))
 if not ok:raise RuntimeError(n+' '+str(d))
def component(c):
 fb=c.get_flipbook() if isinstance(c,u.PaperFlipbookComponent) else c.get_sprite() if isinstance(c,u.PaperSpriteComponent) else None
 up=c.get_up_vector();right=c.get_forward_vector();camera=u.GameplayStatics.get_player_camera_manager(S['world'],0);rot=camera.get_camera_rotation();screen_up=u.MathLibrary.get_up_vector(rot);screen_right=u.MathLibrary.get_right_vector(rot)
 return dict(name=c.get_name(),visible=c.is_visible(),hidden=prop(c,'hidden_in_game'),asset=fb.get_path_name() if fb else None,rotation=str(c.get_world_rotation()),scale=str(c.get_world_scale()),position=str(c.get_world_location()),up=str(up),up_dot_screen_up=u.MathLibrary.dot_vector_vector(up,screen_up),forward_dot_screen_right=u.MathLibrary.dot_vector_vector(right,screen_right),sort=prop(c,'translucency_sort_priority'))
def actors_snapshot():
 rows=[]
 for role,cls in S['classes'].items():
  for a in u.GameplayStatics.get_all_actors_of_class(S['world'],cls):
   comps=list(a.get_components_by_class(u.PaperFlipbookComponent))+list(a.get_components_by_class(u.PaperSpriteComponent))
   rows.append(dict(role=role,name=a.get_name(),rotation=str(a.get_actor_rotation()),scale=str(a.get_actor_scale3d()),components=[component(c) for c in comps]))
 return rows
def finish(error=None):
 (OUT/'result.json').write_text(json.dumps(dict(success=not error,error=error,checks=S['checks'],profile=S.get('profile_audit'),cases=S['cases'],assets_saved=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8');S['phase']='done';u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>150:raise RuntimeError('Timeout '+S['phase'])
  if S['phase']=='boot':
   profile=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation');S['profile_audit']=dict(phases={str(k):dict(animation=prop(v,'animation').get_path_name(),anchor=str(prop(v,'anchor')),screen_aligned=prop(v,'screen_aligned')) for k,v in prop(profile,'phase_effects').items()},cut_styles={str(k):v for k,v in prop(profile,'cut_style_angles').items()})
   u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S['phase']='startup';return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   player=u.GameplayStatics.get_player_pawn(world,0)
   if not player:return
   S.update(player=player,world=world);loadout=player.get_loadout_component();pending=loadout.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=loadout.commit_loadout_acquisition(pending.token);check(valid(rt),'Equip Excalibur',str(status));S['runtime']=rt
   for a in u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatTestDummy):a.destroy_actor()
   S['classes']={role:u.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_'+role+'.BP_Excalibur_'+role+'_C') for role in ['GroundField','Visual']};S['classes']['NewPresentation']=u.ARCombatSpriteEffect
   phase('settle');return
  if S['phase']=='settle':
   if time.monotonic()-S['real']>.6:phase('start')
   return
  if S['phase']=='start':
   if S['index']>=4:finish();return
   angle=S['index']*90;rad=math.radians(angle);p=S['player'];p.set_actor_location(u.Vector(0,0,100),False,False);p.set_aim_world_location(p.get_actor_location()+u.Vector(math.cos(rad)*1000,math.sin(rad)*1000,0));p.get_mana_component().restore(10000,SRC);p.get_stamina_component().restore(10000,SRC);S['runtime'].set_item_skill_cooldown('KnightSwordsmanship',0);u.WeaponReworkEditorTestLibrary.prepare_knight_form(S['runtime'],3)
   t=u.GameplayTag();t.import_text('(TagName="Input.Skill.MouseRight")');status,group=p.get_loadout_component().handle_skill_input(t);check(status.result==u.ARRequestResult.SUCCESS,'Actual AAA1S input '+str(angle),str(status));ex=prop(S['runtime'],'Execution');check(prop(ex,'Kind')==14,'AAA1S kind14');S['cases'].append(dict(requested_direction=angle,committed_aim=str(prop(ex,'Aim')),camera_rotation=str(u.GameplayStatics.get_player_camera_manager(world,0).get_camera_rotation()),samples=[]));phase('capture',start_clock=now(),sample=0);return
  if S['phase']=='capture':
   threshold,label=TIMES[S['sample']];age=now()-S['start_clock']
   if age<threshold:return
   file=str(OUT/('aaa_'+str(S['index']*90)+'_'+label+'.png'));S['cases'][-1]['samples'].append(dict(time=age,stage=label,file=file,actors=actors_snapshot()));u.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+file+'"',u.GameplayStatics.get_player_controller(world,0));S['sample']+=1
   if S['sample']>=len(TIMES):phase('next')
   return
  if S['phase']=='next':
   if time.monotonic()-S['real']<.3:return
   for role in ['GroundField','NewPresentation']:
    for a in u.GameplayStatics.get_all_actors_of_class(world,S['classes'][role]):a.destroy_actor()
   S['index']+=1;phase('start')
 except Exception:finish(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
