"""Reloaded sprite geometry + real player/weapon transforms and GPU captures; no saved game changes."""
import hashlib,json,math,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/CaliburnAlignment_20261030'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
GPU='-GripCapture' in unreal.SystemLibrary.get_command_line()
STAGES=['Excalibur','Caliburn','SealedCaliburn']
CASES=[('A','MouseLeft',0,.30),('AA','MouseLeft',1,.30),('AAA','MouseLeft',2,.78),('1S','MouseRight',0,.78),('A1S','MouseRight',1,.28),('AA1S','MouseRight',2,.24),('2S','Shift',0,.40)]
S={'phase':'startup','wall':time.monotonic(),'checks':[],'stage_i':-1,'captures':[],'samples':[],'sprites':[]};callback=None
before={str(q.relative_to(P)):hashlib.sha256(q.read_bytes()).hexdigest() for root in ['Content','Source','Config'] for q in (P/root).rglob('*') if q.is_file()}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def put(o,n,v):o.set_editor_property(n,v)
def check(ok,label,detail=None):
    S['checks'].append(dict(name=label,passed=bool(ok),detail=str(detail)))
    if not ok:raise RuntimeError(label+' '+str(detail))
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def phase(n):S.update(phase=n,start=now())
def aim(i):
    camera=S['p'].get_top_down_camera();rot=camera.get_world_rotation();right=unreal.MathLibrary.get_right_vector(rot);up=unreal.MathLibrary.get_up_vector(rot);angle=i*math.pi/4
    S['p'].set_aim_world_location(S['p'].get_actor_location()+(up*math.cos(angle)+right*math.sin(angle))*1000)
def pose(label):
    v=prop(S['rt'],'Visual');blade=prop(v,'Blade');hand=prop(v,'IdleGripHand');sprite=blade.get_sprite();pivot=prop(sprite,'custom_pivot_point')
    check(prop(sprite,'pivot_mode')==unreal.SpritePivotMode.CUSTOM and abs(pivot.x-16)<.001 and abs(pivot.y-11)<.001,'Actual blade grip origin '+label)
    check(blade.is_visible() and hand.is_visible(),'Held blade and contact hand visible '+label)
    delta=hand.get_world_location()-blade.get_world_location();check((delta-unreal.Vector(0,0,.05)).length()<.01,'Physical grip meets contact hand '+label,str(delta))
    check((hand.get_world_scale()-blade.get_world_scale()).length()<.001,'Hand/blade pixel scale '+label)
    S['samples'].append(dict(stage=S['key'],label=label,blade=str(blade.get_world_location()),hand=str(hand.get_world_location()),angle=prop(v,'SwordAngle'),motion=prop(v,'MotionKind')))
def capture(label):
    if not GPU:return
    world=S['world'];c=S['capture'];p=S['p'];c.get_owner().set_actor_location(p.get_actor_location()+unreal.Vector(0,0,1600),False,True);c.set_world_rotation(p.get_top_down_camera().get_world_rotation(),False,True)
    c.clear_show_only_components();c.show_only_actor_components(p);c.show_only_actor_components(prop(S['rt'],'Visual'))
    c.capture_scene();unreal.GameplayStatics.set_game_paused(world,True);S['pending']=[S['key']+'_'+label,0]
def reset():
    p=S['p'];p.get_action_component().cancel_all_actions(unreal.ARActionCancelReason.MANUAL)
    unreal.ARResourceBlueprintLibrary.restore_mana(p,10000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo())
    if 'rt' in S:S['rt'].call_method('ClearCombo')
def next_stage():
    reset();S['stage_i']+=1
    if S['stage_i']==len(STAGES):finish();return
    S['key']=STAGES[S['stage_i']];definition=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+S['key']+'/DA/DA_'+S['key']);pending=S['p'].get_loadout_component().begin_loadout_acquisition(definition);rt,status=S['p'].get_loadout_component().commit_loadout_acquisition(pending.token)
    check(rt is not None and rt.is_registered(),'Equip '+S['key'],status);S.update(rt=rt,direction=0,case_i=-1);aim(0);phase('idle')
def next_action():
    reset();S['case_i']+=1
    if S['case_i']==len(CASES):next_stage();return
    label,key,combo,age=CASES[S['case_i']];rt=S['rt'];put(rt,'Combo',combo);put(rt,'ComboDeadline',now()+100);put(rt,'Charges',prop(rt,'MaximumCharges'));put(rt,'ChargeDeadline',now()+100)
    for skill in ['BasicAttack','KnightSwordsmanship','TorchLight']:rt.set_item_skill_cooldown(skill,0)
    aim(3);tag=unreal.GameplayTag();tag.import_text('(TagName="Input.Skill.'+key+'")');status,group=S['p'].get_loadout_component().handle_skill_input(tag);check(status.result==unreal.ARRequestResult.SUCCESS,'Real input '+S['key']+'/'+label,status)
    phase('action')
def finish(error=None):
    if S['phase']=='done':return
    try:check(all(hashlib.sha256((P/q).read_bytes()).hexdigest()==sha for q,sha in before.items()),'No game/source/config files saved by verification')
    except Exception:error=(error or'')+traceback.format_exc()
    S['phase']='done';(OUT/('grip_gpu.json' if GPU else 'grip_native.json')).write_text(json.dumps(dict(success=error is None,error=error,checks=S['checks'],samples=S['samples'],captures=S['captures']),ensure_ascii=False,indent=2),encoding='utf8')
    if callback:unreal.unregister_slate_post_tick_callback(callback)
    if S.get('world'):unreal.GameplayStatics.set_game_paused(S['world'],False)
    if GPU and 'capture' in S:S['capture'].set_editor_property('texture_target',None);unreal.RenderingLibrary.release_render_target2d(S['target'])
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play();S['shutdown_start']=time.monotonic()
    def shutdown(dt):
        if time.monotonic()-S['shutdown_start']<.6:return
        unreal.unregister_slate_post_tick_callback(S['shutdown']);unreal.SystemLibrary.quit_editor()
    S['shutdown']=unreal.register_slate_post_tick_callback(shutdown)
def tick(dt):
    try:
        if S['phase']=='done':return
        if time.monotonic()-S['wall']>150:raise RuntimeError('Timeout '+S['phase'])
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if S.get('pending'):
            S['pending'][1]+=1;S['capture'].capture_scene()
            if S['pending'][1]>=3:
                label=S['pending'][0];unreal.RenderingLibrary.export_render_target(world,S['target'],str(OUT),label+'.png');S['captures'].append(label+'.png');S.pop('pending');unreal.GameplayStatics.set_game_paused(world,False)
            return
        if S['phase']=='startup':
            p=unreal.GameplayStatics.get_player_pawn(world,0)
            if not p:return
            S.update(p=p,world=world);p.get_controller().set_actor_tick_enabled(False);p.get_component_by_class(unreal.CharacterMovementComponent).set_movement_mode(unreal.MovementMode.MOVE_NONE)
            if GPU:
                c=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D)[0].get_component_by_class(unreal.SceneCaptureComponent2D);target=unreal.RenderingLibrary.create_render_target2d(world,768,768,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.05,.07,.09,1),False,False)
                for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=400,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=False,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():put(c,k,v)
                flags=[]
                for n in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
                    f=unreal.EngineShowFlagsSetting();put(f,'show_flag_name',n);put(f,'enabled',False);flags.append(f)
                put(c,'show_flag_settings',flags);S.update(capture=c,target=target)
            phase('settle');return
        t=now()-S['start']
        if S['phase']=='settle' and t>.4:next_stage();return
        if S['phase']=='idle':
            aim(S['direction'])
            if t<.20:return
            pose(S['key']+'/idle/'+str(S['direction']))
            if S['direction']==3:capture('idle_SE')
            if S['direction']<7:S['direction']+=1;phase('idle')
            else:next_action()
            return
        if S['phase']=='action':
            label,key,combo,age=CASES[S['case_i']]
            if t<age:return
            pose(S['key']+'/'+label)
            if label=='2S':capture('raised');phase('after_capture')
            else:next_action()
            return
        if S['phase']=='after_capture':next_action();return
    except Exception:finish(traceback.format_exc())
try:
    for name in ['Combo','ComboDeadline','Charges','ChargeDeadline']:a.B.set_blueprint_variable_instance_editable(a.bp('Runtime'),name,True)
    a.compile_bp(a.bp('Runtime'))
    for key in STAGES:
        bp=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+key+'/RunTime/BP_'+key+'_W');a.compile_bp(bp);sprite=unreal.get_default_object(a.B.generated_class(bp)).get_editor_property('FamilyBlade');pivot=prop(sprite,'custom_pivot_point')
        check(prop(sprite,'pivot_mode')==unreal.SpritePivotMode.CUSTOM and (pivot-unreal.Vector2D(16,11)).length()<.001,'Reload grip pivot '+key)
        S['sprites'].append((key,sprite))
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    floor=level.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-50));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(1000,1000,1));level.spawn_actor_from_class(unreal.PlayerStart,unreal.Vector(0,0,98))
    if GPU:level.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1600),unreal.Rotator(pitch=-90,yaw=0))
    gm=a.B.generated_class(unreal.load_asset('/Game/Game/Tests/Blueprints/BP_TestPlayer'));world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world();unreal.GameplayStatics.get_all_actors_of_class(world,unreal.WorldSettings)[0].set_editor_property('default_game_mode',gm)
    unreal.SystemLibrary.execute_console_command(world,'t.MaxFPS 60');callback=unreal.register_slate_post_tick_callback(tick);unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()
except Exception:finish(traceback.format_exc())
