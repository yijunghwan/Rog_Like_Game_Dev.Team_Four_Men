"""Saved BP integration checks in an unsaved PIE map; no character assets edited."""
import json
from pathlib import Path
import time
import traceback
import unreal

import sys
sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
import create_relic_batch as relic_base

state = {"started": time.monotonic(), "phase": "waiting", "checks": []}
REPORT = Path(unreal.Paths.project_dir()) / "Saved/Relics/batch2_sets_ranges_pie.json"


def require(condition, label, detail=None):
    state["checks"].append({"check": label, "passed": bool(condition), "detail": detail})
    unreal.log("RELIC_RANGE " + label + " " + str(detail) + " " + str(condition))
    if not condition:
        raise RuntimeError(label + ": " + str(detail))


def close(actual, expected, label):
    require(abs(actual - expected) < 0.002, label, [actual, expected])


def acquire(player, key):
    definition = unreal.load_asset(relic_base.definition_path(key))
    loadout = player.get_loadout_component()
    pending = loadout.begin_loadout_acquisition(definition)
    instance, status = loadout.commit_loadout_acquisition(pending.token)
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
    require(result.outcome == unreal.ARDamageOutcome.APPLIED, "fixture direct damage applied")
    return result


def hp(actor):
    return actor.get_health_component().get_current_health()


def move(actor, x, y):
    actor.set_actor_location(unreal.Vector(x, y, 0), False, True)


def slow_percent(actor):
    return actor.get_stats_component().get_stat_breakdown(unreal.ARStatType.MOVE_SPEED).additive_percent_total


def now():
    return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state["actors"]["cone"], unreal.ARTimeGroup.WORLD)


def skill(player):
    status, handle = player.get_loadout_component().handle_active_relic_slot_input(1, 1)
    return status


def finish(success, error=None):
    unreal.unregister_slate_post_tick_callback(callback)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps({"success": success, "error": error, "checks": state["checks"]},
                                ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("RELIC_RANGE COMPLETE " + str(success))
    unreal.EditorLevelLibrary.editor_end_play()
    unreal.SystemLibrary.quit_editor()


def tick(delta):
    try:
        if time.monotonic() - state["started"] > 75:
            raise RuntimeError("PIE startup/test timeout")
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:
            return
        if state["phase"] == "waiting":
            actors = {str(actor.tags[0]): actor for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor)
                      if len(actor.tags) and str(actor.tags[0]).startswith("relic_fixture_")}
            actors = {name.removeprefix("relic_fixture_"): actor for name, actor in actors.items()}
            state["actors"] = actors
            for actor in actors.values():
                if isinstance(actor, unreal.ARBaseCharacter):
                    actor.set_actor_tick_enabled(False)
                    movement = actor.get_component_by_class(unreal.CharacterMovementComponent)
                    movement.disable_movement()
                    movement.set_component_tick_enabled(False)
                    if isinstance(actor, unreal.ARPlayerCharacter):
                        actor.get_stamina_component().set_component_tick_enabled(False)
                        modifier(actor, unreal.ARStatType.ATTACK_POWER, 20)
                        modifier(actor, unreal.ARStatType.SPELL_POWER, 30)
            state["combat"] = next(s for s in unreal.ObjectIterator(unreal.ARCombatSubsystem) if s.get_outer() == world)
            root = unreal.GameplayTag()
            require(root.import_text('(TagName="Status.Root")'), "root tag")
            state["root_tag"] = root
            cone = actors["cone"]
            close(actors["cone_wall"].get_actor_location().z, cone.get_actor_location().z,
                  "obstacle fixture shares gameplay plane")
            traced = unreal.SystemLibrary.line_trace_single_for_objects(
                cone, cone.get_actor_location(), actors["blocked"].get_actor_location(),
                [unreal.ObjectTypeQuery.cast(12)], False, [], unreal.DrawDebugTrace.NONE, True)
            require(traced is not None, "ARWorldObstacle fixture blocks ObjectTypeQuery13")
            cone.set_aim_direction(unreal.Vector(1, 0, 0))
            acquire(cone, "N004")
            before = cone.get_mana_component().get_current()
            result = skill(cone)
            require(result.result == unreal.ARRequestResult.SUCCESS, "N004 active request succeeds", str(result))
            close(cone.get_mana_component().get_current(), before - 8, "N004 costs mana 8 once")
            close(cone.get_stamina_component().get_current(), 100, "N004 costs no stamina")
            require(cone.get_action_component().get_active_action_count() == 0, "N004 ends action")
            for key in ["front", "inside", "edge"]:
                close(hp(actors[key]), 73, "N004 cone damage " + key)
                require(actors[key].get_status_effect_component().has_status(root), "N004 roots " + key)
            for key in ["outside", "far", "back", "blocked"]:
                close(hp(actors[key]), 100, "N004 excludes " + key)
                require(not actors[key].get_status_effect_component().has_status(root), "N004 no root " + key)
            before = cone.get_mana_component().get_current()
            result = skill(cone)
            require(result.result != unreal.ARRequestResult.SUCCESS, "N004 cooldown blocks repeat", str(result))
            close(cone.get_mana_component().get_current(), before, "blocked active costs nothing")
            slow_owner = actors["slow"]
            state["slow_instance"] = acquire(slow_owner, "N003")
            damage(slow_owner, actors["slow_target"], 1)
            close(slow_percent(actors["slow_target"]), -10, "N003 alone slows 10 percent")
            close(hp(actors["slow_target"]), 99, "S02 needs equipped N004")
            damage(slow_owner, actors["slow_target"], 1)
            close(slow_percent(actors["slow_target"]), -10, "N003 immediate hit cannot stack")
            expiry = actors["expiry"]
            acquire(expiry, "N004")
            acquire(expiry, "N003")
            damage(expiry, actors["expiry_target"], 1)
            close(hp(actors["expiry_target"]), 81, "S02 adds 60 percent magic once")
            close(slow_percent(actors["expiry_target"]), -25, "N003 plus S02 add to 25 percent")
            damage(expiry, actors["expiry_target"], 1, False)
            close(hp(actors["expiry_target"]), 80, "S02 ignores secondary damage")
            food = actors["food"]
            acquire(food, "N005")
            food.get_mana_component().try_consume(30, unreal.ARSourceInfo())
            food.get_stamina_component().try_consume(30, unreal.ARSourceInfo())
            damage(actors["food_enemy"], food, 30, False)
            damage(food, actors["food_enemy"], 10000)
            close(hp(food), 70, "S03 incomplete gives no health")
            close(food.get_mana_component().get_current(), 70, "S03 incomplete gives no mana")
            close(food.get_stamina_component().get_current(), 76, "N005 works before S03 completion")
            acquire(food, "N006")
            burst = actors["burst"]
            acquire(burst, "N002")
            acquire(burst, "N001")
            acquire(burst, "N005")
            modifier(burst, unreal.ARStatType.CRITICAL_CHANCE, 100)
            modifier(burst, unreal.ARStatType.CRITICAL_DAMAGE, 100)
            modifier(burst, unreal.ARStatType.ABSORPTION, 100)
            damage(actors["burst_dead"], burst, 30, False)
            burst.get_stamina_component().try_consume(30, unreal.ARSourceInfo())
            damage(burst, actors["burst_low"], 90, False)
            damage(burst, actors["burst_dead"], 10000)
            close(hp(actors["burst_near"]), 55, "N002 and S01 separate bursts total 150 percent")
            close(hp(actors["burst_outer"]), 70, "S01 reaches 180 cm beyond N002 150 cm")
            close(hp(actors["burst_far"]), 100, "S01 excludes beyond 180 cm")
            close(hp(actors["burst_blocked"]), 100, "both bursts blocked by obstacle")
            close(hp(burst), 70, "secondary bursts do not absorb health")
            require(state["combat"].get_active_damage_over_time_count(actors["burst_near"]) == 0,
                    "secondary bursts do not trigger N001 DOT")
            close(burst.get_stamina_component().get_current(), 76, "burst secondary kill gives no extra N005 reward")
            timer_owner = actors["timer"]
            state["timer_instance"] = acquire(timer_owner, "N006")
            timer_owner.get_mana_component().try_consume(30, unreal.ARSourceInfo())
            timer_owner.get_stamina_component().try_consume(30, unreal.ARSourceInfo())
            state.update(phase="running", start_world=now(), root_checked=False, slow_two=False,
                         slow_three=False, food_checked=False, frost_checked=False, timer_skip=False,
                         timer_pulse=False, active_ready=False)
        elif state["phase"] == "running":
            a = state["actors"]
            elapsed = now() - state["start_world"]
            if elapsed >= 1.15 and not state["root_checked"]:
                require(not a["front"].get_status_effect_component().has_status(state["root_tag"]), "N004 root expires after one second")
                state["root_checked"] = True
            if elapsed >= 2.2 and not state["slow_two"]:
                close(slow_percent(a["expiry_target"]), -15, "after N003 expires S02 15 percent remains")
                food = a["food"]
                damage(food, a["food_second"], 10000)
                close(hp(food), 73, "S03 restores 3 percent max HP")
                close(food.get_mana_component().get_current(), 78, "S03 restores mana 8")
                close(food.get_stamina_component().get_current(), 82, "N005 also restores stamina 6")
                damage(food, a["food_third"], 10000)
                close(hp(food), 73, "S03 independent 4-second interval blocks repeat")
                state["slow_two"] = True
            if elapsed >= 3.2 and not state["slow_three"]:
                close(slow_percent(a["expiry_target"]), 0, "S02 expires after three seconds")
                state["slow_three"] = True
            if elapsed >= 5.2 and not state["frost_checked"]:
                acquire(a["slow"], "N004")
                damage(a["slow"], a["slow_target"], 1)
                close(slow_percent(a["slow_target"]), -25, "acquiring active completes S02 immediately")
                a["slow"].destroy_actor()
                close(slow_percent(a["slow_target"]), 0, "owner EndPlay cleans both slow sources")
                require(not state["slow_instance"].is_registered(), "owner EndPlay unregisters N003")
                state["frost_checked"] = True
            if elapsed >= 8.3 and not state["timer_skip"]:
                close(a["timer"].get_mana_component().get_current(), 70, "N006 skips first period without nearby enemy")
                close(a["timer"].get_stamina_component().get_current(), 70, "N006 no early stamina recovery")
                move(a["timer_enemy"], 20400, 0)
                move(a["timer_second"], 20500, 0)
                state["timer_skip"] = True
            if elapsed >= 16.3 and not state["timer_pulse"]:
                close(a["timer"].get_mana_component().get_current(), 76, "N006 pulse restores mana 6, no banking")
                close(a["timer"].get_stamina_component().get_current(), 76, "N006 pulse occurs once with multiple enemies")
                move(a["timer_enemy"], 20000, 400)
                move(a["timer_second"], 21500, 0)
                state["timer_pulse"] = True
            if elapsed >= 18.3 and not state["active_ready"]:
                a["cone"].set_aim_direction(unreal.Vector(0, 1, 0))
                before = a["cone"].get_mana_component().get_current()
                result = skill(a["cone"])
                require(result.result == unreal.ARRequestResult.SUCCESS, "N004 ready after 18 seconds", str(result))
                close(a["cone"].get_mana_component().get_current(), before - 8, "N004 second cast costs mana 8")
                require(a["cone"].get_action_component().get_active_action_count() == 0, "N004 empty cone also ends action")
                state["active_ready"] = True
            if elapsed >= 24.3:
                close(a["timer"].get_mana_component().get_current(), 76, "N006 obstacle blocks next pulse")
                a["timer"].destroy_actor()
                require(not state["timer_instance"].is_registered(), "owner EndPlay unregisters timer relic")
                finish(True)
    except Exception:
        finish(False, traceback.format_exc())


unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
level = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def spawn(name, player, x, y):
    actor = level.spawn_actor_from_class(unreal.ARPlayerCharacter if player else unreal.ARBaseEnemy,
                                       unreal.Vector(x, y, 0))
    actor.set_actor_location(unreal.Vector(x, y, 0), False, True)
    actor.tags = ["relic_fixture_" + name]
    return actor


def wall(name, x, y, sx, sy):
    actor = level.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, 0))
    actor.set_actor_location(unreal.Vector(x, y, 0), False, True)
    actor.tags = ["relic_fixture_" + name]
    component = actor.static_mesh_component
    component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
    component.set_collision_profile_name("BlockAll")
    component.set_collision_object_type(unreal.CollisionChannel.cast(20))  # Config: ECC_GameTraceChannel7 / ARWorldObstacle.
    actor.set_actor_scale3d(unreal.Vector(sx, sy, 2))


for name, x in [("cone", 0), ("food", 10000), ("timer", 20000),
                ("burst", 30000), ("slow", 40000), ("expiry", 50000)]:
    spawn(name, True, x, 0)
for name, x, y in [
    ("front", 300, 0), ("inside", 300, 150), ("edge", 450, 0),
    ("outside", 300, 200), ("far", 451, 0), ("back", -300, 0), ("blocked", 200, -100),
    ("food_enemy", 11000, 0), ("food_second", 11300, 0), ("food_third", 11600, 0),
    ("timer_enemy", 21500, 0), ("timer_second", 21800, 0),
    ("burst_dead", 31000, 0), ("burst_near", 31140, 0), ("burst_outer", 31170, 0),
    ("burst_far", 31181, 0), ("burst_blocked", 31000, 140), ("burst_low", 31000, -140),
    ("slow_target", 40200, 0), ("expiry_target", 50200, 0),
]:
    spawn(name, False, x, y)
wall("cone_wall", 100, -50, 0.25, 0.35)
wall("burst_wall", 31000, 70, 0.35, 0.25)
wall("timer_wall", 20000, 200, 1, 0.25)
callback = unreal.register_slate_post_tick_callback(tick)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
unreal.EditorLevelLibrary.editor_play_simulate()
unreal.log("RELIC_RANGE starting disposable map")
