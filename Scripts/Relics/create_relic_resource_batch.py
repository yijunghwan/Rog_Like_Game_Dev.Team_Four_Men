"""Create/check approved resource reactions and item-owned buffs; no C++ changes."""
import json
from pathlib import Path
import sys
import unreal

sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / 'Scripts/Relics'))
import create_effect_relic_batch as effect
from create_effect_relic_batch import B, G, ROOT, action, branch, call, combat_subscription, event_graph, hit_function, owner, pin, power_amount, proc_interval, secondary_damage, source, tidy, value, wire
from create_relic_expansion_batch import restore
from create_relic_reaction_batch import reaction_function, end_action
from create_relic_combat_batch import finish_hit

base = effect.base
COUNTERS = {'N051': (3, 'Mana', 5), 'N058': (3, 'Groggy', 25),
            'N085': (4, 'Physical', .70), 'N110': (4, 'Magic', 1.60)}
IDS = ['N024', 'N025', 'N026', 'N029', 'N031', 'N038', 'N062', 'N068', 'N090', 'N091', 'N108'] + list(COUNTERS)
ROWS = [r for key in IDS for r in base.ROWS if r['id'] == key]
CONDITIONS = {
    'N024': ('Mana', .25, False, 'StaminaRecoveryPerSecond', 'AdditivePercent', 20),
    'N025': ('Stamina', .25, False, 'ManaRecoveryPerSecond', 'AdditivePercent', 20),
    'N038': ('Health', .50, False, 'DirectDamageAmplification', 'Flat', 10),
    'N062': ('Health', .50, False, 'MoveSpeed', 'AdditivePercent', 12),
    'N068': ('Stamina', .25, False, 'StaminaRecoveryPerSecond', 'AdditivePercent', 35),
    'N091': ('Mana', .75, True, 'DirectDamageAmplification', 'Flat', 15),
}


def item_modifier(graph, previous, row, stat, operation, amount, duration=-1, output='then'):
    spec = action(graph, 'Utilities|Struct|MakeARStatModifierSpec')
    for name, val in [('StatType', stat), ('Operation', operation), ('Value', amount), ('Duration', duration)]:
        value(spec, name, val)
    wire(source(graph, row), 'ARSourceInfo', spec, 'Source')
    apply = call(graph, '/Script/Action_RogueLike.ARLoadoutItemInstance.ApplyItemStatModifier')
    wire(previous, output, apply, 'execute')
    wire(spec, 'ARStatModifierSpec', apply, 'Spec')
    return apply


def groggy_buff(graph, previous, row, amount):
    # Replace our previous handle even at the exact expiry tick; other relics remain intact.
    handle_type = B.get_struct_type(unreal.load_object(None, '/Script/Action_RogueLike.ARStatModifierHandle'))
    base.require(graph.add_member_variable('GroggyBuffHandle', handle_type)
                 or graph.add_get_member_variable_node('GroggyBuffHandle') is not None, 'Groggy buff handle')
    remove = call(graph, '/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemModifier')
    wire(previous, 'then', remove, 'execute')
    wire(graph.add_get_member_variable_node('GroggyBuffHandle'), 'GroggyBuffHandle', remove, 'Handle')
    apply = item_modifier(graph, remove, row, 'GroggyDamageAmplification', 'Flat', amount, 2)
    saved = graph.add_set_member_variable_node('GroggyBuffHandle')
    wire(apply, 'then', saved, 'execute')
    wire(apply, 'ReturnValue', saved, 'GroggyBuffHandle')
    return saved


def resource_handler(bp, resource, name):
    graph = G.create_and_edit_function_graph(bp, name)
    graph.add_graph_input_parameter('Target', B.get_object_reference_type(unreal.Actor.static_class()))
    probe = call(graph, '/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource')
    for field in (('CurrentHealth', 'MaxHealth', 'Delta') if resource == 'Health' else ('Current', 'Maximum', 'Delta')):
        graph.add_graph_input_parameter(field, pin(probe, 'Current').get_pin_type())
    graph.remove_nodes([probe])
    probe = call(graph, '/Script/Action_RogueLike.ARBaseCharacter.ReceiveShieldBroken')
    graph.add_graph_input_parameter('Reason', pin(probe, 'Reason').get_pin_type())
    graph.remove_nodes([probe])
    if resource != 'Health':
        graph.add_graph_input_parameter('Source', B.get_struct_type(unreal.load_object(None, '/Script/Action_RogueLike.ARSourceInfo')))
    return graph, graph.list_all_nodes()[0]


def resource_subscription(bp, resource, handler, initial=None):
    graph = event_graph(bp)
    acquired = graph.find_event_node('ReceiveItemRegistered') or B.add_event_override(bp, 'ReceiveItemRegistered', unreal.IntPoint(0, 0))
    removed = graph.find_event_node('ReceiveItemUnregistered') or B.add_event_override(bp, 'ReceiveItemUnregistered', unreal.IntPoint(0, 600))
    component = call(graph, '/Script/Action_RogueLike.' + ('ARBaseCharacter.GetHealthComponent' if resource == 'Health' else 'ARPlayerCharacter.Get' + resource + 'Component'))
    wire(owner(graph), 'ReturnValue', component, 'self')
    category = 'Health' if resource == 'Health' else resource
    event = 'OnHealthChanged' if resource == 'Health' else 'OnResourceChanged'
    bind = action(graph, 'AR|' + category + '|BindEventto' + event)
    old = pin(acquired, 'then', True).list_connected_pins()
    pin(acquired, 'then', True).break_pin_links()
    wire(acquired, 'then', bind, 'execute')
    wire(component, 'ReturnValue', bind, 'self')
    names = [n for n in graph.list_available_nodes([pin(bind, 'Delegate')]) if n.startswith('EventDispatchers|')]
    base.require(len(names) == 1, 'Resource delegate')
    delegate = action(graph, names[0], [pin(bind, 'Delegate')])
    wire(delegate, 'OutputDelegate', bind, 'Delegate')
    B.set_create_delegate_function(delegate, handler)
    previous = bind
    if initial:
        previous = call(graph, B.generated_class(bp).get_path_name() + '.' + initial)
        wire(bind, 'then', previous, 'execute')
    for old_pin in old:
        base.require(pin(previous, 'then', True).try_create_connection(old_pin), 'Keep registration')
    old = pin(removed, 'then', True).list_connected_pins()
    pin(removed, 'then', True).break_pin_links()
    unbind = action(graph, 'AR|' + category + '|UnbindEventfrom' + event)
    wire(removed, 'then', unbind, 'execute')
    wire(component, 'ReturnValue', unbind, 'self')
    wire(delegate, 'OutputDelegate', unbind, 'Delegate')
    for old_pin in old:
        base.require(pin(unbind, 'then', True).try_create_connection(old_pin), 'Keep unregistration')
    tidy(graph)


def make_condition(bp, row):
    resource, fraction, above, stat, operation, amount = CONDITIONS[row['id']]
    graph = G.create_and_edit_function_graph(bp, 'UpdateCondition')
    entry = graph.list_all_nodes()[0]
    base.require(graph.add_member_variable('ConditionActive', B.get_basic_type_by_name('bool'), 'false'), 'Condition flag')
    base.require(graph.add_member_variable('ConditionHandle', B.get_struct_type(unreal.load_object(None, '/Script/Action_RogueLike.ARStatModifierHandle'))), 'Condition handle')
    check = branch(graph, entry, 'then', call(graph, '/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    current = call(graph, '/Script/Action_RogueLike.ARResourceBlueprintLibrary.GetCurrentResource')
    wire(owner(graph), 'ReturnValue', current, 'Target')
    value(current, 'ResourceType', resource)
    threshold = call(graph, '/Script/Engine.KismetMathLibrary.Multiply_DoubleDouble')
    wire(current, 'Maximum', threshold, 'A')
    value(threshold, 'B', fraction)
    wanted = call(graph, '/Script/Engine.KismetMathLibrary.' + ('GreaterEqual_DoubleDouble' if above else 'LessEqual_DoubleDouble'))
    wire(current, 'Current', wanted, 'A')
    wire(threshold, 'ReturnValue', wanted, 'B')
    changed = call(graph, '/Script/Engine.KismetMathLibrary.NotEqual_BoolBool')
    wire(wanted, 'ReturnValue', changed, 'A')
    wire(graph.add_get_member_variable_node('ConditionActive'), 'ConditionActive', changed, 'B')
    check = branch(graph, check, 'then', changed)
    store = graph.add_set_member_variable_node('ConditionActive')
    wire(check, 'then', store, 'execute')
    wire(wanted, 'ReturnValue', store, 'ConditionActive')
    enabled = branch(graph, store, 'then', wanted)
    apply = item_modifier(graph, enabled, row, stat, operation, amount)
    success = branch(graph, apply, 'then', apply, 'bSuccess')
    handle = graph.add_set_member_variable_node('ConditionHandle')
    wire(success, 'then', handle, 'execute')
    wire(apply, 'ReturnValue', handle, 'ConditionHandle')
    failed = graph.add_set_member_variable_node('ConditionActive')
    wire(success, 'else', failed, 'execute')
    value(failed, 'ConditionActive', 'false')
    remove = call(graph, '/Script/Action_RogueLike.ARLoadoutItemInstance.RemoveOwnItemModifier')
    wire(enabled, 'else', remove, 'execute')
    wire(graph.add_get_member_variable_node('ConditionHandle'), 'ConditionHandle', remove, 'Handle')
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), 'Condition function')
    graph, entry = resource_handler(bp, resource, 'HandleResourceChanged')
    update = call(graph, B.generated_class(bp).get_path_name() + '.UpdateCondition')
    wire(entry, 'then', update, 'execute')
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), 'Condition handler')
    resource_subscription(bp, resource, 'HandleResourceChanged', 'UpdateCondition')


def make_n026(bp, row):
    for resource, other in [('Mana', 'Stamina'), ('Stamina', 'Mana')]:
        handler = 'Handle' + resource + 'Changed'
        graph, entry = resource_handler(bp, resource, handler)
        check = branch(graph, entry, 'then', call(graph, '/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
        reason = call(graph, '/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte')
        wire(entry, 'Reason', reason, 'A')
        value(reason, 'B', unreal.ARResourceChangeReason.CONSUME.value)
        check = branch(graph, check, 'then', reason)
        consumed = call(graph, '/Script/Engine.KismetMathLibrary.Less_DoubleDouble')
        wire(entry, 'Delta', consumed, 'A')
        value(consumed, 'B', 0)
        check = branch(graph, check, 'then', consumed)
        # Store the shared cooldown before recovery can emit a nested resource event.
        restore(graph, proc_interval(graph, check, 4), row, owner(graph), other, 5)
        graph.set_function_is_private()
        tidy(graph)
        base.require(B.compile_blueprint(bp), handler)
        resource_subscription(bp, resource, handler)


def make_n029(bp, row):
    graph, check, result, item_owner, context = reaction_function(bp, health_only=False)
    item_modifier(graph, proc_interval(graph, check, 6), row, 'MoveSpeed', 'AdditivePercent', 15, 3)
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), 'N029 handler')
    combat_subscription(bp, 'HandleDamageReceived', 'OnDamageReceived')


def make_n031(bp, row, recovery="Mana", recovery_amount=8, evasion=5, damage_boost=0):
    graph, check, result, item_owner, context = reaction_function(bp, True)
    stats = call(graph, '/Script/Action_RogueLike.ARBaseCharacter.GetStatsComponent')
    wire(item_owner, 'ReturnValue', stats, 'self')
    guaranteed = call(graph, '/Script/Action_RogueLike.ARStatsComponent.HasGuaranteedEvasion')
    wire(stats, 'ReturnValue', guaranteed, 'self')
    ordinary = call(graph, '/Script/Engine.KismetMathLibrary.Not_PreBool')
    wire(guaranteed, 'ReturnValue', ordinary, 'A')
    previous = proc_interval(graph, branch(graph, check, 'then', ordinary), 5)
    if damage_boost:
        previous = item_modifier(graph, previous, row, 'DirectDamageAmplification', 'Flat', damage_boost, 4)
    restore(graph, previous, row, item_owner, recovery, recovery_amount)
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), 'N031 handler')
    events, unbind = combat_subscription(bp, 'HandleDamageEvaded', 'OnDamageEvaded')
    acquired = events.find_event_node('ReceiveItemRegistered')
    old = pin(acquired, 'then', True).list_connected_pins()
    pin(acquired, 'then', True).break_pin_links()
    apply = item_modifier(events, acquired, row, 'Evasion', 'Flat', evasion)
    for old_pin in old:
        base.require(pin(apply, 'then', True).try_create_connection(old_pin), 'Keep evade subscription')
    tidy(events)


def shield_break_function(bp):
    graph = G.create_and_edit_function_graph(bp, 'HandleShieldBroken')
    graph.add_graph_input_parameter('Target', B.get_object_reference_type(unreal.Actor.static_class()))
    probe = call(graph, '/Script/Action_RogueLike.ARBaseCharacter.ReceiveShieldBroken')
    for name in ('PreviousShield', 'Reason'):
        graph.add_graph_input_parameter(name, pin(probe, name).get_pin_type())
    graph.remove_nodes([probe])
    base.require(graph.add_member_variable('DamageBrokeShield', B.get_basic_type_by_name('bool'), 'false'), 'Break flag')
    entry = graph.list_all_nodes()[0]
    reason = call(graph, '/Script/Engine.KismetMathLibrary.EqualEqual_ByteByte')
    wire(entry, 'Reason', reason, 'A')
    value(reason, 'B', unreal.ARResourceChangeReason.DAMAGE.value)
    remember = graph.add_set_member_variable_node('DamageBrokeShield')
    wire(entry, 'then', remember, 'execute')
    wire(reason, 'ReturnValue', remember, 'DamageBrokeShield')
    graph.set_function_is_private()
    tidy(graph)
    graph = G.create_and_edit_function_graph(bp, 'HandleDamageReceived')
    graph.add_graph_input_parameter('Subject', B.get_object_reference_type(unreal.Actor.static_class()))
    graph.add_graph_input_parameter('Result', B.get_struct_type(unreal.load_object(None, '/Script/Action_RogueLike.ARCombatDamageResult')))
    entry = graph.list_all_nodes()[0]
    item_owner = owner(graph)
    check = branch(graph, entry, 'then', call(graph, '/Script/Action_RogueLike.ARLoadoutItemInstance.IsRegistered'))
    same = call(graph, '/Script/Engine.KismetMathLibrary.EqualEqual_ObjectObject')
    wire(entry, 'Subject', same, 'A')
    wire(item_owner, 'ReturnValue', same, 'B')
    check = branch(graph, check, 'then', same)
    check = branch(graph, check, 'then', graph.add_get_member_variable_node('DamageBrokeShield'), 'DamageBrokeShield')
    reset = graph.add_set_member_variable_node('DamageBrokeShield')
    wire(check, 'then', reset, 'execute')
    value(reset, 'DamageBrokeShield', 'false')
    result = action(graph, 'Utilities|Struct|BreakARCombatDamageResult')
    wire(entry, 'Result', result, 'ARCombatDamageResult')
    alive = call(graph, '/Script/Engine.KismetMathLibrary.Not_PreBool')
    wire(result, 'bKilledTarget', alive, 'A')
    check = branch(graph, reset, 'then', alive)
    return graph, check, item_owner


def shield_break_subscription(bp):
    events, previous_unbind = combat_subscription(bp, 'HandleDamageReceived', 'OnDamageReceived')
    health = call(events, '/Script/Action_RogueLike.ARBaseCharacter.GetHealthComponent')
    wire(owner(events), 'ReturnValue', health, 'self')
    acquired = events.find_event_node('ReceiveItemRegistered')
    old = pin(acquired, 'then', True).list_connected_pins()
    pin(acquired, 'then', True).break_pin_links()
    bind = action(events, 'AR|Health|BindEventtoOnShieldBroken')
    wire(acquired, 'then', bind, 'execute')
    wire(health, 'ReturnValue', bind, 'self')
    for old_pin in old:
        base.require(pin(bind, 'then', True).try_create_connection(old_pin), 'Keep received subscription')
    names = [n for n in events.list_available_nodes([pin(bind, 'Delegate')]) if n.startswith('EventDispatchers|')]
    base.require(len(names) == 1, 'Break delegate')
    delegate = action(events, names[0], [pin(bind, 'Delegate')])
    wire(delegate, 'OutputDelegate', bind, 'Delegate')
    B.set_create_delegate_function(delegate, 'HandleShieldBroken')
    unbind = action(events, 'AR|Health|UnbindEventfromOnShieldBroken')
    wire(previous_unbind, 'then', unbind, 'execute')
    wire(health, 'ReturnValue', unbind, 'self')
    wire(delegate, 'OutputDelegate', unbind, 'Delegate')
    tidy(events)
    return events, unbind



def make_n090(bp, row):
    graph, check, item_owner = shield_break_function(bp)
    restored = restore(graph, proc_interval(graph, check, 10), row, item_owner, 'Stamina', 25)
    item_modifier(graph, restored, row, 'MoveSpeed', 'AdditivePercent', 15, 3)
    graph.set_function_is_private()
    tidy(graph)
    base.require(B.compile_blueprint(bp), 'N090 handlers')
    shield_break_subscription(bp)


def make_n108(bp, row):
    graph = event_graph(bp)
    execute = B.add_event_override(bp, 'ExecuteItemSkill', unreal.IntPoint(0, 0))
    speed = item_modifier(graph, execute, row, 'AttackSpeed', 'AdditivePercent', 30, 5)
    evasion = item_modifier(graph, speed, row, 'Evasion', 'Flat', 10, 5)
    end_action(graph, execute, owner(graph), evasion)
    tidy(graph)


def make_counter(bp, row):
    graph, check, result, item_owner = hit_function(bp, False)
    if row['id'] == 'N110':
        check = branch(graph, check, 'then', result, 'bCritical')
    base.require(graph.add_member_variable('HitCount', B.get_basic_type_by_name('int'), '0'), 'Hit counter')
    base.require(graph.add_member_variable('NextProcTime', B.get_basic_type_by_name('real'), '0.0'), 'Counter interval')
    now = call(graph, '/Script/Action_RogueLike.ARTimeBlueprintLibrary.GetTimeGroupSeconds')
    value(now, 'TimeGroup', 'World')
    ready = call(graph, '/Script/Engine.KismetMathLibrary.GreaterEqual_DoubleDouble')
    wire(now, 'ReturnValue', ready, 'A')
    wire(graph.add_get_member_variable_node('NextProcTime'), 'NextProcTime', ready, 'B')
    # The approved interval gate precedes increment; hits during it leave no charge.
    check = branch(graph, check, 'then', ready)
    increment = call(graph, '/Script/Engine.KismetMathLibrary.Add_IntInt')
    wire(graph.add_get_member_variable_node('HitCount'), 'HitCount', increment, 'A')
    value(increment, 'B', 1)
    count = graph.add_set_member_variable_node('HitCount')
    wire(check, 'then', count, 'execute')
    wire(increment, 'ReturnValue', count, 'HitCount')
    third = call(graph, '/Script/Engine.KismetMathLibrary.GreaterEqual_IntInt')
    wire(graph.add_get_member_variable_node('HitCount'), 'HitCount', third, 'A')
    value(third, 'B', 3)
    check = branch(graph, count, 'then', third)
    reset = graph.add_set_member_variable_node('HitCount')
    wire(check, 'then', reset, 'execute')
    value(reset, 'HitCount', 0)
    seconds, kind, amount = COUNTERS[row['id']]
    previous = proc_interval(graph, reset, seconds)
    if kind == 'Mana':
        restore(graph, previous, row, item_owner, 'Mana', amount)
    elif kind == 'Groggy':
        groggy_buff(graph, previous, row, amount)
    else:
        context = action(graph, 'Utilities|Struct|BreakARDamageHitContext')
        wire(result, 'HitContext', context, 'ARDamageHitContext')
        damage = power_amount(graph, item_owner, amount)
        secondary_damage(graph, previous, row, item_owner, (context, 'Target'), (damage, 'ReturnValue'), kind)
    events, unbind = finish_hit(bp, graph)
    reset = events.add_set_member_variable_node('HitCount')
    wire(unbind, 'then', reset, 'execute')
    value(reset, 'HitCount', 0)
    tidy(events)


def main():
    base.preflight()
    builders = {key: make_condition for key in CONDITIONS}
    builders.update(N026=make_n026, N029=make_n029, N031=make_n031, N090=make_n090, N108=make_n108)
    builders.update({key: make_counter for key in COUNTERS})
    effect.BUILDERS.update(builders)
    for row in ROWS:
        key = row['id']
        row.update(base.relic_paths(row))
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    planned = {(r['kind'], r['item_id']): r['definition_asset'] for r in ROWS}
    for data in registry.get_assets_by_class(unreal.TopLevelAssetPath('/Script/Action_RogueLike', 'ARItemDefinition'), True):
        item = data.get_asset()
        for (kind, item_id), path in planned.items():
            tag = '(TagName="Item.Type.'+('ActiveRelic' if kind=='Active' else 'PassiveRelic')+'")'
            if item.get_editor_property('item_type_tag').export_text()==tag and item.get_editor_property('item_id')==item_id:
                base.require(str(data.package_name)==path, 'Reserved ID conflict: '+path)
    for row in ROWS:
        texture = base.icon(row)
        bp = effect.runtime(row, with_sets=False)
        item = effect.definition(row, texture, bp, ('Relic.N108.Pendulum', 30, 18, 0) if row['id']=='N108' else None)
        base.pickup(row, item, base.sprite(row, texture))
        unreal.log('RELIC_RESOURCE verified '+row['id'])
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    base.require(errors is not None and not errors, 'Item catalogue: '+str(errors))
    report = {'version':'0.2.0-relics-batch-6','mode':'check' if base.CHECK_ONLY else 'create','ids':IDS,
              'item_catalog_valid':True,'gameplay_tested':False,'vfx_implemented':False,'sets_implemented':[]}
    if not base.CHECK_ONLY:
        base.MANIFEST['version'] = report['version']
        (base.PROJECT/'Scripts/Relics/relic_manifest.json').write_text(json.dumps(base.MANIFEST,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (base.PROJECT/('Saved/Relics/batch6_'+report['mode']+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    unreal.log('RELIC_RESOURCE complete')


if __name__ == '__main__':
    main()
