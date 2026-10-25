"""Reloaded PIE: visible run rate, mouse idle versus WASD, live X/other VFX depth."""
import unreal,math,json,time,traceback,sys
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/LocalPatch_0_3_3_3';O.mkdir(parents=True,exist_ok=True)
B=unreal.BlueprintEditorLibrary;ROOT='/Game/Game/Objects/Items/Weapons/Excalibur';GPU='DepthCapture' in unreal.SystemLibrary.get_command_line()
CLS=unreal.load_class(None,'/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel_C');GM=B.generated_class(unreal.load_asset('/Game/Game/Tests/Blueprints/BP_TestPlayer'));MOVE=unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Move')
# A saved-asset test must not import generators that require private ArtSource.
PATHS={'Runtime':ROOT+'/RunTime/BP_Excalibur_W',**{role:ROOT+'/Actors/BP_Excalibur_'+role for role in ['OwnerEffects','Visual','Attack','MagicSword','GroundField']}}
CASES=[(body,yaw,angle) for body in [0,4] for yaw in [0,90] for angle in [-90,-45,0,45,90,135,180,-135,-157.6,-157.4,22.4,22.6]]
S=dict(phase='startup',wall=time.monotonic(),checks=[],runs=[],idle=[],captures=[],layers={},stageSamples=[],firstSeen={});callback=None
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def check(ok,name,detail=None):
 S['checks'].append(dict(passed=bool(ok),name=name,detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def phase(name,**kw):S.update(phase=name,start=now(),**kw)
def inject(x,y):S['input'].inject_input_vector_for_action(MOVE,unreal.Vector(x,y,0),[],[])
def setstat(stat,value):
 p=S['p'];s=unreal.ARStatModifierSpec();s.set_editor_property('stat_type',stat);s.set_editor_property('value',value-p.get_stats_component().get_final_stat(stat));s.set_editor_property('duration',-1);unreal.ARStatsBlueprintLibrary.apply_stat_modifier(p,s)
def tag(key):t=unreal.GameplayTag();t.import_text('(TagName="Input.Skill.'+key+'")');return t
def aim(angle):
 p=S['p'];r=p.get_top_down_camera().get_world_rotation();right=unreal.MathLibrary.get_right_vector(r);up=unreal.MathLibrary.get_up_vector(r);a=math.radians(angle);v=right*math.cos(a)-up*math.sin(a);p.set_aim_world_location(p.get_actor_location()+v*1000);return v
def capture(name):
 if not GPU or name in S['captures']:return
 c=S['capture'];c.get_owner().set_actor_location(S['p'].get_actor_location()+unreal.Vector(0,0,1600),False,True);c.set_world_rotation(S['p'].get_top_down_camera().get_world_rotation(),False,True);c.clear_show_only_components();c.show_only_actor_components(S['p'])
 for role in PATHS:
  if role=='Runtime':continue
  cls=B.generated_class(unreal.load_asset(PATHS[role]))
  for actor in unreal.GameplayStatics.get_all_actors_of_class(S['w'],cls):c.show_only_actor_components(actor)
 c.capture_scene();unreal.RenderingLibrary.export_render_target(S['w'],S['target'],str(O),name+'.png');S['captures'].append(name)
def audit_layers():
 p=S['p'];origin,normal,up,facing,gap=p.call_method('GetPlayerVisualPlane')
 for role,names in ROLES.items():
  cls=B.generated_class(unreal.load_asset(PATHS[role]))
  for actor in unreal.GameplayStatics.get_all_actors_of_class(S['w'],cls):
   first=S['firstSeen'].setdefault(actor.get_path_name(),now())
   if now()-first<.03:continue
   for n,mode in names.items():
    c=prop(actor,n)
    if not c.is_visible():continue
    # Observe the real Tick path; do not repair its depth from the test.
    depth=unreal.MathLibrary.dot_vector_vector(c.get_world_location()-origin,normal);priority=prop(c,'translucency_sort_priority');key=role+'.'+n
    old=S['layers'].setdefault(key,dict(samples=0,minDepth=depth,maxDepth=depth));old['samples']+=1;old['minDepth']=min(old['minDepth'],depth);old['maxDepth']=max(old['maxDepth'],depth)
    if mode<0:check(depth<-.5 and priority<0,'Rear layer '+key,[depth,priority])
    elif mode==1:check(depth>0 and priority>0,'Front layer '+key,[depth,priority])
def finish(error=None):
 if S['phase']=='done':return
 S['phase']='done';report=dict(success=error is None,error=error,checks=S['checks'],runs=S['runs'],idle=S['idle'],layers=S['layers'],stageSamples=S['stageSamples'],captures=S['captures'],assetsSaved=False)
 (O/('pie_gpu.json' if GPU else 'pie.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 if callback:unreal.unregister_slate_post_tick_callback(callback)
 if GPU and 'capture' in S:
  S['capture'].set_editor_property('texture_target',None);unreal.RenderingLibrary.release_render_target2d(S['target'])
 unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
 # Let PIE and scene-capture resources finish teardown before unloading the editor.
 shutdownStart=time.monotonic()
 def shutdown(dt):
  if time.monotonic()-shutdownStart<.6:return
  unreal.unregister_slate_post_tick_callback(S['shutdownCallback']);unreal.SystemLibrary.quit_editor()
 S['shutdownCallback']=unreal.register_slate_post_tick_callback(shutdown)
def tick(dt):
 try:
  if time.monotonic()-S['wall']>180:raise RuntimeError('Watchdog '+S['phase'])
  w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
  if not w:return
  p=unreal.GameplayStatics.get_player_pawn(w,0)
  if not p:return
  state=S['phase']
  if state=='startup':
   systems=[x for x in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem) if not x.get_name().startswith('Default__')];S.update(w=w,p=p,input=systems[0],i=0)
   check(p.get_class()==CLS,'Pixel pawn possessed');check(abs(prop(p,'RunAnimationSpeedScale')-.2)<1e-6 and prop(p,'RunAnimationMaxFPS')==20,'Run defaults .2 and20fps');check(abs(p.get_calculated_roll_duration()-.5)<1e-5,'Roll timing preserved')
   if GPU:
    c=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.SceneCapture2D)[0].get_component_by_class(unreal.SceneCaptureComponent2D);target=unreal.RenderingLibrary.create_render_target2d(w,768,768,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.05,.07,.09,1),False,False)
    for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=850,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=False,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():c.set_editor_property(k,v)
    flags=[]
    for name in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
     f=unreal.EngineShowFlagsSetting();f.set_editor_property('show_flag_name',name);f.set_editor_property('enabled',False);flags.append(f)
    c.set_editor_property('show_flag_settings',flags);S.update(capture=c,target=target)
   phase('run_start');return
  elapsed=now()-S['start']
  if state=='run_start':
   speed=[300,600,900,1800][S['i']];setstat(unreal.ARStatType.MOVE_SPEED,speed);phase('running',speed=speed,samples=[]);return
  if state=='running':
   inject(1,0)
   if elapsed>.3:S['samples'].append(dict(t=now(),phase=prop(p,'RunAnimationPhase'),speed=p.get_velocity().length()))
   if elapsed<.95:return
   a,b=S['samples'][0],S['samples'][-1];fps=(b['phase']-a['phase'])/(b['t']-a['t']);target=min(20,S['speed']/75*8*.2);check(abs(fps-target)<max(.6,target*.13),'Run fps '+str(S['speed']),[fps,target]);check(fps<20.1,'Run cap');S['runs'].append(dict(speed=S['speed'],fps=fps,target=target));capture('GPU_Run_'+str(S['speed']));S['i']+=1
   if S['i']<4:phase('run_start')
   else:
    setstat(unreal.ARStatType.MOVE_SPEED,300);pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(ROOT+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);check(rt is not None,'Native weapon acquisition');S.update(rt=rt,case=0,previous=None);phase('idle_setup')
  elif state=='idle_setup':
   body,yaw,angle=CASES[S['case']];p.get_top_down_camera().set_world_rotation(unreal.Rotator(pitch=-90,yaw=yaw),False,True)
   # Actual WASD establishes body heading; mouse is varied after release.
   if body==0:inject(0,1)
   else:inject(0,-1)
   if elapsed<.14:return
   phase('idle_aim',body=body,yaw=yaw,angle=angle);return
  elif state=='idle_aim':
   direction=aim(S['angle']);v=prop(S['rt'],'Visual')
   if elapsed<.08:return
   v.call_method('RefreshBodyIdleFacing');v.call_method('ResetIdle');v.call_method('UpdateBlade');v.call_method('UpdatePlayerDepthLayers')
   check((prop(v,'BodyIdleFacing')-direction).length()<.001,'Weapon mouse basis '+str(S['case']));worldBody=unreal.Vector(1 if S['body']==0 else -1,0,0);check((prop(p,'MovementFacing')-worldBody).length()<.001,'Body retains WASD '+str(S['case']))
   front=-157.5<=S['angle']<22.5;check(bool(prop(v,'IdleGripFront'))==front,'HTML idle front mask '+str(S['case']),[S['angle'],front]);origin,normal,up,_,gap=p.call_method('GetPlayerVisualPlane');depth=unreal.MathLibrary.dot_vector_vector(prop(v,'Blade').get_world_location()-origin,normal);check(abs(depth-(gap if front else -gap))<.01,'Actual blade plane '+str(S['case']),depth)
   frame=int(now()*8);wave=math.sin(math.radians(frame*15));delta=math.radians(S['angle']-90);x=-10-.3*wave;y=6+.5*wave;rx=math.cos(delta)*x-math.sin(delta)*y;ry=math.sin(delta)*x+math.cos(delta)*y;hand=prop(v,'HandOffset');check(abs(hand.x+ry)<.002 and abs(hand.y-rx)<.002,'HTML grip coordinates '+str(S['case']))
   S['idle'].append(dict(body=S['body'],cameraYaw=S['yaw'],mouseAngle=S['angle'],front=front,depth=depth))
   if S['yaw']==0 and S['angle'] in [-90,90]:capture('GPU_Idle_B'+str(S['body'])+'_M'+str(S['angle']))
   S['case']+=1
   if S['case']<len(CASES):phase('idle_setup')
   else:
    p.get_top_down_camera().set_world_rotation(unreal.Rotator(pitch=-90,yaw=0),False,True);aim(-90);S['rt'].call_method('GrantInheritanceUses',(1,));status,group=p.get_loadout_component().handle_skill_input(tag('X'));check(status.result==unreal.ARRequestResult.SUCCESS,'Native X inheritance');phase('inheritance')
  elif state=='inheritance':
   audit_layers()
   if elapsed>.18:capture('GPU_X_Inheritance_Cast')
   if elapsed<.7:return
   capture('GPU_X_Inheritance_Active');status,group=p.get_loadout_component().handle_skill_input(tag('X'));check(status.result==unreal.ARRequestResult.SUCCESS,'Native X round recast');ex=prop(S['rt'],'Execution');check(prop(ex,'Kind')==32,'Round kind32');phase('round',roundSeen=set())
  elif state=='round':
   audit_layers();S['roundSeen'].add(int(elapsed))
   for t,name in [(0.3,'Circle'),(1.2,'Knights'),(2.8,'KingCharge'),(3.7,'KingHit'),(5.3,'Finish')]:
    if elapsed>=t:capture('GPU_X_Round_'+name)
   if elapsed<6.1:return
   for name in ['Visual.CastRing','Visual.RoundMarkers','Visual.Sigil','Visual.KingTail','Attack.PixelKnightTail']:check(name in S['layers'],'Observed X component '+name)
   # UpdatePixelKing deliberately hides the obsolete KingAura component.
   check(ROLES['Visual']['KingAura']==-1,'Unused KingAura retains rear policy without making it visible')
   phase('cleanup')
  elif state=='cleanup':
   if elapsed<.3:return
   check(not prop(p,'RequestActive'),'X body request finishes');finish()
 except Exception:finish(traceback.format_exc())
try:
 # No changes to saved maps, game mode defaults or weapon rules.
 ROLES=json.loads((O/'patch.json').read_text())['layerRoles']
 unreal.get_default_object(GM).set_editor_property('default_pawn_class',CLS);unreal.EditorLoadingAndSavingUtils.new_blank_map(False);ed=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);floor=ed.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-50));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(1000,1000,1));ed.spawn_actor_from_class(unreal.PlayerStart,unreal.Vector(0,0,98));ed.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1600),unreal.Rotator(pitch=-90,yaw=0));world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world();unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WorldSettings)[0].set_editor_property('default_game_mode',GM);unreal.SystemLibrary.execute_console_command(world,'t.MaxFPS 90');callback=unreal.register_slate_post_tick_callback(tick);unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()
except Exception:finish(traceback.format_exc())
