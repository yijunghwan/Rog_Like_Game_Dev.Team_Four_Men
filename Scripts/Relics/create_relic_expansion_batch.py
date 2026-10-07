"""Create/check 15 approved relic effects using the existing native BP helpers."""
import json
from pathlib import Path
import sys
import unreal

sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
import create_effect_relic_batch as effect
from create_effect_relic_batch import (
    B, G, ROOT, action, branch, call, combat_subscription, event_graph,
    hit_function, owner, pin, power_amount, proc_interval, secondary_damage,
    source, tidy, value, wire,
)
from create_relic_combat_batch import live_hit, finish_hit

base = effect.base
IDS = ["N017", "N018", "N033", "N035", "N040", "N049", "N050", "N053",
       "N056", "N063", "N065", "N067", "N074", "N080", "N081"]
ROWS = [row for key in IDS for row in base.ROWS if row["id"] == key]
ACTIVE = {"N080": ("Relic.N080.Bandage", 28.0, 10.0, 0.0),
          "N081": ("Relic.N081.BreathSeed", 22.0, 6.0, 0.0)}


def fraction_amount(graph, item_owner, fraction):
    maximum = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.GetFinalStat")
    wire(item_owner, "ReturnValue", maximum, "Target")
    value(maximum, "StatType", "MaxHealth")
    amount = call(graph, "/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble")
    wire(maximum, "ReturnValue", amount, "A")
    value(amount, "B", fraction)
    return amount


def ratio_gate(graph, previous, item_owner, resource, fraction, above=False):
    current = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource")
    wire(item_owner, "ReturnValue", current, "Target")
    value(current, "ResourceType", resource)
    threshold = call(graph, "/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble")
    wire(current, "Maximum", threshold, "A")
    value(threshold, "B", fraction)
    compare = call(graph, "/Script/Engine.KismetMathLibrary." +
                   ("GreaterEqual_DoubleDouble" if above else "LessEqual_DoubleDouble"))
    wire(current, "Current", compare, "A")
    wire(threshold, "ReturnValue", compare, "B")
    return branch(graph, previous, "then", compare)


def restore(graph, previous, row, item_owner, resource, amount, output="then"):
    node = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.Restore" + resource)
    wire(previous, output, node, "execute")
    wire(item_owner, "ReturnValue", node, "Target")
    if isinstance(amount, tuple):
        wire(amount[0], amount[1], node, "Amount")
    else:
        value(node, "Amount", amount)
    info = source(graph, row)
    wire(info, "ARSourceInfo", node, "Source")
    return node


def make_recovery(bp, row):
    key = row["id"]
    graph, check, result, item_owner = hit_function(bp, key in ("N035", "N050", "N063"))
    if key == "N033":
        check = branch(graph, check, "then", result, "bCritical")
    if key in ("N040", "N063"):
        check = ratio_gate(graph, check, item_owner, "Health", 0.5)
    if key == "N074":
        check = ratio_gate(graph, check, item_owner, "Mana", 0.75, True)
    seconds = {"N033": 2, "N035": 4, "N040": 5, "N049": 6, "N050": 3, "N063": 8, "N074": 3}[key]
    store = proc_interval(graph, check, seconds)
    if key in ("N035", "N040", "N063"):
        amount = fraction_amount(graph, item_owner, 0.02)
        restore(graph, store, row, item_owner, "Health", (amount, "ReturnValue"))
    else:
        resource, amount = {"N033": ("Mana", 3), "N049": ("Health", 1),
                            "N050": ("Stamina", 8), "N074": ("Stamina", 3)}[key]
        restore(graph, store, row, item_owner, resource, amount)
    finish_hit(bp, graph)


def make_groggy(bp, row):
    graph, check, result, item_owner, context = live_hit(bp)
    if row["id"] == "N018":
        check = branch(graph, check, "then", result, "bCritical")
    store = proc_interval(graph, check, 4.0)
    from create_relic_resource_batch import groggy_buff
    groggy_buff(graph, store, row, 15 if row["id"] == "N017" else 30)
    finish_hit(bp, graph)


def make_bonus_damage(bp, row):
    graph, check, result, item_owner, context = live_hit(bp)
    critical = row["id"] == "N065"
    if critical:
        check = branch(graph, check, "then", result, "bCritical")
    store = proc_interval(graph, check, 2 if critical else 5)
    amount = power_amount(graph, item_owner, 0.20 if critical else 0.25)
    secondary_damage(graph, store, row, item_owner, (context, "Target"), (amount, "ReturnValue"), "Physical")
    finish_hit(bp, graph)


def make_n056(bp, row):
    effect.make_dot(bp, row, 0.15, 4.0, "Physical", 6.0, critical=True)


def make_n067(bp, row):
    graph, check, result, item_owner = hit_function(bp, False)
    check = branch(graph, check, "then", result, "bCritical")
    store = proc_interval(graph, check, 6.0)
    spec = action(graph, "Utilities|Struct|MakeARShieldSpec")
    value(spec, "Amount", 6)
    value(spec, "Duration", 4)
    wire(source(graph, row), "ARSourceInfo", spec, "Source")
    apply = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.ApplyShield")
    wire(store, "then", apply, "execute")
    wire(item_owner, "ReturnValue", apply, "Target")
    wire(spec, "ARShieldSpec", apply, "Spec")
    base.require(graph.add_member_variable("OwnShields", B.get_array_type(pin(apply, "ReturnValue").get_pin_type())), "Shield handles")
    handles = graph.add_get_member_variable_node("OwnShields")
    add = call(graph, "/Script/Engine.KismetArrayLibrary.Array_AddUnique")
    wire(handles, "OwnShields", add, "TargetArray")
    wire(apply, "ReturnValue", add, "NewItem")
    success = branch(graph, apply, "then", apply, "bSuccess")
    wire(success, "then", add, "execute")
    events, unbind = finish_hit(bp, graph)
    loop = events.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    wire(unbind, "then", loop, "Exec")
    own = events.add_get_member_variable_node("OwnShields")
    wire(own, "OwnShields", loop, "Array")
    remove = call(events, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.RemoveShield")
    wire(loop, "LoopBody", remove, "execute")
    wire(owner(events), "ReturnValue", remove, "Target")
    wire(loop, "ArrayElement", remove, "Handle")
    tidy(events)


def make_active_restore(bp, row):
    graph = event_graph(bp)
    execute = B.add_event_override(bp, "ExecuteItemSkill", unreal.IntPoint(0, 0))
    item_owner = owner(graph)
    if row["id"] == "N080":
        amount = fraction_amount(graph, item_owner, 0.10)
        restored = restore(graph, execute, row, item_owner, "Health", (amount, "ReturnValue"))
    else:
        restored = restore(graph, execute, row, item_owner, "Stamina", 30)
    actions = call(graph, "/Script/Action_RogueLike.ARBaseCharacter.GetActionComponent")
    wire(item_owner, "ReturnValue", actions, "self")
    end = call(graph, "/Script/Action_RogueLike.ARActionComponent.EndAction")
    wire(restored, "then", end, "execute")
    wire(actions, "ReturnValue", end, "self")
    wire(execute, "ActionHandle", end, "Handle")
    tidy(graph)


def main():
    base.preflight()
    builders = {key: make_recovery for key in ("N033", "N035", "N040", "N049", "N050", "N063", "N074")}
    builders.update(N017=make_groggy, N018=make_groggy, N053=make_bonus_damage,
                    N065=make_bonus_damage, N056=make_n056, N067=make_n067,
                    N080=make_active_restore, N081=make_active_restore)
    effect.BUILDERS.update(builders)
    for row in ROWS:
        key = row["id"]
        row.update(base.relic_paths(row))
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    for data in registry.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Action_RogueLike", "ARItemDefinition"), True):
        item = data.get_asset()
        for row in ROWS:
            expected = '(TagName="Item.Type.' + ("ActiveRelic" if row["kind"] == "Active" else "PassiveRelic") + '")'
            if item.get_editor_property("item_type_tag").export_text() == expected and item.get_editor_property("item_id") == row["item_id"]:
                base.require(str(data.package_name) == row["definition_asset"], "Reserved ID conflict: " + row["id"])
    for row in ROWS:
        texture = base.icon(row)
        bp = effect.runtime(row, with_sets=False)
        if row["kind"] == "Passive":
            base.require(not G.get_graph_editor_by_name(bp, "HandleDamageHit").list_nodes_with_errors(), "Handler graph")
        item = effect.definition(row, texture, bp, ACTIVE.get(row["id"]))
        base.pickup(row, item, base.sprite(row, texture))
        unreal.log("RELIC_EXPANSION verified " + row["id"])
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    base.require(errors is not None and len(errors) == 0, "Item catalogue: " + str(errors))
    report = {"version": "0.2.0-relics-batch-4", "mode": "check" if base.CHECK_ONLY else "create",
              "ids": IDS, "item_catalog_valid": True, "gameplay_tested": False,
              "vfx_implemented": False, "sets_implemented": []}
    if not base.CHECK_ONLY:
        base.MANIFEST["version"] = report["version"]
        (base.PROJECT / "Scripts/Relics/relic_manifest.json").write_text(json.dumps(base.MANIFEST, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (base.PROJECT / ("Saved/Relics/batch4_" + report["mode"] + ".json")).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("RELIC_EXPANSION complete " + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
