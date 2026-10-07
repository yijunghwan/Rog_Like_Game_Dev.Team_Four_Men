"""Reproduce N001 with the saved test gun and capture its actual rendered pixels."""
import ast,json,os,re,sys,time,traceback
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import bind_relic_vfx as v
OUT=v.base.PROJECT/'Saved/Relics/vfx_n001_diagnosis_20261007'
TEST_CHAIN=os.environ.get('ROG_RELIC_TEST_KILLED_CHAIN')=='1'
state={'phase':'waiting','checks':[],'started':time.monotonic(),'done':set()}
tree=ast.parse((v.base.PROJECT/'Scripts/Relics/test_relic_response_pie.py').read_text(encoding='utf-8'))
names={'require','close','enum','stat','modifier','hp','damage','heal'}
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'<existing fixtures>','exec'))
def effects():return [a for a in unreal.GameplayStatics.get_all_actors_of_class(state['p'],v.B.generated_class(v.VISUAL)) if a.get_owner()==state['p']]
def acquire(path,player=None):
    loadout=(player or state['p']).get_loadout_component();pending=loadout.begin_loadout_acquisition(unreal.load_asset(path));item,status=loadout.commit_loadout_acquisition(pending.token);require(item is not None,'Acquired '+path);return item
def capture(label):
    rows=[];fx=effects();scene=state['capture'].get_editor_property('capture_component2d')
    scene.clear_show_only_components()
    for a in fx:
        scene.show_only_actor_components(a,False);c=a.get_editor_property('RenderComponent')
        rows.append(dict(id=str(a.get_editor_property('VisualId')),position=str(a.get_actor_location()),frame=c.get_playback_position(),bounds=str(unreal.SystemLibrary.get_component_bounds(c)),hidden=a.get_editor_property('hidden'),visible=c.get_editor_property('visible')))
    scene.capture_scene();state[label]=rows
    state['pending_export']=(label,unreal.GameplayStatics.get_time_seconds(state['p'])+.1)
def finish(ok,error=None):
    if state['phase']=='finished':return
    state['phase']='finished';unreal.unregister_slate_post_tick_callback(callback)
    data={k:val for k,val in state.items() if k in ['checks','direct','gun','camera','gun_result','gun_diagnostic','health','death','dot_count']};data.update(success=ok,error=error)
    (OUT/('killed_chain_pie.json' if TEST_CHAIN else 'render_pie.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.EditorLevelLibrary.editor_end_play();unreal.SystemLibrary.quit_editor()
def tick(delta):
    try:
        if time.monotonic()-state['started']>90:raise RuntimeError('N001 render timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            if unreal.GameplayStatics.get_time_seconds(world)<1:return
            state['p']=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter) if 'n001_probe_player' in list(map(str,a.tags)))
            state['e']=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy) if 'n001_probe_enemy' in list(map(str,a.tags)))
            state['capture']=next(iter(unreal.GameplayStatics.get_all_actors_of_class(world,unreal.SceneCapture2D)))
            state['camera']=dict(rotation=str(state['capture'].get_actor_rotation()),forward=str(state['capture'].get_actor_forward_vector()))
            state['killer']=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter) if 'n131_kill_player' in list(map(str,a.tags)))
            state['victim']=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy) if 'n131_kill_enemy' in list(map(str,a.tags)))
            state['chain_player']=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARPlayerCharacter) if 'chain_player' in list(map(str,a.tags)))
            state['chain_first']=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy) if 'chain_first' in list(map(str,a.tags)))
            state['chain_other']=next(a for a in unreal.GameplayStatics.get_all_actors_of_class(world,unreal.ARBaseEnemy) if 'chain_other' in list(map(str,a.tags)))
            for a in [state['p'],state['e']]:
                a.set_actor_tick_enabled(False);move=a.get_component_by_class(unreal.CharacterMovementComponent);move.disable_movement();move.set_component_tick_enabled(False)
                loc=a.get_actor_location();a.set_actor_location(unreal.Vector(loc.x,loc.y,0),False,True)
                for name in ['PhysicalDefense','MagicDefense','Tenacity']:modifier(a,name,-stat(a,name))
            modifier(state['e'],'MaxHealth',100000-stat(state['e'],'MaxHealth'));heal(state['e'])
            for name in ['AttackPower','SpellPower']:modifier(state['p'],name,30-stat(state['p'],name))
            modifier(state['p'],'Range',50-stat(state['p'],'Range'))
            for a in [state['killer'],state['victim']]:
                a.set_actor_tick_enabled(False);move=a.get_component_by_class(unreal.CharacterMovementComponent);move.disable_movement();move.set_component_tick_enabled(False)
                loc=a.get_actor_location();a.set_actor_location(unreal.Vector(loc.x,loc.y,0),False,True)
                for name in ['PhysicalDefense','MagicDefense','Tenacity']:modifier(a,name,-stat(a,name))
            modifier(state['victim'],'MaxHealth',1-stat(state['victim'],'MaxHealth'));heal(state['victim'])
            for name in ['AttackPower','SpellPower']:modifier(state['killer'],name,30-stat(state['killer'],name))
            unreal.ARResourceBlueprintLibrary.restore_mana(state['killer'],1000,unreal.ARSourceInfo());state['killer'].set_aim_direction(unreal.Vector(1,0,0))
            acquire(v.base.definition_path('N131'),state['killer']);result,_=state['killer'].get_loadout_component().handle_active_relic_slot_input(1,1);require(result.result==unreal.ARRequestResult.SUCCESS,'N131 lethal projectile cast')
            for a in [state['chain_player'],state['chain_first'],state['chain_other']]:
                a.set_actor_tick_enabled(False);move=a.get_component_by_class(unreal.CharacterMovementComponent);move.disable_movement();move.set_component_tick_enabled(False)
                loc=a.get_actor_location();a.set_actor_location(unreal.Vector(loc.x,loc.y,0),False,True)
                for name in ['PhysicalDefense','MagicDefense','Tenacity']:modifier(a,name,-stat(a,name))
            modifier(state['chain_first'],'MaxHealth',1-stat(state['chain_first'],'MaxHealth'));heal(state['chain_first'])
            modifier(state['chain_other'],'MaxHealth',1000-stat(state['chain_other'],'MaxHealth'));heal(state['chain_other'])
            if TEST_CHAIN:
                acquire(v.base.definition_path('N086'),state['chain_player']);damage(state['chain_player'],state['chain_first'],1)
                require(not unreal.SystemLibrary.is_valid(state['chain_first']),'N086 original hit destroys actual BP_TestEnemy');require(hp(state['chain_other'])<1000,'N086 chains after killing original enemy')
            acquire(v.base.definition_path('N001'))
            state['rt']=unreal.RenderingLibrary.create_render_target2d(world,256,256,unreal.TextureRenderTargetFormat.RTF_RGBA8,unreal.LinearColor(0,0,0,1))
            c=state['capture'].get_editor_property('capture_component2d');c.set_editor_property('texture_target',state['rt']);c.set_editor_property('projection_type',unreal.CameraProjectionMode.ORTHOGRAPHIC);c.set_editor_property('ortho_width',240);c.set_editor_property('capture_source',unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR);c.set_editor_property('primitive_render_mode',unreal.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
            state['initial_hp']=hp(state['e']);damage(state['p'],state['e'],1);require(len(effects())==2,'N001 direct hit spawns impact and fire loop')
            state['start']=unreal.GameplayStatics.get_time_seconds(world);state['phase']='running'
        else:
            t=unreal.GameplayStatics.get_time_seconds(world)-state['start']
            if state.get('pending_export') and unreal.GameplayStatics.get_time_seconds(world)>state['pending_export'][1]:
                unreal.RenderingLibrary.export_render_target(state['p'],state['rt'],str(OUT),state['pending_export'][0]+'.png');state['pending_export']=None
            if t>.15 and 'direct' not in state['done']:capture('direct');state['done'].add('direct')
            if t>1.5 and 'death' not in state['done']:
                state['death']=dict(health=hp(state['victim']) if unreal.SystemLibrary.is_valid(state['victim']) else None,player=str(state['killer'].get_actor_location()),enemy=str(state['victim'].get_actor_location()) if unreal.SystemLibrary.is_valid(state['victim']) else None)
                require(not unreal.SystemLibrary.is_valid(state['victim']),'N131 kills and destroys actual BP_TestEnemy');state['done'].add('death')
            if t>3.3 and 'expiry' not in state['done']:
                state['health']=[hp(state['e'])];require(hp(state['e'])<state['initial_hp']-1,'N001 direct DOT damages after shot');require(not effects(),'N001 visuals expire');state['done'].add('expiry')
            if t>4.2 and 'reload' not in state['done']:
                gun=acquire('/Game/Game/Objects/Items/Relics/Active/Test_1_R_A/Data/DA_GUN_R_A');state['p'].set_aim_direction(unreal.Vector(1,0,0));state['p'].set_aim_world_location(state['e'].get_actor_location())
                unreal.ARResourceBlueprintLibrary.restore_mana(state['p'],1000,unreal.ARSourceInfo());unreal.ARResourceBlueprintLibrary.restore_stamina(state['p'],1000,unreal.ARSourceInfo())
                result,_=state['p'].get_loadout_component().handle_active_relic_slot_input(1,1);require(result.result==unreal.ARRequestResult.SUCCESS,'Saved test gun Reload request',str(result));state['done'].add('reload')
            if t>9.5 and 'gun' not in state['done']:
                definition=unreal.load_asset('/Game/Game/Objects/Items/Relics/Active/Test_1_R_A/Data/DA_GUN_R_A');fire=next(s for s in definition.get_editor_property('skill_definitions') if str(s.skill_id)=='Fire')
                result,_=state['p'].get_loadout_component().handle_skill_input(fire.input_tag);state['gun_result']=str(result);require(result.result==unreal.ARRequestResult.SUCCESS,'Saved test gun Fire request',str(result))
                cls=unreal.load_class(None,'/Game/Game/Objects/Items/Relics/Active/Test_1_R_A/Runtime/BP_GUN_Projectile.BP_GUN_Projectile_C')
                state['gun_diagnostic']=dict(projectiles=[dict(position=str(a.get_actor_location()),direction=str(a.get_editor_property('FlightDirection')),distance=a.get_editor_property('RemainingDistance'),speed=a.get_editor_property('BulletSpeed'),root=str(a.root_component),collision=str(a.root_component.get_collision_enabled())) for a in unreal.GameplayStatics.get_all_actors_of_class(state['p'],cls)])
                state['done'].add('gun')
            if t>10.2 and 'gun_capture' not in state['done']:capture('gun');state['done'].add('gun_capture')
            if t>11.6:
                state['health'].append(hp(state['e']))
                require(any(str(a.get_editor_property('VisualId'))=='FX_Shared_dotFire' for a in effects()),'Saved test gun triggers N001 fire loop');finish(True)
    except Exception:finish(False,traceback.format_exc())
callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    v.make_visual();unreal.EditorLoadingAndSavingUtils.new_blank_map(False);level=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    a=level.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Tests/Player/BP_test_Player.BP_test_Player_C'),unreal.Vector(0,0,300));a.tags=['n001_probe_player']
    a=level.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Test_1/BP_TestEnemy.BP_TestEnemy_C'),unreal.Vector(300,0,300));a.tags=['n001_probe_enemy']
    a=level.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(2000,0,300));a.tags=['n131_kill_player']
    a=level.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Test_1/BP_TestEnemy.BP_TestEnemy_C'),unreal.Vector(2300,0,300));a.tags=['n131_kill_enemy']
    a=level.spawn_actor_from_class(unreal.ARPlayerCharacter,unreal.Vector(4000,0,300));a.tags=['chain_player']
    for i,key in enumerate(['chain_first','chain_other']):
        a=level.spawn_actor_from_class(unreal.load_class(None,'/Game/Game/Objects/Characters/Enemies/Test_1/BP_TestEnemy.BP_TestEnemy_C'),unreal.Vector(4100+i*100,0,300));a.tags=[key]
    camera=level.spawn_actor_from_class(unreal.SceneCapture2D,unreal.Vector(300,0,700),unreal.Rotator(pitch=-90,yaw=0,roll=0))
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:finish(False,traceback.format_exc())
