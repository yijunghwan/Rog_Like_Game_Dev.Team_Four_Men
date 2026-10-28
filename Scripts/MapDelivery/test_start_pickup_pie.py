"""Smoke-check the temporary start-room placement and actual mapped F acquisition."""
import json,time,traceback
from pathlib import Path
import unreal
OUT=Path(unreal.Paths.project_saved_dir())/'MapMovement_20261027'
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
state={'phase':'waiting','start':time.monotonic(),'deadline':0,'checks':[],'restore':[]}
pickup_class=unreal.load_class(None,'/Game/Game/Objects/Items/Weapons/Excalibur/BP_Excalibur_Pickup.BP_Excalibur_Pickup_C')

def check(ok,label):
    assert ok,label
    state['checks'].append(label)
def pickups():return unreal.GameplayStatics.get_all_actors_of_class(state['world'],pickup_class)
def move(delta):
    r=state['runtime'];direction=[(0,1),(0,-1),(-1,0),(1,0)].index(delta)
    check(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'Room transition accepted')
    for _ in range(100):
        if not r.is_busy():break
        yield .05
    yield .2
    check(not r.is_busy(),'Room transition finishes')
def suite():
    r=state['runtime'];p=state['player'];loadout=p.get_component_by_class(unreal.ARLoadoutComponent)
    for _ in range(100):
        if r.get_floor_number()>0 and not r.is_busy():break
        yield .05
    yield .2
    check(len(pickups())==1,'Start room has exactly one original Excalibur pickup')
    pickup=pickups()[0];definition=pickup.get_editor_property('ItemDefinition')
    check(definition and definition.get_path_name()=='/Game/Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur.DA_Excalibur','Pickup uses the existing Excalibur definition')
    check(pickup.get_owner()==r.get_current_host().get_owner(),'Pickup is directly owned by the start-room host')
    if 'NullRHI' not in unreal.SystemLibrary.get_command_line():
        yield 1.0;unreal.MapFacilityEditorTestLibrary.capture_screen(str(OUT/'start_pickup_world.png'));yield .1
    position=pickup.get_actor_location();position.x-=60;position.z=p.get_actor_location().z
    p.set_actor_location(position,False,True);yield .2
    interaction=p.get_component_by_class(unreal.ARInteractionComponent);interaction.refresh_interaction_candidate()
    check(interaction.get_current_candidate()==pickup,'Common interaction selects the pickup')
    before=len(loadout.get_loadout_inventory())
    unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],'F',True);yield .06
    unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],'F',False);yield .25
    check(loadout.has_acquired_item_definition(definition),'Mapped F acquires the weapon through the original pickup')
    check(not pickups() and len(loadout.get_loadout_inventory())==before+1,'Successful pickup removes the actor and adds exactly one item')
    for group in r.get_current_floor().get_editor_property('Groups'):
        for candidate in group.get_editor_property('Candidates'):
            room=candidate.get_editor_property('Room')
            if room and room.get_editor_property('bUseCombat'):state['restore'].append(room);room.set_editor_property('bUseCombat',False)
    coord=r.get_context().room_key.coord;edge=next(x for x in r.get_layout().edges if x.a==coord or x.b==coord)
    other=edge.b if edge.a==coord else edge.a;delta=(other.x-coord.x,other.y-coord.y)
    yield from move(delta);check(not pickups(),'Start-only pickup is absent in the neighbour')
    yield from move((-delta[0],-delta[1]));check(len(pickups())==1,'Temporary direct placement recreates one pickup on start-room revisit')
    check(len(loadout.get_loadout_inventory())==before+1,'Room change retains the acquired weapon without granting another')
def finish(ok,error=None):
    state['phase']='ending'
    unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],'F',False)
    for room in state['restore']:room.set_editor_property('bUseCombat',True)
    result={'success':ok,'error':error,'checks':state['checks'],'map':'/Game/Game/Maps/Main/LevelTestXY'}
    (OUT/'start_pickup_pie.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    unreal.log('START_PICKUP_PIE '+str(result));level.editor_request_end_play()
def tick(dt):
    if state.get('busy'):return
    if state['phase']=='ending':
        if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
            unreal.unregister_slate_post_tick_callback(callback);state.clear();unreal.SystemLibrary.quit_editor()
        return
    state['busy']=True
    try:
        if time.monotonic()-state['start']>100:raise RuntimeError('Pickup test timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            managers=unreal.GameplayStatics.get_all_actors_of_class(world,unreal.load_class(None,'/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C'))
            p=unreal.GameplayStatics.get_player_character(world,0)
            if not managers or not p:return
            state.update(world=world,player=p,runtime=managers[0].get_component_by_class(unreal.ARMapRuntimeComponent),phase='testing',suite=suite())
        if time.monotonic()<state['deadline']:return
        state['deadline']=time.monotonic()+next(state['suite'])
    except StopIteration:finish(True)
    except Exception:finish(False,traceback.format_exc())
    finally:state['busy']=False
unreal.EditorLoadingAndSavingUtils.load_map('/Game/Game/Maps/Main/LevelTestXY')
callback=unreal.register_slate_post_tick_callback(tick)
unreal.EditorPythonScripting.set_keep_python_script_alive(True);level.editor_request_begin_play()
