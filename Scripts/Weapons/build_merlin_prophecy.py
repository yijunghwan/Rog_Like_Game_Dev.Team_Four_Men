"""Author Prophecy Realized and share the current-room mark query with later spells."""

import json
import traceback

import unreal

from build_merlin_staff import (
    A, ART, B, EXCALIBUR, ITEMS, OUT, ROOT, Graph, V, actor_position, add_component,
    camera_basis, cdo, class_of, cmp_int, compile_bp, controlled_owner, effect,
    fresh_blueprint, need, obj, pin, put, save, save_blueprint, self_value, spawn, visual_blueprint,
)
from build_merlin_barrier import set_clip
from build_merlin_spells import (
    actor_loop, call_on, can_damage, cast_to, end_action, get_owner, install_events,
    map_runtime, pick, planar_point, register_fields, set_local, source, spell_hit,
)
from import_merlin_staff import MATERIAL_PATH, import_prophecy_effects


PROPHECY = 'ProphecyRealized'
MARK = ROOT + '/Actors/BP_MerlinProphecyMark'
BURST = ROOT + '/Actors/BP_MerlinProphecyBurst'
ASSETS = ('ProphecyEye', 'ProphecyPillar', 'ProphecyWave', 'ProphecyImpact', 'EnhancedProphecyImpact')


def external(g, value, bp, name):
    return V(g.node(g.ed.add_get_member_variable_node(name, class_of(bp).get_path_name()), self=value), name)


def array_loop(g, data):
    node = g.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    put(node, 'Array', data)
    need(g.cursor.handle().try_create_connection(pin(node, 'Exec')), 'Loop array')
    g.at(V(node, 'LoopBody'))
    return V(node, 'ArrayElement'), V(node, 'Completed')


def local_array(g, name, value_kind):
    g.ed.add_local_variable(name, B.get_array_type(value_kind))
    return V(g.ed.add_get_local_variable_node(name), name)


def room_key(g, context):
    return V(g.action('Utilities|Struct|BreakARMapContext', ARMapContext=context), 'RoomInstanceId')


def write_room_filter(runtime):
    g = Graph(runtime, 'IsInProphecyRoom')
    rt, target = g.input('Runtime'), g.input('Target')
    invalid = g.branch(g.yes(g.valid(rt), g.valid(target)))
    host = V(g.api('ARMapRuntimeComponent.GetCurrentHost', self=rt))
    no_room = g.branch(g.yes(g.valid(host), g.no(V(g.api('ARMapRuntimeComponent.IsBusy', self=rt)))))
    actual = room_key(g, V(g.api('ARMapBlueprintLibrary.GetActorMapContext', Actor=target)))
    current = room_key(g, V(g.api('ARMapRuntimeComponent.GetContext', self=rt)))
    equal = V(g.engine('KismetGuidLibrary.EqualEqual_GuidGuid', A=actual, B=current))
    assigned = V(g.engine('KismetGuidLibrary.IsValid_Guid', InGuid=actual))
    different_room = g.branch(g.either(equal, g.no(assigned)))
    room = V(g.engine('ActorComponent.GetOwner', self=host))
    tiles = V(g.engine('Actor.GetComponentByClass', self=room, ComponentClass=unreal.PaperTileMapComponent.static_class()))
    no_tiles = g.branch(g.valid(tiles))
    bounds = g.engine('KismetSystemLibrary.GetComponentBounds', Component=tiles)
    center = V(bounds, 'Origin')
    position = planar_point(g, actor_position(g, target), center)
    g.result(InRoom=g.math('IsPointInBox', Point=position, BoxOrigin=center, BoxExtent=V(bounds, 'BoxExtent')))
    for branch in (invalid, no_room, different_room, no_tiles):
        g.at(branch)
        g.result(InRoom=False)


def write_mark_query(runtime, mark):
    g = Graph(runtime, 'CollectRoomProphecyMarks')
    found = local_array(g, 'RoomMarks', obj(class_of(mark)))
    caster = controlled_owner(g)
    active = g.input('Runtime')
    candidate, finished = actor_loop(g, class_of(mark))
    mark_actor, _ = cast_to(g, candidate, class_of(mark))
    owner_item = external(g, mark_actor, mark, 'Item')
    expires = external(g, mark_actor, mark, 'Expires')
    count = external(g, mark_actor, mark, 'Count')
    is_own = g.math('EqualEqual_ObjectObject', A=owner_item, B=self_value(g))
    available = g.yes(g.gt(count, 0), g.lt(g.now(), expires))
    g.branch(g.yes(is_own, available))
    target = get_owner(g, mark_actor)
    g.branch(can_damage(g, caster, target))
    g.branch(V(g.own('IsInProphecyRoom', Runtime=active, Target=target), 'InRoom'))
    g.engine('KismetArrayLibrary.Array_AddUnique', TargetArray=found, NewItem=mark_actor)
    g.at(finished)
    g.result(Marks=found)


def burst_blueprint(assets):
    bp, created = fresh_blueprint(BURST, unreal.Actor)
    if created:
        for name, priority in [('PillarLayer', 21), ('BurstLayer', 22), ('WaveLayer', -6)]:
            layer = add_component(bp, name, unreal.PaperFlipbookComponent)
            layer.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            layer.set_editor_property('translucency_sort_priority', priority)
    register_fields(bp, [
        ('Mage', obj(unreal.ARPlayerCharacter), '', True), ('GreaterMark', 'bool', 'false', True),
        ('WideBurst', 'bool', 'false', True), ('Start', 'real', '0', False),
        *[(key, 'flipbook', '', False) for key in ASSETS if key != 'ProphecyEye'],
    ], {'DrawBurst': ({}, {})})
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('Start', g.now())
    right, up = camera_basis(g, g.get('Mage'))
    facing = g.math('MakeRotFromXZ', X=right, Z=up)
    g.engine('Actor.K2_SetActorRotation', NewRotation=facing, bTeleportPhysics=True)
    g.engine('Actor.SetActorTickEnabled', bEnabled=True)
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('DrawBurst')
    g = Graph(bp, 'DrawBurst')
    elapsed = g.sub(g.now(), g.get('Start'))
    visible = g.branch(g.ge(elapsed, .77))
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(visible)
    wait_pillar = g.branch(g.ge(elapsed, 10 / 30))
    set_clip(g, 'PillarLayer', g.get('ProphecyPillar'), g.sub(elapsed, 10 / 30))
    wait_impact = g.branch(g.ge(elapsed, .4))
    regular = g.branch(g.get('GreaterMark'))
    set_clip(g, 'BurstLayer', g.get('EnhancedProphecyImpact'), g.sub(elapsed, .4))
    enhanced_path = g.cursor
    g.at(regular)
    set_clip(g, 'BurstLayer', g.get('ProphecyImpact'), g.sub(elapsed, .4))
    wait_wave = g.branch(g.yes(g.get('WideBurst'), g.ge(elapsed, 13 / 30)))
    need(enhanced_path.handle().try_create_connection(pin(wait_wave.node, 'execute')), 'Display shockwave after amplified burst')
    set_clip(g, 'WaveLayer', g.get('ProphecyWave'), g.sub(elapsed, 13 / 30))
    g.result()
    for branch in (wait_wave, wait_impact, wait_pillar):
        g.at(branch)
        g.result()
    compile_bp(bp)
    for key in ASSETS:
        if key != 'ProphecyEye':
            cdo(bp).set_editor_property(key, assets[key])
    save_blueprint(bp)
    return bp


def write_detonation(runtime, mark, burst):
    g = Graph(runtime, 'DetonateProphecyMarks')
    caster = controlled_owner(g)
    centers = local_array(g, 'BurstCenters', B.get_struct_type(unreal.load_object(None, '/Script/CoreUObject.Vector')))
    target_marks = V(g.own('CollectRoomProphecyMarks', Runtime=g.input('Runtime')), 'Marks')
    rune, all_done = array_loop(g, target_marks)
    g.branch(g.valid(rune))
    target = get_owner(g, rune)
    g.branch(can_damage(g, caster, target))
    count = external(g, rune, mark, 'Count')
    point = actor_position(g, target)
    tier_three = cmp_int(g, g.get('Tier'), 3)
    spawn(g, burst, point, caster, Mage=caster, GreaterMark=g.ge(count, 5), WideBurst=tier_three)
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=centers, NewItem=point)
    no_stun = g.branch(g.ge(count, 3))
    stun = g.api('ARCombatBlueprintLibrary.ApplyCrowdControl', Target=target, CCType='Stun', Duration=.5,
                 bAffectedByTenacity=False, Source=source(g, PROPHECY))
    g.at(no_stun)
    popped = call_on(g, mark, 'PopMark', rune, Multiplier=1)
    need(V(stun, 'then').handle().try_create_connection(pin(popped, 'execute')), 'Apply direct detonation after stun')
    g.at(all_done)
    lower_tier = g.branch(tier_three)
    g.own('ApplyProphecySplash', Runtime=g.input('Runtime'), Centers=centers)
    g.result()
    g.at(lower_tier)
    g.result()


def write_splash(runtime):
    g = Graph(runtime, 'ApplyProphecySplash')
    if_empty = g.branch(g.gt(V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=g.input('Centers'))), 0))
    affected = local_array(g, 'AlreadyHit', obj(unreal.Actor))
    enemies = V(g.engine('GameplayStatics.GetAllActorsOfClass', ActorClass=unreal.ARBaseEnemy.static_class()), 'OutActors')
    center, all_done = array_loop(g, g.input('Centers'))
    target, _ = array_loop(g, enemies)
    caster = controlled_owner(g)
    point = actor_position(g, target)
    delta = g.math('Subtract_VectorVector', A=point, B=center)
    unseen = g.no(V(g.engine('KismetArrayLibrary.Array_Contains', TargetArray=affected, ItemToFind=target)))
    within = g.no(g.gt(g.math('VSizeXY', A=delta), 150))
    g.branch(g.yes(g.yes(unseen, within), can_damage(g, caster, target)))
    g.branch(V(g.own('IsInProphecyRoom', Runtime=g.input('Runtime'), Target=target), 'InRoom'))
    g.engine('KismetArrayLibrary.Array_AddUnique', TargetArray=affected, NewItem=target)
    spell_hit(g, caster, target, 'ProphecySplash', .3, on_hit=False)
    g.at(all_done)
    g.result()
    g.at(if_empty)
    g.result()


def write_cast(runtime, visual):
    g = Graph(runtime, 'ExecuteProphecy')
    caster = controlled_owner(g)
    _, up = camera_basis(g, caster)
    above = g.math('Add_VectorVector', A=actor_position(g, caster),
                   B=g.math('Multiply_VectorFloat', A=up, B=145))
    effect(g, visual, above, caster, g.get('ProphecyEye'), '(X=0,Y=0,Z=0)')
    g.own('DetonateProphecyMarks', Runtime=map_runtime(g))
    end_action(g, caster, g.input('Handle'))
    g.result()


def configure_runtime(runtime, mark, burst, visual, assets):
    runtime_pin = obj(unreal.ARMapRuntimeComponent)
    register_fields(runtime, [('ProphecyEye', 'flipbook', '', False)], {
        'IsInProphecyRoom': ({'Runtime': runtime_pin, 'Target': obj(unreal.Actor)}, {'InRoom': 'bool'}),
        'CollectRoomProphecyMarks': ({'Runtime': runtime_pin}, {'Marks': B.get_array_type(obj(class_of(mark)))}),
        'DetonateProphecyMarks': ({'Runtime': runtime_pin}, {}),
        'ApplyProphecySplash': ({'Runtime': runtime_pin, 'Centers': 'array:vector'}, {}),
        'ExecuteProphecy': ({'Handle': 'ARActionHandle'}, {}),
    })
    write_room_filter(runtime)
    write_mark_query(runtime, mark)
    write_splash(runtime)
    write_detonation(runtime, mark, burst)
    write_cast(runtime, visual)
    install_events(runtime)
    compile_bp(runtime)
    cdo(runtime).set_editor_property('ProphecyEye', assets['ProphecyEye'])
    save_blueprint(runtime)


def skill_row():
    sword = A.load_asset(EXCALIBUR + '/DA/DA_Excalibur')
    row = next(x for x in sword.get_editor_property('skill_definitions') if str(x.get_editor_property('skill_id')) == 'SwordThrow')
    action = row.get_editor_property('action_request')
    action.set_editor_property('bCancelOnOtherSkillAction', False)
    for key, value in dict(skill_id=PROPHECY, resource_cost=unreal.ARResourceCost(mana=20, stamina=0),
                           base_cooldown=8., minimum_cooldown=0., bApplyCooldownReduction=False, action_request=action,
                           skill_display_name='예언 실현', skill_icon=A.load_asset(ART + '/HUD/T_ProphecyRealized_Icon_32'),
                           skill_description='현재 방 안의 표식을 기폭합니다. 표식 3개 이상은 0.5초 기절을 부여합니다.').items():
        row.set_editor_property(key, value)
    return row


def main():
    imported = json.loads((OUT / 'Import.json').read_text(encoding='utf-8'))['effects']
    imported.update(import_prophecy_effects(A.load_asset(MATERIAL_PATH)))
    assets = {key: A.load_asset(imported[key]) for key in ASSETS}
    need(all(assets.values()), 'Prophecy effect clips')
    mark = A.load_asset(MARK)
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    need(mark and runtime, 'Existing staff and prophecy marks')
    burst = burst_blueprint(assets)
    configure_runtime(runtime, mark, burst, visual_blueprint(), assets)
    for stage in ('CrystalCaveStaff', 'MerlinStaff'):
        definition = A.load_asset(f'{ITEMS}/{stage}/DA/DA_{stage}')
        rows = [x for x in definition.get_editor_property('skill_definitions') if str(x.get_editor_property('skill_id')) != PROPHECY]
        definition.set_editor_property('skill_definitions', rows + [skill_row()])
        save(definition)
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    need(errors is not None and not errors, str(errors))
    return dict(success=True, runtime=runtime.get_path_name(), burst=burst.get_path_name())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / 'ProphecyRealized.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
