"""Test the 15 saved batch-4 relics through public APIs in a disposable PIE map."""
import json
from pathlib import Path
import time
import traceback
import sys
import unreal

import sys
sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
import create_relic_batch as relic_base

IDS = ["N017", "N018", "N033", "N035", "N040", "N049", "N050", "N053",
       "N056", "N063", "N065", "N067", "N074", "N080", "N081"]
state = {"started": time.monotonic(), "phase": "waiting", "checks": [], "done": set()}
REPORT = Path(unreal.Paths.project_dir()) / "Saved/Relics/batch4_pie.json"


def require(condition, label, detail=None):
    state["checks"].append({"check": label, "passed": bool(condition), "detail": detail})
    unreal.log("RELIC_EXPANSION_PIE " + label + " " + str(detail) + " " + str(condition))
    if not condition:
        raise RuntimeError(label + ": " + str(detail))


def close(actual, expected, label):
    require(abs(actual - expected) < 0.002, label, [actual, expected])


def hp(actor):
    return actor.get_health_component().get_current_health()


def mana(actor):
    return actor.get_mana_component().get_current()


def stamina(actor):
    return actor.get_stamina_component().get_current()


def modifier(actor, stat, amount):
    spec = unreal.ARStatModifierSpec()
    spec.set_editor_property("stat_type", stat)
    spec.set_editor_property("value", amount)
    _, success = unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor, spec)
    require(success, "fixture stat modifier", str(stat))


def damage(attacker, target, amount=1, on_hit=True, critical=False):
    request = unreal.ARCombatDamageRequest()
    for key, val in {"attacker": attacker, "target": target, "base_damage": amount,
                     "can_crit": critical, "guaranteed_critical": critical,
                     "apply_absorption": False, "apply_evasion": False,
                     "apply_amplification": False, "ignore_defense": True,
                     "apply_on_hit_effects": on_hit, "ignore_damage_name_interval": True}.items():
        request.set_editor_property(key, val)
    result = unreal.ARCombatBlueprintLibrary.apply_combat_damage(attacker, request)
    require(result.outcome == unreal.ARDamageOutcome.APPLIED, "fixture damage applied")
    if critical:
        require(result.critical, "fixture guaranteed critical")
    return result


def set_hp(actor, amount):
    if hp(actor) > amount:
        damage(state["actors"]["N017.e3"], actor, hp(actor) - amount, False)
    else:
        unreal.ARResourceBlueprintLibrary.restore_health(actor, amount - hp(actor), unreal.ARSourceInfo())
    close(hp(actor), amount, "fixture current HP")


def set_resource(actor, resource, amount):
    current = mana(actor) if resource == "mana" else stamina(actor)
    if current > amount:
        new_value = getattr(unreal.ARResourceBlueprintLibrary, "try_consume_" + resource)(actor, current - amount, unreal.ARSourceInfo())
        require(new_value is not None, "fixture resource consumption")
    else:
        getattr(unreal.ARResourceBlueprintLibrary, "restore_" + resource)(actor, amount - current, unreal.ARSourceInfo())
    close(mana(actor) if resource == "mana" else stamina(actor), amount, "fixture current " + resource)


def hit(key, enemy=0, kill=False, on_hit=True, critical=False):
    a = state["actors"]
    return damage(a[key], a[key + ".e" + str(enemy)], 10000 if kill else 1, on_hit, critical)


def now():
    return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state["actors"]["N017"], unreal.ARTimeGroup.WORLD)


def shield_changed(target, current, delta, handle, reason):
    state["shield_changes"].append([float(current), float(delta)])


def initial():
    a = state["actors"]
    for key in IDS:
        p = a[key]
        set_hp(p, 70)
        set_resource(p, "mana", 20)
        set_resource(p, "stamina", 20)
        definition = unreal.load_asset(relic_base.definition_path(key))
        loadout = p.get_loadout_component()
        pending = loadout.begin_loadout_acquisition(definition)
        instance, status = loadout.commit_loadout_acquisition(pending.token)
        require(instance is not None, key + " acquired", str(status))
        state[key + ".instance"] = instance
    for key, amount in [("N017", 4), ("N018", 8)]:
        e = a[key + ".e0"].get_component_by_class(unreal.ARStaggerComponent)
        before = e.get_current_groggy()
        if key == "N018":
            hit(key)
            close(e.get_current_groggy(), before, key + " noncritical ignored")
        hit(key, critical=key == "N018")
        close(e.get_current_groggy(), before - amount, key + " additional groggy")
        hit(key, critical=key == "N018")
        close(e.get_current_groggy(), before - amount, key + " interval")
    hit("N033")
    close(mana(a["N033"]), 20, "N033 noncritical ignored")
    hit("N033", critical=True)
    close(mana(a["N033"]), 23, "N033 critical restores mana 3")
    hit("N033", critical=True)
    close(mana(a["N033"]), 23, "N033 interval")
    for key, getter, expected in [("N035", hp, 72), ("N050", stamina, 28)]:
        hit(key)
        close(getter(a[key]), 70 if key == "N035" else 20, key + " nonkill ignored")
        hit(key, kill=True)
        close(getter(a[key]), expected, key + " direct kill restores")
        hit(key, 1, kill=True, on_hit=False)
        hit(key, 2, kill=True)
        close(getter(a[key]), expected, key + " secondary kill and interval ignored")
    for key in ("N040", "N063"):
        set_hp(a[key], 51)
        hit(key, kill=key == "N063")
        close(hp(a[key]), 51, key + " above half ignored")
        set_hp(a[key], 50)
        hit(key, 1, kill=key == "N063")
        close(hp(a[key]), 52, key + " exact half restores 2 percent")
        set_hp(a[key], 49)
        hit(key, 2, kill=key == "N063")
        close(hp(a[key]), 49, key + " interval below half")
    hit("N049")
    close(hp(a["N049"]), 71, "N049 direct hit restores 1")
    hit("N049")
    hit("N049", on_hit=False)
    close(hp(a["N049"]), 71, "N049 interval and secondary ignored")
    for key, bonus in [("N053", 7), ("N065", 6)]:
        if key == "N065":
            hit(key)
            close(hp(a[key + ".e0"]), 99, key + " noncritical ignored")
        before = hp(a[key + ".e0"])
        result = hit(key, critical=key == "N065")
        close(hp(a[key + ".e0"]), before - result.final_damage - bonus, key + " physical bonus damage")
        before = hp(a[key + ".e0"])
        result = hit(key, critical=key == "N065")
        close(hp(a[key + ".e0"]), before - result.final_damage, key + " interval and no recursion")
    hit("N056")
    close(state["combat"].get_active_damage_over_time_count(a["N056.e0"]), 0, "N056 noncritical ignored")
    hit("N056", critical=True)
    state["dot_start_hp"] = hp(a["N056.e0"])
    close(state["combat"].get_active_damage_over_time_count(a["N056.e0"]), 1, "N056 critical DOT")
    hit("N056", 1, critical=True)
    close(state["combat"].get_active_damage_over_time_count(a["N056.e1"]), 0, "N056 interval")
    spec = unreal.ARShieldSpec(amount=5, duration=-1)
    _, success, _ = unreal.ARResourceBlueprintLibrary.apply_shield(a["N067"], spec)
    require(success, "fixture external shield")
    hit("N067")
    close(a["N067"].get_health_component().get_current_shield(), 5, "N067 noncritical ignored")
    hit("N067", critical=True)
    hit("N067", critical=True)
    close(a["N067"].get_health_component().get_current_shield(), 11, "N067 shield 6 and interval")
    state["shield_changes"] = []
    a["N067"].get_health_component().on_shield_changed.add_callable(shield_changed)
    hit("N074")
    close(stamina(a["N074"]), 20, "N074 low mana ignored")
    set_resource(a["N074"], "mana", a["N074"].get_mana_component().get_max() * 0.75)
    hit("N074")
    close(stamina(a["N074"]), 23, "N074 exact 75 percent restores 3")
    hit("N074")
    close(stamina(a["N074"]), 23, "N074 interval")
    for key, cost in [("N080", 10), ("N081", 6)]:
        p = a[key]
        before = mana(p)
        status, _ = p.get_loadout_component().handle_active_relic_slot_input(1, 1)
        require(status.result == unreal.ARRequestResult.SUCCESS, key + " native slot execution", str(status))
        close(mana(p), before - cost, key + " mana cost once")
        close(hp(p) if key == "N080" else stamina(p), 80 if key == "N080" else 50, key + " immediate recovery")
        close(p.get_action_component().get_active_action_count(), 0, key + " action completed")
        status, _ = p.get_loadout_component().handle_active_relic_slot_input(1, 1)
        require(status.result != unreal.ARRequestResult.SUCCESS, key + " cooldown blocks repeated use")
        close(mana(p), before - cost, key + " blocked request costs nothing")


def step(elapsed):
    a, done = state["actors"], state["done"]
    if elapsed >= 1.1 and "one" not in done:
        close(hp(a["N056.e0"]), state["dot_start_hp"] - 4, "N056 first DOT tick floors to 4")
        state.update(pause_hp=hp(a["N056.e0"]), pause_world=now(), pause_start=time.monotonic(), phase="paused")
        require(unreal.GameplayStatics.set_game_paused(a["N017"], True), "pause fixture")
        done.add("one")
    if elapsed >= 4.3 and "four" not in done:
        close(hp(a["N056.e0"]), state["dot_start_hp"] - 16, "N056 four ticks and expiry")
        close(state["combat"].get_active_damage_over_time_count(a["N056.e0"]), 0, "N056 DOT expired")
        close(a["N067"].get_health_component().get_current_shield(), 5, "N067 own shield expires leaving external shield")
        for key in ("N017", "N018"):
            component = a[key + ".e0"].get_component_by_class(unreal.ARStaggerComponent)
            before = component.get_current_groggy()
            hit(key, critical=key == "N018")
            close(component.get_current_groggy(), before - (4 if key == "N017" else 8), key + " four-second ready")
        hit("N033", critical=True)
        close(mana(a["N033"]), 26, "N033 ready after two seconds")
        hit("N035", 3, kill=True)
        hit("N050", 3, kill=True)
        close(hp(a["N035"]), 74, "N035 ready after four seconds")
        close(stamina(a["N050"]), 36, "N050 ready after three seconds")
        hit("N074")
        close(stamina(a["N074"]), 26, "N074 ready after three seconds")
        done.add("four")
    if elapsed >= 6.3 and "six" not in done:
        hit("N040", 3)
        close(hp(a["N040"]), 51, "N040 ready after five seconds")
        hit("N049")
        close(hp(a["N049"]), 72, "N049 ready after six seconds")
        for key, bonus in [("N053", 7), ("N065", 6)]:
            before = hp(a[key + ".e0"])
            result = hit(key, critical=key == "N065")
            close(hp(a[key + ".e0"]), before - result.final_damage - bonus, key + " bonus interval ready")
        hit("N056", critical=True)
        a["N056"].destroy_actor()
        close(state["combat"].get_active_damage_over_time_count(a["N056.e0"]), 0, "N056 owner cleanup removes own DOT")
        require(not state["N056.instance"].is_registered(), "N056 unregisters")
        hit("N067", critical=True)
        state["shield_changes"].clear()
        a["N067"].destroy_actor()
        require([5.0, -6.0] in state["shield_changes"], "N067 removes only own shield", state["shield_changes"])
        require(not state["N067.instance"].is_registered(), "N067 unregisters")
        done.add("six")
    if elapsed >= 8.3 and "eight" not in done:
        close(hp(a["N063"]), 49, "N063 has no automatic regeneration")
        hit("N063", 3, kill=True)
        close(hp(a["N063"]), 51, "N063 ready after eight seconds")
        done.add("eight")
    if elapsed >= 9:
        for key in IDS:
            if key not in ("N056", "N067"):
                a[key].destroy_actor()
                require(not state[key + ".instance"].is_registered(), key + " owner unregister")
        finish(True)


def finish(success, error=None):
    if state["phase"] == "finished":
        return
    state["phase"] = "finished"
    unreal.unregister_slate_post_tick_callback(callback)
    REPORT.write_text(json.dumps({"success": success, "error": error, "checks": state["checks"]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("RELIC_EXPANSION_PIE COMPLETE " + str(success))
    unreal.EditorLevelLibrary.editor_end_play()
    unreal.SystemLibrary.quit_editor()


def tick(delta):
    try:
        if time.monotonic() - state["started"] > 100:
            raise RuntimeError("PIE startup/test timeout")
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if world is None:
            return
        if state["phase"] == "waiting":
            state["actors"] = {str(actor.tags[0]).removeprefix("expansion_"): actor
                               for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.Actor)
                               if len(actor.tags) and str(actor.tags[0]).startswith("expansion_")}
            for actor in state["actors"].values():
                actor.set_actor_tick_enabled(False)
                movement = actor.get_component_by_class(unreal.CharacterMovementComponent)
                movement.disable_movement()
                movement.set_component_tick_enabled(False)
                component = actor.get_component_by_class(unreal.ARStaggerComponent)
                component.set_component_tick_enabled(False)
                if isinstance(actor, unreal.ARPlayerCharacter):
                    actor.get_stamina_component().set_component_tick_enabled(False)
                    actor.get_mana_component().set_component_tick_enabled(False)
                    modifier(actor, unreal.ARStatType.ATTACK_POWER, 20)
                    modifier(actor, unreal.ARStatType.SPELL_POWER, 30)
                else:
                    modifier(actor, unreal.ARStatType.MAX_GROGGY, 100)
                    component.reset_groggy_gauge()
            state["combat"] = next(s for s in unreal.ObjectIterator(unreal.ARCombatSubsystem) if s.get_outer() == world)
            initial()
            state.update(phase="running", start_world=now())
        elif state["phase"] == "paused":
            if time.monotonic() - state["pause_start"] >= 0.5:
                close(hp(state["actors"]["N056.e0"]), state["pause_hp"], "N056 DOT pauses")
                close(now(), state["pause_world"], "World time pauses")
                unreal.GameplayStatics.set_game_paused(state["actors"]["N017"], False)
                state["phase"] = "running"
        elif state["phase"] == "running":
            step(now() - state["start_world"])
    except Exception:
        finish(False, traceback.format_exc())


callback = unreal.register_slate_post_tick_callback(tick)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
    import create_relic_expansion_batch as batch
    batch.base.CHECK_ONLY = True
    batch.main()
    # Check the reused definitions/handlers without regenerating older assets.
    batch.effect.main()
    import create_relic_combat_batch as previous
    previous.main()
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    level = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for i, key in enumerate(IDS):
        for j in range(5):
            location = unreal.Vector(200000 + i * 3000 + j * 250, 0, 0)
            actor = level.spawn_actor_from_class(unreal.ARPlayerCharacter if j == 0 else unreal.ARBaseEnemy, location)
            actor.set_actor_location(location, False, True)
            actor.tags = ["expansion_" + (key if j == 0 else key + ".e" + str(j - 1))]
            if j:
                actor.get_component_by_class(unreal.ARStaggerComponent).set_editor_property("bUseGroggyGauge", True)
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:
    finish(False, traceback.format_exc())
