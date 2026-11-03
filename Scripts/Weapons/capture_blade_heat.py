"""Render the actual weapon heat material at native-aligned pixels; never save game assets."""
import hashlib,json,time,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();ROOT='/Game/Game/Art/Items/Weapons/Excalibur'
AFTER='-HeatAfter' in unreal.SystemLibrary.get_command_line();OUT=P/'Saved/BladeHeat_20261030'/('After' if AFTER else 'Before');OUT.mkdir(parents=True,exist_ok=True)
S={'phase':'startup','wall':time.monotonic(),'i':-1,'frames':0,'captures':[]};callback=None
NAMES=[('Excalibur','excalibur_v18_wide_fuller_32x64'),('Caliburn','caliburn_v19_white_center_32x64'),('SealedCaliburn','sealed_caliburn_v03_caliburn_palette_32x64')]
before={str(q.relative_to(P)):hashlib.sha256(q.read_bytes()).hexdigest() for root in ['Content','Source','Config'] for q in (P/root).rglob('*') if q.is_file()}
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
def prop(o,n):return o.get_editor_property(n)
def put(o,n,v):o.set_editor_property(n,v)
def finish(error=None):
    if S['phase']=='done':return
    changed=[q for q,h in before.items() if hashlib.sha256((P/q).read_bytes()).hexdigest()!=h]
    if changed:error=(error or'')+' Game file changes '+str(changed)
    S['phase']='done';(OUT/'render.json').write_text(json.dumps(dict(success=error is None,error=error,captures=S['captures'],game_files_saved=len(changed)),ensure_ascii=False,indent=2),encoding='utf8')
    if callback:unreal.unregister_slate_post_tick_callback(callback)
    if 'capture' in S:S['capture'].set_editor_property('texture_target',None);unreal.RenderingLibrary.release_render_target2d(S['target'])
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play();S['shutdown_start']=time.monotonic()
    def shutdown(dt):
        if time.monotonic()-S['shutdown_start']<.6:return
        unreal.unregister_slate_post_tick_callback(S['shutdown']);unreal.SystemLibrary.quit_editor()
    S['shutdown']=unreal.register_slate_post_tick_callback(shutdown)
def next_case():
    S['i']+=1
    if S['i']>=6:finish();return
    index,hot=divmod(S['i'],2);key,stem=NAMES[index];sprite=unreal.load_asset(ROOT+'/Sprites/S_'+stem);S['sprite'].set_sprite(sprite)
    if S['sprite'].get_sprite()!=sprite:raise RuntimeError('Sprite swap failed '+key)
    material=S['sprite'].create_dynamic_material_instance(0,unreal.load_asset(ROOT+'/Materials/M_Excalibur_Blade'));S['material']=material
    for n,v in [('Heat',float(hot)),('RuneLevel',0),('RunePulse',.75),('TipLimit',1)]:material.set_scalar_parameter_value(n,v)
    S.update(label=key+('_hot' if hot else '_cold'),phase='warmup',start=time.monotonic(),frames=0)
def tick(dt):
    try:
        if S['phase']=='done':return
        if time.monotonic()-S['wall']>120:raise RuntimeError('Timeout '+S['phase'])
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if S['phase']=='startup':
            actor=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.PaperSpriteActor)[0];sprite=actor.get_component_by_class(unreal.PaperSpriteComponent);c=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D)[0].get_component_by_class(unreal.SceneCaptureComponent2D)
            target=unreal.RenderingLibrary.create_render_target2d(world,320,640,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB,unreal.LinearColor(0,0,0,1),False,False)
            for k,v in dict(texture_target=target,projection_type=unreal.CameraProjectionMode.ORTHOGRAPHIC,ortho_width=100,capture_source=unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR,capture_every_frame=False,capture_on_movement=False,primitive_render_mode=unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST).items():put(c,k,v)
            flags=[]
            for n in ['AntiAliasing','TemporalAA','MotionBlur','Bloom','EyeAdaptation','PostProcessing']:
                f=unreal.EngineShowFlagsSetting();put(f,'show_flag_name',n);put(f,'enabled',False);flags.append(f)
            put(c,'show_flag_settings',flags);c.clear_show_only_components();c.show_only_actor_components(actor);S.update(world=world,sprite=sprite,capture=c,target=target);next_case();return
        if S['phase']=='warmup':
            S['capture'].capture_scene()
            if time.monotonic()-S['start']<1.25:return
            S['frames']+=1
            if S['frames']<4:return
            unreal.RenderingLibrary.export_render_target(world,S['target'],str(OUT),S['label']+'.png');S['captures'].append(S['label']+'.png');next_case()
    except Exception:finish(traceback.format_exc())
try:
    if not AFTER:
        mat=unreal.load_asset(ROOT+'/Materials/M_Excalibur_Blade');M=unreal.MaterialEditingLibrary;nodes=[];seen=set();pending=[M.get_material_property_input_node(mat,p) for p in [unreal.MaterialProperty.MP_EMISSIVE_COLOR,unreal.MaterialProperty.MP_OPACITY]]
        while pending:
            n=pending.pop()
            if not n or n.get_path_name() in seen:continue
            seen.add(n.get_path_name());nodes.append(n);pending.extend(M.get_inputs_for_material_expression(mat,n))
        heat=next(n for n in nodes if n.get_class().get_name()=='MaterialExpressionScalarParameter' and str(n.get_editor_property('parameter_name'))=='Heat')
        masked=next(n for n in nodes if heat in M.get_inputs_for_material_expression(mat,n));consumers=[n for n in nodes if masked in M.get_inputs_for_material_expression(mat,n)]
        # The saved shader is never reverted: bypass the new gate only in this process.
        if len(consumers)==1 and masked.get_class().get_name()=='MaterialExpressionMultiply':
            if not M.connect_material_expressions(heat,'',consumers[0],'A'):raise RuntimeError('Legacy heat preview')
            M.recompile_material(mat)
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False);actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor=actors.spawn_actor_from_class(unreal.PaperSpriteActor,unreal.Vector(0,65.625,0),unreal.Rotator(roll=90));actor.set_actor_hidden_in_game(False);actor.set_actor_scale3d(unreal.Vector(3.125,3.125,3.125));component=actor.get_component_by_class(unreal.PaperSpriteComponent);component.set_mobility(unreal.ComponentMobility.MOVABLE);component.set_visibility(True,True);component.set_hidden_in_game(False,True);component.set_sprite(unreal.load_asset(ROOT+'/Sprites/S_excalibur_v18_wide_fuller_32x64'))
    actors.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(0,0,500),unreal.Rotator(pitch=-90,yaw=-90))
    callback=unreal.register_slate_post_tick_callback(tick);unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()
except Exception:finish(traceback.format_exc())
