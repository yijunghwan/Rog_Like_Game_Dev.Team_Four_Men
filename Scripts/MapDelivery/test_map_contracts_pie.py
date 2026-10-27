"""Editor-only transient fixtures exercise real map contracts. Never saves any asset."""
import json,time,traceback
from pathlib import Path
import unreal

OUT=Path(unreal.Paths.project_saved_dir())/'MapImplementation_20261027'
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
probe=unreal.ARMapRuntimeTestLibrary
state={'started':time.monotonic(),'phase':'waiting','checks':[],'events':[],'deadline':0}
def check(ok,text):
    assert ok,text
    state['checks'].append(text)
def r():return state['runtime']
def e():return r().get_current_host().get_owner().get_component_by_class(unreal.ARMapEncounterComponent)
def alive():return [a for a in unreal.GameplayStatics.get_all_actors_of_class(state['world'],unreal.ARBaseEnemy) if not a.get_health_component().is_dead()]
def drops():return [a for a in unreal.GameplayStatics.get_all_actors_of_class(state['world'],unreal.ARMapPersistentActor) if str(a.get_editor_property('MapRewardKey')).startswith('KillReward/')]
def kill(a):
    req=unreal.ARCombatDamageRequest()
    for k,v in [('Attacker',state['player']),('Target',a),('BaseDamage',1e6),('bGuaranteedHit',True),('bApplyEvasion',False),('bIgnoreDefense',True),('bCanCrit',False),('bApplyOnHitEffects',False),('bApplyGroggyDamage',False)]:req.set_editor_property(k,v)
    unreal.ARCombatBlueprintLibrary.apply_combat_damage(state['world'],req)
def settled():
    for _ in range(100):
        if not r().is_busy():return
        yield .05
    raise RuntimeError('Transition timeout')
def enter_combat():
    edge=r().get_layout().edges[0];start=r().get_context().room_key.coord
    other=edge.b if edge.a==start else edge.a
    delta=(other.x-start.x,other.y-start.y)
    state['direction']=[(0,1),(0,-1),(-1,0),(1,0)].index(delta)
    check(r().request_adjacent_room(r().get_context().room_instance_id,state['direction']).accepted,'Probe combat transition accepted')
    yield from settled();yield .2
def back_and_revisit():
    check(r().request_adjacent_room(r().get_context().room_instance_id,state['direction']^1).accepted,'Leave cleared fixture room')
    yield from settled()
    check(r().request_adjacent_room(r().get_context().room_instance_id,state['direction']).accepted,'Revisit fixture room')
    yield from settled();yield .1
def fixture_actor(id,role,save):
    a=probe.spawn_probe_actor(state['world'],unreal.ARMapPersistentActor,unreal.Transform(location=unreal.Vector(0,100,120)))
    check(a is not None and r().register_room_actor(r().get_context(),a,id,role,save) is not None,'Register '+id)
    return a
def suite():
    for _ in range(100):
        if r().get_floor_number()==1 and not r().is_busy():break
        yield .1
    check(r().get_layout().success and len(r().get_layout().rooms)==2,'Transient two-room contract floor generated')
    room=r().get_current_floor().get_editor_property('Groups')[0].get_editor_property('Candidates')[0].get_editor_property('Room')
    rules=list(room.get_editor_property('SpawnRules'));markers=list(rules[0].get_editor_property('MarkerIds'))
    rules[0].set_editor_property('MarkerIds',['Missing_Probe']);room.set_editor_property('SpawnRules',rules)
    previous=r().get_context().room_instance_id.to_string();previous_actor=r().get_current_host().get_owner();previous_location=state['player'].get_actor_location()
    yield from enter_combat()
    check(r().get_context().room_instance_id.to_string()==previous and r().get_current_host().get_owner()==previous_actor,'Missing marker fails before destroying the original room')
    check((state['player'].get_actor_location()-previous_location).length()<.1 and not r().is_busy(),'Failed preparation restores player placement and releases transition guard')
    rules[0].set_editor_property('MarkerIds',markers);room.set_editor_property('SpawnRules',rules)
    yield from enter_combat()
    source=alive()[0]
    check(source.get_editor_property('bContextReadyOnBegin'),'Enemy receives map context before BeginPlay')
    logical=str(unreal.ARMapBlueprintLibrary.get_actor_map_context(source).source_logical_id)
    source.destroy_actor();yield .2
    check(len(alive())==1 and str(unreal.ARMapBlueprintLibrary.get_actor_map_context(alive()[0]).source_logical_id)==logical,'Unexpected live removal repairs same logical enemy without consuming total quota again')
    check(not drops(),'Unexpected live removal does not award a kill reward')
    source=alive()[0]
    ctx=unreal.ARMapBlueprintLibrary.get_actor_map_context(source)
    check(r().can_use_map_context(ctx),'Active enemy context can be checked by Blueprint before delayed damage')
    pattern=probe.make_child_pattern()
    spec=unreal.ARMapExternalSpawnSpec(context=ctx,source=source,pattern=pattern,rule_id='Child',plan_key='CapacityProbe')
    cap=probe.begin_external(e(),spec)
    check(not cap.success and str(cap.failure.code)=='AtCapacity','External reservation rejects shared alive cap without spawning')
    conflict_pattern=probe.make_child_pattern();conflict_rules=list(conflict_pattern.get_editor_property('Rules'))
    conflict_rules[0].set_editor_property('RuleId','Main');conflict_pattern.set_editor_property('Rules',conflict_rules)
    conflict_spec=unreal.ARMapExternalSpawnSpec(context=ctx,source=source,pattern=conflict_pattern,rule_id='Main',plan_key='ConflictProbe')
    conflict=probe.begin_external(e(),conflict_spec)
    check(not conflict.success and str(conflict.failure.code)=='RuleConflict','Conflicting shared rule is rejected atomically')
    source.set_editor_property('bSpawnOnDeath',True);source.set_editor_property('bDestroySelfOnDeath',True)
    source.set_editor_property('ChildPattern',pattern);source.set_editor_property('ChildDelaySeconds',.35)
    environment=fixture_actor('PersistentSwitch',unreal.ARMapActorRole.ENVIRONMENT,True)
    residue=fixture_actor('TemporaryTrail',unreal.ARMapActorRole.TRANSIENT,False)
    kill(source);yield .05
    check(e().get_pending_spawn_count()==1 and e().is_door_locked(),'Death reservation releases cap=1 and keeps room locked after parent removal')
    unreal.GameplayStatics.set_game_paused(state['world'],True);yield .5
    check(not alive() and e().get_pending_spawn_count()==1,'Pause freezes delayed reinforcement and reservation')
    unreal.GameplayStatics.set_game_paused(state['world'],False);yield .45
    children=alive();check(len(children)==1 and isinstance(children[0],unreal.MapRuntimeProbeChild),'Delayed child survives parent destruction and registers')
    check(len(drops())==1,'Override kill reward creates one managed reward BP')
    check(children[0].get_editor_property('bContextReadyOnBegin'),'External child context is available before BeginPlay')
    child_context=unreal.ARMapBlueprintLibrary.get_actor_map_context(children[0])
    check(str(child_context.wave_id)==str(ctx.wave_id),'Child remains attributed to original wave')
    kill(children[0]);yield .2
    check(e().get_encounter_state()==unreal.ARMapRoomState.CLEARED,'Reserved child death completes encounter exactly once')
    check(not r().can_use_map_context(ctx) and r().can_use_map_context(r().get_context()),'Clear rejects enemy delayed effects while allowing persistent environment context')
    check(unreal.SystemLibrary.is_valid(environment) and not unreal.SystemLibrary.is_valid(residue),'Combat cleanup keeps environment and removes registered residue')
    old=e();stale=probe.begin_external(old,spec)
    check(not stale.success and str(stale.failure.code)=='StaleContext','Completed encounter rejects late spawn request')
    gate=probe.begin_delivery(r(),r().get_context(),'OneReward')
    check(gate.success and not probe.begin_delivery(r(),r().get_context(),'OneReward').success,'Reward delivery is reserved once')
    check(r().report_reward_outcome(gate.handle,True,True),'Applied reward result recorded')
    check(not probe.begin_delivery(r(),r().get_context(),'OneReward').success,'Applied reward cannot be delivered again')
    unknown=probe.begin_delivery(r(),r().get_context(),'UnknownReward')
    check(unknown.success and r().report_reward_outcome(unknown.handle,False,False),'Unknown delivery outcome recorded')
    check(not probe.begin_delivery(r(),r().get_context(),'UnknownReward').success,'Unknown outcome is not silently retried')
    objstate=unreal.ARMapActorState(outer=environment);objstate.set_editor_property('bConsumed',True)
    environment.set_editor_property('State',objstate)
    check(r().record_actor_state_changed(r().get_context()) is not None,'Consumed state captured')
    objstate.set_editor_property('bConsumed',False)
    check(probe.saved_consumed(r(),'PersistentSwitch'),'Captured state is isolated from later content mutation')
    objstate.set_editor_property('bConsumed',True)
    survivor=fixture_actor('SurvivingEnvironment',unreal.ARMapActorRole.ENVIRONMENT,True)
    survivor_state=unreal.ARMapActorState(outer=survivor);survivor_state.set_editor_property('Transform',unreal.Transform(location=unreal.Vector(27,42,120)))
    survivor.set_editor_property('State',survivor_state)
    yield from back_and_revisit()
    actors=unreal.GameplayStatics.get_all_actors_of_class(state['world'],unreal.ARMapPersistentActor)
    ids={str(a.get_component_by_class(unreal.ARMapActorContextComponent).logical_id):a for a in actors}
    check('PersistentSwitch' not in ids,'Consumed dynamic environment is not recreated')
    check('SurvivingEnvironment' in ids and ids['SurvivingEnvironment'].get_editor_property('State').get_editor_property('Version')==1,'Dynamic environment class and state restore on revisit')
    check(len(drops())==1,'Unclaimed kill reward is restored once on revisit')
    probe.collect_test_garbage();yield .1
    check(ids['SurvivingEnvironment'].get_editor_property('State').get_editor_property('Version')==1,'Restored state survives garbage collection')
    yield from back_and_revisit()
    actors=unreal.GameplayStatics.get_all_actors_of_class(state['world'],unreal.ARMapPersistentActor)
    ids=[str(a.get_component_by_class(unreal.ARMapActorContextComponent).logical_id) for a in actors]
    check('PersistentSwitch' not in ids and ids.count('SurvivingEnvironment')==1,'Tombstones and live state survive repeated revisits without duplication')
    check(len(drops())==1,'Repeated revisits do not duplicate kill rewards')
    check(not probe.begin_delivery(r(),r().get_context(),'OneReward').success,'Delivery history survives physical room recreation')
    check(r().request_checkpoint_room(r().get_context().room_instance_id).accepted,'Cleared boss contract permits checkpoint')
    yield from settled()
    check(r().get_context().room_key.checkpoint and r().get_floor_number()==1,'Checkpoint retains floor number')
    check(r().request_next_floor(r().get_context().room_instance_id).accepted,'Transient next-floor request accepted')
    yield from settled()
    check(r().get_floor_number()==2,'Transient DA remains alive across generation and commits floor 2')
    check(unreal.GameplayStatics.get_player_character(state['world'],0)==state['player'],'Contract tests preserve original player')
    yield from enter_combat()
    source=alive()[0];ctx=unreal.ARMapBlueprintLibrary.get_actor_map_context(source)
    kill(source)
    spec=unreal.ARMapExternalSpawnSpec(context=ctx,source=source,pattern=probe.make_child_pattern(),rule_id='Child',plan_key='CancelledProbe',death_triggered=True,reservation_seconds=.12)
    reservation=probe.begin_external(e(),spec)
    check(reservation.success and e().cancel_external_spawn(reservation.handle),'Explicit cancellation returns an unused death reservation')
    check(not e().cancel_external_spawn(reservation.handle),'Repeated reservation cancellation has no second effect')
    spec.set_editor_property('PlanKey','ExpiryProbe');reservation=probe.begin_external(e(),spec)
    check(reservation.success,'Expiry probe is reserved before death callbacks close')
    yield .3
    check(e().get_encounter_state()==unreal.ARMapRoomState.ERROR and str(e().get_editor_property('LastFailure').code)=='ReservationExpired','Unfulfilled required reservation reports an explicit fault')
    check(r().request_encounter_retry(r().get_context().room_instance_id).accepted,'Faulted encounter has an explicit retry path')
    yield from settled();yield .2
    check(len(alive())==1 and e().get_encounter_state()==unreal.ARMapRoomState.COMBAT,'Retry resets execution and reuses frozen wave plan')
    source=alive()[0];source.set_editor_property('bSpawnOnDeath',True);source.set_editor_property('ChildPattern',probe.make_child_pattern(True))
    kill(source);yield .2
    state['events'].append({'immediate_death':str(e().get_encounter_state()),'failure':str(e().get_editor_property('LastFailure')),'accepted':source.get_editor_property('bDeathReservationAccepted'),'source_failure':str(source.get_editor_property('LastProbeFailure')),'children':[{'class':a.get_class().get_name(),'hp':a.get_health_component().get_current_health(),'die_on_begin':a.get_editor_property('bDieOnBeginPlay')} for a in alive()]})
    check(e().get_encounter_state()==unreal.ARMapRoomState.CLEARED and not alive(),'Child death during BeginPlay is counted without a permanent lock')
def finish(ok,error=None):
    state['phase']='ending'
    (OUT/'contracts_pie.json').write_text(json.dumps({'success':ok,'error':error,'checks':state['checks'],'events':state['events'],'elapsed':time.monotonic()-state['started']},indent=2),encoding='utf-8')
    unreal.log('MAP_CONTRACTS_PIE '+str({'success':ok,'checks':len(state['checks']),'error':error}))
    # The loaded editor world is discarded on exit; no level or DA is saved.
    level.editor_request_end_play()
def tick(dt):
    if state.get('busy') or state['phase']=='finished':return
    if state['phase']=='ending':
        if not unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world():
            unreal.unregister_slate_post_tick_callback(callback);state.clear();state['phase']='finished';unreal.SystemLibrary.quit_editor()
        return
    state['busy']=True
    try:
        if time.monotonic()-state['started']>120:raise RuntimeError('Contract timeout')
        world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:return
        if state['phase']=='waiting':
            player=unreal.GameplayStatics.get_player_character(world,0)
            managers=unreal.GameplayStatics.get_all_actors_of_class(world,state['manager_class'])
            if not player or not managers:return
            state.update(world=world,player=player,runtime=managers[0].get_component_by_class(unreal.ARMapRuntimeComponent),phase='testing',suite=suite())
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
    cls=unreal.load_class(None,'/Game/Map/BP_RoomManager.BP_RoomManager_C');state['manager_class']=cls
    world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    manager=unreal.GameplayStatics.get_all_actors_of_class(world,cls)[0]
    er=manager.get_component_by_class(unreal.ARMapRuntimeComponent)
    state.update(editor_runtime=er,original_floor=er.get_editor_property('InitialFloor'))
    er.set_editor_property('InitialFloor',probe.make_contract_floor())
    callback=unreal.register_slate_post_tick_callback(tick)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True);level.editor_request_begin_play()
except Exception:
    (OUT/'contracts_pie.json').write_text(json.dumps({'success':False,'error':traceback.format_exc()},indent=2),encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
