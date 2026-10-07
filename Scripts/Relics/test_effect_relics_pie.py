"""Exercise saved relic BPs in a disposable PIE world, without saving a map.

Run in a separate UnrealEditor-Cmd with -ExecutePythonScript=<this file>.
The existing Test_Level and character assets are never edited or saved.
"""

import json
from pathlib import Path
import time
import traceback
import unreal

import sys
sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
import create_relic_batch as relic_base

unreal.EditorPythonScripting.set_keep_python_script_alive(True)

REPORT = Path(unreal.Paths.project_dir()) / "Saved/Relics/batch2_pie.json"
state = {"started": time.monotonic(), "phase": "waiting", "checks": []}


def require(condition, label, detail=None):
    state["checks"].append({"check": label, "passed": bool(condition), "detail": detail})
    unreal.log("RELIC_PIE " + label + " " + str(detail) + " " + str(condition))
    if not condition:
        raise RuntimeError(label + ": " + str(detail))


def acquire(player, key):
    definition = unreal.load_asset(relic_base.definition_path(key))
    loadout = player.get_loadout_component()
    pending = loadout.begin_loadout_acquisition(definition)
    instance, status = loadout.commit_loadout_acquisition(pending.token)
    require(instance is not None, key + " acquired", str(status))
    return instance


def damage(attacker, target, amount, on_hit=True, delivery=unreal.ARDamageDelivery.DIRECT):
    request = unreal.ARCombatDamageRequest()
    for name, value in {"attacker": attacker, "target": target, "base_damage": amount,
                        "delivery": delivery, "apply_evasion": False, "can_crit": False,
                        "apply_amplification": False, "ignore_defense": True,
                        "apply_on_hit_effects": on_hit, "ignore_damage_name_interval": True}.items():
        request.set_editor_property(name, value)
    result = unreal.ARCombatBlueprintLibrary.apply_combat_damage(attacker, request)
    require(result.outcome == unreal.ARDamageOutcome.APPLIED, "combat applied", str(result))
    return result


def now():
    return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state["player"], unreal.ARTimeGroup.WORLD)


def finish(success, error=None):
    unreal.unregister_slate_post_tick_callback(callback)
    state["success"] = success
    state["error"] = error
    state["phase"] = "finished"
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    # Actor/runtime references remain in memory only; report contains checks.
    REPORT.write_text(json.dumps({key: state[key] for key in ("success", "error", "checks")},
                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("RELIC_PIE COMPLETE " + str(success))
    unreal.EditorLevelLibrary.editor_end_play()
    unreal.SystemLibrary.quit_editor()


def tick(delta):
    try:
        if time.monotonic() - state["started"] > 60:
            raise RuntimeError("PIE startup/test timeout")
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:
            return
        if state["phase"] == "waiting":
            players = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ARPlayerCharacter)
            enemies = unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ARBaseEnemy)
            require(len(players) >= 1 and len(enemies) >= 8, "PIE actors", [len(players), len(enemies)])
            player = players[0]
            player.set_actor_tick_enabled(False)
            for actor in enemies:
                actor.set_actor_tick_enabled(False)
            stamina = player.get_stamina_component()
            stamina.set_component_tick_enabled(False)
            state.update(player=player, enemies=enemies, stamina=stamina)
            # Native fixture characters have zero power. Use public modifiers in
            # this disposable world so the saved BP must select max(20, 30).
            for stat, amount in [(unreal.ARStatType.ATTACK_POWER, 20.0),
                                 (unreal.ARStatType.SPELL_POWER, 30.0)]:
                spec = unreal.ARStatModifierSpec()
                spec.set_editor_property("stat_type", stat)
                spec.set_editor_property("value", amount)
                spec.set_editor_property("duration", -1.0)
                unreal.ARStatsBlueprintLibrary.apply_stat_modifier(player, spec)
            require(player.get_stats_component().get_final_stat(unreal.ARStatType.SPELL_POWER) == 30.0,
                    "fixture spell power is 30")
            state["n005"] = acquire(player, "N005")
            stamina.try_consume(30.0, unreal.ARSourceInfo())
            before = stamina.get_current()
            damage(player, enemies[0], 10000.0)
            require(abs(stamina.get_current() - before - 6.0) < 0.001,
                    "N005 direct kill restores 6", [before, stamina.get_current()])
            before = stamina.get_current()
            damage(player, enemies[1], 10000.0)
            require(stamina.get_current() == before, "N005 interval blocks immediate second kill", before)
            acquire(player, "N010")
            health = player.get_health_component()
            state["health"] = health
            expected = player.get_stats_component().get_final_stat(unreal.ARStatType.MAX_HEALTH) * 0.1
            require(abs(health.get_current_shield() - expected) < 0.001, "N010 shield is 10% maximum HP", health.get_current_shield())
            damage(enemies[2], player, 3.0, False)
            require(abs(health.get_current_shield() - expected + 3.0) < 0.001, "N010 shield absorbs damage", health.get_current_shield())
            state.update(shield_after=health.get_current_shield(), phase="interval", due=now() + 2.1)
        elif state["phase"] == "interval" and now() >= state["due"]:
            player, stamina, enemies = state["player"], state["stamina"], state["enemies"]
            before = stamina.get_current()
            damage(player, enemies[3], 10000.0, False)
            require(stamina.get_current() == before, "N005 secondary kill does not restore", before)
            damage(player, enemies[4], 10000.0)
            require(abs(stamina.get_current() - before - 6.0) < 0.001, "N005 restores after 2 seconds", stamina.get_current())
            require(state["health"].get_current_shield() == state["shield_after"], "N010 does not refill over time", state["health"].get_current_shield())
            state["n001"] = acquire(player, "N001")
            damage(player, enemies[6], 1.0)
            combat = next(subsystem for subsystem in unreal.ObjectIterator(unreal.ARCombatSubsystem)
                          if subsystem.get_outer() == world)
            state["combat"] = combat
            require(combat.get_active_damage_over_time_count(enemies[6]) == 1, "N001 applies one DOT", 1)
            damage(player, enemies[7], 1.0)
            require(combat.get_active_damage_over_time_count(enemies[7]) == 0, "N001 4-second interval blocks second target", 0)
            state.update(dot_target=enemies[6], dot_health=enemies[6].get_health_component().get_current_health(),
                         phase="dot_tick", due=now() + 1.15)
        elif state["phase"] == "dot_tick" and now() >= state["due"]:
            hp = state["dot_target"].get_health_component().get_current_health()
            require(abs(state["dot_health"] - hp - 3.0) < 0.001,
                    "N001 tick uses max power: 3.6 base, native floor to 3", [state["dot_health"], hp])
            require(unreal.GameplayStatics.set_game_paused(world, True), "PIE pause accepted")
            state.update(paused_health=hp, phase="paused", wall_due=time.monotonic() + 1.2)
        elif state["phase"] == "paused" and time.monotonic() >= state["wall_due"]:
            hp = state["dot_target"].get_health_component().get_current_health()
            require(hp == state["paused_health"], "N001 DOT pauses with world", hp)
            unreal.GameplayStatics.set_game_paused(world, False)
            state.update(phase="dot_end", due=now() + 2.15)
        elif state["phase"] == "dot_end" and now() >= state["due"]:
            target = state["dot_target"]
            require(state["combat"].get_active_damage_over_time_count(target) == 0, "N001 ends after three seconds", 0)
            require(target.get_health_component().get_current_health() < state["paused_health"], "N001 remaining ticks resume", target.get_health_component().get_current_health())
            require(abs(state["dot_health"] - target.get_health_component().get_current_health() - 9.0) < 0.001,
                    "N001 deals exactly three ticks")
            state.update(phase="dot_cleanup", due=now() + 1.1)
        elif state["phase"] == "dot_cleanup" and now() >= state["due"]:
            target = state["dot_target"]
            damage(state["player"], target, 1.0)
            require(state["combat"].get_active_damage_over_time_count(target) == 1,
                    "N001 can proc again after interval")
            state["player"].destroy_actor()
            require(not state["n001"].is_registered(), "owner EndPlay unregisters N001")
            require(not state["n005"].is_registered(), "owner EndPlay unregisters N005")
            require(state["combat"].get_active_damage_over_time_count(target) == 0,
                    "owner EndPlay removes live N001 DOT")
            finish(True)
    except Exception:
        finish(False, traceback.format_exc())


unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
level = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
level.spawn_actor_from_class(unreal.ARPlayerCharacter, unreal.Vector(0, 0, 300))
for index in range(8):
    level.spawn_actor_from_class(unreal.ARBaseEnemy, unreal.Vector(1000 + index * 250, 0, 300))
callback = unreal.register_slate_post_tick_callback(tick)
unreal.EditorLevelLibrary.editor_play_simulate()
unreal.log("RELIC_PIE starting disposable map")
