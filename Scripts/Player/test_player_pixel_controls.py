"""Real PIE: PlayerStart -> configured GameMode -> possessed pawn -> Enhanced Input -> movement.

No map/assets are saved. Does not force movement, set velocity, or enable
run_physics_with_no_controller. Input is injected at Input Action level, not OS keys.
"""
import json, math, time, traceback
from pathlib import Path
import unreal

P = Path(unreal.Paths.project_dir()).resolve()
OUT = P / 'Saved/PlayerMovementFix_20261018'
OUT.mkdir(parents=True, exist_ok=True)
B = unreal.BlueprintEditorLibrary
CLASS = B.generated_class(unreal.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel'))
GM_CLASS = B.generated_class(unreal.load_asset('/Game/Game/Tests/Blueprints/BP_TestPlayer'))
MOVE = unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Move')
ROLL = unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Roll')
CONTEXT = unreal.load_asset('/Game/Game/Tests/Player/IMC_Player')
S = {'phase': 'startup', 'wall': time.monotonic(), 'checks': [], 'directions': []}
CALLBACK = None
unreal.EditorPythonScripting.set_keep_python_script_alive(True)

def check(ok, name):
    if not ok: raise RuntimeError(name)
    S['checks'].append(name)

def vec(v): return [v.x, v.y, v.z]
def now(w): return unreal.GameplayStatics.get_time_seconds(w)
def motion(): return str(S['pawn'].get_editor_property('VisualMotion'))
def inject(action, value): S['input'].inject_input_vector_for_action(action, value, [], [])
def has_context(subsystem):
    result = subsystem.has_mapping_context(CONTEXT)
    # This engine's Python wrapper returns found priority (0 is valid),
    # not a boolean. Other wrappers can return (bool, priority).
    if type(result) is bool: return result
    if type(result) is int: return result >= 0
    if isinstance(result, tuple): return next((v for v in result if type(v) is bool), False)
    return False

def finish(error=None):
    S['phase'] = 'done'
    report = {key: S[key] for key in ['checks', 'directions']}
    report.update(success=error is None, error=error, assetsSaved=False,
                  inputScope='Enhanced Input Action injection, not OS keyboard',
                  initial=S.get('initial'), rollDistance=S.get('roll_distance'), inputSystems=S.get('input_systems'))
    (OUT / 'controls.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if CALLBACK: unreal.unregister_slate_post_tick_callback(CALLBACK)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()
    unreal.SystemLibrary.quit_editor()

def tick(dt):
    try:
        if S['phase'] == 'done': return
        if time.monotonic() - S['wall'] > 90: raise RuntimeError('PIE controls timeout in ' + S['phase'])
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world: return
        if S['phase'] == 'startup':
            pc = unreal.GameplayStatics.get_player_controller(world, 0)
            pawn = unreal.GameplayStatics.get_player_pawn(world, 0)
            if not pc or not pawn: return
            check(pawn.get_class() == CLASS, 'GameMode automatically spawned BP_Player_Pixel')
            check(pawn.get_controller() == pc, 'PlayerController possesses new pawn')
            check(unreal.GameplayStatics.get_game_mode(world).get_class() == GM_CLASS, 'Configured BP_TestPlayer GameMode active')
            movement = pawn.get_component_by_class(unreal.CharacterMovementComponent)
            check(not movement.get_editor_property('run_physics_with_no_controller'), 'Normal possessed physics, no test override')
            check(abs(pawn.get_actor_location().z - 98) < .1, 'Spawned above floor on saved Z98 plane')
            check(movement.get_editor_property('max_walk_speed') == 600, 'Runtime MoveSpeed binding 600')
            S['input_systems'] = [{'path': o.get_path_name(), 'mappingResult': repr(o.has_mapping_context(CONTEXT))} for o in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem) if not o.get_name().startswith('Default__')]
            systems = [o for o in unreal.ObjectIterator(unreal.EnhancedInputLocalPlayerSubsystem)
                       if not o.get_name().startswith('Default__') and has_context(o)]
            check(len(systems) == 1, 'Controller registered IMC_Player on local player')
            S.update(pawn=pawn, input=systems[0], start=now(world), phase='settle',
                     initial={'pawn': pawn.get_path_name(), 'controller': pc.get_class().get_path_name(),
                              'position': vec(pawn.get_actor_location()), 'plane': vec(movement.get_editor_property('plane_constraint_origin'))})
        elif S['phase'] == 'settle':
            if now(world) - S['start'] < .3: return
            check(motion() == 'Idle', 'Idle at rest')
            S.update(phase='move', index=0, start=now(world), origin=S['pawn'].get_actor_location(), saw_run=False)
        elif S['phase'] == 'move':
            i = S['index']; angle = i * math.pi / 4
            direction = unreal.Vector(math.sin(angle), math.cos(angle), 0)
            inject(MOVE, direction)
            S['saw_run'] |= motion() == 'Run'
            if now(world) - S['start'] < .45: return
            delta = S['pawn'].get_actor_location() - S['origin']
            projected = delta.x * direction.y + delta.y * direction.x
            check(projected > 30, 'Input direction moves actor ' + str(i))
            check(S['saw_run'], 'Actual input/velocity produces Run ' + str(i))
            check(abs(S['pawn'].get_actor_location().z - 98) < .1, 'Floor height stable ' + str(i))
            S['directions'].append({'index': i, 'input': vec(direction), 'displacement': vec(delta), 'projected': projected})
            S.update(phase='stop', start=now(world))
        elif S['phase'] == 'stop':
            if now(world) - S['start'] < .4: return
            check(motion() == 'Idle', 'Input release returns Idle ' + str(S['index']))
            if S['index'] < 7:
                S.update(phase='move', index=S['index']+1, start=now(world), origin=S['pawn'].get_actor_location(), saw_run=False)
            else:
                S.update(phase='roll', start=now(world), origin=S['pawn'].get_actor_location(), saw_roll=False, pressed=False)
        elif S['phase'] == 'roll':
            if not S['pressed']:
                inject(ROLL, unreal.Vector(1, 0, 0)); S['pressed'] = True
            S['saw_roll'] |= bool(S['pawn'].get_editor_property('RollVisualActive'))
            # Enhanced Input is consumed on the next frame; allow the current stat-based roll plus input/tick latency.
            if now(world) - S['start'] < S['pawn'].get_calculated_roll_duration() + .2: return
            delta = S['pawn'].get_actor_location() - S['origin']
            S['roll_distance'] = math.hypot(delta.x, delta.y)
            check(S['saw_roll'], 'Roll Input Action starts native roll and body animation')
            check(S['roll_distance'] > 50, 'Roll physically moves player')
            check(not S['pawn'].get_editor_property('RollVisualActive'), 'Roll normally completes')
            finish()
    except Exception: finish(traceback.format_exc())

CALLBACK = unreal.register_slate_post_tick_callback(tick)
try:
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    level = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    floor = level.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -50))
    floor.get_component_by_class(unreal.StaticMeshComponent).set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'))
    floor.set_actor_scale3d(unreal.Vector(100, 100, 1))
    level.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(0, 0, 98))
    editor_world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    settings = unreal.GameplayStatics.get_all_actors_of_class(editor_world, unreal.WorldSettings)[0]
    settings.set_editor_property('default_game_mode', GM_CLASS)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()
except Exception: finish(traceback.format_exc())
