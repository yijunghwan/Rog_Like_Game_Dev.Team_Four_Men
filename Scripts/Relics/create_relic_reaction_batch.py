"""Create/check 15 approved relics; reuse native events and existing graph helpers."""
import json
from pathlib import Path
import sys
import unreal

sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
import create_effect_relic_batch as effect
from create_effect_relic_batch import (
    B, G, ROOT, action, branch, call, combat_subscription, enemies_loop,
    event_graph, hit_function, owner, pin, power_amount, proc_interval,
    secondary_damage, source, target_gate, tidy, value, visible_gate, wire,
)
from create_relic_combat_batch import finish_hit, live_hit
from create_relic_expansion_batch import fraction_amount, ratio_gate, restore

base = effect.base
IDS = ["N039", "N042", "N052", "N060", "N069", "N070", "N075", "N078",
       "N084", "N089", "N092", "N095", "N097", "N099", "N107"]
ROWS = [row for key in IDS for row in base.ROWS if row["id"] == key]
ACTIVE = {"N078": ("Relic.N078.StillBell", 20, 8, 0),
          "N084": ("Relic.N084.WhisperHorn", 22, 0, 12),
          "N107": ("Relic.N107.ManaCrucible", 24, 0, 25)}


def reaction_function(bp, evaded=False, health_only=True):
    graph = G.create_and_edit_function_graph(bp, "HandleDamageEvaded" if evaded else "HandleDamageReceived")
    graph.add_graph_input_parameter("Subject", B.get_object_reference_type(unreal.Actor.static_class()))
    graph.add_graph_input_parameter("Result", B.get_struct_type(unreal.load_object(None, "/Script/Action_RogueLike.ARCombatDamageResult")))
    entry = graph.list_all_nodes()[0]
    result = action(graph, "Utilities|Struct|BreakARCombatDamageResult")
    wire(entry, "Result", result, "ARCombatDamageResult")
    item_owner = owner(graph)
    registered = call(graph, "/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered")
    check = branch(graph, entry, "then", registered)
    same = call(graph, "/Script/Engine.KismetMathLibrary.EqualEqual_ObjectObject")
    wire(entry, "Subject", same, "A")
    wire(item_owner, "ReturnValue", same, "B")
    check = branch(graph, check, "then", same)
    outcome = call(graph, "/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte")
    wire(result, "Outcome", outcome, "A")
    value(outcome, "B", (unreal.ARDamageOutcome.EVADED if evaded else unreal.ARDamageOutcome.APPLIED).value)
    check = branch(graph, check, "then", outcome)
    alive = call(graph, "/Script/Engine.KismetMathLibrary.Not_PreBool")
    wire(result, "bKilledTarget", alive, "A")
    check = branch(graph, check, "then", alive)
    context = action(graph, "Utilities|Struct|BreakARDamageHitContext")
    wire(result, "HitContext", context, "ARDamageHitContext")
    if not evaded:
        direct = call(graph, "/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte")
        wire(context, "Delivery", direct, "A")
        value(direct, "B", unreal.ARDamageDelivery.DIRECT.value)
        check = branch(graph, check, "then", direct)
        if health_only:
            positive = call(graph, "/Script/Engine.KismetMathLibrary.Greater_IntInt")
            wire(result, "HealthDamage", positive, "A")
            value(positive, "B", 0)
            check = branch(graph, check, "then", positive)
    return graph, check, result, item_owner, context


def own_shield(graph, previous, row, item_owner, amount, duration, output="then"):
    spec = action(graph, "Utilities|Struct|MakeARShieldSpec")
    if isinstance(amount, tuple):
        wire(amount[0], amount[1], spec, "Amount")
    else:
        value(spec, "Amount", amount)
    value(spec, "Duration", duration)
    wire(source(graph, row), "ARSourceInfo", spec, "Source")
    apply = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.ApplyShield")
    wire(previous, output, apply, "execute")
    wire(item_owner, "ReturnValue", apply, "Target")
    wire(spec, "ARShieldSpec", apply, "Spec")
    base.require(graph.add_member_variable("OwnShields", B.get_array_type(pin(apply, "ReturnValue").get_pin_type())), "Own shield handles")
    handles = graph.add_get_member_variable_node("OwnShields")
    add = call(graph, "/Script/Engine.KismetArrayLibrary.Array_AddUnique")
    wire(handles, "OwnShields", add, "TargetArray")
    wire(apply, "ReturnValue", add, "NewItem")
    success = branch(graph, apply, "then", apply, "bSuccess")
    wire(success, "then", add, "execute")
    # ponytail: retain expired handles until unregister; prune if long runs show growth.
    return add, success


def shield_cleanup(bp, graph, previous):
    loop = graph.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    wire(previous, "then", loop, "Exec")
    handles = graph.add_get_member_variable_node("OwnShields")
    wire(handles, "OwnShields", loop, "Array")
    remove = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.RemoveShield")
    wire(loop, "LoopBody", remove, "execute")
    wire(owner(graph), "ReturnValue", remove, "Target")
    wire(loop, "ArrayElement", remove, "Handle")
    tidy(graph)


def make_received(bp, row):
    graph, check, result, item_owner, context = reaction_function(bp)
    key = row["id"]
    if key == "N075":
        physical = call(graph, "/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte")
        wire(context, "Attribute", physical, "A")
        value(physical, "B", unreal.ARDamageAttribute.PHYSICAL.value)
        check = branch(graph, check, "then", physical)
    if key == "N070":
        eligible = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget")
        wire(item_owner, "ReturnValue", eligible, "Attacker")
        wire(context, "Attacker", eligible, "Target")
        check = branch(graph, check, "then", eligible)
        origin = call(graph, "/Script/Engine.Actor.K2_GetActorLocation")
        wire(item_owner, "ReturnValue", origin, "self")
        location = call(graph, "/Script/Engine.Actor.K2_GetActorLocation")
        wire(context, "Attacker", location, "self")
        check = visible_gate(graph, check, (origin, "ReturnValue"), location)
    store = proc_interval(graph, check, {"N039": 5, "N052": 12, "N070": 5, "N075": 6, "N089": 6}[key])
    if key == "N052":
        own_shield(graph, store, row, item_owner, 8, 5)
    elif key == "N070":
        amount = power_amount(graph, item_owner, 0.45)
        secondary_damage(graph, store, row, item_owner, (context, "Attacker"), (amount, "ReturnValue"), "Physical")
    elif key == "N089":
        damage_float = call(graph, "/Script/Engine.KismetMathLibrary.Conv_IntToDouble")
        wire(result, "HealthDamage", damage_float, "InInt")
        amount = call(graph, "/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble")
        wire(damage_float, "ReturnValue", amount, "A")
        value(amount, "B", 0.2)
        restore(graph, store, row, item_owner, "Health", (amount, "ReturnValue"))
    else:
        restore(graph, store, row, item_owner, "Stamina" if key == "N039" else "Mana", 8 if key == "N039" else 7)
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), key + " received handler")
    events, unbind = combat_subscription(bp, "HandleDamageReceived", "OnDamageReceived")
    if key == "N052":
        shield_cleanup(bp, events, unbind)


def make_n060(bp, row):
    graph, check, result, item_owner, context = reaction_function(bp, True)
    stats = call(graph, "/Script/Action_RogueLike.ARBaseCharacter.GetStatsComponent")
    wire(item_owner, "ReturnValue", stats, "self")
    guaranteed = call(graph, "/Script/Action_RogueLike.ARStatsComponent.HasGuaranteedEvasion")
    wire(stats, "ReturnValue", guaranteed, "self")
    probabilistic = call(graph, "/Script/Engine.KismetMathLibrary.Not_PreBool")
    wire(guaranteed, "ReturnValue", probabilistic, "A")
    check = branch(graph, check, "then", probabilistic)
    store = proc_interval(graph, check, 5)
    restore(graph, store, row, item_owner, "Stamina", 10)
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), "Evaded handler")
    combat_subscription(bp, "HandleDamageEvaded", "OnDamageEvaded")


def make_n069(bp, row):
    graph = G.create_and_edit_function_graph(bp, "HandleHealthChanged")
    graph.add_graph_input_parameter("Target", B.get_object_reference_type(unreal.Actor.static_class()))
    probe = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource")
    for key in ("CurrentHealth", "MaxHealth", "Delta"):
        graph.add_graph_input_parameter(key, pin(probe, "Current").get_pin_type())
    graph.remove_nodes([probe])
    probe = call(graph, "/Script/Action_RogueLike.ARBaseCharacter.ReceiveShieldBroken")
    graph.add_graph_input_parameter("Reason", pin(probe, "Reason").get_pin_type())
    graph.remove_nodes([probe])
    entry = graph.list_all_nodes()[0]
    item_owner = owner(graph)
    registered = call(graph, "/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered")
    check = branch(graph, entry, "then", registered)
    reason = call(graph, "/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte")
    wire(entry, "Reason", reason, "A")
    value(reason, "B", unreal.ARResourceChangeReason.RESTORE.value)
    check = branch(graph, check, "then", reason)
    positive = call(graph, "/Script/Engine.KismetMathLibrary.Greater_DoubleDouble")
    wire(entry, "Delta", positive, "A")
    value(positive, "B", 0)
    check = branch(graph, check, "then", positive)
    restore(graph, proc_interval(graph, check, 5), row, item_owner, "Mana", 3)
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), "Health restore handler")
    events = event_graph(bp)
    acquired = B.add_event_override(bp, "ReceiveItemRegistered", unreal.IntPoint(0, 0))
    health = call(events, "/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent")
    wire(owner(events), "ReturnValue", health, "self")
    bind = action(events, "AR|Health|BindEventtoOnHealthChanged")
    wire(acquired, "then", bind, "execute")
    wire(health, "ReturnValue", bind, "self")
    names = [name for name in events.list_available_nodes([pin(bind, "Delegate")]) if name.startswith("EventDispatchers|")]
    base.require(len(names) == 1, "Health delegate")
    delegate = action(events, names[0], [pin(bind, "Delegate")])
    wire(delegate, "OutputDelegate", bind, "Delegate")
    B.set_create_delegate_function(delegate, "HandleHealthChanged")
    unregistered = B.add_event_override(bp, "ReceiveItemUnregistered", unreal.IntPoint(0, 600))
    unbind = action(events, "AR|Health|UnbindEventfromOnHealthChanged")
    wire(unregistered, "then", unbind, "execute")
    wire(health, "ReturnValue", unbind, "self")
    wire(delegate, "OutputDelegate", unbind, "Delegate")
    tidy(events)


def make_n042(bp, row):
    graph, check, result, item_owner = hit_function(bp, False)
    check = ratio_gate(graph, check, item_owner, "Health", 0.35)
    store = proc_interval(graph, check, 5)
    context = action(graph, "Utilities|Struct|BreakARDamageHitContext")
    wire(result, "HitContext", context, "ARDamageHitContext")
    amount = power_amount(graph, item_owner, 1)
    apply = secondary_damage(graph, store, row, item_owner, (context, "Target"), (amount, "ReturnValue"), "Physical")
    restore(graph, apply, row, item_owner, "Stamina", 10)
    finish_hit(bp, graph)


def make_n092(bp, row):
    graph, check, result, item_owner, context = live_hit(bp)
    check = ratio_gate(graph, check, item_owner, "Stamina", 0.75, True)
    store = proc_interval(graph, check, 2)
    from create_relic_resource_batch import groggy_buff
    groggy_buff(graph, store, row, 25)
    finish_hit(bp, graph)


def make_n095(bp, row):
    graph, check, result, item_owner = hit_function(bp, True)
    amount = fraction_amount(graph, item_owner, 0.04)
    restore(graph, proc_interval(graph, check, 4), row, item_owner, "Health", (amount, "ReturnValue"))
    finish_hit(bp, graph)


def make_n097(bp, row):
    effect.make_dot(bp, row, 0.25, 3, "Fire", 6)


def make_n099(bp, row):
    graph, check, result, item_owner, context = live_hit(bp)
    cc = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl")
    wire(proc_interval(graph, check, 8), "then", cc, "execute")
    wire(context, "Target", cc, "Target")
    value(cc, "CCType", "Root")
    value(cc, "Duration", 0.8)
    wire(source(graph, row), "ARSourceInfo", cc, "Source")
    finish_hit(bp, graph)


def end_action(graph, execute, item_owner, previous, failure=None):
    actions = call(graph, "/Script/Action_RogueLike.ARBaseCharacter.GetActionComponent")
    wire(item_owner, "ReturnValue", actions, "self")
    end = call(graph, "/Script/Action_RogueLike.ARActionComponent.EndAction")
    wire(previous, "then", end, "execute")
    if failure is not None:
        wire(failure, "else", end, "execute")
    wire(actions, "ReturnValue", end, "self")
    wire(execute, "ActionHandle", end, "Handle")


def make_active(bp, row):
    graph = event_graph(bp)
    execute = B.add_event_override(bp, "ExecuteItemSkill", unreal.IntPoint(0, 0))
    item_owner = owner(graph)
    key = row["id"]
    if key in ("N078", "N084"):
        previous = execute
        if key == "N084":
            base.require(graph.add_member_variable("CastDamage", B.get_basic_type_by_name("real")), "Cast snapshot")
            amount = power_amount(graph, item_owner, 0.65)
            previous = graph.add_set_member_variable_node("CastDamage")
            wire(execute, "then", previous, "execute")
            wire(amount, "ReturnValue", previous, "CastDamage")
        origin = call(graph, "/Script/Engine.Actor.K2_GetActorLocation")
        wire(item_owner, "ReturnValue", origin, "self")
        loop = enemies_loop(graph, previous)
        check, location, delta = target_gate(graph, loop, item_owner, (origin, "ReturnValue"), 150 if key == "N078" else 180)
        check = visible_gate(graph, check, (origin, "ReturnValue"), location)
        if key == "N078":
            cc = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl")
            wire(check, "then", cc, "execute")
            wire(loop, "ArrayElement", cc, "Target")
            value(cc, "CCType", "Root")
            value(cc, "Duration", 0.7)
            wire(source(graph, row), "ARSourceInfo", cc, "Source")
        else:
            amount = graph.add_get_member_variable_node("CastDamage")
            secondary_damage(graph, check, row, item_owner, (loop, "ArrayElement"), (amount, "CastDamage"), "Magic")
        previous = loop
    else:
        previous = restore(graph, execute, row, item_owner, "Mana", 35)
    if key == "N084":
        previous = restore(graph, previous, row, item_owner, "Mana", 10, output="Completed")
        end_action(graph, execute, item_owner, previous)
    else:
        amount = (fraction_amount(graph, item_owner, 0.08), "ReturnValue") if key == "N107" else 10
        add, success = own_shield(graph, previous, row, item_owner, amount, 5 if key == "N107" else 4,
                                  output="Completed" if key == "N078" else "then")
        end_action(graph, execute, item_owner, add, success)
        unregistered = B.add_event_override(bp, "ReceiveItemUnregistered", unreal.IntPoint(0, 600))
        shield_cleanup(bp, graph, unregistered)
    tidy(graph)


def main():
    base.preflight()
    builders = {key: make_received for key in ("N039", "N052", "N070", "N075", "N089")}
    builders.update(N042=make_n042, N060=make_n060, N069=make_n069, N092=make_n092,
                    N095=make_n095, N097=make_n097, N099=make_n099,
                    N078=make_active, N084=make_active, N107=make_active)
    effect.BUILDERS.update(builders)
    for row in ROWS:
        key = row["id"]
        row.update(base.relic_paths(row))
    planned = {(row["kind"], row["item_id"]): row["definition_asset"] for row in ROWS}
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    for data in registry.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Action_RogueLike", "ARItemDefinition"), True):
        item = data.get_asset()
        for (kind, item_id), path in planned.items():
            expected = '(TagName="Item.Type.' + ("ActiveRelic" if kind == "Active" else "PassiveRelic") + '")'
            if item.get_editor_property("item_type_tag").export_text() == expected and item.get_editor_property("item_id") == item_id:
                base.require(str(data.package_name) == path, "Reserved ID conflict: " + path)
    for row in ROWS:
        texture = base.icon(row)
        bp = effect.runtime(row, with_sets=False)
        handler = "HandleDamageReceived" if row["id"] in ("N039", "N052", "N070", "N075", "N089") else {"N060": "HandleDamageEvaded", "N069": "HandleHealthChanged"}.get(row["id"], "HandleDamageHit")
        if row["kind"] == "Passive":
            base.require(not G.get_graph_editor_by_name(bp, handler).list_nodes_with_errors(), "Handler error: " + row["id"])
        if row["id"] in ("N070", "N078", "N084"):
            defaults = unreal.get_default_object(B.generated_class(bp))
            base.require(list(defaults.get_editor_property("ObstacleTypes")) == [unreal.ObjectTypeQuery.cast(i) for i in (0, 1, 12)], "Obstacle types: " + row["id"])
        item = effect.definition(row, texture, bp, ACTIVE.get(row["id"]))
        base.pickup(row, item, base.sprite(row, texture))
        unreal.log("RELIC_REACTION verified " + row["id"])
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    base.require(errors is not None and len(errors) == 0, "Item catalogue: " + str(errors))
    report = {"version": "0.2.0-relics-batch-5", "mode": "check" if base.CHECK_ONLY else "create",
              "ids": IDS, "item_catalog_valid": True, "gameplay_tested": False,
              "vfx_implemented": False, "sets_implemented": []}
    if not base.CHECK_ONLY:
        base.MANIFEST["version"] = report["version"]
        (base.PROJECT / "Scripts/Relics/relic_manifest.json").write_text(json.dumps(base.MANIFEST, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (base.PROJECT / ("Saved/Relics/batch5_" + report["mode"] + ".json")).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("RELIC_REACTION complete " + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
