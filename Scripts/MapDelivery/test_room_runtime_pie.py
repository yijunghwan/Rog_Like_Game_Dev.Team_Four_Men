"""Real PIE regression. Runtime-only operations; never saves the level or gameplay DAs."""
import json, time, traceback
from pathlib import Path
import unreal

OUT=Path(unreal.Paths.project_saved_dir())/'MapImplementation_20261027'
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
state={'started':time.monotonic(),'phase':'waiting','checks':[],'events':[],'deadline':0}

def check(ok,text):
    assert ok,text
    state['checks'].append(text)
def prop(obj,key):return obj.get_editor_property(key)
def runtime():return state['runtime']
def enemies():return unreal.GameplayStatics.get_all_actors_of_class(state['world'],unreal.ARBaseEnemy)
def alive():return [e for e in enemies() if not e.get_health_component().is_dead()]
def encounter():return runtime().get_current_host().get_owner().get_component_by_class(unreal.ARMapEncounterComponent)
def kill(enemy):
    req=unreal.ARCombatDamageRequest()
    for key,value in [('Attacker',state['player']),('Target',enemy),('BaseDamage',1000000.0),('bGuaranteedHit',True),('bApplyEvasion',False),('bIgnoreDefense',True),('bIgnoreShield',True),('bCanCrit',False),('bApplyOnHitEffects',False),('bApplyGroggyDamage',False),('bApplyAmplification',False)]:req.set_editor_property(key,value)
    before=enemy.get_health_component().get_current_health()
    result=unreal.ARCombatBlueprintLibrary.apply_combat_damage(state['world'],req)
    state['events'].append({'damage':str(result),'health_before':before,'health_after':enemy.get_health_component().get_current_health() if unreal.SystemLibrary.is_valid(enemy) else 'removed'})
    check(not unreal.SystemLibrary.is_valid(enemy) or enemy.get_health_component().is_dead(),'Public damage pipeline confirms enemy death')
def settled():
    for i in range(80):
        if not runtime().is_busy():return
        yield .1
    raise RuntimeError('Transition never settled')
def clear_combat():
    for i in range(100):
        e=encounter()
        if e.get_encounter_state()==unreal.ARMapRoomState.CLEARED:return
        check(e.get_encounter_state()!=unreal.ARMapRoomState.ERROR,'Encounter has no runtime fault')
        for target in alive():kill(target)
        yield .1
    raise RuntimeError('Encounter never cleared')
def visit(coord):
    r=runtime();start=r.get_context().room_key.coord
    def tup(c):return (c.x,c.y)
    graph={tup(v.coord):[] for v in r.get_layout().rooms}
    for e in r.get_layout().edges:graph[tup(e.a)].append(tup(e.b));graph[tup(e.b)].append(tup(e.a))
    queue=[tup(start)];previous={tup(start):None}
    for c in queue:
        for n in graph[c]:
            if n not in previous:previous[n]=c;queue.append(n)
    path=[];c=tup(coord)
    while c!=tup(start):path.append(c);c=previous[c]
    for target in reversed(path):
        yield from clear_combat()
        current=tup(r.get_context().room_key.coord)
        direction=[(0,1),(0,-1),(-1,0),(1,0)].index((target[0]-current[0],target[1]-current[1]))
        check(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'Traversal uses an explicit connected edge')
        yield from settled()
        yield .1
def press_f():
    unreal.MapFacilityEditorTestLibrary.focus_viewport()
    yield .2
    unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],'F',True);yield .1
    unreal.ARMapRuntimeTestLibrary.input_player_key(state['world'],'F',False);yield .25
def snapshot():
    r=runtime();c=r.get_context();h=r.get_current_host()
    return {'floor':r.get_floor_number(),'busy':r.is_busy(),'context':str(c),'room_id':c.room_instance_id.to_string(),'room':h.get_owner().get_path_name() if h else None,'enemies':[a.get_path_name() for a in enemies()]}
def suite():
    r=runtime();p=state['player']
    for i in range(100):
        if r.get_floor_number()==1 and not r.is_busy():break
        yield .1
    state['snapshot']=snapshot()
    check(r.get_floor_number()==1 and r.get_current_host() is not None,'Initial floor starts through the existing manager')
    m=r.get_layout();check(m.success and len(m.rooms)==15,'Floor DA produces fifteen rooms')
    check(len(m.edges)>=14,'Explicit connected edge graph is available')
    ctx=r.get_context();check(ctx.room_key.coord==unreal.IntPoint(0,0),'Existing player begins in start room')
    h=r.get_current_host();check(h.get_owner()==prop(state['manager'],'CurrentRoom'),'Legacy current-room view points at the native host')
    for i,(x,y) in enumerate([(-300,-250),(300,-250),(-300,250),(300,250)],1):
        transform=h.get_marker('Enemy_'+str(i).zfill(2))
        check(transform is not None,'Configured spawn marker exists '+str(i))
        loc=transform.translation
        state['events'].append({'marker':str(i),'location':[loc.x,loc.y,loc.z]})
        check(abs(loc.x-x)<.01 and abs(loc.y-y)<.01 and abs(loc.z-110)<.01,'Stable layout origin preserves spawn marker transform '+str(i))
    check(h.get_owner().get_component_by_class(unreal.ARMapEncounterComponent).get_encounter_state()==unreal.ARMapRoomState.CLEARED,'Start room has no combat lock')
    state['initial_location']=str(p.get_actor_location())
    # Use real edges to choose a neighbor; proximity alone is not a connection.
    start=ctx.room_key.coord
    edge=next(e for e in m.edges if e.a==start or e.b==start)
    other=edge.b if edge.a==start else edge.a
    delta=(other.x-start.x,other.y-start.y)
    direction=[(0,1),(0,-1),(-1,0),(1,0)].index(delta)
    old_id=ctx.room_instance_id
    result=r.request_adjacent_room(old_id,direction)
    check(result.accepted,'Connected door request accepted')
    duplicate=r.request_adjacent_room(old_id,direction)
    check(not duplicate.accepted and str(duplicate.failure.code)=='Busy','Concurrent transition request rejected')
    for i in range(80):
        if not r.is_busy():break
        yield .1
    state['snapshot']=snapshot()
    check(r.get_context().room_key.coord==other,'Connected room switch commits')
    check(r.get_context().room_instance_id.to_string()!=old_id.to_string(),'New physical room receives a new instance ID')
    stale=r.request_adjacent_room(old_id,direction)
    check(not stale.accepted and str(stale.failure.code)=='StaleContext','Old room callbacks are rejected')
    yield .4
    e=encounter()
    check(e.get_encounter_state()==unreal.ARMapRoomState.COMBAT,'Normal room starts configured encounter')
    check(e.get_alive_enemy_count()==2 and e.get_pending_spawn_count()==1,'Third enemy waits outside reservations while alive cap is two')
    locked=r.request_adjacent_room(r.get_context().room_instance_id,direction ^ 1)
    check(not locked.accepted and str(locked.failure.code)=='DoorLocked','Combat blocks normal exit')
    identities=sorted(str(unreal.ARMapBlueprintLibrary.get_actor_map_context(a).source_logical_id) for a in alive())
    check(r.request_safe_return(r.get_context().room_instance_id).accepted,'Exceptional return is a separate request')
    yield from settled()
    check(r.get_context().room_key.coord==start,'Exceptional return reaches safe start room')
    check(not enemies(),'Old encounter actors removed on room exit')
    yield from visit(other)
    yield .2
    check(sorted(str(unreal.ARMapBlueprintLibrary.get_actor_map_context(a).source_logical_id) for a in alive())==identities,'Exceptional retry preserves initial enemy composition and logical IDs')
    e=encounter()
    state['fault_target']=e
    state['fault_callback']=lambda failure:state['events'].append({'fault':str(failure)})
    e.on_encounter_fault.add_callable(state['fault_callback'])
    yield 5.5
    check(e.get_pending_spawn_count()==1 and e.get_encounter_state()==unreal.ARMapRoomState.COMBAT,'Capacity wait is not expired by five-second reservation timeout')
    first=alive()[0];kill(first);yield .4
    state['snapshot']=snapshot()
    state['snapshot'].update(alive=e.get_alive_enemy_count(),pending=e.get_pending_spawn_count(),encounter=str(e.get_encounter_state()))
    check(e.get_alive_enemy_count()==2 and e.get_pending_spawn_count()==0,'Vacated capacity resumes waiting enemy')
    yield from clear_combat()
    e.on_encounter_fault.remove_callable(state.pop('fault_callback'));state.pop('fault_target',None)
    check(not e.is_door_locked(),'All required waves complete and unlock the door')
    check(not enemies(),'Combat cleanup removes corpses as well as live records')
    yield from visit(start)
    yield from visit(other)
    check(encounter().get_encounter_state()==unreal.ARMapRoomState.CLEARED and not enemies(),'Cleared room does not respawn enemies on revisit')
    e=encounter();a=e.acquire_room_door_lock(state['manager'],'Test_A')
    b=e.acquire_room_door_lock(state['manager'],'Test_B')
    check(e.is_door_locked(),'Manual lock can hold a cleared room')
    check(not e.release_room_door_lock(p,b),'Another requester cannot release a door token')
    check(e.release_room_door_lock(state['manager'],b),'Owner can release its token')
    check(e.is_door_locked(),'Remaining independent door token is retained')
    check(e.release_room_door_lock(state['manager'],a) and not e.is_door_locked(),'Door opens after final owner token release')
    unreal.GameplayStatics.set_game_paused(state['world'],True)
    paused=r.request_safe_return(r.get_context().room_instance_id)
    check(not paused.accepted and str(paused.failure.code)=='Paused','Map request rejects pause without releasing another system pause')
    unreal.GameplayStatics.set_game_paused(state['world'],False)
    yield from visit(start)
    current_id=r.get_context().room_instance_id
    current_actor=r.get_current_host().get_owner()
    pending=r.request_adjacent_room(current_id,direction)
    check(pending.accepted and r.cancel_map_request(pending.request_id),'Queued room request can be cancelled before physical switch')
    state['events'].append({'cancel_immediate':snapshot(),'same_actor':current_actor==r.get_current_host().get_owner(),'same_id':current_id.to_string()==r.get_context().room_instance_id.to_string()})
    yield .2
    state['events'].append({'cancel_later':snapshot(),'same_actor':current_actor==r.get_current_host().get_owner(),'same_id':current_id.to_string()==r.get_context().room_instance_id.to_string()})
    check(r.get_context().room_instance_id.to_string()==current_id.to_string() and current_actor==r.get_current_host().get_owner() and not r.is_busy(),'Cancelled request preserves old room and releases busy state')
    # Walk to the boss using the saved logical graph; regular combat is cleared en route.
    types=list(prop(state['manager'],'RoomTypes'));coords=list(prop(state['manager'],'RoomCoords'))
    boss=next(c for c,t in zip(coords,types) if t.value==4)
    yield from visit(boss)
    yield .2
    check(encounter().get_encounter_state()==unreal.ARMapRoomState.COMBAT,'Boss room starts first wave')
    for target in alive():kill(target)
    yield .15
    check(encounter().is_door_locked() and not alive(),'Gap before next wave does not count as room clear')
    yield .6
    check(len(alive())==1,'Second boss wave starts after configured delay')
    yield from clear_combat()
    travel=unreal.GameplayStatics.get_all_actors_of_class(state['world'],unreal.ARMapTravelNPC)
    check(len(travel)==1,'Boss travel NPC survives combat cleanup')
    npc=travel[0];loc=npc.get_actor_location();loc.x+=100;loc.z=p.get_actor_location().z
    p.set_actor_location(loc,False,True);p.get_interaction_component().refresh_interaction_candidate()
    yield .2
    check(p.get_interaction_component().get_current_candidate()==npc,'Travel NPC uses existing player interaction candidate')
    yield from press_f();yield from settled()
    check(r.get_context().room_key.checkpoint and r.get_floor_number()==1,'Mapped F reaches checkpoint without incrementing floor')
    travel=unreal.GameplayStatics.get_all_actors_of_class(state['world'],unreal.ARMapTravelNPC)
    check(len(travel)==1 and prop(travel[0],'bNextFloor'),'Checkpoint contains the next-floor NPC')
    npc=travel[0];loc=npc.get_actor_location();loc.x+=100;loc.z=p.get_actor_location().z
    p.set_actor_location(loc,False,True);p.get_interaction_component().refresh_interaction_candidate()
    yield .2
    yield from press_f();yield from settled()
    check(r.get_floor_number()==2 and not r.get_context().room_key.checkpoint,'Next-floor NPC generates new floor and commits exactly one floor increment')
    check(unreal.GameplayStatics.get_player_character(state['world'],0)==p,'Floor transition preserves the original player object')
    state['snapshot']=snapshot()

def finish(ok,error=None):
    state['phase']='ending'
    (OUT/'runtime_pie.json').write_text(json.dumps({'success':ok,'error':error,'checks':state['checks'],'snapshot':state.get('snapshot'),'events':state['events'],'elapsed':time.monotonic()-state['started']},ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('MAP_RUNTIME_PIE '+str({'success':ok,'checks':len(state['checks']),'error':error}))
    if state.get('request_callback'):runtime().on_request_finished.remove_callable(state['request_callback'])
    if state.get('interaction_callback'):state['player'].get_interaction_component().on_interaction_completed.remove_callable(state['interaction_callback'])
    if state.get('fault_callback') and unreal.SystemLibrary.is_valid(state.get('fault_target')):state['fault_target'].on_encounter_fault.remove_callable(state['fault_callback'])
    level.editor_request_end_play()
def tick(dt):
    if state.get('busy') or state['phase']=='finished':return
    if state['phase']=='ending':
        if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
            unreal.unregister_slate_post_tick_callback(callback);state.clear();state['phase']='finished';unreal.SystemLibrary.quit_editor()
        return
    state['busy']=True
    try:
        if time.monotonic()-state['started']>150:raise RuntimeError('Map PIE timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            player=unreal.GameplayStatics.get_player_character(world,0)
            cls=unreal.load_class(None,'/Game/Map/BP_RoomManager.BP_RoomManager_C')
            managers=unreal.GameplayStatics.get_all_actors_of_class(world,cls)
            if not player or not managers:return
            state.update(world=world,player=player,manager=managers[0],runtime=managers[0].get_component_by_class(unreal.ARMapRuntimeComponent),phase='testing')
            state['request_callback']=lambda id,ok,failure:state['events'].append({'request_complete':ok,'failure':str(failure)})
            state['interaction_callback']=lambda candidate,status:state['events'].append({'interaction':str(candidate),'status':str(status)})
            runtime().on_request_finished.add_callable(state['request_callback'])
            player.get_interaction_component().on_interaction_completed.add_callable(state['interaction_callback'])
            state['suite']=suite()
        if time.monotonic()<state['deadline']:return
        state['deadline']=time.monotonic()+next(state['suite'])
    except StopIteration:finish(True)
    except Exception:finish(False,traceback.format_exc())
    finally:state['busy']=False

try:
    unreal.EditorLoadingAndSavingUtils.load_map('/Game/LevelTestXY')
    descs=unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
    if isinstance(descs,tuple):descs=next(v for v in descs if not isinstance(v,bool))
    unreal.WorldPartitionBlueprintLibrary.load_actors([d.guid for d in descs])
    callback=unreal.register_slate_post_tick_callback(tick)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    level.editor_request_begin_play()
except Exception:
    (OUT/'runtime_pie.json').write_text(json.dumps({'success':False,'error':traceback.format_exc()},ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
