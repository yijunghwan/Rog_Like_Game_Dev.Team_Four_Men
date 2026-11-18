"""Create approved effect relics using UE 5.8's native Blueprint graph editor.

No C++ or existing character/system assets are changed. Existing generated
assets are checked rather than regenerated; --check does not save assets.
"""

import json
from pathlib import Path
import sys

import unreal

sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / "Scripts/Relics"))
import create_relic_batch as base

B = unreal.BlueprintEditorLibrary
G = unreal.BlueprintGraphEditor
ROOT = "/Game/Game/Objects/Items/Relics"
IDS = ["N005", "N010", "N001", "N004", "N002", "N006", "N003"]
ROWS = [row for key in IDS for row in base.ROWS if row["id"] == key]


def pin(node, name, output=False):
    candidates = [p for p in node.list_all_pins()
                  if str(p.get_pin_name()).replace(" ", "") == name.replace(" ", "")]
    result = candidates[0] if len(candidates) == 1 else (node.find_output_pin(name) if output else node.find_input_pin(name))
    base.require(result.is_valid(), "Missing pin: " + node.get_name() + "." + name + " available=" + str([str(p.get_pin_name()) for p in node.list_all_pins()]))
    return result


def wire(node, output, target, input_name):
    base.require(pin(node, output, True).try_create_connection(pin(target, input_name)),
                 "Cannot connect " + node.get_name() + "." + output + " -> " + target.get_name() + "." + input_name)


def value(node, name, text):
    base.require(pin(node, name).set_pin_value(str(text)), "Cannot set pin: " + name)


def call(graph, function):
    node = graph.add_call_function_node(function)
    base.require(node is not None, "Missing function: " + function)
    return node


def action(graph, name, context=None):
    node = graph.create_node_from_name(name, unreal.Vector2D(0, 0), context or [])
    base.require(node is not None, "Missing Blueprint action: " + name)
    return node


def source(graph, row):
    node = action(graph, "Utilities|Struct|MakeARSourceInfo")
    value(node, "Category", "Relic")
    value(node, "SourceId", row["id"])
    value(node, "DisplayName", row["name"])
    return node


def owner(graph):
    return call(graph, "/Script/Action_RogueLike.ARLoadoutItemInstance.GetItemOwner")


def branch(graph, previous, output, condition, condition_pin="ReturnValue"):
    node = graph.add_branch_node()
    wire(previous, output, node, "execute")
    wire(condition, condition_pin, node, "Condition")
    return node


def event_graph(bp):
    return G.get_graph_editor(B.find_event_graph(bp))


def tidy(graph):
    # Three rows keep generated graphs readable without modifying their logic.
    for index, node in enumerate(graph.list_all_nodes()):
        node.set_node_pos(unreal.IntPoint((index // 3) * 360, (index % 3) * 240))
    # UE 5.8's comment creation API omits the protected NodeGuid. Avoid new
    # comment objects; the layout and README document these generated graphs.
    for node in graph.list_comment_nodes():
        graph.remove_comment_node(node)


def combat_subscription(bp, handler, event_name="OnDamageHit"):
    graph = event_graph(bp)
    registered = graph.find_event_node("ReceiveItemRegistered") or B.add_event_override(bp, "ReceiveItemRegistered", unreal.IntPoint(0, 0))
    names = [name for name in graph.list_available_nodes([]) if name.endswith("|GetARCombatSubsystem")]
    base.require(len(names) == 1, "Cannot resolve combat subsystem getter")
    events = action(graph, names[0])
    bind = action(graph, "AR|Combat|BindEventto" + event_name)
    old_registered = pin(registered, "then", True).list_connected_pins()
    pin(registered, "then", True).break_pin_links()
    wire(registered, "then", bind, "execute")
    for old in old_registered:
        base.require(pin(bind, "then", True).try_create_connection(old), "Preserve registration chain")
    wire(events, "ReturnValue", bind, "self")
    names = graph.list_available_nodes([pin(bind, "Delegate")])
    # UE localizes this one menu name; its category is stable and unique here.
    names = [name for name in names if name.startswith("EventDispatchers|")]
    base.require(len(names) == 1, "Cannot resolve Create Event action: " + str(names))
    delegate = action(graph, names[0], [pin(bind, "Delegate")])
    wire(delegate, "OutputDelegate", bind, "Delegate")
    B.set_create_delegate_function(delegate, handler)
    base.require(str(B.get_create_delegate_function(delegate)) == handler, "Delegate function selection")
    unregistered = graph.find_event_node("ReceiveItemUnregistered") or B.add_event_override(bp, "ReceiveItemUnregistered", unreal.IntPoint(0, 600))
    old_unregistered = pin(unregistered, "then", True).list_connected_pins()
    pin(unregistered, "then", True).break_pin_links()
    valid = call(graph, "/Script/Engine.KismetSystemLibrary.IsValid")
    wire(events, "ReturnValue", valid, "Object")
    check = branch(graph, unregistered, "then", valid)
    unbind = action(graph, "AR|Combat|UnbindEventfrom" + event_name)
    wire(check, "then", unbind, "execute")
    wire(events, "ReturnValue", unbind, "self")
    wire(delegate, "OutputDelegate", unbind, "Delegate")
    for old in old_unregistered:
        base.require(pin(unbind, "then", True).try_create_connection(old), "Preserve unregistration chain")
    graph.add_comment_to_nodes("Subscribe once; remove only this relic's handler on unregister.", [bind, unbind], 32)
    tidy(graph)
    return graph, unbind


def hit_function(bp, require_kill, name="HandleDamageHit"):
    graph = G.create_and_edit_function_graph(bp, name)
    graph.add_graph_input_parameter("Subject", B.get_object_reference_type(unreal.Actor.static_class()))
    graph.add_graph_input_parameter("Result", B.get_struct_type(unreal.load_object(None, "/Script/Action_RogueLike.ARCombatDamageResult")))
    entry = graph.list_all_nodes()[0]
    result = action(graph, "Utilities|Struct|BreakARCombatDamageResult")
    wire(entry, "Result", result, "ARCombatDamageResult")
    item_owner = owner(graph)
    same = call(graph, "/Script/Engine.KismetMathLibrary.EqualEqual_ObjectObject")
    wire(entry, "Subject", same, "A")
    wire(item_owner, "ReturnValue", same, "B")
    registered = call(graph, "/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered")
    check = branch(graph, entry, "then", registered)
    check = branch(graph, check, "then", same)
    check = branch(graph, check, "then", result, "bOnHitEffectsTriggered")
    if require_kill:
        check = branch(graph, check, "then", result, "bKilledTarget")
    return graph, check, result, item_owner


def proc_interval(graph, previous, seconds, variable="NextProcTime"):
    base.require(graph.add_member_variable(variable, B.get_basic_type_by_name("real"), "0.0"), "Proc time variable")
    now = call(graph, "/Script/Action_RogueLike.ARTimeBlueprintLibrary.GetTimeGroupSeconds")
    value(now, "TimeGroup", "World")
    next_time = graph.add_get_member_variable_node(variable)
    ready = call(graph, "/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble")
    wire(now, "ReturnValue", ready, "A")
    wire(next_time, variable, ready, "B")
    check = branch(graph, previous, "then", ready)
    add = call(graph, "/Script/Engine.KismetMathLibrary.Add_DoubleDouble")
    wire(now, "ReturnValue", add, "A")
    value(add, "B", seconds)
    store = graph.add_set_member_variable_node(variable)
    wire(check, "then", store, "execute")
    wire(add, "ReturnValue", store, variable)
    return store


def power_amount(graph, item_owner, fraction):
    attack = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.GetFinalStat")
    spell = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.GetFinalStat")
    for node, stat in [(attack, "AttackPower"), (spell, "SpellPower")]:
        wire(item_owner, "ReturnValue", node, "Target")
        value(node, "StatType", stat)
    power = call(graph, "/Script/Engine.KismetMathLibrary.FMax")
    wire(attack, "ReturnValue", power, "A")
    wire(spell, "ReturnValue", power, "B")
    amount = call(graph, "/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble")
    wire(power, "ReturnValue", amount, "A")
    value(amount, "B", fraction)
    return amount


def enemies_loop(graph, previous, output="then", breakable=False):
    query = call(graph, "/Script/Engine.GameplayStatics.GetAllActorsOfClass")
    value(query, "ActorClass", "/Script/Action_RogueLike.ARBaseEnemy")
    wire(previous, output, query, "execute")
    loop = graph.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:" + ("ForEachLoopWithBreak" if breakable else "ForEachLoop"))
    wire(query, "then", loop, "Exec")
    wire(query, "OutActors", loop, "Array")
    return loop


def target_gate(graph, loop, item_owner, center, radius):
    alive = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget")
    wire(item_owner, "ReturnValue", alive, "Attacker")
    wire(loop, "ArrayElement", alive, "Target")
    check = branch(graph, loop, "LoopBody", alive)
    location = call(graph, "/Script/Engine.Actor.K2_GetActorLocation")
    wire(loop, "ArrayElement", location, "self")
    delta = call(graph, "/Script/Engine.KismetMathLibrary.Subtract_VectorVector")
    wire(location, "ReturnValue", delta, "A")
    wire(center[0], center[1], delta, "B")
    distance = call(graph, "/Script/Engine.KismetMathLibrary.VSizeXY")
    wire(delta, "ReturnValue", distance, "A")
    inside = call(graph, "/Script/Engine.KismetMathLibrary.LessEqual_DoubleDouble")
    wire(distance, "ReturnValue", inside, "A")
    if isinstance(radius, tuple):
        wire(radius[0], radius[1], inside, "B")
    else:
        value(inside, "B", radius)
    check = branch(graph, check, "then", inside)
    return check, location, delta


def visible_gate(graph, previous, center, location):
    # WorldStatic, WorldDynamic and the configured ARWorldObstacle object channel.
    # Actors use ARPlayer/AREnemy, so they do not occlude these relic effects.
    trace = call(graph, "/Script/Engine.KismetSystemLibrary.LineTraceSingleForObjects")
    wire(previous, "then", trace, "execute")
    wire(center[0], center[1], trace, "Start")
    wire(location, "ReturnValue", trace, "End")
    graph.add_member_variable("ObstacleTypes", pin(trace, "ObjectTypes").get_pin_type(),
                              "(ObjectTypeQuery1,ObjectTypeQuery2,ObjectTypeQuery13)")
    types = graph.add_get_member_variable_node("ObstacleTypes")
    wire(types, "ObstacleTypes", trace, "ObjectTypes")
    value(trace, "DrawDebugType", "None")
    value(trace, "bTraceComplex", "false")
    clear = call(graph, "/Script/Engine.KismetMathLibrary.Not_PreBool")
    wire(trace, "ReturnValue", clear, "A")
    return branch(graph, trace, "then", clear)


def secondary_damage(graph, previous, row, item_owner, target, amount, attribute, damage_name=None, ignore_defense=False, delivery="Direct"):
    request = action(graph, "Utilities|Struct|MakeARCombatDamageRequest")
    wire(item_owner, "ReturnValue", request, "Attacker")
    wire(target[0], target[1], request, "Target")
    wire(amount[0], amount[1], request, "BaseDamage")
    for name, val in [("Delivery", delivery),
                      ("bApplyGroggyDamage", str(delivery != "DamageOverTime").lower()),
                      ("bCanCrit", "false"), ("bApplyAbsorption", "false"),
                      ("bApplyOnHitEffects", "false"), ("bApplyEvasion", "false"),
                      ("DamageName", damage_name or "Relic." + row["id"]),
                      ("bIgnoreDamageNameInterval", "true")]:
        value(request, name, val)
    value(request, "bIgnoreDefense", str(ignore_defense).lower())
    if isinstance(attribute, tuple):
        wire(attribute[0], attribute[1], request, "Attribute")
    else:
        value(request, "Attribute", attribute)
    info = source(graph, row)
    wire(info, "ARSourceInfo", request, "Source")
    apply = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCombatDamage")
    wire(previous, "then", apply, "execute")
    wire(request, "ARCombatDamageRequest", apply, "Request")
    return apply


def make_n004(bp, row):
    graph = event_graph(bp)
    execute = B.add_event_override(bp, "ExecuteItemSkill", unreal.IntPoint(0, 0))
    item_owner = owner(graph)
    base.require(graph.add_member_variable("CastDamage", B.get_basic_type_by_name("real")), "Cast snapshot")
    amount = power_amount(graph, item_owner, 0.9)
    store = graph.add_set_member_variable_node("CastDamage")
    wire(execute, "then", store, "execute")
    wire(amount, "ReturnValue", store, "CastDamage")
    origin = call(graph, "/Script/Engine.Actor.K2_GetActorLocation")
    wire(item_owner, "ReturnValue", origin, "self")
    loop = enemies_loop(graph, store)
    check, location, delta = target_gate(graph, loop, item_owner, (origin, "ReturnValue"), 450.0)
    direction = call(graph, "/Script/Engine.KismetMathLibrary.Vector_Normal2D")
    wire(delta, "ReturnValue", direction, "A")
    aim = call(graph, "/Script/Action_RogueLike.ARBaseCharacter.GetAimDirection")
    wire(item_owner, "ReturnValue", aim, "self")
    normal_aim = call(graph, "/Script/Engine.KismetMathLibrary.Vector_Normal2D")
    wire(aim, "ReturnValue", normal_aim, "A")
    dot = call(graph, "/Script/Engine.KismetMathLibrary.Dot_VectorVector")
    wire(direction, "ReturnValue", dot, "A")
    wire(normal_aim, "ReturnValue", dot, "B")
    cone = call(graph, "/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble")
    wire(dot, "ReturnValue", cone, "A")
    value(cone, "B", 0.8660254037844386)  # cos(60 degrees / 2)
    check = branch(graph, check, "then", cone)
    check = visible_gate(graph, check, (origin, "ReturnValue"), location)
    snapshot = graph.add_get_member_variable_node("CastDamage")
    apply = secondary_damage(graph, check, row, item_owner, (loop, "ArrayElement"), (snapshot, "CastDamage"), "Magic")
    result = action(graph, "Utilities|Struct|BreakARCombatDamageResult")
    wire(apply, "ReturnValue", result, "ARCombatDamageResult")
    applied = call(graph, "/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte")
    wire(result, "Outcome", applied, "A")
    value(applied, "B", unreal.ARDamageOutcome.APPLIED.value)
    check = branch(graph, apply, "then", applied)
    root = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyCrowdControl")
    wire(check, "then", root, "execute")
    wire(loop, "ArrayElement", root, "Target")
    value(root, "CCType", "Root")
    value(root, "Duration", 1.0)
    info = source(graph, row)
    wire(info, "ARSourceInfo", root, "Source")
    actions = call(graph, "/Script/Action_RogueLike.ARBaseCharacter.GetActionComponent")
    wire(item_owner, "ReturnValue", actions, "self")
    end = call(graph, "/Script/Action_RogueLike.ARActionComponent.EndAction")
    wire(loop, "Completed", end, "execute")
    wire(actions, "ReturnValue", end, "self")
    wire(execute, "ActionHandle", end, "Handle")
    graph.add_comment_to_nodes("450 cm / full 60 degree cone, aim direction, obstacle LOS. Native cost once; always end action.", [execute, loop, root, end], 32)
    tidy(graph)


def make_n002(bp, row):
    graph, check, result, item_owner = hit_function(bp, False)
    context = action(graph, "Utilities|Struct|BreakARDamageHitContext")
    wire(result, "HitContext", context, "ARDamageHitContext")
    killed_with_origin = call(graph, "/Script/Engine.KismetMathLibrary.BooleanAND")
    wire(result, "bKilledTarget", killed_with_origin, "A")
    wire(context, "bHasTargetSpatialSnapshot", killed_with_origin, "B")
    check = branch(graph, check, "then", killed_with_origin)
    store = proc_interval(graph, check, 4.0)
    base.require(graph.add_member_variable("BurstDamage", B.get_basic_type_by_name("real")), "Burst snapshot")
    amount = power_amount(graph, item_owner, 0.5)
    snapshot = graph.add_set_member_variable_node("BurstDamage")
    wire(store, "then", snapshot, "execute")
    wire(amount, "ReturnValue", snapshot, "BurstDamage")
    # Death callbacks may destroy Target before OnDamageHit is broadcast.
    center = (context, "TargetLocationSnapshot")
    loop = enemies_loop(graph, snapshot)
    check, location, delta = target_gate(graph, loop, item_owner, center, 150.0)
    other = call(graph, "/Script/Engine.KismetMathLibrary.NotEqual_ObjectObject")
    wire(context, "Target", other, "A")
    wire(loop, "ArrayElement", other, "B")
    check = branch(graph, check, "then", other)
    check = visible_gate(graph, check, center, location)
    saved = graph.add_get_member_variable_node("BurstDamage")
    secondary_damage(graph, check, row, item_owner, (loop, "ArrayElement"), (saved, "BurstDamage"), "Fire")
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), "N002 handler compile")
    combat_subscription(bp, "HandleDamageHit")


def make_n006(bp, row):
    graph = G.create_and_edit_function_graph(bp, "RestoreNearEnemy")
    entry = graph.list_all_nodes()[0]
    item_owner = owner(graph)
    registered = call(graph, "/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered")
    check = branch(graph, entry, "then", registered)
    origin = call(graph, "/Script/Engine.Actor.K2_GetActorLocation")
    wire(item_owner, "ReturnValue", origin, "self")
    loop = enemies_loop(graph, check, breakable=True)
    check, location, delta = target_gate(graph, loop, item_owner, (origin, "ReturnValue"), 600.0)
    check = visible_gate(graph, check, (origin, "ReturnValue"), location)
    info = source(graph, row)
    mana = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.RestoreMana")
    stamina = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.RestoreStamina")
    for restore in [mana, stamina]:
        wire(item_owner, "ReturnValue", restore, "Target")
        wire(info, "ARSourceInfo", restore, "Source")
        value(restore, "Amount", 6.0)
    wire(check, "then", mana, "execute")
    wire(mana, "then", stamina, "execute")
    wire(stamina, "then", loop, "Break")  # Restore once, even with several enemies.
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), "N006 handler compile")
    events = event_graph(bp)
    acquired = B.add_event_override(bp, "ReceiveItemRegistered", unreal.IntPoint(0, 0))
    timer = call(events, "/Script/Action_RogueLike.ARLoadoutItemInstance.SetGroupedItemTimerByEvent")
    wire(acquired, "then", timer, "execute")
    value(timer, "Time", 8.0)
    value(timer, "bLooping", "true")
    value(timer, "TimeGroup", "World")
    value(timer, "InitialStartDelay", 0.0)
    names = [name for name in events.list_available_nodes([pin(timer, "Event")]) if name.startswith("EventDispatchers|")]
    base.require(len(names) == 1, "Timer event action")
    delegate = action(events, names[0], [pin(timer, "Event")])
    wire(delegate, "OutputDelegate", timer, "Event")
    B.set_create_delegate_function(delegate, "RestoreNearEnemy")
    events.add_comment_to_nodes("Every 8 world seconds from acquisition. No target: skip, never bank. Item unregister clears native timer.", [acquired, timer], 32)
    tidy(events)


def make_n005(bp, row):
    graph, check, result, item_owner = hit_function(bp, True)
    store = proc_interval(graph, check, 2.0)
    restore = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.RestoreStamina")
    wire(store, "then", restore, "execute")
    wire(item_owner, "ReturnValue", restore, "Target")
    value(restore, "Amount", 6.0)
    info = source(graph, row)
    wire(info, "ARSourceInfo", restore, "Source")
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), "N005 handler compile")
    combat_subscription(bp, "HandleDamageHit")


def make_n010(bp, row):
    graph = event_graph(bp)
    base.require(graph.add_member_variable("AcquisitionShield", B.get_struct_type(unreal.load_object(None, "/Script/Action_RogueLike.ARShieldHandle"))), "Shield handle variable")
    registered = B.add_event_override(bp, "ReceiveItemRegistered", unreal.IntPoint(0, 0))
    item_owner = owner(graph)
    maximum = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.GetFinalStat")
    wire(item_owner, "ReturnValue", maximum, "Target")
    value(maximum, "StatType", "MaxHealth")
    amount = call(graph, "/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble")
    wire(maximum, "ReturnValue", amount, "A")
    value(amount, "B", 0.1)
    spec = action(graph, "Utilities|Struct|MakeARShieldSpec")
    wire(amount, "ReturnValue", spec, "Amount")
    value(spec, "Duration", -1.0)
    info = source(graph, row)
    wire(info, "ARSourceInfo", spec, "Source")
    apply = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.ApplyShield")
    wire(registered, "then", apply, "execute")
    wire(item_owner, "ReturnValue", apply, "Target")
    wire(spec, "ARShieldSpec", apply, "Spec")
    store = graph.add_set_member_variable_node("AcquisitionShield")
    wire(apply, "then", store, "execute")
    wire(apply, "ReturnValue", store, "AcquisitionShield")
    unregistered = B.add_event_override(bp, "ReceiveItemUnregistered", unreal.IntPoint(0, 600))
    remove = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.RemoveShield")
    wire(unregistered, "then", remove, "execute")
    wire(item_owner, "ReturnValue", remove, "Target")
    handle = graph.add_get_member_variable_node("AcquisitionShield")
    wire(handle, "AcquisitionShield", remove, "Handle")
    graph.add_comment_to_nodes("Acquire once: 10% of current max HP. No timer/room-entry refill.", [registered, apply, store], 32)
    tidy(graph)


def make_dot(bp, row, fraction, duration, attribute, interval, critical=False):
    graph, check, result, item_owner = hit_function(bp, False)
    context = action(graph, "Utilities|Struct|BreakARDamageHitContext")
    wire(result, "HitContext", context, "ARDamageHitContext")
    alive = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget")
    wire(item_owner, "ReturnValue", alive, "Attacker")
    wire(context, "Target", alive, "Target")
    check = branch(graph, check, "then", alive)
    if critical:
        check = branch(graph, check, "then", result, "bCritical")
    store = proc_interval(graph, check, interval)
    attack = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.GetFinalStat")
    spell = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.GetFinalStat")
    for node, stat in [(attack, "AttackPower"), (spell, "SpellPower")]:
        wire(item_owner, "ReturnValue", node, "Target")
        value(node, "StatType", stat)
    power = call(graph, "/Script/Engine.KismetMathLibrary.FMax")
    wire(attack, "ReturnValue", power, "A")
    wire(spell, "ReturnValue", power, "B")
    amount = call(graph, "/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble")
    wire(power, "ReturnValue", amount, "A")
    value(amount, "B", fraction)
    request = action(graph, "Utilities|Struct|MakeARCombatDamageRequest")
    wire(item_owner, "ReturnValue", request, "Attacker")
    wire(context, "Target", request, "Target")
    wire(amount, "ReturnValue", request, "BaseDamage")
    for name, val in [("Delivery", "DamageOverTime"), ("bApplyGroggyDamage", "false"), ("Attribute", attribute),
                      ("bCanCrit", "false"), ("bApplyAbsorption", "false"),
                      ("bApplyOnHitEffects", "false"), ("bApplyEvasion", "false"),
                      ("DamageName", "Relic." + row["id"]), ("bIgnoreDamageNameInterval", "true")]:
        value(request, name, val)
    info = source(graph, row)
    wire(info, "ARSourceInfo", request, "Source")
    spec = action(graph, "Utilities|Struct|MakeARDamageOverTimeSpec")
    wire(request, "ARCombatDamageRequest", spec, "DamageRequest")
    for name, val in [("Duration", duration), ("TickInterval", 1.0), ("DotName", "Relic." + row["id"]),
                      ("StackPolicy", "RefreshSameName"), ("bApplyStaggerAndGroggyEachTick", "false")]:
        value(spec, name, val)
    apply = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.ApplyDamageOverTime")
    wire(store, "then", apply, "execute")
    wire(spec, "ARDamageOverTimeSpec", apply, "Spec")
    base.require(graph.add_member_variable("OwnDots", B.get_array_type(B.get_struct_type(unreal.load_object(None, "/Script/Action_RogueLike.ARDotHandle")))), "DOT handles")
    handles = graph.add_get_member_variable_node("OwnDots")
    add = call(graph, "/Script/Engine.KismetArrayLibrary.Array_AddUnique")
    wire(handles, "OwnDots", add, "TargetArray")
    wire(apply, "ReturnValue", add, "NewItem")
    success = branch(graph, apply, "then", apply, "bSuccess")
    wire(success, "then", add, "execute")
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), row["id"] + " DOT handler compile")
    events, unbind = combat_subscription(bp, "HandleDamageHit")
    loop = events.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    base.require(loop is not None, "DOT cleanup loop")
    own = events.add_get_member_variable_node("OwnDots")
    wire(unbind, "then", loop, "Exec")
    wire(own, "OwnDots", loop, "Array")
    remove = call(events, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.RemoveDamageOverTime")
    wire(loop, "LoopBody", remove, "execute")
    wire(loop, "ArrayElement", remove, "Handle")
    tidy(events)


def make_n001(bp, row):
    make_dot(bp, row, 0.12, 3.0, "Fire", 4.0)


def companion_function(bp, item_id, active=False):
    """Read actual registered relics; active inventory alone cannot complete a set."""
    graph = G.create_and_edit_function_graph(bp, "HasSetCompanion")
    entry = graph.list_all_nodes()[0]
    returned = graph.add_graph_output_parameter("Found", B.get_basic_type_by_name("bool"))
    base.require(graph.add_local_variable("HasCompanion", B.get_basic_type_by_name("bool"), "false"), "Companion flag")
    reset = graph.add_set_local_variable_node("HasCompanion")
    wire(entry, "then", reset, "execute")
    value(reset, "HasCompanion", "false")
    item_owner = owner(graph)
    loadout = call(graph, "/Script/Action_RogueLike.ARPlayerCharacter.GetLoadoutComponent")
    wire(item_owner, "ReturnValue", loadout, "self")
    relics = call(graph, "/Script/Action_RogueLike.ARLoadoutComponent." + ("GetActiveRelics" if active else "GetPassiveRelics"))
    wire(loadout, "ReturnValue", relics, "self")
    loop = graph.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoopWithBreak")
    wire(reset, "then", loop, "Exec")
    wire(relics, "ReturnValue", loop, "Array")
    valid = call(graph, "/Script/Engine.KismetSystemLibrary.IsValid")
    wire(loop, "ArrayElement", valid, "Object")
    check = branch(graph, loop, "LoopBody", valid)
    registered = call(graph, "/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered")
    wire(loop, "ArrayElement", registered, "self")
    check = branch(graph, check, "then", registered)
    definition = call(graph, "/Script/Action_RogueLike.ARLoadoutItemInstance.GetItemDefinition")
    wire(loop, "ArrayElement", definition, "self")
    same = call(graph, "/Script/Engine.KismetMathLibrary.EqualEqual_ObjectObject")
    wire(definition, "ReturnValue", same, "A")
    value(same, "B", base.definition_path("N" + str(item_id).zfill(3)))
    check = branch(graph, check, "then", same)
    found = graph.add_set_local_variable_node("HasCompanion")
    wire(check, "then", found, "execute")
    value(found, "HasCompanion", "true")
    wire(found, "then", loop, "Break")
    get_found = graph.add_get_local_variable_node("HasCompanion")
    wire(loop, "Completed", returned, "execute")
    wire(get_found, "HasCompanion", returned, "Found")
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), "Companion function compile")


def set_gate(bp, graph, previous):
    query = call(graph, B.generated_class(bp).get_path_name() + ".HasSetCompanion")
    wire(previous, "then", query, "execute")
    return branch(graph, query, "then", query, "Found")


def slow(graph, previous, target, row, percent, duration):
    # Remove this source only, then reapply once. Different sources add together.
    remove = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.RemoveStatModifiersBySource")
    wire(previous, "then", remove, "execute")
    wire(target[0], target[1], remove, "Target")
    value(remove, "Category", "Relic")
    value(remove, "SourceId", row["id"])
    spec = action(graph, "Utilities|Struct|MakeARStatModifierSpec")
    for name, val in [("StatType", "MoveSpeed"), ("Operation", "AdditivePercent"),
                      ("Value", -percent), ("Duration", duration), ("bAffectedByTenacity", "false"),
                      ("HUDDisplay", "Debuff"), ("HUDName", row["name"])]:
        value(spec, name, val)
    info = source(graph, row)
    wire(info, "ARSourceInfo", spec, "Source")
    apply = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.ApplyStatModifier")
    wire(remove, "then", apply, "execute")
    wire(target[0], target[1], apply, "Target")
    wire(spec, "ARStatModifierSpec", apply, "Spec")
    base.require(graph.add_member_variable("SlowTargets", B.get_array_type(B.get_object_reference_type(unreal.Actor.static_class())))
                 or graph.add_get_member_variable_node("SlowTargets") is not None, "Slow target list")
    targets = graph.add_get_member_variable_node("SlowTargets")
    add = call(graph, "/Script/Engine.KismetArrayLibrary.Array_AddUnique")
    wire(targets, "SlowTargets", add, "TargetArray")
    wire(target[0], target[1], add, "NewItem")
    check = branch(graph, apply, "then", apply, "bSuccess")
    wire(check, "then", add, "execute")
    return add


def slow_cleanup(bp, unbind, source_ids):
    graph = event_graph(bp)
    own = graph.add_get_member_variable_node("SlowTargets")
    loop = graph.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    wire(unbind, "then", loop, "Exec")
    wire(own, "SlowTargets", loop, "Array")
    valid = call(graph, "/Script/Engine.KismetSystemLibrary.IsValid")
    wire(loop, "ArrayElement", valid, "Object")
    prev = branch(graph, loop, "LoopBody", valid)
    for key in source_ids:
        remove = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.RemoveStatModifiersBySource")
        wire(prev, "then", remove, "execute")
        wire(loop, "ArrayElement", remove, "Target")
        value(remove, "Category", "Relic")
        value(remove, "SourceId", key)
        prev = remove
    tidy(graph)


def make_n003(bp, row):
    graph, check, result, item_owner = hit_function(bp, False)
    context = action(graph, "Utilities|Struct|BreakARDamageHitContext")
    wire(result, "HitContext", context, "ARDamageHitContext")
    alive = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget")
    wire(item_owner, "ReturnValue", alive, "Attacker")
    wire(context, "Target", alive, "Target")
    check = branch(graph, check, "then", alive)
    store = proc_interval(graph, check, 5.0)
    slow(graph, store, (context, "Target"), row, 10.0, 2.0)
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), "N003 handler compile")
    events, unbind = combat_subscription(bp, "HandleDamageHit")
    slow_cleanup(bp, unbind, ["N003", "Set.S02.2"])


def make_set(bp, row):
    set_id, companion, active, killed, interval = {
        "N002": ("S01", 1, False, True, 5.0),
        "N003": ("S02", 4, True, False, 4.0),
        "N005": ("S03", 6, False, True, 4.0),
    }[row["id"]]
    companion_function(bp, companion, active)
    set_row = {"id": "Set." + set_id + ".2", "name": {"S01": "화로 2세트", "S02": "서리 2세트", "S03": "야전 식기 2세트"}[set_id]}
    handler = "HandleSetDamageHit"
    graph, check, result, item_owner = hit_function(bp, killed, handler)
    check = set_gate(bp, graph, check)
    context = action(graph, "Utilities|Struct|BreakARDamageHitContext")
    wire(result, "HitContext", context, "ARDamageHitContext")
    if not killed:
        alive = call(graph, "/Script/Action_RogueLike.ARCombatBlueprintLibrary.CanDamageTarget")
        wire(item_owner, "ReturnValue", alive, "Attacker")
        wire(context, "Target", alive, "Target")
        check = branch(graph, check, "then", alive)
    store = proc_interval(graph, check, interval, "NextSetProcTime")
    if set_id == "S03":
        maximum = call(graph, "/Script/Action_RogueLike.ARStatsBlueprintLibrary.GetFinalStat")
        wire(item_owner, "ReturnValue", maximum, "Target")
        value(maximum, "StatType", "MaxHealth")
        amount = call(graph, "/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble")
        wire(maximum, "ReturnValue", amount, "A")
        value(amount, "B", 0.03)
        health = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.RestoreHealth")
        wire(store, "then", health, "execute")
        wire(item_owner, "ReturnValue", health, "Target")
        wire(amount, "ReturnValue", health, "Amount")
        mana = call(graph, "/Script/Action_RogueLike.ARResourceBlueprintLibrary.RestoreMana")
        wire(health, "then", mana, "execute")
        wire(item_owner, "ReturnValue", mana, "Target")
        value(mana, "Amount", 8.0)
        info = source(graph, set_row)
        for node in [health, mana]:
            wire(info, "ARSourceInfo", node, "Source")
    elif set_id == "S01":
        base.require(graph.add_member_variable("SetBurstDamage", B.get_basic_type_by_name("real")), "Set burst snapshot")
        amount = power_amount(graph, item_owner, 1.0)
        snapshot = graph.add_set_member_variable_node("SetBurstDamage")
        wire(store, "then", snapshot, "execute")
        wire(amount, "ReturnValue", snapshot, "SetBurstDamage")
        origin = call(graph, "/Script/Engine.Actor.K2_GetActorLocation")
        wire(context, "Target", origin, "self")
        loop = enemies_loop(graph, snapshot)
        check, location, delta = target_gate(graph, loop, item_owner, (origin, "ReturnValue"), 180.0)
        check = visible_gate(graph, check, (origin, "ReturnValue"), location)
        saved = graph.add_get_member_variable_node("SetBurstDamage")
        secondary_damage(graph, check, set_row, item_owner, (loop, "ArrayElement"), (saved, "SetBurstDamage"), "Fire", "Set.S01.2")
    else:
        amount = power_amount(graph, item_owner, 0.6)
        apply = secondary_damage(graph, store, set_row, item_owner, (context, "Target"), (amount, "ReturnValue"), "Magic", "Set.S02.2")
        # OnDamageHit is being dispatched: secondary damage is queued. Slow is
        # independent of that queued result and uses the original valid target.
        slow(graph, apply, (context, "Target"), set_row, 15.0, 3.0)
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), "Set handler compile")
    combat_subscription(bp, handler)


BUILDERS = {"N005": make_n005, "N010": make_n010, "N001": make_n001,
            "N004": make_n004, "N002": make_n002, "N006": make_n006, "N003": make_n003}


def runtime(row, with_sets=True):
    path = row["runtime_asset"]
    if not base.ASSETS.does_asset_exist(path):
        base.require(not base.CHECK_ONLY, "Missing runtime: " + path)
        bp = B.create_blueprint_asset_with_parent(path, unreal.ARLoadoutItemInstance)
        base.require(bp is not None, "Runtime creation: " + path)
        BUILDERS[row["id"]](bp, row)
        base.require(B.compile_blueprint(bp), "Runtime compile: " + path)
        base.ASSETS.set_metadata_tag(bp, "RelicCatalogueId", row["id"])
        base.save(bp)
    bp = base.load(path, unreal.Blueprint)
    base.require(B.get_blueprint_parent_class(bp) == unreal.ARLoadoutItemInstance.static_class(), "Runtime parent: " + path)
    base.require(base.ASSETS.get_metadata_tag(bp, "RelicCatalogueId") == row["id"], "Runtime identity: " + path)
    if with_sets and row["id"] in ("N002", "N003", "N005"):
        if base.ASSETS.get_metadata_tag(bp, "RelicSmallSetStage") != "2":
            base.require(not base.CHECK_ONLY, "Missing small set: " + path)
            make_set(bp, row)
            base.ASSETS.set_metadata_tag(bp, "RelicSmallSetStage", "2")
            base.require(B.compile_blueprint(bp), "Set runtime compile: " + path)
            base.save(bp)
    base.require(B.compile_blueprint(bp), "Runtime compile: " + path)
    if row["id"] in ("N002", "N004", "N006"):
        defaults = unreal.get_default_object(B.generated_class(bp))
        base.require(list(defaults.get_editor_property("ObstacleTypes")) ==
                     [unreal.ObjectTypeQuery.cast(i) for i in (0, 1, 12)],
                     "WorldStatic/WorldDynamic/ARWorldObstacle trace types: " + path)
    graphs = [event_graph(bp)]
    if row["id"] in ("N005", "N001", "N002", "N003"):
        graphs.append(G.get_graph_editor_by_name(bp, "HandleDamageHit"))
    if row["id"] in ("N002", "N003", "N005") and base.ASSETS.get_metadata_tag(bp, "RelicSmallSetStage") == "2":
        graphs += [G.get_graph_editor_by_name(bp, name) for name in ("HasSetCompanion", "HandleSetDamageHit")]
    if row["id"] == "N006":
        graphs.append(G.get_graph_editor_by_name(bp, "RestoreNearEnemy"))
    base.require(all(not graph.list_nodes_with_errors() for graph in graphs), "Runtime graph errors: " + path)
    if not base.CHECK_ONLY:
        # PostLoad repairs GUIDs in older generated comments. Save that native
        # repair along with the verified BP; Python cannot edit protected GUIDs.
        base.save(bp)
    return bp


def definition(row, texture, bp, skill_config=None):
    if row["id"] == "N004":
        skill_config = ("Relic.N004.IceBreath", 18.0, 8.0, 0.0)
    base.require((skill_config is not None) == (row["kind"] == "Active"), "Active skill configuration")
    path = row["definition_asset"]
    labels = ["Relic.Catalogue.132", "Relic." + row["id"], row["tier"]]
    if row["set"] != "없음":
        labels.append("Set." + row["set"])
    if not base.ASSETS.does_asset_exist(path):
        base.require(not base.CHECK_ONLY, "Missing definition: " + path)
        factory = unreal.DataAssetFactory()
        factory.set_editor_property("data_asset_class", unreal.ARItemDefinition)
        asset = base.create(path, unreal.ARItemDefinition, factory)
        tag = unreal.GameplayTag()
        base.require(tag.import_text('(TagName="Item.Type.' + ("ActiveRelic" if row["kind"] == "Active" else "PassiveRelic") + '")'), "Relic tag")
        for key, val in [("item_type_tag", tag), ("item_id", row["item_id"]), ("additional_tags", labels),
                         ("display_name", row["name"]), ("short_description", row.get("short_description", row["effect"])),
                         ("detailed_description", row.get("detailed_description", row["effect"])), ("icon", texture),
                         ("runtime_behavior_class", B.generated_class(bp))]:
            asset.set_editor_property(key, val)
        if skill_config is not None:
            skill = unreal.ARSkillDefinition()
            skill.set_editor_property("skill_id", skill_config[0])
            skill.set_editor_property("input_mode", unreal.ARSkillInputMode.ACTIVE_RELIC_SLOT)
            skill.set_editor_property("slot_skill_index", 1)
            skill.set_editor_property("base_cooldown", skill_config[1])
            skill.set_editor_property("cooldown_time_group", unreal.ARTimeGroup.PLAYER)
            skill.set_editor_property("bApplyCooldownReduction", True)
            skill.set_editor_property("bScaleWithAttackSpeed", False)
            cost = unreal.ARResourceCost()
            cost.set_editor_property("mana", skill_config[2])
            cost.set_editor_property("stamina", skill_config[3])
            skill.set_editor_property("resource_cost", cost)
            skill.set_editor_property("skill_display_name", row.get("ability_name", row["name"]))
            skill.set_editor_property("skill_description", row["effect"])
            skill.set_editor_property("skill_icon", texture)
            asset.set_editor_property("skill_definitions", [skill])
        base.save(asset)
    asset = base.load(path, unreal.ARItemDefinition)
    base.require(asset.get_editor_property("item_type_tag").export_text() == '(TagName="Item.Type.' + ("ActiveRelic" if row["kind"] == "Active" else "PassiveRelic") + '")', "DA type")
    for key, val in [("item_id", row["item_id"]), ("display_name", row["name"]), ("short_description", row.get("short_description", row["effect"]))]:
        base.require(str(asset.get_editor_property(key)) == str(val), "Definition " + key + ": " + path)
    base.require(list(asset.get_editor_property("additional_tags")) == labels, "Definition labels")
    base.require(asset.get_editor_property("icon") == texture, "Definition icon")
    base.require(asset.get_editor_property("runtime_behavior_class") == B.generated_class(bp), "Definition runtime")
    skills = asset.get_editor_property("skill_definitions")
    base.require(len(asset.get_editor_property("default_stat_modifiers")) == 0, "Unexpected DA modifiers")
    base.require(len(skills) == (1 if row["kind"] == "Active" else 0), "Unexpected DA skills")
    if skill_config is not None:
        base.require(skills[0].input_mode == unreal.ARSkillInputMode.ACTIVE_RELIC_SLOT
                     and skills[0].slot_skill_index == 1 and str(skills[0].skill_id) == skill_config[0]
                     and skills[0].base_cooldown == skill_config[1]
                     and skills[0].cooldown_time_group == unreal.ARTimeGroup.PLAYER
                     and skills[0].get_editor_property("bApplyCooldownReduction")
                     and not skills[0].get_editor_property("bScaleWithAttackSpeed")
                     and skills[0].resource_cost.mana == skill_config[2]
                     and skills[0].resource_cost.stamina == skill_config[3], "Active slot/cost/cooldown")
    return asset


def main():
    base.preflight()
    for row in ROWS:
        key = row["id"]
        row.update(base.relic_paths(row))
    planned = {('(TagName="Item.Type.' + ("ActiveRelic" if row["kind"] == "Active" else "PassiveRelic") + '")',
                row["item_id"]): row["definition_asset"] for row in ROWS}
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    for data in registry.get_assets_by_class(unreal.TopLevelAssetPath("/Script/Action_RogueLike", "ARItemDefinition"), True):
        item = data.get_asset()
        key = (item.get_editor_property("item_type_tag").export_text(), item.get_editor_property("item_id"))
        base.require(key not in planned or str(data.package_name) == planned[key],
                     "Reserved effect Item Id conflicts: " + str(data.package_name))
    for row in ROWS:
        key = row["id"]
        texture = base.icon(row)
        bp = runtime(row, with_sets=False)
        item = definition(row, texture, bp)
        base.pickup(row, item, base.sprite(row, texture))
        unreal.log("RELIC_EFFECT verified " + key)
    # Companion DA references must exist before any set graph is constructed.
    for row in ROWS:
        if row["id"] in ("N002", "N003", "N005"):
            runtime(row)
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    base.require(errors is not None and len(errors) == 0, "Item catalogue: " + str(errors))
    report = {"version": "0.2.0-relics-batch-2", "mode": "check" if base.CHECK_ONLY else "create",
              "ids": IDS, "runtime_blueprints": len(ROWS), "item_catalog_valid": True,
              "gameplay_tested": False, "vfx_implemented": False, "sets_implemented": ["S01.2", "S02.2", "S03.2"]}
    if not base.CHECK_ONLY:
        base.MANIFEST["version"] = report["version"]
        (base.PROJECT / "Scripts/Relics/relic_manifest.json").write_text(
            json.dumps(base.MANIFEST, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (base.PROJECT / ("Saved/Relics/batch2_" + report["mode"] + ".json")).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    unreal.log("RELIC_EFFECT complete " + json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
