"""Real saved-map spawn/possession/input checks. No game-mode overrides or asset saves."""
import unreal,json,time,traceback
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/PlayerDefaults_20261025';O.mkdir(parents=True,exist_ok=True)
L=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);U=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
MAPS=['/Game/Game/Tests/Maps/Test_Level2','/Game/LevelTestXY']
PIXEL=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C');MOVE=unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Move');ROLL=unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Roll')
S={'phase':'init','wall':time.monotonic(),'checks':[],'maps':[],'index':0};callback=None
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def check(ok,label,detail=None):
 S['checks'].append({'passed':bool(ok),'name':label,'detail':detail});assert ok,(label,detail)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def phase(name,**kwargs):S.update(phase=name,start=now(),**kwargs)
def inject(action,v):S['input'].inject_input_vector_for_action(action,v,[],[])
def load_case():
 name=MAPS[S['index']];world=unreal.EditorLoadingAndSavingUtils.load_map(name);check(bool(world),'Saved map loads '+name)
 if name=='/Game/LevelTestXY':
  ds=unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
  if isinstance(ds,tuple):ds=next(x for x in ds if not isinstance(x,bool))
  unreal.WorldPartitionBlueprintLibrary.load_actors([d.guid for d in ds])
 S.update(phase='spawn',caseWall=time.monotonic(),map=name);L.editor_request_begin_play()
def finish(error=None):
 if S['phase']=='done':return
 S['phase']='done';(O/'maps-pie.json').write_text(json.dumps({'success':error is None,'error':error,'startupMap':S.get('startup'),'checks':S['checks'],'maps':S['maps'],'assetsSaved':False},ensure_ascii=False,indent=2),encoding='utf-8')
 L.editor_request_end_play();unreal.unregister_slate_post_tick_callback(callback)
 def quit_later(dt):
  if time.monotonic()-end<.6:return
  unreal.unregister_slate_post_tick_callback(q);unreal.SystemLibrary.quit_editor()
 end=time.monotonic();q=unreal.register_slate_post_tick_callback(quit_later)
def tick(dt):
 if S.get('busy') or S['phase']=='done':return
 S['busy']=True
 try:
  check_time=time.monotonic();assert check_time-S['wall']<150,'Map test timeout '+S['phase']
  if S['phase']=='init':
   if check_time-S['wall']<1:return
   S['startup']=U.get_editor_world().get_path_name().split('.')[0];check(S['startup']==MAPS[0],'Editor opens Test_Level2 without a map command-line override',S['startup']);load_case();return
  if S['phase']=='end':
   if U.get_game_world() or check_time-S['endWall']<.6:return
   S['index']+=1
   if S['index']==len(MAPS):finish();return
   load_case();return
  w=U.get_game_world()
  if not w:return
  state=S['phase']
  if state=='spawn':
   p=unreal.GameplayStatics.get_player_pawn(w,0)
   if not p or unreal.GameplayStatics.get_time_seconds(w)<1:return
   check(p.get_class()==PIXEL,'Saved map automatically creates pixel player '+S['map'],p.get_class().get_path_name())
   pc=unreal.GameplayStatics.get_player_controller(w,0);check(p.get_controller()==pc,'Normal controller possesses the spawned pawn')
   check(len(unreal.GameplayStatics.get_all_actors_of_class(w,unreal.ARPlayerCharacter))==1,'One player pawn without a placed duplicate')
   gm=unreal.GameplayStatics.get_game_mode(w);check(gm.get_class().get_path_name()=='/Game/Game/Tests/Blueprints/BP_TestPlayer.BP_TestPlayer_C','Reuses Test_Level2 existing game mode')
   S.update(p=p,row={'map':S['map'],'pawn':p.get_class().get_path_name(),'gameMode':gm.get_class().get_path_name()})
   movement=p.get_component_by_class(unreal.CharacterMovementComponent);check(movement.get_editor_property('movement_mode')==unreal.MovementMode.MOVE_WALKING,'Player settles on floor',str(movement.get_editor_property('movement_mode')))
   phase('move',origin=p.get_actor_location(),runSeen=False)
  elif state=='move':
   S['p'].add_movement_input(unreal.Vector(0,1,0),1);S['runSeen']|=str(S['p'].get_editor_property('VisualMotion'))=='Run'
   if now()-S['start']<.25:return
   distance=(S['p'].get_actor_location()-S['origin']).length();check(distance>15,'Movement moves the saved-map player',distance);check(S['runSeen'],'Run animation accompanies actual movement');S['row']['walkDistance']=distance;phase('stop')
  elif state=='stop':
   if now()-S['start']<.2:return
   check(str(S['p'].get_editor_property('VisualMotion'))=='Idle','Stopping input returns to idle')
   p=S['p'];p.set_aim_world_location(p.get_actor_location()+unreal.Vector(0,1000,0));check(p.try_start_roll(False),'Native roll starts');phase('roll',rollSeen=False)
  elif state=='roll':
   S['rollSeen']|=S['p'].is_rolling() and str(S['p'].get_editor_property('VisualMotion'))=='Roll'
   if now()-S['start']<.8:return
   check(S['rollSeen'],'Native roll produces roll animation');check(not S['p'].is_rolling(),'Roll ends normally');S['maps'].append(S['row']);L.editor_request_end_play();S.update(phase='end',endWall=time.monotonic())
 except Exception:finish(traceback.format_exc())
 finally:S['busy']=False
callback=unreal.register_slate_post_tick_callback(tick)
