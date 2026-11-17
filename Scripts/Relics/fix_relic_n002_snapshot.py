"""Patch only N002's kill origin; --apply saves, otherwise verify saved pins."""
import json
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(unreal.Paths.project_dir()) / 'Scripts/Relics'))
import create_effect_relic_batch as e

OUT = e.base.PROJECT / 'Saved/Relics/n002_snapshot_fix_20261114'
PATH = '/Game/Game/Objects/Items/Relics/Passive/N002/Runtime/BP_Relic_N002'


def has(node, name):
    return any(str(p.get_pin_name()) == name for p in node.list_all_pins())


def origin_readers(context):
    return [p.get_owning_node() for p in e.pin(context, 'Target', True).list_connected_pins()
            if str(p.get_pin_name()) == 'self']


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    bp = unreal.load_asset(PATH)
    graph = e.G.get_graph_editor_by_name(bp, 'HandleDamageHit')
    context = next(n for n in graph.list_all_nodes() if has(n, 'ARDamageHitContext'))
    result = next(n for n in graph.list_all_nodes() if has(n, 'bKilledTarget'))
    before_positions = {n.get_name(): (n.get_node_pos().x, n.get_node_pos().y)
                        for n in graph.list_all_nodes()}
    readers = origin_readers(context)
    changed = False
    if '--apply' in sys.argv and readers:
        e.base.require(len(readers) == 1, 'Expected one original-target location lookup')
        original = readers[0]
        consumers = list(e.pin(original, 'ReturnValue', True).list_connected_pins())
        e.base.require(sorted(str(p.get_pin_name()) for p in consumers) == ['B', 'Center', 'Start'],
                       'Expected radius, VFX and LOS consumers')
        killed = e.pin(result, 'bKilledTarget', True)
        conditions = list(killed.list_connected_pins())
        e.base.require(len(conditions) == 1 and str(conditions[0].get_pin_name()) == 'Condition',
                       'Expected existing kill gate')
        # Both inputs are copied booleans, so this AND never evaluates Target.
        ready = e.call(graph, '/Script/Engine.KismetMathLibrary.BooleanAND')
        ready.set_node_pos(original.get_node_pos())
        conditions[0].break_pin_links()
        e.wire(result, 'bKilledTarget', ready, 'A')
        e.wire(context, 'bHasTargetSpatialSnapshot', ready, 'B')
        e.base.require(e.pin(ready, 'ReturnValue', True).try_create_connection(conditions[0]),
                       'Preserve kill gate before cooldown')
        for dest in consumers:
            dest.break_pin_links()
            e.base.require(e.pin(context, 'TargetLocationSnapshot', True).try_create_connection(dest),
                           'Use pre-damage origin')
        graph.remove_nodes([original])
        for node in graph.list_all_nodes():
            if node.get_name() in before_positions:
                pos = node.get_node_pos()
                e.base.require((pos.x, pos.y) == before_positions[node.get_name()], 'Preserve existing layout')
        changed = True

    e.base.require(not origin_readers(context), 'Destroyed Target still dereferenced')
    e.base.require(sorted(str(p.get_pin_name()) for p in
                          e.pin(context, 'TargetLocationSnapshot', True).list_connected_pins())
                   == ['B', 'Center', 'Start'], 'Snapshot consumers')
    availability = list(e.pin(context, 'bHasTargetSpatialSnapshot', True).list_connected_pins())
    e.base.require(len(availability) == 1, 'Snapshot availability gate')
    ready = availability[0].get_owning_node()
    e.base.require(e.pin(ready, 'A').list_connected_pins()[0].get_owning_node() == result,
                   'Snapshot gate also requires kill result')
    e.base.require(str(e.pin(ready, 'A').list_connected_pins()[0].get_pin_name()) == 'bKilledTarget',
                   'Kill gate input')
    e.base.require(str(e.pin(ready, 'ReturnValue', True).list_connected_pins()[0].get_pin_name()) == 'Condition',
                   'Snapshot guards execution')
    visuals = [e.pin(n, 'Id').get_pin_value() for n in graph.list_all_nodes() if has(n, 'Id')]
    e.base.require(visuals == ['FX_N002_area'], 'Preserve N002 area visual')
    e.base.require(e.B.compile_blueprint(bp), 'Compile N002 snapshot patch')
    definition = unreal.load_asset(e.base.definition_path('N002'))
    e.base.require(definition.get_editor_property('item_id') == 2, 'N002 item ID')
    e.base.require(definition.get_editor_property('item_type_tag').export_text() ==
                   '(TagName="Item.Type.PassiveRelic")', 'N002 passive type')
    e.base.require('T2' in list(definition.get_editor_property('additional_tags')), 'N002 literal T2 label')
    e.base.require(definition.get_editor_property('runtime_behavior_class') == e.B.generated_class(bp),
                   'N002 runtime reference')
    e.base.require(definition.get_editor_property('icon') is not None, 'N002 icon reference')
    e.base.require(not definition.get_editor_property('skill_definitions'), 'N002 has no active skill cost')
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    e.base.require(errors is not None and len(errors) == 0, 'Item catalogue: ' + str(errors))
    if changed:
        e.base.save(bp)
    report = dict(success=True, changed=changed, asset=PATH, compile=True,
                  snapshot_consumers=3, visuals=visuals, existing_layout_preserved=True,
                  item_id=2, tier='T2', passive=True, catalogue_valid=True)
    (OUT / ('apply.json' if '--apply' in sys.argv else 'reload.json')).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.log('N002_SNAPSHOT ' + str(report))


if __name__ == '__main__':
    main()
