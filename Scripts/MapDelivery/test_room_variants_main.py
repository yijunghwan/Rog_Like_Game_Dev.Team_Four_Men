"""Generate the actual main floor with several seeds in separate transient PIE worlds."""
from collections import Counter
from pathlib import Path
import json
import time
import traceback
import unreal as u

OUT = Path(u.Paths.project_dir()) / 'Saved/RoomVariants_20261107'
LEVEL = u.get_editor_subsystem(u.LevelEditorSubsystem)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
SEEDS = [1, 2, 3, 4, 5, 8]
state = dict(phase='starting', index=0, start=time.monotonic(), checks=[], samples=[], families=set(), busy=False)


def check(ok, text):
    assert ok, text
    state['checks'].append(text)


def start():
    assert LEVEL.load_level('/Game/Game/Maps/Main/LevelTestXY')
    cls = u.load_class(None, '/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C')
    manager = u.GameplayStatics.get_all_actors_of_class(EDITOR.get_editor_world(), cls)[0]
    runtime = manager.get_component_by_class(u.ARMapRuntimeComponent)
    assert runtime.get_editor_property('initial_floor') == u.load_asset('/Game/Game/Maps/Data/Floors/DA_Floor_Example_01')
    if 'default_seed' not in state:
        state['default_seed']=runtime.get_editor_property('initial_seed')
        SEEDS[:]=list(dict.fromkeys([state['default_seed']]+SEEDS))
    runtime.set_editor_property('initial_seed', SEEDS[state['index']])
    LEVEL.editor_request_begin_play()
    state['phase'] = 'playing'


def tick(dt):
    if state['busy']:
        return
    state['busy'] = True
    try:
        if time.monotonic() - state['start'] > 210:
            raise TimeoutError('Main floor generation checks timed out')
        world = EDITOR.get_game_world()
        if state['phase'] == 'starting':
            start()
        elif state['phase'] == 'playing' and world:
            cls = u.load_class(None, '/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C')
            managers = u.GameplayStatics.get_all_actors_of_class(world, cls)
            if not managers:
                return
            runtime = managers[0].get_component_by_class(u.ARMapRuntimeComponent)
            if runtime.is_busy():
                return
            layout = runtime.get_layout()
            if not layout.success:
                raise AssertionError('Actual main floor failed: ' + str(layout.failure))
            seed = SEEDS[state['index']]
            check(len(layout.rooms) == 15, f'시드 {seed}: 기본 층 15개 방')
            groups = runtime.get_current_floor().get_editor_property('groups')
            counts = Counter()
            variants = []
            for room in layout.rooms:
                definition = runtime.get_room_definition_at(room.coord)
                name = str(groups[room.group_index].group_id) if room.group_index >= 0 else 'Start'
                counts[name] += 1
                variants.append(str(definition.variant_id))
                check((definition.allowed_entrances & room.entrance_mask) == room.entrance_mask,
                      f'시드 {seed}: 출입 방향 호환 {definition.variant_id}')
                if name in ['Normal', 'Straight', 'Corner', 'Cliff', 'Trap']:
                    state['families'].add(name)
            for required in runtime.get_current_floor().get_editor_property('requirements'):
                check(counts[str(required.group_id)] >= required.count, f'시드 {seed}: 기존 필수방 {required.group_id}')
            player = u.GameplayStatics.get_player_character(world, 0)
            view = player.get_component_by_class(u.ARRunUIComponent).get_mini_map()
            check(any(n.current and n.visited for n in view.nodes), f'시드 {seed}: 시작 미니맵 표시')
            state['samples'].append(dict(seed=seed, counts=dict(counts), variants=variants))
            LEVEL.editor_request_end_play()
            state['phase'] = 'closing'
        elif state['phase'] == 'closing' and not world:
            state['index'] += 1
            if state['index'] < len(SEEDS):
                state['phase'] = 'starting'
            else:
                check(state['families'] == {'Normal', 'Straight', 'Corner', 'Cliff', 'Trap'}, '여러 시드에서 일반방 5종 모두 무작위 배정')
                check(len({tuple(sorted(s['counts'].items())) for s in state['samples']}) > 1, '종류별 고정 배정 없이 시드별 구성 변화')
                state['phase'] = 'done'
        if state['phase'] == 'done':
            report = {k: state[k] for k in ['checks', 'samples','default_seed']}
            report.update(success=True, families=sorted(state['families']))
            (OUT / 'main-result.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
            u.unregister_slate_post_tick_callback(callback)
            u.EditorPythonScripting.set_keep_python_script_alive(False)
    except Exception:
        (OUT / 'main-result.json').write_text(json.dumps(dict(success=False, error=traceback.format_exc(), samples=state['samples']), ensure_ascii=False, indent=2), encoding='utf-8')
        if world:
            LEVEL.editor_request_end_play()
        u.unregister_slate_post_tick_callback(callback)
        u.EditorPythonScripting.set_keep_python_script_alive(False)
    finally:
        state['busy'] = False


callback = u.register_slate_post_tick_callback(tick)
u.EditorPythonScripting.set_keep_python_script_alive(True)
