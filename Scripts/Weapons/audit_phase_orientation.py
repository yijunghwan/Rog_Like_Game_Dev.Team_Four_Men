"""Isolated display-path audit of saved six phase mappings. No asset saves/gameplay changes."""
from pathlib import Path
import unreal as u
import json,time,traceback
P=Path(u.Paths.project_dir()).resolve();OUT=P/'Saved/AAAFieldOrientationAudit_20261116';OUT.mkdir(exist_ok=True)
u.EditorPythonScripting.set_keep_python_script_alive(True)
S={'phase':'boot','wall':time.monotonic(),'rows':[],'index':0};callback=None
def prop(o,n):return o.get_editor_property(n)
def valid(o):return o is not None and u.SystemLibrary.is_valid(o)
def finish(error=None):
 (OUT/'phase-audit.json').write_text(json.dumps(dict(success=not error,error=error,rows=S['rows'],method='Actual saved PlayAttackPhase display route with persistent OwnerEffects actor; not six skill gameplay casts',assets_saved=False),ensure_ascii=False,indent=2,default=str),encoding='utf-8');S['phase']='done';u.unregister_slate_post_tick_callback(callback);u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_end_play();u.SystemLibrary.quit_editor()
def tick(dt):
 try:
  if S['phase']=='done':return
  if time.monotonic()-S['wall']>90:raise RuntimeError('Timeout '+S['phase'])
  if S['phase']=='boot':
   S['phases']=list(prop(u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation'),'phase_effects').items());u.get_editor_subsystem(u.LevelEditorSubsystem).load_level('/Game/Game/Tests/Maps/L_CombatPresentation');u.get_editor_subsystem(u.LevelEditorSubsystem).editor_request_begin_play();S['phase']='startup';return
  world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world()
  if not world:return
  if S['phase']=='startup':
   p=u.GameplayStatics.get_player_pawn(world,0)
   if not p:return
   l=p.get_loadout_component();pending=l.begin_loadout_acquisition(u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur'));rt,status=l.commit_loadout_acquisition(pending.token)
   if not valid(rt):raise RuntimeError(str(status))
   S.update(player=p,world=world,owner=prop(rt,'Effects'),phase='settle',real=time.monotonic());return
  if S['phase']=='settle':
   if time.monotonic()-S['real']>.6:S['phase']='start'
   return
  if S['phase']=='start':
   if S['index']>=len(S['phases']):finish();return
   for a in u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatSpriteEffect):a.destroy_actor()
   key,entry=S['phases'][S['index']];name,kind=str(key).rsplit('.',1);u.ARCombatPresentationLibrary.play_attack_phase(S['owner'],int(kind),name);S.update(phase='capture',real=time.monotonic(),key=str(key),entry=entry);return
  if S['phase']=='capture':
   if time.monotonic()-S['real']<.17:return
   animation=prop(S['entry'],'animation');rows=[];camera=u.GameplayStatics.get_player_camera_manager(world,0);rot=camera.get_camera_rotation();up=u.MathLibrary.get_up_vector(rot);right=u.MathLibrary.get_right_vector(rot)
   for a in u.GameplayStatics.get_all_actors_of_class(world,u.ARCombatSpriteEffect):
    for c in a.get_components_by_class(u.PaperFlipbookComponent):
     if c.get_flipbook()==animation:rows.append(dict(component=c.get_name(),rotation=str(c.get_world_rotation()),scale=str(c.get_world_scale()),up_dot_screen_up=u.MathLibrary.dot_vector_vector(c.get_up_vector(),up),right_dot_screen_right=u.MathLibrary.dot_vector_vector(c.get_forward_vector(),right)))
   if not rows:raise RuntimeError('No rendered phase '+S['key'])
   file=str(OUT/('phase_'+animation.get_name()+'.png'));S['rows'].append(dict(key=S['key'],asset=animation.get_path_name(),screen_aligned=prop(S['entry'],'screen_aligned'),components=rows,file=file));u.SystemLibrary.execute_console_command(world,'HighResShot 1280x720 filename="'+file+'"',u.GameplayStatics.get_player_controller(world,0));S.update(phase='next',real=time.monotonic());return
  if S['phase']=='next':
   if time.monotonic()-S['real']<.25:return
   S['index']+=1;S['phase']='start'
 except Exception:finish(traceback.format_exc())
callback=u.register_slate_post_tick_callback(tick)
