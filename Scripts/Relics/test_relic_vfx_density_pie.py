"""Reuse the VFX PIE suite and render native-density variable-length strips on GPU."""
import json,sys
from pathlib import Path
import unreal
ROOT=Path(unreal.Paths.project_dir());sys.path.insert(0,str(ROOT/'Scripts/Relics'))
import bind_relic_vfx as v
v.OUT=ROOT/'Saved/Relics/density32_20261016'
plans=json.loads((ROOT/'Scripts/Relics/relic_vfx_density.json').read_text(encoding='utf8'))['assets']
source=(ROOT/'Scripts/Relics/test_relic_vfx_pie.py').read_text(encoding='utf8')
setup='''
    for row,plan in enumerate(p for p in plans if p['variable_length']):
        for col,fraction in enumerate([1,.5]):
            image=level.spawn_actor_from_class(unreal.PaperFlipbookActor,unreal.Vector(20000-row*100,-400 if col==0 else 400,0))
            image.tags=['density_'+plan['name']+'_'+str(col)]
            image.set_actor_rotation(unreal.MathLibrary.make_rot_from_xz(unreal.Vector(0,1,0),unreal.Vector(1,0,0)),False)
            image.set_actor_scale3d(unreal.Vector(plan['world_cm'][0]*fraction*.32/plan['width'],1,plan['world_cm'][1]*.32/plan['height']))
            image.set_actor_enable_collision(False)
            component=image.get_component_by_class(unreal.PaperFlipbookComponent)
            component.set_mobility(unreal.ComponentMobility.MOVABLE)
            component.set_flipbook(unreal.load_asset(v.ASSETS[plan['name']]['flipbook']))
            component.set_looping(False);component.set_playback_position(.09,False);component.stop()
    camera=level.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(19700,0,900),unreal.Rotator(pitch=-90,yaw=0,roll=0))
    camera.tags=['density_camera']
'''
source=source.replace('    unreal.EditorLevelLibrary.editor_play_simulate()',setup+'\n    unreal.EditorLevelLibrary.editor_play_simulate()')
ns={'plans':plans};exec(compile(source,str(ROOT/'Scripts/Relics/test_relic_vfx_pie.py'),'exec'),ns)
original=ns['initial'];old_step=ns['step']

def initial():
    original();state=ns['state'];world=state['a']['N010']
    for name,diameter in [('FX_N127_field',600),('FX_N119_field',500),('FX_N078_area',300)]:
        owner='N127' if 'N127' in name else 'N119' if 'N119' in name else 'N078'
        actor=ns['fx'](owner,name)[0]
        ns['close'](actor.get_actor_scale3d().x,1,name+' native width without enlargement')
        ns['close'](actor.get_actor_scale3d().z,1,name+' native height without enlargement')
    actors=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.PaperFlipbookActor)
    probes=[a for a in actors if a.tags and str(a.tags[0]).startswith('density_')]
    ns['require'](len(probes)==14,'Seven variable visuals at full and half length')
    for a in probes:
        component=a.get_component_by_class(unreal.PaperFlipbookComponent)
        ns['require']('M_RelicPixelDensity' in component.get_material(0).get_path_name(),'Runtime density material '+str(a.tags[0]))
    camera=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D) if a.tags and str(a.tags[0])=='density_camera')
    scene=camera.get_editor_property('capture_component2d')
    target=unreal.RenderingLibrary.create_render_target2d(world,1024,512,unreal.TextureRenderTargetFormat.RTF_RGBA8,unreal.LinearColor(0,0,0,1))
    for k,val in [('capture_every_frame',False),('capture_on_movement',False),('texture_target',target),('projection_type',unreal.CameraProjectionMode.ORTHOGRAPHIC),('ortho_width',1600),('capture_source',unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR),('primitive_render_mode',unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)]:scene.set_editor_property(k,val)
    for a in probes:scene.show_only_actor_components(a,False)
    scene.capture_scene();state['density_target']=target;state['density_scene']=scene
    state['density_owner']=state['a']['N010']

def step(t):
    state=ns['state']
    if t>.6 and 'density_capture' not in state['done']:
        state['density_scene'].capture_scene();state['done'].add('density_capture')
    if t>.9 and 'density_export' not in state['done']:
        unreal.RenderingLibrary.export_render_target(state['density_owner'],state['density_target'],str(v.OUT),'variable_lengths_gpu.png');state['done'].add('density_export')
    old_step(t)
ns['initial']=initial;ns['step']=step
