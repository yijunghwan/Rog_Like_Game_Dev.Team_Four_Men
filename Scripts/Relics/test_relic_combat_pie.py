"""Exercise saved batch-3 relic BPs through public AR APIs in an unsaved PIE map."""
import json
from pathlib import Path
import time
import traceback
import unreal

import sys
sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
import create_relic_batch as relic_base

state = {"started": time.monotonic(), "phase": "waiting", "checks": [], "done": set()}
REPORT = Path(unreal.Paths.project_dir()) / "Saved/Relics/batch3_pie.json"


def require(condition, label, detail=None):
    state["checks"].append({"check": label, "passed": bool(condition), "detail": detail})
    unreal.log("RELIC_COMBAT_PIE " + label + " " + str(detail) + " " + str(condition))
    if not condition:
        raise RuntimeError(label + ": " + str(detail))


def close(actual, expected, label):
    require(abs(actual - expected) < 0.002, label, [actual, expected])


def acquire(actor, key):
    definition = unreal.load_asset(relic_base.definition_path(key))
    pending = actor.get_loadout_component().begin_loadout_acquisition(definition)
    instance, status = actor.get_loadout_component().commit_loadout_acquisition(pending.token)
    require(instance is not None, key + " acquired", str(status))
    return instance


def modifier(actor, stat, amount):
    spec = unreal.ARStatModifierSpec()
    spec.set_editor_property("stat_type", stat)
    spec.set_editor_property("value", amount)
    _, success = unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor, spec)
    require(success, "fixture modifier", str(stat))


def damage(attacker, target, amount, on_hit=True):
    request = unreal.ARCombatDamageRequest()
    for key, val in {"attacker": attacker, "target": target, "base_damage": amount,
                     "can_crit": False, "apply_absorption": False, "apply_evasion": False,
                     "apply_amplification": False, "ignore_defense": True,
                     "apply_on_hit_effects": on_hit, "ignore_damage_name_interval": True}.items():
        request.set_editor_property(key, val)
    result = unreal.ARCombatBlueprintLibrary.apply_combat_damage(attacker, request)
    require(result.outcome == unreal.ARDamageOutcome.APPLIED, "fixture damage applied")
    return result


def hp(actor):
    return actor.get_health_component().get_current_health()


def shield(actor, amount, duration=-1):
    spec = unreal.ARShieldSpec()
    spec.set_editor_property("amount", amount)
    spec.set_editor_property("duration", duration)
    handle, success, total = unreal.ARResourceBlueprintLibrary.apply_shield(actor, spec)
    require(success, "fixture shield applied", total)
    return handle


def total_shield(actor):
    return actor.get_health_component().get_current_shield()


def groggy(actor):
    return actor.get_component_by_class(unreal.ARStaggerComponent).get_current_groggy()


def move(actor, x, y=0):
    actor.set_actor_location(unreal.Vector(x, y, 0), False, True)


def now():
    return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state["actors"]["groggy"], unreal.ARTimeGroup.WORLD)


def dot_count(actor):
    return state["combat"].get_active_damage_over_time_count(actor)


def rooted(actor):
    return actor.get_status_effect_component().has_status(state["root_tag"])


def cleanup_shield_changed(target, current, delta, handle, reason):
    # Observe the live cleanup notification; do not query destroyed components.
    state["cleanup_shield_changes"].append([float(current), float(delta)])


def finish(success, error=None):
    if state["phase"] == "finished":
        return
    state["phase"] = "finished"
    unreal.unregister_slate_post_tick_callback(callback)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({"success": success, "error": error, "checks": state["checks"]},
                                ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("RELIC_COMBAT_PIE COMPLETE " + str(success))
    unreal.EditorLevelLibrary.editor_end_play()
    unreal.SystemLibrary.quit_editor()


def initial():
    a = state["actors"]
    g = a["groggy_target"]
    state["groggy_max"] = groggy(g)
    require(state["groggy_max"] >= 100, "fixture groggy gauge enabled", state["groggy_max"])
    acquire(a["groggy"], "N007")
    damage(a["groggy"], g, 1)
    close(groggy(g), state["groggy_max"] - 3, "N007 deals additional groggy 3")
    close(hp(g), 99, "N007 adds no HP damage")
    damage(a["groggy"], g, 1)
    damage(a["chain"], g, 1)
    close(groggy(g), state["groggy_max"] - 3, "N007 interval and owner filter")
    damage(a["groggy"], a["groggy_other"], 1, False)
    close(groggy(a["groggy_other"]), state["groggy_max"], "N007 ignores secondary hits")

    p = a["chain"]
    damage(p, a["chain_dead"], 10000, False)
    acquire(p, "N008")
    acquire(p, "N013")
    modifier(p, unreal.ARStatType.CRITICAL_CHANCE, 100)
    modifier(p, unreal.ARStatType.CRITICAL_DAMAGE, 100)
    modifier(p, unreal.ARStatType.ABSORPTION, 100)
    damage(a["chain_far"], p, 30, False)
    damage(p, a["chain_primary"], 1)
    close(hp(a["chain_near"]), 87, "N008 nearest eligible gets floor 13 damage")
    for name in ["chain_far", "chain_blocked", "chain_out"]:
        close(hp(a[name]), 100, "N008 excludes " + name)
    close(hp(p), 70, "N008 secondary does not absorb")
    close(dot_count(a["chain_near"]), 0, "N008 secondary does not trigger N013")
    damage(p, a["chain_primary"], 1)
    close(hp(a["chain_near"]), 87, "N008 five-second interval blocks repeat")

    p, e = a["reflect"], a["reflect_enemy"]
    state["reflect_instance"] = acquire(p, "N011")
    shield(p, 5)
    shield(p, 5)
    damage(e, p, 5, False)
    close(total_shield(p), 5, "N011 requires all shield layers to break")
    close(hp(e), 100, "N011 partial break gives no reflection")
    damage(e, p, 5, False)
    close(hp(e), 76, "N011 full damage break reflects 80 percent")
    shield(p, 10)
    damage(e, p, 10, False)
    close(hp(e), 76, "N011 interval blocks second break")
    handle = shield(p, 5)
    unreal.ARResourceBlueprintLibrary.remove_shield(p, handle)
    damage(e, p, 1, False)
    close(hp(e), 76, "N011 manual removal cannot arm later damage")
    shield(p, 5, 0.5)
    fatal = a["fatal"]
    acquire(fatal, "N011")
    shield(fatal, 5)
    damage(a["fatal_enemy"], fatal, 10000, False)
    close(hp(a["fatal_enemy"]), 100, "N011 owner death gives no reflection")

    for name in ["timer", "cleanup"]:
        state[name + "_instance"] = acquire(a[name], "N012")
        shield(a[name], 5)
        close(total_shield(a[name]), 5, "N012 no immediate acquisition shield " + name)
    state["cleanup_shield_changes"] = []
    a["cleanup"].get_health_component().on_shield_changed.add_callable(cleanup_shield_changed)
    state["dot_instance"] = acquire(a["dot"], "N013")
    damage(a["dot"], a["dot_target"], 1)
    close(dot_count(a["dot_target"]), 1, "N013 starts one DOT")
    damage(a["dot"], a["dot_other"], 1)
    close(dot_count(a["dot_other"]), 0, "N013 five-second interval")
    acquire(a["root"], "N014")
    damage(a["root"], a["root_target"], 1)
    require(rooted(a["root_target"]), "N014 roots ordinary hit")
    damage(a["root"], a["root_other"], 1)
    require(not rooted(a["root_other"]), "N014 interval blocks repeat")


def step(elapsed):
    a = state["actors"]
    done = state["done"]
    if elapsed >= 1.1 and "one" not in done:
        require(not rooted(a["root_target"]), "N014 0.6-second root expires")
        close(total_shield(a["reflect"]), 0, "fixture short shield expires")
        damage(a["reflect_enemy"], a["reflect"], 1, False)
        close(hp(a["reflect_enemy"]), 76, "N011 expiry gives no reflection")
        close(hp(a["dot_target"]), 96, "N013 first tick deals 3")
        state.update(pause_hp=hp(a["dot_target"]), pause_world=now(), pause_started=time.monotonic())
        require(unreal.GameplayStatics.set_game_paused(a["groggy"], True), "pause fixture")
        state["phase"] = "paused"
        done.add("one")
    if elapsed >= 3.2 and "three" not in done:
        damage(a["groggy"], a["groggy_target"], 1)
        close(groggy(a["groggy_target"]), state["groggy_max"] - 6, "N007 ready after 3 seconds")
        done.add("three")
    if elapsed >= 4.3 and "four" not in done:
        close(hp(a["dot_target"]), 87, "N013 four ticks total 12")
        close(dot_count(a["dot_target"]), 0, "N013 expires after four ticks")
        done.add("four")
    if elapsed >= 5.3 and "five" not in done:
        # Empty radius must not consume N008's interval.
        for i, name in enumerate(["chain_near", "chain_far", "chain_blocked", "chain_out"]):
            move(a[name], 73000 + i * 300)
        damage(a["chain"], a["chain_primary"], 1)
        move(a["chain_near"], 70250)
        damage(a["chain"], a["chain_primary"], 1)
        close(hp(a["chain_near"]), 74, "N008 edge 250 works after empty search")
        damage(a["dot"], a["dot_target"], 1)
        close(dot_count(a["dot_target"]), 1, "N013 ready after five seconds")
        a["dot"].destroy_actor()
        close(dot_count(a["dot_target"]), 0, "N013 owner EndPlay clears own DOT")
        require(not state["dot_instance"].is_registered(), "N013 unregisters on owner EndPlay")
        done.add("five")
    if elapsed >= 8.3 and "eight" not in done:
        p, e = a["reflect"], a["reflect_enemy"]
        shield(p, 5)
        damage(e, p, 5, False)
        close(hp(e), 52, "N011 ready after eight seconds")
        # LOS gate plus no consumption on blocked return.
        move(e, 80000, 300)
        shield(p, 5)
        damage(e, p, 5, False)
        close(hp(e), 52, "N011 repeat blocked during interval")
        damage(a["root"], a["root_other"], 1, False)
        require(not rooted(a["root_other"]), "N014 ignores secondary damage")
        damage(a["root"], a["root_target"], 1)
        require(rooted(a["root_target"]), "N014 ready after eight seconds")
        done.add("eight")
    if elapsed >= 9.2 and "nine" not in done:
        require(not rooted(a["root_target"]), "N014 second root also expires")
        done.add("nine")
    if elapsed >= 12.3 and "twelve" not in done:
        for name, x in [("timer", 90000), ("cleanup", 100000)]:
            close(total_shield(a[name]), 5, "N012 skips no-enemy first period " + name)
            move(a[name + "_enemy"], x + 600)
            move(a[name + "_second"], x + 400)
        done.add("twelve")
    if elapsed >= 16.6 and "sixteen" not in done:
        p, e = a["reflect"], a["reflect_enemy"]
        shield(p, 5)
        damage(e, p, 5, False)
        close(hp(e), 52, "N011 obstacle blocks reflection")
        move(e, 80300)
        shield(p, 5)
        damage(e, p, 5, False)
        close(hp(e), 28, "N011 blocked return did not consume interval")
        a["reflect"].destroy_actor()
        require(not state["reflect_instance"].is_registered(), "N011 owner EndPlay unregisters subscriptions")
        done.add("sixteen")
    if elapsed >= 24.3 and "twentyfour" not in done:
        for name in ["timer", "cleanup"]:
            close(total_shield(a[name]), 20, "N012 gives max-HP 15 percent once " + name)
        state["cleanup_shield_changes"].clear()
        a["cleanup"].destroy_actor()
        changes = state["cleanup_shield_changes"]
        require([5.0, -15.0] in changes, "N012 EndPlay removes own shield only", changes)
        require(not state["cleanup_instance"].is_registered(), "N012 unregisters owned timer")
        move(a["timer_enemy"], 90000, 400)
        move(a["timer_second"], 91500)
        done.add("twentyfour")
    if elapsed >= 32.5 and "thirtytwo" not in done:
        close(total_shield(a["timer"]), 5, "N012 own shield expires after eight seconds")
        done.add("thirtytwo")
    if elapsed >= 36.3:
        close(total_shield(a["timer"]), 5, "N012 obstacle blocks next pulse")
        a["timer"].destroy_actor()
        require(not state["timer_instance"].is_registered(), "N012 final owner cleanup")
        finish(True)


def tick(delta):
    try:
        if time.monotonic() - state["started"] > 100:
            raise RuntimeError("PIE startup/test timeout")
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:
            return
        if state["phase"] == "waiting":
            state["actors"] = {str(actor.tags[0]).removeprefix("combat_fixture_"): actor
                               for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor)
                               if len(actor.tags) and str(actor.tags[0]).startswith("combat_fixture_")}
            for actor in state["actors"].values():
                if isinstance(actor, unreal.ARBaseCharacter):
                    actor.set_actor_tick_enabled(False)
                    movement = actor.get_component_by_class(unreal.CharacterMovementComponent)
                    movement.disable_movement()
                    movement.set_component_tick_enabled(False)
                    actor.get_component_by_class(unreal.ARStaggerComponent).set_component_tick_enabled(False)
                    if isinstance(actor, unreal.ARPlayerCharacter):
                        actor.get_stamina_component().set_component_tick_enabled(False)
                        modifier(actor, unreal.ARStatType.ATTACK_POWER, 20)
                        modifier(actor, unreal.ARStatType.SPELL_POWER, 30)
                    else:
                        modifier(actor, unreal.ARStatType.MAX_GROGGY, 100)
                        actor.get_component_by_class(unreal.ARStaggerComponent).reset_groggy_gauge()
            state["combat"] = next(s for s in unreal.ObjectIterator(unreal.ARCombatSubsystem) if s.get_outer() == world)
            root = unreal.GameplayTag()
            require(root.import_text('(TagName="Status.Root")'), "root tag")
            state["root_tag"] = root
            initial()
            state.update(phase="running", start_world=now())
        elif state["phase"] == "paused":
            if time.monotonic() - state["pause_started"] >= 0.8:
                close(hp(state["actors"]["dot_target"]), state["pause_hp"], "N013 DOT pauses with game")
                close(now(), state["pause_world"], "World time stops during pause")
                unreal.GameplayStatics.set_game_paused(state["actors"]["groggy"], False)
                state["phase"] = "running"
        elif state["phase"] == "running":
            step(now() - state["start_world"])
    except Exception:
        finish(False, traceback.format_exc())


def spawn(name, player, x, y=0):
    actor = level.spawn_actor_from_class(unreal.ARPlayerCharacter if player else unreal.ARBaseEnemy,
                                       unreal.Vector(x, y, 0))
    move(actor, x, y)
    actor.tags = ["combat_fixture_" + name]
    if not player:
        actor.get_component_by_class(unreal.ARStaggerComponent).set_editor_property("bUseGroggyGauge", True)
    return actor


def wall(name, x, y, sx, sy):
    actor = level.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, 0))
    move(actor, x, y)
    actor.tags = ["combat_fixture_" + name]
    mesh = actor.static_mesh_component
    mesh.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
    mesh.set_collision_profile_name("BlockAll")
    mesh.set_collision_object_type(unreal.CollisionChannel.cast(20))
    actor.set_actor_scale3d(unreal.Vector(sx, sy, 2))


callback = unreal.register_slate_post_tick_callback(tick)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    level = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for name, x in [("groggy", 60000), ("chain", 69000), ("reflect", 80000),
                    ("fatal", 85000), ("timer", 90000), ("cleanup", 100000),
                    ("dot", 110000), ("root", 120000)]:
        spawn(name, True, x)
    for name, x, y in [
        ("groggy_target", 60300, 0), ("groggy_other", 60600, 0),
        ("chain_primary", 70000, 0), ("chain_near", 70200, 0),
        ("chain_far", 70240, 0), ("chain_out", 70251, 0),
        ("chain_blocked", 70000, 100), ("chain_dead", 69900, 0),
        ("reflect_enemy", 80300, 0), ("fatal_enemy", 85300, 0),
        ("timer_enemy", 91500, 0), ("timer_second", 91800, 0),
        ("cleanup_enemy", 101500, 0), ("cleanup_second", 101800, 0),
        ("dot_target", 110300, 0), ("dot_other", 110600, 0),
        ("root_target", 120300, 0), ("root_other", 120600, 0),
    ]:
        spawn(name, False, x, y)
    wall("chain_wall", 70000, 50, 0.3, 0.25)
    wall("reflect_wall", 80000, 150, 0.5, 0.25)
    wall("timer_wall", 90000, 200, 1, 0.25)
    unreal.EditorLevelLibrary.editor_play_simulate()
    unreal.log("RELIC_COMBAT_PIE starting disposable map")
except Exception:
    finish(False, traceback.format_exc())
