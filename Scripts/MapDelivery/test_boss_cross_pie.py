"""Cold-load and play the saved five-room map through real map requests."""
from pathlib import Path
import json
import gc
import math
import time
import traceback
import unreal as u

OUT = Path(u.Paths.project_dir()).resolve() / 'Saved/BossCrossTest_20261117'
ROOT = '/Game/Game/Tests'
MAP = ROOT + '/Maps/L_BossCrossTest'
LEVEL = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
state = dict(start=time.monotonic(), phase='waiting', checks=[], visits=[], busy=False, deadline=0.)

def check(ok, message):
    assert ok, message
    state['checks'].append(message)

def runtime():
    return state['runtime']

def encounter():
    return runtime().get_current_host().get_owner().get_component_by_class(u.ARMapEncounterComponent)

def coord(point):
    return point.x, point.y

def settled():
    for _ in range(160):
        if not runtime().is_busy():
            return
        yield .05
    raise RuntimeError('Map request did not settle')

def move(target):
    current = coord(runtime().get_context().room_key.coord)
    delta = target[0] - current[0], target[1] - current[1]
    direction = [(0, 1), (0, -1), (-1, 0), (1, 0)].index(delta)
    result = runtime().request_adjacent_room(runtime().get_context().room_instance_id, direction)
    check(result.accepted, 'Connected room request accepted: ' + str(target))
    yield from settled()
    check(coord(runtime().get_context().room_key.coord) == target, 'Entered requested room: ' + str(target))
    yield .03

def kill(target):
    request = u.ARCombatDamageRequest()
    for key, value in {'Attacker': state['player'], 'Target': target, 'BaseDamage': 10000000.,
        'bGuaranteedHit': True, 'bApplyEvasion': False, 'bIgnoreDefense': True,
        'bIgnoreShield': True, 'bCanCrit': False, 'bApplyOnHitEffects': False,
        'bApplyGroggyDamage': False, 'bApplyAmplification': False}.items():
        request.set_editor_property(key, value)
    u.ARCombatBlueprintLibrary.apply_combat_damage(state['world'], request)

def suite():
    for _ in range(160):
        if runtime().get_current_host() and not runtime().is_busy():
            break
        yield .05
    r = runtime()
    floor = r.get_current_floor()
    check(floor.get_path_name().split('.')[0] == ROOT + '/Data/DA_Floor_BossCrossTest', 'Saved map starts its isolated test floor')
    check(coord(r.get_context().room_key.coord) == (0, 0), 'Player starts in the center room')
    layout = r.get_layout()
    expected_coords = {(0, 0), (0, 1), (0, -1), (-1, 0), (1, 0)}
    check(len(layout.rooms) == 5 and {coord(x.coord) for x in layout.rooms} == expected_coords, 'Exactly five rooms form a cross')
    check(len(layout.edges) == 4 and all((0, 0) in (coord(e.a), coord(e.b)) for e in layout.edges), 'Four direct start-to-boss connections only')
    check(all(x.distance == (0 if coord(x.coord) == (0, 0) else 1) for x in layout.rooms), 'Every boss room is at door distance one')
    rooms = [(coord(x.coord), r.get_room_definition_at(x.coord)) for x in layout.rooms if x.distance == 1]
    ids = {str(room.get_editor_property('VariantId')) for _, room in rooms}
    check(ids == {'BossTest_Wolf', 'BossTest_OrkLord', 'BossTest_DungeonCore', 'BossTest_Arthur'}, 'All four boss types occur exactly once')
    check(len(floor.get_editor_property('Requirements')) == 4, 'Each boss room has its own required exact placement')
    state['layout'] = [{'coord': list(c), 'room': str(room.get_editor_property('VariantId'))} for c, room in rooms]
    # Only the runtime test player is protected; saved player/boss balance is untouched.
    state['player'].get_health_component().set_editor_property('bDamageSystemEnabled', False)
    for target, room in sorted(rooms):
        ident = str(room.get_editor_property('VariantId'))
        rules = room.get_editor_property('SpawnRules')
        check(len(rules) == 1 and rules[0].get_editor_property('RequestedCount') == 1
              and rules[0].get_editor_property('MinimumCount') == 1
              and rules[0].get_editor_property('SpawnChance') == 1., ident + ': one guaranteed boss')
        class_ref = rules[0].get_editor_property('Candidates')[0].get_editor_property('EnemyClass')
        class_path = class_ref.get_path_name() if hasattr(class_ref, 'get_path_name') else str(class_ref)
        expected_class = u.load_class(None, class_path)
        check(expected_class is not None, ident + ': original boss class resolves')
        yield from move(target)
        for _ in range(100):
            bosses = [x for x in u.GameplayStatics.get_all_actors_of_class(state['world'], expected_class)
                      if not x.get_health_component().is_dead()]
            if bosses:
                break
            yield .02
        check(len(bosses) == 1, ident + ': exactly one living boss spawned')
        marker_result = r.get_current_host().get_marker('BossCenter')
        # UE Python exposes a bool + one out parameter as out-value-or-None.
        marker_transform = marker_result[1] if isinstance(marker_result, tuple) else marker_result
        check(marker_transform is not None, ident + ': center spawn marker exists')
        center = marker_transform.translation
        origin = r.get_current_host().get_owner().get_actor_location()
        check(abs(center.x - origin.x) < .01 and abs(center.y - origin.y) < .01,
              ident + ': marker is exactly at room center')
        position = bosses[0].get_actor_location()
        offset = math.hypot(position.x - center.x, position.y - center.y)
        check(offset < 60., ident + ': spawned boss starts at center (including first-frame movement)')
        check(encounter().is_door_locked(), ident + ': combat locks the room')
        visit = {'boss': ident, 'coord': list(target), 'initial_xy_offset_cm': offset}
        state['visits'].append(visit)
        until = time.monotonic() + 120
        # The core keeps its real ten-wave behavior. Kill spawned enemies through
        # the normal damage API, wait for its immunity to end, then clear the boss.
        while encounter().get_encounter_state() != u.ARMapRoomState.CLEARED:
            check(encounter().get_encounter_state() != u.ARMapRoomState.ERROR, ident + ': encounter has no fault')
            if time.monotonic() > until:
                raise RuntimeError(ident + ': combat did not clear')
            for enemy in u.GameplayStatics.get_all_actors_of_class(state['world'], u.ARBaseEnemy):
                if u.SystemLibrary.is_valid(enemy) and not enemy.get_health_component().is_dead():
                    kill(enemy)
            yield .2
        check(not encounter().is_door_locked(), ident + ': clearing unlocks the room')
        yield from move((0, 0))
        check(r.get_floor_number() == 1, ident + ': return to start keeps the test floor')
        yield from move(target)
        check(encounter().get_encounter_state() == u.ARMapRoomState.CLEARED, ident + ': cleared state survives revisiting')
        check(not [x for x in u.GameplayStatics.get_all_actors_of_class(state['world'], expected_class)
                   if not x.get_health_component().is_dead()], ident + ': boss does not duplicate on revisit')
        yield from move((0, 0))

def finish(success, error=None):
    state['phase'] = 'ending'
    report = {key: state.get(key) for key in ('checks', 'visits', 'layout')}
    report.update(success=success, error=error, elapsed=time.monotonic() - state['start'],
                  map=MAP, runtime_only_player_protection=True)
    (OUT / 'test.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    LEVEL.editor_request_end_play()

def tick(dt):
    if state['busy']:
        return
    if state['phase'] == 'ending':
        if not EDITOR.get_game_world():
            u.unregister_slate_post_tick_callback(callback)
            # Drop references to the ended PIE world before UE tears down Python.
            # Holding them until interpreter finalization can touch dead UObjects.
            state.clear()
            state['phase'] = 'finished'
            gc.collect()
            u.SystemLibrary.quit_editor()
        return
    state['busy'] = True
    try:
        if time.monotonic() - state['start'] > 300:
            raise RuntimeError('Boss map PIE timeout')
        world = EDITOR.get_game_world()
        if not world:
            return
        if state['phase'] == 'waiting':
            player = u.GameplayStatics.get_player_character(world, 0)
            managers = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None,
                '/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C'))
            if not player or not managers:
                return
            state.update(world=world, player=player, runtime=managers[0].get_component_by_class(u.ARMapRuntimeComponent), phase='testing')
            state['suite'] = suite()
        if time.monotonic() >= state['deadline']:
            state['deadline'] = time.monotonic() + next(state['suite'])
    except StopIteration:
        finish(True)
    except Exception:
        finish(False, traceback.format_exc())
    finally:
        state['busy'] = False

try:
    assert LEVEL.load_level(MAP)
    callback = u.register_slate_post_tick_callback(tick)
    u.EditorPythonScripting.set_keep_python_script_alive(True)
    LEVEL.editor_request_begin_play()
except Exception:
    finish(False, traceback.format_exc())
    u.SystemLibrary.quit_editor()
