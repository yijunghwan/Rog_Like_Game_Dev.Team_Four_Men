"""N002 regression: deleted Goblin, moved/zero origin, range, wall and 4s interval."""
import ast
import json
import re
import sys
import time
import traceback
from pathlib import Path

import unreal

ROOT = Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0, str(ROOT / 'Scripts/Relics'))
import create_relic_batch as base

OUT = ROOT / 'Saved/Relics/n002_snapshot_fix_20261114'
REPORT = OUT / ('before_pie.json' if '--before' in sys.argv else 'pie.json')
state = {'phase': 'waiting', 'checks': [], 'started': time.monotonic(), 'positions': {}, 'items': {}, 'origins': {}}
tree = ast.parse((ROOT / 'Scripts/Relics/test_relic_response_pie.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in
                             {'require', 'close', 'enum', 'stat', 'modifier', 'hp', 'damage', 'heal'}],
                        type_ignores=[]), '<existing relic fixtures>', 'exec'))
CASES = ['retained', 'deleted', 'moved_deleted', 'zero', 'alive', 'no_onhit', 'wall', 'control', 'set']


def visuals(player, uid='N002'):
    cls = unreal.load_class(None, '/Game/Game/Objects/Items/Relics/VFX/BP_RelicVisual.BP_RelicVisual_C')
    return [a for a in unreal.GameplayStatics.get_all_actors_of_class(player, cls)
            if a.get_owner() == player and str(a.get_editor_property('VisualId')) == 'FX_' + uid + '_area']


def destroy_on_death(character, killing_damage):
    if 'moved_deleted' in str(character.tags[0]):
        character.set_actor_location(character.get_actor_location() + unreal.Vector(1000, 0, 0), False, True)
    character.destroy_actor()


def acquire(player, uid):
    loadout = player.get_loadout_component()
    pending = loadout.begin_loadout_acquisition(unreal.load_asset(base.definition_path(uid)))
    item, status = loadout.commit_loadout_acquisition(pending.token)
    require(item is not None, str(player.tags[0]) + ' acquired ' + uid, str(status))
    return item


def initial():
    actors = state['actors']
    for key, actor in actors.items():
        actor.set_actor_tick_enabled(False)
        movement = actor.get_component_by_class(unreal.CharacterMovementComponent)
        movement.disable_movement()
        movement.set_component_tick_enabled(False)
        actor.set_actor_location(unreal.Vector(*state['positions'][key]), False, True)
        for name in ['PhysicalDefense', 'MagicDefense', 'Tenacity']:
            modifier(actor, name, -stat(actor, name))
        modifier(actor, 'MaxHealth', (1000 if key.endswith('.player') or key.startswith('alive.') or
                                      not key.endswith(('.victim', '.second', '.third')) else 1)
                 - stat(actor, 'MaxHealth'))
        heal(actor, 10000)
        if key.endswith(('.victim', '.second', '.third')) and key.split('.')[0] in ['deleted', 'moved_deleted', 'zero', 'no_onhit', 'wall', 'control']:
            actor.get_editor_property('OnCharacterDeath').add_callable(destroy_on_death)
        if isinstance(actor, unreal.ARPlayerCharacter):
            for name in ['AttackPower', 'SpellPower']:
                modifier(actor, name, 30 - stat(actor, name))

    for case in CASES:
        player = actors[case + '.player']
        if case != 'control':
            state['items'][case] = acquire(player, 'N002')
        if case == 'set':
            acquire(player, 'N001')
        victim = actors[case + '.victim']
        origin = victim.get_actor_location()
        state['origins'][case] = origin
        result = damage(player, victim, 1 if case == 'alive' else 100,
                        apply_on_hit_effects=case != 'no_onhit')
        lethal = case != 'alive'
        require(bool(result.get_editor_property('killed_target')) == lethal, case + ' kill result')
        ctx = result.get_editor_property('hit_context')
        require(ctx.get_editor_property('bHasTargetSpatialSnapshot'), case + ' spatial snapshot valid')
        close((ctx.get_editor_property('TargetLocationSnapshot') - origin).length(), 0, case + ' saved origin')
        if case in ['deleted', 'moved_deleted', 'zero', 'no_onhit', 'wall', 'control']:
            require(not unreal.SystemLibrary.is_valid(victim), case + ' real Goblin deleted before hit callback')
        active = case not in ['alive', 'no_onhit', 'control']
        expected = 955 if case == 'set' else 985 if active else 1000
        close(hp(actors[case + '.near']), 1000 if case == 'wall' else expected, case + ' near damage')
        close(hp(actors[case + '.other']), expected, case + ' second nearby enemy')
        close(hp(actors[case + '.edge']), expected, case + ' 150cm inclusive boundary')
        close(hp(actors[case + '.outside']), 970 if case == 'set' else 1000, case + ' beyond 150cm')
        fx = visuals(player)
        require(len(fx) == int(active), case + ' area visual count', len(fx))
        if active:
            visual_delta = fx[0].get_actor_location() - origin
            close((visual_delta.x ** 2 + visual_delta.y ** 2) ** .5, 0, case + ' VFX uses original XY position')

    # Use another kill, not a nonlethal hit, to check the proc interval.
    player = actors['deleted.player']
    actors['deleted.second'].set_actor_location(state['origins']['deleted'], False, True)
    damage(player, actors['deleted.second'], 100)
    close(hp(actors['deleted.near']), 985, 'N002 immediate second kill blocked by cooldown')
    state['wait_start'] = unreal.GameplayStatics.get_time_seconds(player)


def finish(ok, error=None):
    if state['phase'] == 'finished':
        return
    state['phase'] = 'finished'
    unreal.unregister_slate_post_tick_callback(callback)
    REPORT.write_text(json.dumps(dict(success=ok, error=error, checks=state['checks']),
                                 ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.EditorLevelLibrary.editor_end_play()
    unreal.SystemLibrary.quit_editor()


def tick(delta):
    try:
        if time.monotonic() - state['started'] > 50:
            raise RuntimeError('N002 snapshot regression PIE timeout')
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not world:
            return
        if state['phase'] == 'waiting' and unreal.GameplayStatics.get_time_seconds(world) > .7:
            state['actors'] = {str(a.tags[0]).removeprefix('n002snapshot_'): a for a in
                               unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ARBaseCharacter)
                               if a.tags and str(a.tags[0]).startswith('n002snapshot_')}
            initial()
            state['phase'] = 'waiting_cooldown'
        elif state['phase'] == 'waiting_cooldown' and unreal.GameplayStatics.get_time_seconds(world) - state['wait_start'] > 4.1:
            actors = state['actors']
            actors['deleted.third'].set_actor_location(state['origins']['deleted'], False, True)
            damage(actors['deleted.player'], actors['deleted.third'], 100)
            close(hp(actors['deleted.near']), 970, 'N002 rearms after 4 seconds')
            actors['deleted.player'].get_loadout_component().destroy_component(actors['deleted.player'])
            require(not state['items']['deleted'].is_registered(), 'N002 unregisters')
            finish(True)
    except Exception:
        finish(False, traceback.format_exc())


OUT.mkdir(parents=True, exist_ok=True)
callback = unreal.register_slate_post_tick_callback(tick)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    level = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    goblin = unreal.load_class(None, '/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin.BP_Goblin_C')
    assert goblin
    for i, case in enumerate(CASES):
        x = 0 if case == 'zero' else 10000 + i * 4000
        victims = unreal.ARBaseEnemy if case in ['retained', 'alive', 'set'] else goblin
        for role, dx, dy, cls in [('player', -600, 0, unreal.ARPlayerCharacter),
                                  ('victim', 0, 0, victims), ('near', 100, 0, unreal.ARBaseEnemy),
                                  ('other', -100, 0, unreal.ARBaseEnemy), ('edge', 0, 150, unreal.ARBaseEnemy),
                                  ('outside', 0, 151, unreal.ARBaseEnemy)] + (
                [('second', 600, 300, goblin), ('third', 600, -300, goblin)] if case == 'deleted' else []):
            actor = level.spawn_actor_from_class(cls, unreal.Vector(x + dx, dy, 0))
            key = case + '.' + role
            actor.tags = ['n002snapshot_' + key]
            state['positions'][key] = (x + dx, dy, 0)
        if case == 'wall':
            wall = level.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x + 50, 0, 0))
            wall.static_mesh_component.set_static_mesh(unreal.load_asset('/Engine/BasicShapes/Cube'))
            wall.static_mesh_component.set_collision_profile_name('BlockAll')
            wall.static_mesh_component.set_collision_object_type(unreal.CollisionChannel.cast(20))
            wall.set_actor_scale3d(unreal.Vector(.1, .5, 3))
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:
    finish(False, traceback.format_exc())
