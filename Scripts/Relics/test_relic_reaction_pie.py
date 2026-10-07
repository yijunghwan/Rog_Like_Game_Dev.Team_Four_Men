"""Check saved batch-5 effects in one disposable PIE map, through public AR APIs."""
import json
from pathlib import Path
import sys
import time
import traceback
import unreal

import sys
sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
import create_relic_batch as relic_base

IDS = ["N039", "N042", "N052", "N060", "N069", "N070", "N075", "N078",
       "N084", "N089", "N092", "N095", "N097", "N099", "N107"]
state = {"started": time.monotonic(), "phase": "waiting", "checks": [], "done": set(), "shields": []}
REPORT = Path(unreal.Paths.project_dir()) / "Saved/Relics/batch5_pie.json"


def require(condition, label, detail=None):
    state["checks"].append({"check": label, "passed": bool(condition), "detail": detail})
    unreal.log("RELIC_REACTION_PIE " + label + " " + str(detail) + " " + str(condition))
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


def modifier(actor, stat, amount, guaranteed=False):
    spec = unreal.ARStatModifierSpec()
    spec.set_editor_property("stat_type", stat)
    spec.set_editor_property("value", amount)
    spec.set_editor_property("bGuaranteeEvasion", guaranteed)
    handle, success = unreal.ARStatsBlueprintLibrary.apply_stat_modifier(actor, spec)
    require(success, "fixture modifier", str(stat))
    return handle


def damage(attacker, target, amount=1, **options):
    request = unreal.ARCombatDamageRequest()
    values = {"attacker": attacker, "target": target, "base_damage": amount,
              "can_crit": False, "apply_absorption": False, "apply_evasion": False,
              "apply_amplification": False, "ignore_defense": True,
              "apply_on_hit_effects": True, "ignore_damage_name_interval": True}
    values.update(options)
    for key, val in values.items():
        request.set_editor_property(key, val)
    result = unreal.ARCombatBlueprintLibrary.apply_combat_damage(attacker, request)
    require(result.outcome in (unreal.ARDamageOutcome.APPLIED, unreal.ARDamageOutcome.EVADED), "fixture damage result", str(result.outcome))
    return result


def hit(key, enemy=0, **options):
    return damage(state["actors"][key], state["actors"][key + ".e" + str(enemy)], **options)


def set_hp(actor, amount):
    if hp(actor) > amount:
        damage(state["actors"]["N095.e3"], actor, hp(actor) - amount, apply_on_hit_effects=False, ignore_shield=True)
    else:
        unreal.ARResourceBlueprintLibrary.restore_health(actor, amount - hp(actor), unreal.ARSourceInfo())
    close(hp(actor), amount, "fixture HP")


def consume(actor, resource, amount):
    new_value = getattr(unreal.ARResourceBlueprintLibrary, "try_consume_" + resource)(actor, amount, unreal.ARSourceInfo())
    require(new_value is not None, "fixture consumes " + resource)


def acquire(actor, key):
    loadout = actor.get_loadout_component()
    pending = loadout.begin_loadout_acquisition(unreal.load_asset(relic_base.definition_path(key)))
    instance, status = loadout.commit_loadout_acquisition(pending.token)
    require(instance is not None, key + " acquired", str(status))
    return instance


def external_shield(actor, amount=5):
    handle, success, _ = unreal.ARResourceBlueprintLibrary.apply_shield(actor, unreal.ARShieldSpec(amount=amount, duration=-1))
    require(success, "fixture external shield")
    return handle


def shield_changed(target, current, delta, handle, reason):
    state["shields"].append([float(current), float(delta)])


def now():
    return unreal.ARTimeBlueprintLibrary.get_time_group_seconds(state["actors"]["N042"], unreal.ARTimeGroup.WORLD)


def skill(actor, key):
    before = mana(actor), stamina(actor)
    status, _ = actor.get_loadout_component().handle_active_relic_slot_input(1, 1)
    require(status.result == unreal.ARRequestResult.SUCCESS, key + " native active execution", str(status))
    close(actor.get_action_component().get_active_action_count(), 0, key + " action ends")
    blocked, _ = actor.get_loadout_component().handle_active_relic_slot_input(1, 1)
    require(blocked.result != unreal.ARRequestResult.SUCCESS, key + " cooldown blocks repeat")
    return before


def initial():
    a = state["actors"]
    for key in IDS + ["N078.empty", "N084.empty", "N107.full"]:
        p = a[key]
        set_hp(p, 70)
        consume(p, "mana", mana(p) - 40)
        consume(p, "stamina", stamina(p) - 40)
        state[key + ".instance"] = acquire(p, key.split(".")[0])
    for key in ("N039", "N052", "N070", "N075", "N089"):
        p, enemy = a[key], a[key + ".e0"]
        protected = external_shield(p)
        before = mana(p), stamina(p), hp(enemy)
        damage(enemy, p, 1)
        close(mana(p), before[0], key + " shield-only does not restore mana")
        close(stamina(p), before[1], key + " shield-only does not restore stamina")
        close(hp(enemy), before[2], key + " shield-only does not counter")
        close(p.get_health_component().get_current_shield(), 4, key + " shield-only does not grant shield")
        unreal.ARResourceBlueprintLibrary.remove_shield(p, protected)
        damage(enemy, p, 1, delivery=unreal.ARDamageDelivery.DAMAGE_OVER_TIME)
        close(mana(p), before[0], key + " DOT does not restore mana")
        close(stamina(p), before[1], key + " DOT does not restore stamina")
        close(hp(enemy), before[2], key + " DOT does not counter")
        close(p.get_health_component().get_current_shield(), 0, key + " DOT does not grant shield")
    damage(a["N039.e0"], a["N039"], 1)
    damage(a["N039.e0"], a["N039"], 1)
    close(stamina(a["N039"]), 48, "N039 direct HP damage restores 8 and interval")
    external_shield(a["N052"])
    damage(a["N052.e0"], a["N052"], 1, ignore_shield=True)
    damage(a["N052.e0"], a["N052"], 1, ignore_shield=True)
    close(a["N052"].get_health_component().get_current_shield(), 13, "N052 shield 8 and interval")
    a["N052"].get_health_component().on_shield_changed.add_callable(shield_changed)
    damage(a["N070.e0"], a["N070"], 1)
    close(hp(a["N070.e0"]), 100, "N070 wall blocks counter without consuming interval")
    origin = a["N070"].get_actor_location()
    a["N070.e0"].set_actor_location(origin + unreal.Vector(100, 0, 0), False, True)
    damage(a["N070.e0"], a["N070"], 1)
    damage(a["N070.e0"], a["N070"], 1)
    close(hp(a["N070.e0"]), 87, "N070 physical counter 13 and interval")
    damage(a["N075.e0"], a["N075"], 1, attribute=unreal.ARDamageAttribute.MAGIC)
    close(mana(a["N075"]), 40, "N075 nonphysical ignored")
    damage(a["N075.e0"], a["N075"], 1)
    damage(a["N075.e0"], a["N075"], 1)
    close(mana(a["N075"]), 47, "N075 physical restores 7 and interval")
    before = hp(a["N089"])
    result = damage(a["N089.e0"], a["N089"], 15)
    close(hp(a["N089"]), before - result.health_damage * 0.8, "N089 restores actual HP damage times 20 percent")
    before = hp(a["N089"])
    damage(a["N089.e0"], a["N089"], 5)
    close(hp(a["N089"]), before - 5, "N089 interval")
    p = a["N060"]
    guarantee = modifier(p, unreal.ARStatType.EVASION, 0, True)
    result = damage(a["N060.e0"], p, apply_evasion=True)
    require(result.outcome == unreal.ARDamageOutcome.EVADED, "fixture guaranteed evasion")
    close(stamina(p), 40, "N060 guaranteed roll evasion is excluded")
    require(unreal.ARStatsBlueprintLibrary.remove_stat_modifier(p, guarantee), "fixture clears guarantee")
    modifier(p, unreal.ARStatType.EVASION, 100)
    require(not p.get_stats_component().has_guaranteed_evasion(), "fixture probability evasion has no guarantee")
    for _ in range(2):
        result = damage(a["N060.e0"], p, apply_evasion=True)
        require(result.outcome == unreal.ARDamageOutcome.EVADED, "fixture probability evasion")
    close(stamina(p), 50, "N060 probability evasion restores 10 and interval")
    modifier(a["N060.e1"], unreal.ARStatType.EVASION, 100)
    damage(p, a["N060.e1"], apply_evasion=True)
    close(stamina(p), 50, "N060 filters other subject")
    p = a["N069"]
    modifier(p, unreal.ARStatType.MAX_HEALTH, 15)
    close(mana(p), 40, "N069 max-health sync excluded")
    unreal.ARResourceBlueprintLibrary.restore_health(p, 10, unreal.ARSourceInfo())
    close(mana(p), 43, "N069 real healing restores 3")
    unreal.ARResourceBlueprintLibrary.restore_health(p, 1000, unreal.ARSourceInfo())
    close(mana(p), 43, "N069 interval")
    close(unreal.ARResourceBlueprintLibrary.restore_health(p, 1, unreal.ARSourceInfo()), 0, "fixture overheal is zero")
    close(mana(p), 43, "N069 zero overheal excluded")
    p = a["N042"]
    set_hp(p, 36)
    hit("N042")
    close(hp(a["N042.e0"]), 99, "N042 above 35 percent excluded")
    set_hp(p, 35)
    hit("N042")
    close(hp(a["N042.e0"]), 68, "N042 exact 35 percent adds power 100 percent")
    close(stamina(p), 50, "N042 restores stamina 10")
    hit("N042")
    hit("N042", apply_on_hit_effects=False)
    close(hp(a["N042.e0"]), 66, "N042 interval and secondary exclude bonus")
    close(stamina(p), 50, "N042 interval and secondary exclude recovery")
    hit("N092")
    component = a["N092.e0"].get_component_by_class(unreal.ARStaggerComponent)
    close(component.get_current_groggy(), 100, "N092 below 75 percent excluded")
    unreal.ARResourceBlueprintLibrary.restore_stamina(a["N092"], 35, unreal.ARSourceInfo())
    hit("N092")
    hit("N092")
    close(component.get_current_groggy(), 94, "N092 exact 75 percent groggy 6 and interval")
    hit("N095")
    close(hp(a["N095"]), 70, "N095 nonkill excluded")
    hit("N095", amount=10000)
    hit("N095", 1, amount=10000, apply_on_hit_effects=False)
    hit("N095", 2, amount=10000)
    close(hp(a["N095"]), 74, "N095 direct kill restores 4 percent; interval and secondary excluded")
    hit("N097")
    state["dot_hp"] = hp(a["N097.e0"])
    hit("N097", 1)
    close(state["combat"].get_active_damage_over_time_count(a["N097.e1"]), 0, "N097 interval excludes second target")
    hit("N099")
    hit("N099", 1, apply_on_hit_effects=False)
    require(a["N099.e0"].get_status_effect_component().has_status(state["root"]), "N099 roots ordinary hit")
    require(not a["N099.e1"].get_status_effect_component().has_status(state["root"]), "N099 secondary hit excluded")
    for key in ("N078", "N084"):
        p = a[key]
        before_mana, before_stamina = skill(p, key)
        close(mana(p), before_mana - 8 if key == "N078" else before_mana + 10, key + " mana once")
        close(stamina(p), before_stamina if key == "N078" else before_stamina - 12, key + " stamina once")
        for index in range(4):
            target = a[key + ".e" + str(index)]
            if key == "N078":
                require(target.get_status_effect_component().has_status(state["root"]) == (index < 2), key + " range and wall " + str(index))
            else:
                close(hp(target), 81 if index < 2 else 100, key + " range and wall " + str(index))
        if key == "N078":
            close(p.get_health_component().get_current_shield(), 10, "N078 shield 10")
    for key in ("N078.empty", "N084.empty"):
        p = a[key]
        before_mana, before_stamina = skill(p, key)
        close(mana(p), before_mana - 8 if key.startswith("N078") else before_mana + 10, key + " empty range mana")
        close(stamina(p), before_stamina if key.startswith("N078") else before_stamina - 12, key + " empty range stamina")
    for key in ("N107", "N107.full"):
        p = a[key]
        if key.endswith("full"):
            unreal.ARResourceBlueprintLibrary.restore_mana(p, 1000, unreal.ARSourceInfo())
        before_mana, before_stamina = skill(p, key)
        close(mana(p), min(100, before_mana + 35), key + " mana 35 capped at max")
        close(stamina(p), before_stamina - 25, key + " cost stamina 25 once")
        close(p.get_health_component().get_current_shield(), 8, key + " shield max HP 8 percent")
        external_shield(p)
        p.get_health_component().on_shield_changed.add_callable(shield_changed)

    external_shield(a["N078.empty"])
    a["N078.empty"].get_health_component().on_shield_changed.add_callable(shield_changed)
    for key, shield in (("N078.empty", 10), ("N107.full", 8)):
        state["shields"].clear()
        a[key].destroy_actor()
        require([5.0, -float(shield)] in state["shields"], key + " cleanup preserves external shield", state["shields"])
        require(not state[key + ".instance"].is_registered(), key + " cleanup unregisters")


def step(elapsed):
    a, done = state["actors"], state["done"]
    if elapsed >= 0.9 and "root" not in done:
        for key in ("N099.e0", "N078.e0", "N078.e1"):
            require(not a[key].get_status_effect_component().has_status(state["root"]), key + " root expires")
        done.add("root")
    if elapsed >= 1.1 and "pause" not in done:
        close(hp(a["N097.e0"]), state["dot_hp"] - 7, "N097 first fire DOT tick 7")
        state.update(phase="paused", pause_start=time.monotonic(), pause_world=now(), pause_hp=hp(a["N097.e0"]))
        require(unreal.GameplayStatics.set_game_paused(a["N042"], True), "pause fixture")
        done.add("pause")
    if elapsed >= 3.3 and "dot" not in done:
        close(hp(a["N097.e0"]), state["dot_hp"] - 21, "N097 three ticks")
        close(state["combat"].get_active_damage_over_time_count(a["N097.e0"]), 0, "N097 DOT expires")
        done.add("dot")
    if elapsed >= 5.3 and "five" not in done:
        close(a["N052"].get_health_component().get_current_shield(), 5, "N052 own shield expires leaving external 5")
        close(a["N078"].get_health_component().get_current_shield(), 0, "N078 four-second shield expires")
        close(a["N107"].get_health_component().get_current_shield(), 5, "N107 five-second shield expires leaving external 5")
        damage(a["N039.e0"], a["N039"], 1)
        close(stamina(a["N039"]), 56, "N039 interval ready")
        damage(a["N060.e0"], a["N060"], apply_evasion=True)
        close(stamina(a["N060"]), 60, "N060 interval ready")
        hit("N042")
        close(stamina(a["N042"]), 60, "N042 interval ready")
        close(hp(a["N042.e0"]), 35, "N042 second bonus")
        hit("N095", 3, amount=10000)
        close(hp(a["N095"]), 78, "N095 four-second interval ready")
        consume(a["N092"], "stamina", 1)
        hit("N092", 1)
        component = a["N092.e1"].get_component_by_class(unreal.ARStaggerComponent)
        close(component.get_current_groggy(), 100, "N092 at 74 percent excluded after interval")
        unreal.ARResourceBlueprintLibrary.restore_stamina(a["N092"], 1, unreal.ARSourceInfo())
        hit("N092", 1)
        close(component.get_current_groggy(), 94, "N092 ready at 75 percent")
        done.add("five")
    if elapsed >= 6.3 and "six" not in done:
        damage(a["N075.e0"], a["N075"], 1)
        close(mana(a["N075"]), 54, "N075 six-second interval ready")
        before = hp(a["N089"])
        result = damage(a["N089.e0"], a["N089"], 10)
        close(hp(a["N089"]), before - result.health_damage * 0.8, "N089 six-second interval ready")
        unreal.ARResourceBlueprintLibrary.restore_health(a["N069"], 1, unreal.ARSourceInfo())
        close(mana(a["N069"]), 43, "N069 overheal after interval does not consume proc")
        damage(a["N069.e0"], a["N069"], 1)
        close(mana(a["N069"]), 43, "N069 damage excluded")
        unreal.ARResourceBlueprintLibrary.restore_health(a["N069"], 1, unreal.ARSourceInfo())
        close(mana(a["N069"]), 46, "N069 actual healing after interval")
        hit("N097")
        a["N097"].destroy_actor()
        close(state["combat"].get_active_damage_over_time_count(a["N097.e0"]), 0, "N097 owner cleanup removes own DOT")
        require(not state["N097.instance"].is_registered(), "N097 unregisters")
        done.add("six")
    if elapsed >= 8.3 and "eight" not in done:
        modifier(a["N099.e2"], unreal.ARStatType.TENACITY, 50)
        hit("N099", 2)
        require(a["N099.e2"].get_status_effect_component().has_status(state["root"]), "N099 interval ready")
        state["root_restart"] = now()
        done.add("eight")
    if elapsed >= 8.8 and "root_short" not in done:
        require(not a["N099.e2"].get_status_effect_component().has_status(state["root"]), "N099 tenacity halves duration to 0.4 seconds")
        done.add("root_short")
    if elapsed >= 12.3:
        damage(a["N052.e0"], a["N052"], 1, ignore_shield=True)
        close(a["N052"].get_health_component().get_current_shield(), 13, "N052 twelve-second interval ready")
        state["shields"].clear()
        a["N052"].destroy_actor()
        require([5.0, -8.0] in state["shields"], "N052 owner cleanup preserves external shield", state["shields"])
        for key in ("N039", "N075", "N089"):
            p = a[key]
            before = mana(p), stamina(p)
            damage(a[key + ".e0"], p, 10000, ignore_shield=True)
            close(hp(p), 0, key + " lethal damage is not reversed")
            close(mana(p), before[0], key + " lethal damage gives no mana")
            close(stamina(p), before[1], key + " lethal damage gives no stamina")
        for key in IDS + ["N078.empty", "N084.empty", "N107.full"]:
            if key not in ("N052", "N097", "N078.empty", "N107.full"):
                a[key].destroy_actor()
            require(not state[key + ".instance"].is_registered(), key + " owner unregister")
        finish(True)


def finish(success, error=None):
    if state["phase"] == "finished":
        return
    state["phase"] = "finished"
    unreal.unregister_slate_post_tick_callback(callback)
    REPORT.write_text(json.dumps({"success": success, "error": error, "checks": state["checks"]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("RELIC_REACTION_PIE COMPLETE " + str(success))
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
            state["actors"] = {str(actor.tags[0]).removeprefix("reaction_"): actor
                               for actor in unreal.GameplayStatics.get_all_actors_of_class(world, unreal.ARBaseCharacter)
                               if len(actor.tags) and str(actor.tags[0]).startswith("reaction_")}
            for actor in state["actors"].values():
                actor.set_actor_tick_enabled(False)
                movement = actor.get_component_by_class(unreal.CharacterMovementComponent)
                movement.disable_movement()
                movement.set_component_tick_enabled(False)
                actor.get_component_by_class(unreal.ARStaggerComponent).set_component_tick_enabled(False)
                if isinstance(actor, unreal.ARPlayerCharacter):
                    actor.get_mana_component().set_component_tick_enabled(False)
                    actor.get_stamina_component().set_component_tick_enabled(False)
                    modifier(actor, unreal.ARStatType.ATTACK_POWER, 20)
                    modifier(actor, unreal.ARStatType.SPELL_POWER, 30)
                else:
                    modifier(actor, unreal.ARStatType.MAX_GROGGY, 100)
                    actor.get_component_by_class(unreal.ARStaggerComponent).reset_groggy_gauge()
            state["combat"] = next(s for s in unreal.ObjectIterator(unreal.ARCombatSubsystem) if s.get_outer() == world)
            root = unreal.GameplayTag()
            require(root.import_text('(TagName="Status.Root")'), "root tag")
            state["root"] = root
            initial()
            state.update(phase="running", start_world=now())
        elif state["phase"] == "paused":
            if time.monotonic() - state["pause_start"] >= 0.5:
                close(hp(state["actors"]["N097.e0"]), state["pause_hp"], "N097 DOT pauses")
                close(now(), state["pause_world"], "World time pauses")
                unreal.GameplayStatics.set_game_paused(state["actors"]["N042"], False)
                state["phase"] = "running"
        elif state["phase"] == "running":
            step(now() - state["start_world"])
    except Exception:
        finish(False, traceback.format_exc())


def spawn(name, player, x, y=0):
    actor = level.spawn_actor_from_class(unreal.ARPlayerCharacter if player else unreal.ARBaseEnemy, unreal.Vector(x, y, 0))
    actor.set_actor_location(unreal.Vector(x, y, 0), False, True)
    actor.tags = ["reaction_" + name]
    actor.get_stats_component().set_editor_property("MaxEvasion", 100)
    if not player:
        actor.get_component_by_class(unreal.ARStaggerComponent).set_editor_property("bUseGroggyGauge", True)
    return actor


def wall(x, y, sx, sy):
    actor = level.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, 0))
    actor.set_actor_location(unreal.Vector(x, y, 0), False, True)
    mesh = actor.static_mesh_component
    mesh.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
    mesh.set_collision_profile_name("BlockAll")
    mesh.set_collision_object_type(unreal.CollisionChannel.cast(20))
    actor.set_actor_scale3d(unreal.Vector(sx, sy, 2))


callback = unreal.register_slate_post_tick_callback(tick)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)
try:
    sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
    import create_relic_reaction_batch as batch
    batch.base.CHECK_ONLY = True
    batch.main()
    import create_relic_expansion_batch as previous
    previous.main()  # Read-only regression check for the reused restoration helper.
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    level = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for i, key in enumerate(IDS):
        x = 300000 + i * 3000
        spawn(key, True, x)
        for j in range(4):
            if key in ("N078", "N084"):
                radius = 150 if key == "N078" else 180
                dx, dy = [(75, 0), (-radius, 0), (radius + 1, 0), (0, 100)][j]
            else:
                dx, dy = 300 + j * 250, 0
            spawn(key + ".e" + str(j), False, x + dx, dy)
        if key in ("N078", "N084"):
            wall(x, 50, 0.3, 0.2)
        if key == "N070":
            wall(x + 150, 0, 0.2, 0.4)
    for i, key in enumerate(("N078.empty", "N084.empty", "N107.full")):
        spawn(key, True, 500000 + i * 3000)
    unreal.EditorLevelLibrary.editor_play_simulate()
except Exception:
    finish(False, traceback.format_exc())
