"""Real mapped WASD on the floor; diagnostic first, no asset or level saves."""
import json,time,traceback,re
from pathlib import Path
import unreal
OUT=Path(unreal.Paths.project_saved_dir())/'MapMovement_20261027';OUT.mkdir(exist_ok=True)
cmd=unreal.SystemLibrary.get_command_line()
def arg(name,default):
    m=re.search('-'+name+'=([^ ]+)',cmd);return m.group(1).strip('"') if m else default
MAP=arg('MapMovementAsset','/Game/Game/Maps/Main/LevelTestXY')
MANAGER=arg('MapMovementManager','/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C')
NAME=arg('MapMovementName','maps')
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
state={'phase':'waiting','started':time.monotonic(),'deadline':0,'samples':[],'checks':[]}
def vec(v):return [round(v.x,3),round(v.y,3),round(v.z,3)]
def snap(label):
    p=state['player'];m=p.get_component_by_class(unreal.CharacterMovementComponent)
    c=p.get_component_by_class(unreal.ARMovementControlComponent)
    data={'label':label,'location':vec(p.get_actor_location()),'velocity':vec(m.get_editor_property('velocity')),'mode':str(m.get_editor_property('movement_mode')),'can_basic':c.can_basic_move(),'can_all':c.can_move_at_all(),'blocked_input':p.is_gameplay_input_blocked(),'plane':vec(m.get_plane_constraint_origin()),'max_speed':m.get_editor_property('max_walk_speed')}
    try:data['floor']=str(m.get_editor_property('current_floor'))
    except Exception as ex:data['floor_error']=str(ex)
    state['samples'].append(data)
def suite():
    p=state['player'];r=state['runtime']
    for _ in range(100):
        if r and r.get_floor_number()>0 and not r.is_busy():break
        yield .1
    yield .3;snap('initial')
    gate=r.get_current_host().get_owner().get_component_by_class(unreal.ARMapEncounterComponent)
    token=gate.acquire_room_door_lock(r.get_owner(),'MovementProbe')
    if 'NullRHI' not in cmd:
        yield 2.0 # Allow exposure and lit tile materials to settle before visual QA.
        state['scene']=[]
        for actor in unreal.GameplayStatics.get_all_actors_of_class(state['world'],unreal.Actor):
            components=[]
            for component in actor.get_components_by_class(unreal.PrimitiveComponent):
                row={'name':component.get_name(),'class':component.get_class().get_name(),'location':vec(component.get_world_location())}
                for prop in ['visible','hidden_in_game','static_mesh','tile_map','relative_rotation','relative_scale3d']:
                    try:row[prop]=str(component.get_editor_property(prop))
                    except Exception:pass
                try:row['material']=str(component.get_material(0))
                except Exception:pass
                if isinstance(component,unreal.PaperTileMapComponent):
                    tile=component.get_editor_property('tile_map');row['tile_data']={}
                    for prop in ['map_width','map_height','tile_width','tile_height','pixels_per_unreal_unit','tile_layers']:
                        try:row['tile_data'][prop]=str(tile.get_editor_property(prop))
                        except Exception:pass
                    try:row['first_tile']=str(component.get_tile(1,1,0))
                    except Exception as error:row['first_tile']=str(error)
                    row['layers']=[[str(value) for value in unreal.ARMapAuthoringLibrary.describe_properties(layer)] for layer in tile.get_editor_property('tile_layers')]
                components.append(row)
            if components:state['scene'].append({'actor':actor.get_name(),'class':actor.get_class().get_name(),'components':components})
        unreal.MapFacilityEditorTestLibrary.capture_screen(str(OUT/'maps_world.png'));yield .2
    center=p.get_actor_location()
    for key in ['W','A','S','D']:
        m=p.get_component_by_class(unreal.CharacterMovementComponent);m.stop_movement_immediately()
        p.set_actor_location(center,False,True);yield .15
        start=p.get_actor_location();unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],key,True)
        for i in range(6):yield .05;snap(key+str(i))
        unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],key,False);yield .1
        distance=(p.get_actor_location()-start).length()
        state['checks'].append({'key':key,'distance':distance,'moving':distance>60 and m.get_editor_property('movement_mode')==unreal.MovementMode.MOVE_WALKING})
    m.stop_movement_immediately();p.set_actor_location(center,False,True);yield .1
    before=p.get_actor_location();unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],'SpaceBar',True);yield .05
    unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],'SpaceBar',False);yield .8
    distance=(p.get_actor_location()-before).length();snap('after-roll')
    state['checks'].append({'key':'Roll','distance':distance,'moving':distance>100 and m.get_editor_property('movement_mode')==unreal.MovementMode.MOVE_WALKING})
    assert gate.release_room_door_lock(r.get_owner(),token)
    # Disable combat only in this unsaved diagnostic so enemy CC cannot contaminate floor movement.
    state['combat_restore']=[]
    for group in r.get_current_floor().get_editor_property('Groups'):
        for candidate in group.get_editor_property('Candidates'):
            definition=candidate.get_editor_property('Room')
            if definition and definition.get_editor_property('bUseCombat'):
                state['combat_restore'].append(definition);definition.set_editor_property('bUseCombat',False)
    c=r.get_context().room_key.coord
    edge=next(edge for edge in r.get_layout().edges if edge.a==c or edge.b==c)
    other=edge.b if edge.a==c else edge.a;d=(other.x-c.x,other.y-c.y)
    direction=[(0,1),(0,-1),(-1,0),(1,0)].index(d)
    assert r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted
    for _ in range(100):
        if not r.is_busy():break
        yield .05
    yield .2;snap('after-room-entry')
    center=unreal.Vector(0,0,p.get_actor_location().z)
    for key in ['W','A','S','D']:
        m.stop_movement_immediately();p.set_actor_location(center,False,True);yield .1
        before=p.get_actor_location();unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],key,True);yield .35
        unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],key,False);yield .1
        distance=(p.get_actor_location()-before).length();snap('room-'+key)
        state['checks'].append({'key':'Room-'+key,'distance':distance,'moving':distance>60 and m.get_editor_property('movement_mode')==unreal.MovementMode.MOVE_WALKING})
    snap('complete')
def finish(ok,error=None):
    state['phase']='ending'
    for k in ['W','A','S','D']:unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],k,False)
    result={k:state.get(k) for k in ['samples','checks','scene']};result.update(success=ok,error=error,map=MAP)
    (OUT/(NAME+'.json')).write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
    unreal.log('MAP_MOVEMENT '+str({'success':ok,'checks':state['checks'],'error':error}))
    for definition in state.get('combat_restore',[]):definition.set_editor_property('bUseCombat',True)
    level.editor_request_end_play()
def tick(dt):
    if state.get('busy') or state['phase']=='finished':return
    if state['phase']=='ending':
        if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
            unreal.unregister_slate_post_tick_callback(callback);state.clear();state['phase']='finished';unreal.SystemLibrary.quit_editor()
        return
    state['busy']=True
    try:
        if time.monotonic()-state['started']>100:raise RuntimeError('Movement probe timeout')
        w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not w:return
        if state['phase']=='waiting':
            p=unreal.GameplayStatics.get_player_character(w,0)
            managers=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.load_class(None,MANAGER))
            if not p or not managers:return
            state.update(world=w,player=p,runtime=managers[0].get_component_by_class(unreal.ARMapRuntimeComponent),phase='testing',suite=suite())
        if time.monotonic()<state['deadline']:return
        state['deadline']=time.monotonic()+next(state['suite'])
    except StopIteration:finish(all(x['moving'] for x in state['checks']))
    except Exception:finish(False,traceback.format_exc())
    finally:state['busy']=False
try:
    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    if MAP=='/Game/LevelTestXY':
        descs=unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
        if isinstance(descs,tuple):descs=next(v for v in descs if not isinstance(v,bool))
        if descs:unreal.WorldPartitionBlueprintLibrary.load_actors([d.guid for d in descs])
    callback=unreal.register_slate_post_tick_callback(tick);unreal.EditorPythonScripting.set_keep_python_script_alive(True);level.editor_request_begin_play()
except Exception:
    (OUT/(NAME+'.json')).write_text(json.dumps({'success':False,'error':traceback.format_exc()}),encoding='utf-8');unreal.SystemLibrary.quit_editor()
