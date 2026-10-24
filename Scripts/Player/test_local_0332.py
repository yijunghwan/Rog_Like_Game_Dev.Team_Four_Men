"""Disposable possessed PIE, native inputs/actions. No test assets/maps are saved."""
import unreal,math,json,time,traceback
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/LocalPatch_0_3_3_2';O.mkdir(parents=True,exist_ok=True)
B=unreal.BlueprintEditorLibrary;ROOT='/Game/Game/Objects/Characters/Player';EX='/Game/Game/Objects/Items/Weapons/Excalibur'
CLS=unreal.load_class(None,ROOT+'/BP_Player_Pixel.BP_Player_Pixel_C');DUST=unreal.load_class(None,ROOT+'/FX/BP_PlayerGroundDust.BP_PlayerGroundDust_C')
MOVE=unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Move');GM=B.generated_class(unreal.load_asset('/Game/Game/Tests/Blueprints/BP_TestPlayer'))
GPU='DustCapture' in unreal.SystemLibrary.get_command_line();S=dict(phase='startup',wall=time.monotonic(),checks=[],rolls=[],runs=[],layers=[],captures=[]);callback=None
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def check(ok,name,detail=None):
 S['checks'].append(dict(name=name,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def setstat(stat,value):
 p=S['p'];s=unreal.ARStatModifierSpec();s.set_editor_property('stat_type',stat);s.set_editor_property('value',value-p.get_stats_component().get_final_stat(stat));s.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,s)
def inject(x,y):S['input'].inject_input_vector_for_action(MOVE,unreal.Vector(x,y,0),[],[])
def phase(n,**values):S.update(phase=n,start=now(),**values)
def dusts():return unreal.GameplayStatics.get_all_actors_of_class(S['w'],DUST)
def finish(error=None):
 if S['phase']=='done':return
 S['phase']='done';(O/('pie_gpu.json' if GPU else 'pie.json')).write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],rolls=S['rolls'],runs=S['runs'],layers=S['layers'],captures=S['captures'],assetsSaved=False),ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play();unreal.SystemLibrary.quit_editor()
def start_roll():
 i=S['i'];p=S['p'];speed=[350,700,1400][i%3];distance=350 if i<8 else 525;angle=i%8*math.pi/4;expected=unreal.Vector(math.cos(angle),math.sin(angle),0);setstat(unreal.ARStatType.ROLL_SPEED,speed);setstat(unreal.ARStatType.ROLL_DISTANCE,distance);unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo());p.set_aim_world_location(p.get_actor_location()-expected*1000);check(p.try_start_roll(),'Roll starts '+str(i));check((prop(p,'RollDirection')-expected).length()<.001,'WASD roll direction '+str(i));S.update(origin=p.get_actor_location(),expected=distance/speed,requestedDistance=distance,rollStart=now(),seen=set(),progress=[],evasion=[],puff=None,puffLocation=None);phase('rolling')
def capture(name):
 if not GPU or name in S['captures']:return
 c=S['capture'];c.get_owner().set_actor_location(S['p'].get_actor_location()+unreal.Vector(0,0,1600),False,True);c.clear_show_only_components()
 for actor in [S['p'],*dusts()]:c.show_only_actor_components(actor)
 if 'rt' in S:c.show_only_actor_components(prop(S['rt'],'Visual'))
 c.capture_scene();unreal.RenderingLibrary.export_render_target(S['w'],S['target'],str(O),name+'.png');S['captures'].append(name)
def tick(dt):
 try:
  if time.monotonic()-S['wall']>180:raise RuntimeError('PIE watchdog '+S['phase'])
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  state=S['phase']
  if state=='startup':
   p=unreal.GameplayStatics.get_player_pawn(w,0)
   if not p:return
   check(p.get_class()==CLS,'PlayerStart spawned pixel player');systems=[o for o in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem) if not o.get_name().startswith('Default__')];check(len(systems)==1,'Enhanced Input subsystem');S.update(w=w,p=p,input=systems[0],i=0);p.set_editor_property('roll_cooldown',0.)
   check(prop(p,'bUseRollSpeedStat'),'Opted into roll speed');check(abs(p.get_calculated_roll_duration()-.5)<.001,'Default roll .5 seconds');check(abs(p.get_stats_component().get_final_stat(unreal.ARStatType.ROLL_EVASION_DURATION)-.35)<.001,'Default evasion .35 seconds')
   if GPU:
    c=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.SceneCapture2D)[0].get_component_by_class(unreal.SceneCaptureComponent2D);target=unreal.RenderingLibrary.create_render_target2d(w,640,640,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.05,.07,.09,1),False,False)
    for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=360,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=False,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():c.set_editor_property(k,v)
    flags=[]
    for n in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
     flag=unreal.EngineShowFlagsSetting();flag.set_editor_property('show_flag_name',n);flag.set_editor_property('enabled',False);flags.append(flag)
    c.set_editor_property('show_flag_settings',flags);S.update(capture=c,target=target)
   phase('run_start');return
  p=S['p'];elapsed=now()-S['start']
  if state=='run_start':
   speed=[300,600,900][S['i']];setstat(unreal.ARStatType.MOVE_SPEED,speed);phase('run',origin=p.get_actor_location(),runTravel=prop(p,'RunTravel'),samples=[],speed=speed,puff=None,puffLocation=None);return
  if state=='run':
   inject(1,0);S['samples'].append(dict(time=now(),frame=prop(p,'VisualFrame'),travel=prop(p,'RunTravel'),speed=p.get_velocity().length()))
   if elapsed>.4:capture('GPU_Run_'+str(S['speed']))
   if S['puff'] is None and dusts():S.update(puff=dusts()[0],puffLocation=dusts()[0].get_actor_location())
   if S['puff'] and unreal.SystemLibrary.is_valid(S['puff']):check((S['puff'].get_actor_location()-S['puffLocation']).length()<.001,'Run puff stays at world position')
   if elapsed<.75:return
   travel=prop(p,'RunTravel')-S['runTravel'];check(travel>100,'Run phase follows real travel '+str(S['speed']),travel);check(any(x['speed']>S['speed']*.9 for x in S['samples']),'Actual run speed '+str(S['speed']));check(S['puff'] is not None,'Run dust emitted '+str(S['speed']));S['runs'].append(dict(speed=S['speed'],travel=travel,samples=S['samples']));S['i']+=1
   if S['i']<3:phase('run_start')
   else:S['i']=0;phase('settle')
  elif state=='settle':
   angle=S['i']%8*math.pi/4;inject(math.sin(angle),math.cos(angle))
   if elapsed<.2:return
   start_roll()
  elif state=='rolling':
   active=p.is_rolling();S['progress'].append(p.get_active_roll_progress());S['evasion'].append((now()-S['rollStart'],p.get_stats_component().has_guaranteed_evasion()))
   if active:S['seen'].add(prop(p,'VisualFrame'))
   if active:
    angle=S['i']%8*math.pi/4;inject(-math.sin(angle),-math.cos(angle))
   if active and p.get_active_roll_progress()>.5 and S['i']<3:capture('GPU_Roll_'+str(S['i']))
   if active:check(str(prop(p,'VisualMotion'))=='Roll','Roll pose protected from WASD/mouse');p.set_aim_direction(unreal.Vector(-1,0,0))
   rollpuffs=[o for o in dusts() if abs(prop(o,'DustFPS')-20)<.001]
   if S['puff'] is None and rollpuffs:S.update(puff=rollpuffs[0],puffLocation=rollpuffs[0].get_actor_location())
   if S['puff'] and unreal.SystemLibrary.is_valid(S['puff']):check((S['puff'].get_actor_location()-S['puffLocation']).length()<.001,'Roll puff stays at world position')
   if active:
    if now()-S['rollStart']>S['expected']+.15:raise RuntimeError('Roll stuck')
    return
   duration=now()-S['rollStart'];travel=(p.get_actor_location()-S['origin']).length();check(abs(duration-S['expected'])<.09,'Roll computed duration '+str(S['i']),[duration,S['expected']]);check(abs(travel-S['requestedDistance'])<2,'Roll requested travel '+str(S['i']),travel);check(len(S['seen'])>=5 if GPU else S['seen']==set(range(12)),'Roll frame sequence '+str(S['i']),sorted(S['seen']));check(S['puff'] is not None,'Roll dust emitted');check(not p.get_stats_component().has_guaranteed_evasion(),'Evasion removed at roll finish');S['rolls'].append(dict(i=S['i'],duration=duration,travel=travel,frames=sorted(S['seen']),progress=S['progress'],evasion=S['evasion']));S['i']+=1
   if S['i']<9:phase('settle')
   else:
    pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(EX+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);check(rt is not None,'Excalibur native acquisition');S.update(rt=rt,i=0);phase('heading')
  elif state=='heading':
   angle=S['i']*math.pi/4;inject(math.sin(angle),math.cos(angle))
   if elapsed<.15:return
   phase('layer')
  elif state=='layer':
   if elapsed<.12:return
   v=prop(S['rt'],'Visual');v.call_method('UpdatePlayerDepthLayers');plane=p.call_method('GetPlayerVisualPlane');origin,normal,up,facing,gap=plane;blade=prop(v,'Blade');depth=unreal.MathLibrary.dot_vector_vector(blade.get_world_location()-origin,normal);check(abs(abs(depth)-gap)<.02,'Weapon on front/back plane '+str(S['i']),depth);S['layers'].append(dict(direction=S['i'],depth=depth,priority=prop(blade,'translucency_sort_priority')))
   capture('GPU_Layer_'+str(S['i']))
   for name,sign in [('ApprovedCoreBack',-1),('ApprovedCoreFront',1),('ApprovedWrapBack',-1),('ApprovedWrapFront',1)]:
    c=prop(v,name);d=unreal.MathLibrary.dot_vector_vector(c.get_world_location()-origin,normal);check(abs(d-sign*gap)<.02,'Explicit layer '+name,d)
   S['i']+=1
   if S['i']<8:phase('heading')
   else:
    check(any(x['depth']<0 for x in S['layers']) and any(x['depth']>0 for x in S['layers']),'Eight headings include both front and back');setstat(unreal.ARStatType.ROLL_SPEED,700);setstat(unreal.ARStatType.ROLL_DISTANCE,350);unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo());check(p.try_start_roll(),'Roll before forced cancel');phase('cancel')
  elif state=='cancel':
   if elapsed<.1:return
   p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL);check(not p.is_rolling(),'Cancellation ends movement');check(not prop(p,'RollVisualActive'),'Cancellation ends roll pose');check(not p.get_stats_component().has_guaranteed_evasion(),'Cancellation clears evasion');phase('dust_cleanup')
  elif state=='dust_cleanup':
   if elapsed<.6:return
   check(not dusts(),'All world dust expires while stationary');finish()
 except Exception:finish(traceback.format_exc())
try:
 # A transient map and transient GameMode defaults only.
 unreal.get_default_object(GM).set_editor_property('default_pawn_class',CLS);unreal.EditorLoadingAndSavingUtils.new_blank_map(False);ed=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);floor=ed.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-50));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(1000,1000,1));ed.spawn_actor_from_class(unreal.PlayerStart,unreal.Vector(0,0,98));ed.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1600),unreal.Rotator(pitch=-90,yaw=0));world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world();unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WorldSettings)[0].set_editor_property('default_game_mode',GM);unreal.SystemLibrary.execute_console_command(world,'t.MaxFPS 90');callback=unreal.register_slate_post_tick_callback(tick);unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()
except Exception:finish(traceback.format_exc())
