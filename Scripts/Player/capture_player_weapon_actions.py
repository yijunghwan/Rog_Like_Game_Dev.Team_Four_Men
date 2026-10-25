"""GPU samples of actual native Excalibur/body states in an unsaved simulation."""
import json,sys,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/PlayerActionIntegration_20261018/GPU';OUT.mkdir(parents=True,exist_ok=True)
B=unreal.BlueprintEditorLibrary;EX='/Game/Game/Objects/Items/Weapons/Excalibur'
CLS=B.generated_class(unreal.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel'))
S={'phase':'startup','wall':time.monotonic(),'files':[],'case':0};callback=None
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
CASES=[('Idle',None,0,.1),('Slash','MouseLeft',0,.28),('ReverseSlash','MouseLeft',1,.30),('Thrust','MouseLeft',2,.72),('Plant','MouseRight',3,.45),('Charge','Shift',0,1.2),('Roll',None,0,.09)]
fixture=unreal.load_asset(EX+'/RunTime/BP_Excalibur_W')
for n in ['Combo','ComboDeadline','Charges']:B.set_blueprint_variable_instance_editable(fixture,n,True)
B.compile_blueprint(fixture)
def now():return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(S['p'],unreal.ARTimeGroup.PLAYER)
def prop(o,k):return o.get_editor_property(k)
def finish(error=None):
    (OUT/'capture.json').write_text(json.dumps(dict(success=error is None,error=error,captures=S['files'],assetsSaved=False,method='D3D12 SceneCapture actual native weapon input; controlled simulation camera, not user map'),indent=2),encoding='utf-8')
    if callback:unreal.unregister_slate_post_tick_callback(callback)
    unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def begin():
    p=S['p'];rt=S['rt'];name,key,combo,at=CASES[S['case']]
    p.set_actor_location(unreal.Vector(0,0,98),False,True)
    p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
    p.set_aim_world_location(p.get_actor_location()+unreal.Vector(-1000,0,0))
    if key:
        rt.set_editor_property('Combo',combo);rt.set_editor_property('ComboDeadline',now()+10);rt.set_editor_property('Charges',3)
        for sk in ['BasicAttack','KnightSwordsmanship','TorchLight']:rt.set_item_skill_cooldown(sk,0)
        unreal.ARResourceBlueprintLibrary.restore_mana(p,10000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_stamina(p,10000,unreal.ARSourceInfo())
        t=unreal.GameplayTag();t.import_text('(TagName="Input.Skill.'+key+'")');status,group=p.get_loadout_component().handle_skill_input(t)
        if status.result!=unreal.ARRequestResult.SUCCESS:raise RuntimeError('Native input '+key+' '+str(status))
    elif name=='Roll':
        if not p.try_start_roll(False):raise RuntimeError('Native roll rejected')
    S.update(phase='wait',start=now(),at=at,name=name)
def tick(dt):
    try:
        if time.monotonic()-S['wall']>160:raise RuntimeError('GPU timeout '+S['phase'])
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if S['phase']=='startup':
            players=unreal.GameplayStatics.get_all_actors_of_class(world,CLS)
            if not players:return
            p=players[0];S['p']=p
            # No controller mouse updates in this visual fixture; normal BP Tick remains on.
            pending=p.get_loadout_component().begin_loadout_acquisition(unreal.load_asset(EX+'/DA/DA_Excalibur'));rt,status=p.get_loadout_component().commit_loadout_acquisition(pending.token);S['rt']=rt
            if not rt:raise RuntimeError('Weapon acquisition '+str(status))
            camera=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D)[0];capture=camera.get_component_by_class(unreal.SceneCaptureComponent2D)
            target=unreal.RenderingLibrary.create_render_target2d(world,768,768,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(.035,.05,.065,1),False,False)
            S.update(camera=camera,capture=capture,target=target)
            for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=600,capture_every_frame=True,capture_on_movement=False,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():capture.set_editor_property(k,v)
            capture.show_only_actor_components(p,False);capture.show_only_actor_components(prop(rt,'Visual'),False)
            flags=[]
            for name in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
                f=unreal.EngineShowFlagsSetting();f.set_editor_property('show_flag_name',name);f.set_editor_property('enabled',False);flags.append(f)
            capture.set_editor_property('show_flag_settings',flags);begin()
        elif S['phase']=='wait':
            S['camera'].set_actor_location(S['p'].get_actor_location()+unreal.Vector(0,0,1000),False,True)
            if now()-S['start']<S['at']:return
            name=S['name'];p=S['p'];actual=str(prop(p,'VisualMotion'))
            if actual!=name:raise RuntimeError('Expected '+name+' actual '+actual)
            S['saved']=dict(file=name+'.png',motion=actual,frame=prop(p,'VisualFrame'),direction=prop(p,'VisualDirection'))
            # Freeze this disposable world at the actual state, then allow render frames.
            unreal.GameplayStatics.set_game_paused(world,True);S['capture'].capture_scene();S.update(phase='export',renders=0)
        elif S['phase']=='export':
            S['renders']+=1
            if S['renders']<4:return
            unreal.RenderingLibrary.export_render_target(world,S['target'],str(OUT),S['saved']['file'])
            if not(OUT/S['saved']['file']).exists():raise RuntimeError('Missing capture')
            S['files'].append(S['saved']);unreal.GameplayStatics.set_game_paused(world,False)
            S['p'].get_action_component().cancel_actions_by_reason(unreal.ARActionCancelReason.MANUAL)
            S.update(phase='gap',start=now())
        elif S['phase']=='gap':
            if now()-S['start']<1:return
            S['case']+=1
            if S['case']==len(CASES):finish()
            else:begin()
    except Exception:finish(traceback.format_exc())
callback=unreal.register_slate_post_tick_callback(tick)
try:
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    floor=level.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector(0,0,-50));floor.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'));floor.set_actor_scale3d(unreal.Vector(100,100,1))
    level.spawn_actor_from_class(CLS,unreal.Vector(0,0,98))
    level.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,1098),unreal.Rotator(pitch=-90,yaw=0))
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(traceback.format_exc())
