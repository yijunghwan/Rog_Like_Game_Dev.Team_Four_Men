"""Connect Merlin's spell rotation and prophecy marks to the common Unreal gameplay APIs."""

import json
import traceback

import unreal

import build_merlin_staff as basic
from build_merlin_staff import (
    A, ART, B, ITEMS, OUT, ROOT, Graph, V, actor_position, add_component, add_variable,
    aim_direction, body, camera_basis, cdo, class_of, cmp_int, compile_bp, controlled_owner,
    declare, effect, fresh_blueprint, kind, need, obj, pin, put, save, save_blueprint,
    self_value, spawn, timed, visual_blueprint, wall_trace,
)


SPELL = 'MerlinSpellbook'
MAP_MANAGER = '/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C'
SPELL_CLIPS = ('ArcaneBeam', 'EnhancedBeam', 'BeamImpact', 'DragonBreath', 'EnhancedBreath',
               'RockfallCast', 'RockfallTarget', 'ProphecyImpact')

# 2026-11-26 v9 playtest tuning. Hit tests now include the enemy capsule radius.
# (clip, empowered clip, release seconds, total seconds) per spell index 0 beam / 1 breath / 2 rockfall.
SPELL_TIMING = (('ArcaneBeam', 'EnhancedBeam', .10, .40), ('DragonBreath', 'EnhancedBreath', .15, .60),
                ('RockfallCast', None, None, .15))
BEAM_LENGTH, BEAM_HALF_WIDTH, BEAM_EMPOWERED_HALF_WIDTH = 900, 90, 180       # half width x3 (was 30 / 60)
BREATH_RANGE, BREATH_COS = 800, .7660444                                    # x2 range, 40 degrees each side
BREATH_RESONANT_RANGE, BREATH_RESONANT_COS = 1200, .656                     # resonance: x1.5 range, 49 degrees (matches the art)
# v10: art scaled to the hit areas (local X = along the aim, Z = across). Beam art was 0.6 m wide, breath 4 m / 30 deg.
BEAM_ART_SCALE = '(X=1.000000,Y=1.000000,Z=3.000000)'
BREATH_ART_SCALE, BREATH_RESONANT_ART_SCALE = '(X=2.000000,Y=1.000000,Z=2.900000)', '(X=3.000000,Y=1.000000,Z=6.000000)'
ROCK_ART_SCALE, ROCK_ART_LAYER = '(X=1.500000,Y=1.000000,Z=1.500000)', -30.
ROCK_RADIUS, ROCK_DELAY, ROCK_AIM_ASSIST = 300, .8, 300                     # x1.5 radius, 0.8 s, snap within 3 m
ROCK_ART_IMPACT = 1.2                                                       # impact frame time of the falling art
ROCK_RESONANT = ((0, 0, 0.), (90, -130, .2), (90, 130, .4))                 # world X/Y offset cm, extra delay
MARK_SECONDS = 10
MARK_BREATH, MARK_BREATH_RESONANT, MARK_ROCK = 2, 4, 3
RESONANCE_MANA = 1.5


def source(g, name):
    return V(g.action('Utilities|Struct|MakeARSourceInfo', Category='Weapon', SourceId='MerlinStaff.' + name), 'ARSourceInfo')


def register_fields(bp, fields, functions):
    for name, typ, default, exposed in fields:
        if name not in B.list_member_variable_names(bp, False):
            add_variable(bp, name, typ, default, spawn=exposed)
    for name, (inputs, outputs) in functions.items():
        if not B.find_graph(bp, name):
            declare(bp, name, inputs, outputs)
    compile_bp(bp)


def call_on(g, bp, fn, instance, **args):
    return g.call(class_of(bp).get_path_name() + '.' + fn, self=instance, **args)


def cast_to(g, value, klass):
    node = g.ed.create_node_from_name('Utilities|Casting|CastToActor', unreal.Vector2D(), [])
    need(node and g.ed.retarget_node_class(node, unreal.Actor.static_class(), klass), 'Actor cast')
    put(node, 'Object', value)
    need(g.cursor.handle().try_create_connection(pin(node, 'execute')), 'Connect actor cast')
    converted = next(p for p in node.list_all_pins() if str(p.get_pin_name()).startswith('As'))
    g.at(V(node, 'then'))
    return V(node, str(converted.get_pin_name())), V(node, 'CastFailed')


def actor_loop(g, klass):
    query = g.engine('GameplayStatics.GetAllActorsOfClass', ActorClass=klass)
    macro = g.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    put(macro, 'Array', V(query, 'OutActors'))
    need(g.cursor.handle().try_create_connection(pin(macro, 'Exec')), 'Run actor loop')
    g.at(V(macro, 'LoopBody'))
    return V(macro, 'ArrayElement'), V(macro, 'Completed')


def get_owner(g, target=None):
    return V(g.engine('Actor.GetOwner', **({'self': target} if target else {})))


def set_local(g, name, typ, value):
    g.ed.add_local_variable(name, kind(typ))
    g.node(g.ed.add_set_local_variable_node(name), **{name: value})
    return V(g.ed.add_get_local_variable_node(name), name)


def spell_hit(g, mage, target, name, coefficient, *, attribute='Magic', on_hit=True, stagger=None, base=0):
    request = damage_request(g, mage, target, name, coefficient, attribute, on_hit)
    applied = V(g.api('ARCombatBlueprintLibrary.ApplyCombatDamage', Request=request))
    result = g.action('Utilities|Struct|BreakARCombatDamageResult', ARCombatDamageResult=applied)
    is_applied = g.engine('KismetMathLibrary.EqualEqual_ByteByte', A=V(result, 'Outcome'), B=str(unreal.ARDamageOutcome.APPLIED.value))
    miss = g.branch(V(is_applied))
    if stagger is not None:
        g.api('ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult', DamageResult=applied,
              BaseStaggerDamage=base, StaggerMultiplier=stagger, Source=source(g, name), EffectName='MerlinStaff.' + name)
    return result, miss


def damage_request(g, mage, target, name, coeff, attribute, on_hit, dot=False):
    return V(g.action('Utilities|Struct|MakeARCombatDamageRequest', Attacker=mage, Target=target,
                      Attribute=attribute, SpellPowerCoefficient=coeff, DamageName='MerlinStaff.' + name,
                      Source=source(g, name), bIgnoreDamageNameInterval=True, bApplyOnHitEffects=on_hit,
                      Delivery='DamageOverTime' if dot else 'Direct', bApplyGroggyDamage=on_hit,
                      bApplyEvasion=on_hit, bCanCrit=on_hit), 'ARCombatDamageRequest')


def burn(g, mage, target):
    request = damage_request(g, mage, target, 'DragonBurn', .1, 'Fire', False, True)
    spec = V(g.action('Utilities|Struct|MakeARDamageOverTimeSpec', DamageRequest=request, Duration=3,
                      TickInterval=1, DotName='MerlinStaff.DragonBurn', StackPolicy='RefreshSameName',
                      bApplyStaggerAndGroggyEachTick=False), 'ARDamageOverTimeSpec')
    g.api('ARCombatBlueprintLibrary.ApplyDamageOverTime', Spec=spec)


def body_radius(g, target):
    capsule = V(g.engine('Actor.GetComponentByClass', self=target, ComponentClass=unreal.CapsuleComponent.static_class()))
    return V(g.engine('CapsuleComponent.GetScaledCapsuleRadius', self=capsule))


def can_damage(g, mage, target):
    return V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=mage, Target=target))


def caster_alive(g, item, mage):
    health = V(g.api('ARBaseCharacter.GetHealthComponent', self=mage))
    return g.yes(g.yes(g.valid(mage), V(g.api('ARLoadoutItemInstance.IsRegistered', self=item))),
                 g.no(V(g.api('ARHealthComponent.IsDead', self=health))))


def mark_blueprint():
    bp, created = fresh_blueprint(ROOT + '/Actors/BP_MerlinProphecyMark', unreal.Actor)
    if created:
        art = add_component(bp, 'Rune', unreal.PaperFlipbookComponent)
        art.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        art.set_editor_property('translucency_sort_priority', 25)
    register_fields(bp, [
        ('Item', obj(unreal.ARLoadoutItemInstance), '', True), ('Cap', 'int', '3', True),
        ('Count', 'real', '0', False), ('Expires', 'real', '0', False),
        ('Amplified', 'bool', 'false', False), ('Detonating', 'bool', 'false', False),
        ('Bonus', 'ARStatModifierHandle', '', False), ('RuneClips', B.get_array_type(kind('flipbook')), '', False),
    ], {'AddMark': ({'Amount': 'real'}, {}), 'PopMark': ({'Multiplier': 'real'}, {})})

    g = Graph(bp, 'AddMark')
    g.set('Count', g.math('FMin', A=g.add(g.get('Count'), g.input('Amount')), B=g.get('Cap')))
    g.set('Expires', g.add(g.now(), MARK_SECONDS))
    # 3 + 4 + 5 clips, grouped by cap and ordered by stack count.
    cap_offset = g.math('SelectInt', A=3, B=7, bPickA=cmp_int(g, g.get('Cap'), 4))
    cap_offset = g.math('SelectInt', A=0, B=cap_offset, bPickA=cmp_int(g, g.get('Cap'), 3))
    index = g.math('Round', A=g.sub(g.add(cap_offset, g.get('Count')), 1))
    g.engine('PaperFlipbookComponent.SetFlipbook', self=g.get('Rune'), NewFlipbook=g.arrayget(g.get('RuneClips'), index))
    g.engine('PaperFlipbookComponent.Play', self=g.get('Rune'))
    ignore = g.branch(g.yes(g.no(g.get('Amplified')), g.ge(g.get('Count'), g.get('Cap'))))
    spec = V(g.action('Utilities|Struct|MakeARStatModifierSpec', StatType='MagicDamageTakenIncrease',
                      Value=10, Duration=-1, Source=source(g, 'Mark')), 'ARStatModifierSpec')
    modifier = g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=get_owner(g), Spec=spec)
    g.set('Bonus', V(modifier))
    g.set('Amplified', V(modifier, 'bSuccess'))
    g.result()
    g.at(ignore)
    g.result()

    g = Graph(bp, 'PopMark')
    skip = g.branch(g.yes(g.no(g.get('Detonating')), g.lt(g.now(), g.get('Expires'))))
    g.set('Detonating', True)
    mage = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    coeff = g.add(.3, g.mul(g.sub(g.get('Cap'), 3), .05))
    result, miss = spell_hit(g, mage, get_owner(g), 'Prophecy',
                             g.mul(g.mul(g.get('Count'), coeff), g.input('Multiplier')), on_hit=False)
    lower_tier = g.branch(g.gt(g.get('Cap'), 3))
    g.api('ARStatsBlueprintLibrary.RemoveStatModifiersBySource', Target=mage, Category='Weapon', SourceId='MerlinStaff.Nimue')
    spec = V(g.action('Utilities|Struct|MakeARStatModifierSpec', StatType='DirectDamageReduction',
                      Operation='IndependentDamageReduction', Value=10, Duration=3, Source=source(g, 'Nimue')), 'ARStatModifierSpec')
    g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=mage, Spec=spec)
    still_alive = g.branch(V(result, 'bKilledTarget'))
    g.api('ARResourceBlueprintLibrary.RestoreMana', Target=mage, Amount=5, Source=source(g, 'Nimue'))
    cleanup = g.engine('Actor.K2_DestroyActor')
    for branch in (skip, miss, lower_tier, still_alive):
        need(branch.handle().try_create_connection(pin(cleanup, 'execute')), 'Remove spent mark')
    g.result()

    g = Graph(bp, 'ReceiveTick', event=True)
    target = get_owner(g)
    mage = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    expired = g.branch(g.yes(g.yes(caster_alive(g, g.get('Item'), mage), can_damage(g, mage, target)),
                             g.lt(g.now(), g.get('Expires'))))
    right, up = camera_basis(g, mage)
    # v9: under the feet, so big bodies never hide it: screen bottom of the body sprite, a little lower,
    # drawn 30 cm above the floor (above floor telegraphs, below bodies).
    body = V(g.engine('Actor.GetComponentByClass', self=target, ComponentClass=unreal.PaperFlipbookComponent.static_class()))
    bounds = g.engine('KismetSystemLibrary.GetComponentBounds', Component=body)
    reach = g.math('Dot_VectorVector', A=V(bounds, 'BoxExtent'), B=g.math('Vector_GetAbs', A=up))
    # 2026-11-27 (Q constellation, star-point marks): over the head instead of under the feet - outside the body bounds,
    # so big bodies still never hide it.
    feet = g.math('Add_VectorVector', A=V(bounds, 'Origin'), B=g.math('Multiply_VectorFloat', A=up, B=g.add(reach, 10)))
    capsule = V(g.engine('Actor.GetComponentByClass', self=target, ComponentClass=unreal.CapsuleComponent.static_class()))
    floor = g.sub(V(g.engine('KismetMathLibrary.BreakVector', InVec=actor_position(g, target)), 'Z'),
                  V(g.engine('CapsuleComponent.GetScaledCapsuleHalfHeight', self=capsule)))
    split = g.engine('KismetMathLibrary.BreakVector', InVec=feet)
    # v10: still at the feet, but drawn 8 cm in front of the body so legs never hide it.
    position = V(g.engine('KismetMathLibrary.MakeVector', X=V(split, 'X'), Y=V(split, 'Y'),
                          Z=g.add(V(g.engine('KismetMathLibrary.BreakVector', InVec=actor_position(g, target)), 'Z'), 8)))
    g.engine('Actor.K2_SetActorLocation', NewLocation=position)
    g.engine('SceneComponent.K2_SetWorldRotation', self=g.get('Rune'), NewRotation=g.math('MakeRotFromXZ', X=right, Z=up))
    g.at(expired)
    g.engine('Actor.K2_DestroyActor')
    g = Graph(bp, 'ReceiveEndPlay', event=True)
    g.branch(g.get('Amplified'))
    g.api('ARStatsBlueprintLibrary.RemoveStatModifier', Target=get_owner(g), Handle=g.get('Bonus'))
    save_blueprint(bp)
    return bp


def install_mark_lookup(bp, mark):
    mark_type = obj(class_of(mark))
    register_fields(bp, [], {'FindProphecyMark': ({'Target': obj(unreal.Actor), 'Item': obj(unreal.ARLoadoutItemInstance)}, {'Mark': mark_type})})
    g = Graph(bp, 'FindProphecyMark')
    actor, finished = actor_loop(g, class_of(mark))
    typed, _ = cast_to(g, actor, class_of(mark))
    item = V(g.node(g.ed.add_get_member_variable_node('Item', class_of(mark).get_path_name()), self=typed), 'Item')
    owner_match = g.math('EqualEqual_ObjectObject', A=get_owner(g, typed), B=g.input('Target'))
    item_match = g.math('EqualEqual_ObjectObject', A=item, B=g.input('Item'))
    g.branch(g.yes(owner_match, item_match))
    g.result(Mark=typed)
    g.at(finished)
    g.result(Mark='None')
    register_fields(bp, [], {'ApplyProphecyMark': ({'Target': obj(unreal.Actor), 'Item': obj(unreal.ARLoadoutItemInstance),
                                                   'Cap': 'int', 'Amount': 'real'}, {})})
    g = Graph(bp, 'ApplyProphecyMark')
    target, item = g.input('Target'), g.input('Item')
    apply_mark(g, mark, target, item, g.input('Cap'), g.input('Amount'))
    compile_bp(bp)


def apply_mark(g, mark, target, item, cap, amount):
    node = g.own('FindProphecyMark', Target=target, Item=item)
    existing = V(node, 'Mark')
    missing = g.branch(g.valid(existing))
    call_on(g, mark, 'AddMark', existing, Amount=amount)
    g.result()
    g.at(missing)
    placed = spawn(g, mark, actor_position(g, target), target, Item=item, Cap=cap)
    call_on(g, mark, 'AddMark', V(placed), Amount=amount)
    g.result()


def map_runtime(g):
    manager = V(g.engine('GameplayStatics.GetActorOfClass', ActorClass=unreal.load_class(None, MAP_MANAGER)))
    return V(g.engine('Actor.GetComponentByClass', self=manager, ComponentClass=unreal.ARMapRuntimeComponent.static_class()))


def planar_point(g, point, z_from):
    raw = g.engine('KismetMathLibrary.BreakVector', InVec=point)
    height = g.engine('KismetMathLibrary.BreakVector', InVec=z_from)
    return V(g.engine('KismetMathLibrary.MakeVector', X=V(raw, 'X'), Y=V(raw, 'Y'), Z=V(height, 'Z')))


def clear_line(g, start, end):
    wall, _ = wall_trace(g.ed, g.cursor.node, (start.node, start.name), (end.node, end.name), radius=2)
    g.at(V(wall, 'then'))
    return g.no(V(wall))


def write_rock_target(g, admit_only=False):
    mage = controlled_owner(g)
    origin = actor_position(g, mage)
    target = planar_point(g, V(g.api('ARPlayerCharacter.GetAimWorldLocation', self=mage)), origin)
    rt = map_runtime(g)
    unavailable = g.branch(g.yes(g.valid(rt), V(g.api('ARPlayerCharacter.HasAimWorldLocation', self=mage))))
    host = V(g.api('ARMapRuntimeComponent.GetCurrentHost', self=rt))
    no_room = g.branch(g.yes(g.valid(host), g.no(V(g.api('ARMapRuntimeComponent.IsBusy', self=rt)))))
    room = V(g.engine('ActorComponent.GetOwner', self=host))
    tiles = V(g.engine('Actor.GetComponentByClass', self=room, ComponentClass=unreal.PaperTileMapComponent.static_class()))
    no_tiles = g.branch(g.valid(tiles))
    bounds = g.engine('KismetSystemLibrary.GetComponentBounds', Component=tiles)
    center = V(bounds, 'Origin')
    check = g.math('IsPointInBox', Point=planar_point(g, target, center), BoxOrigin=center, BoxExtent=V(bounds, 'BoxExtent'))
    outside = g.branch(check)
    if admit_only:
        g.result(ReturnValue=clear_line(g, origin, target))
    else:
        # v9: snap to the nearest living enemy within ROCK_AIM_ASSIST of the cursor.
        set_local(g, 'AssistDistance', 'real', ROCK_AIM_ASSIST)
        set_local(g, 'AssistPoint', 'vector', target)
        enemy, done = actor_loop(g, unreal.ARBaseEnemy.static_class())
        gap = g.math('VSizeXY', A=g.math('Subtract_VectorVector', A=actor_position(g, enemy), B=target))
        best = V(g.ed.add_get_local_variable_node('AssistDistance'), 'AssistDistance')
        g.branch(g.yes(can_damage(g, mage, enemy), g.lt(gap, best)))
        g.node(g.ed.add_set_local_variable_node('AssistDistance'), AssistDistance=gap)
        g.node(g.ed.add_set_local_variable_node('AssistPoint'), AssistPoint=planar_point(g, actor_position(g, enemy), origin))
        g.at(done)
        point = set_local(g, 'RockAim', 'vector', V(g.ed.add_get_local_variable_node('AssistPoint'), 'AssistPoint'))
        g.result(Valid=clear_line(g, origin, point), Point=point, Runtime=rt)
    for failure in (unavailable, no_room, no_tiles, outside):
        g.at(failure)
        g.result(**({'ReturnValue': False} if admit_only else {'Valid': False, 'Point': '(X=0,Y=0,Z=0)', 'Runtime': 'None'}))


def rockfall_blueprint(mark, visual):
    bp, _ = fresh_blueprint(ROOT + '/Actors/BP_MerlinRockfall', unreal.Actor)
    register_fields(bp, [
        ('Item', obj(unreal.ARLoadoutItemInstance), '', True), ('Cap', 'int', '4', True),
        ('MapRuntime', obj(unreal.ARMapRuntimeComponent), '', True), ('RoomAtCast', 'ARMapContext', '', True),
        ('TargetClip', 'flipbook', '', True), ('Display', obj(class_of(visual)), '', False),
        ('Began', 'real', '0', False), ('Impacted', 'bool', 'false', False),
        ('ImpactDelay', 'real', str(ROCK_DELAY), True),
    ], {'Impact': ({}, {}), 'Advance': ({}, {})})
    install_mark_lookup(bp, mark)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('Began', g.now())
    mage = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    g.set('Display', V(effect(g, visual, actor_position(g), mage, g.get('TargetClip'), '(X=0,Y=0,Z=0)',
                              ArtScale=ROCK_ART_SCALE, Layer=ROCK_ART_LAYER)))
    # v9: the falling art lands at ImpactDelay instead of its authored 1.2 s.
    art = V(g.engine('Actor.GetComponentByClass', self=g.get('Display'), ComponentClass=unreal.PaperFlipbookComponent.static_class()))
    g.engine('PaperFlipbookComponent.SetPlayRate', self=art, NewRate=g.div(ROCK_ART_IMPACT, g.math('FMax', A=g.get('ImpactDelay'), B=.1)))
    g.engine('Actor.SetActorTickEnabled', bEnabled=True)
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('Advance')
    g = Graph(bp, 'Advance')
    rt = g.get('MapRuntime')
    mage = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    stopped = g.branch(g.yes(g.yes(g.valid(rt), caster_alive(g, g.get('Item'), mage)),
                             V(g.api('ARMapRuntimeComponent.CanUseMapContext', self=rt, Context=g.get('RoomAtCast')))))
    elapsed = g.sub(g.now(), g.get('Began'))
    rate = g.div(ROCK_ART_IMPACT, g.math('FMax', A=g.get('ImpactDelay'), B=.1))
    finished = g.branch(g.ge(elapsed, g.add(g.get('ImpactDelay'), g.div(71 / 30 - ROCK_ART_IMPACT, rate))))
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(finished)
    wait = g.branch(g.yes(g.ge(elapsed, g.get('ImpactDelay')), g.no(g.get('Impacted'))))
    g.set('Impacted', True)
    g.own('Impact')
    g.result()
    g.at(wait)
    g.result()
    g.at(stopped)
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g = Graph(bp, 'ReceiveEndPlay', event=True)
    g.branch(g.valid(g.get('Display')))
    g.engine('Actor.K2_DestroyActor', self=g.get('Display'))
    g = Graph(bp, 'Impact')
    mage = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    point = actor_position(g)
    target, done = actor_loop(g, unreal.ARBaseEnemy.static_class())
    delta = g.math('Subtract_VectorVector', A=actor_position(g, target), B=point)
    g.branch(g.yes(can_damage(g, mage, target), g.no(g.gt(g.math('VSizeXY', A=delta), g.add(ROCK_RADIUS, body_radius(g, target))))))
    base = g.math('SelectFloat', A=10, B=1, bPickA=cmp_int(g, g.get('Cap'), 3))
    spell_hit(g, mage, target, 'Rockfall', 3, stagger=3, base=base)
    g.branch(can_damage(g, mage, target))
    g.own('ApplyProphecyMark', Target=target, Item=g.get('Item'), Cap=g.get('Cap'), Amount=MARK_ROCK)
    g.at(done)
    g.result()
    save_blueprint(bp)
    return bp


def pick(g, typ, a, b, condition):
    return g.math('Select' + typ, A=a, B=b, bPickA=condition)


def end_action(g, owner, handle):
    actions = V(g.api('ARBaseCharacter.GetActionComponent', self=owner))
    g.api('ARActionComponent.EndAction', self=actions, Handle=handle)


LIBRARY_COUNT = 'MerlinStaff.Library.Count'  # 수정 동굴의 서고: one permanent stack per kill on the player (build_merlin_library.py)
LIBRARY_MAX, LIBRARY_DISCOUNT = 100, .8


def library_stacks(g, owner=None):
    owner = owner or V(g.api('ARLoadoutItemInstance.GetItemOwner'))
    state = V(g.api('ARStatsBlueprintLibrary.GetStatModifiersBySource', Target=owner, Category='Weapon', SourceId=LIBRARY_COUNT))
    return g.split('ARStatModifierQueryResult', state)('StackCount')


def library_mana(g, base, owner=None):
    """별지기의 서고 (2026-11-28): at 100 stacks a star-moon skill costs 80 % of its base, rounded (8/15/20 -> 6/12/16)."""
    full = g.math('GreaterEqual_IntInt', A=library_stacks(g, owner), B=LIBRARY_MAX)
    return pick(g, 'Float', float(round(base * LIBRARY_DISCOUNT)), float(base), full)


def spell_mana(g, order):
    # Beam 20 / breath 25 / rockfall 35; the library's 100 stacks make them 16 / 20 / 28.
    mana = pick(g, 'Float', 25, 35, cmp_int(g, order, 1))
    mana = pick(g, 'Float', 20, mana, cmp_int(g, order, 0))
    full = g.math('GreaterEqual_IntInt', A=library_stacks(g), B=LIBRARY_MAX)
    return g.mul(mana, pick(g, 'Float', LIBRARY_DISCOUNT, 1, full))


def make_cost(g):
    mana = g.mul(spell_mana(g, g.get('SpellOrder')), pick(g, 'Float', RESONANCE_MANA, 1, g.get('CurrentResonant')))
    return V(g.action('Utilities|Struct|MakeARResourceCost', Mana=mana, Stamina=1), 'ARResourceCost')


def write_admission(runtime):
    if not B.find_graph(runtime, 'CanExecuteItemSkill'):
        need(B.add_function_override(runtime, 'CanExecuteItemSkill'), 'Override item skill predicate')
    compile_bp(runtime)
    g = Graph(runtime, 'CanExecuteItemSkill')
    if B.find_graph(runtime, 'ExecuteHalo'):
        from build_merlin_moonhalo import halo_admission
        halo_admission(g)
    elif B.find_graph(runtime, 'ExecuteBarrier'):
        from build_merlin_barrier import barrier_admission
        barrier_admission(g)
    if B.find_graph(runtime, 'ExecuteSky'):
        from build_merlin_sky import sky_admission
        sky_admission(g)
    elif B.find_graph(runtime, 'ExecuteComet'):
        from build_merlin_comet import comet_admission
        comet_admission(g)
    if B.find_graph(runtime, 'CastStarBolts'):
        from build_merlin_starbolt import starbolt_admission
        starbolt_admission(g)
    if B.find_graph(runtime, 'ExecuteConstellation'):
        from build_merlin_constellation import constellation_admission
        constellation_admission(g)
    other = g.branch(g.nameeq(g.input('SkillId'), SPELL))
    owner = controlled_owner(g)
    blocked = g.branch(V(g.api('ARResourceBlueprintLibrary.CanAffordResources', Target=owner, Cost=make_cost(g))))
    # v9: holding the button swaps cards, so admission only checks resources; StartSpell checks the rock target.
    g.result(ReturnValue=True)
    g.at(blocked)
    g.result(ReturnValue=False)
    g.at(other)
    g.result(ReturnValue=True)


def write_cast(runtime, visual, rockfall):
    g = Graph(runtime, 'StartSpell')
    mage = controlled_owner(g)
    rock_check = g.own('CheckRockTarget')
    valid = g.either(g.no(cmp_int(g, g.get('SpellOrder'), 2)), V(rock_check, 'Valid'))
    invalid_target = g.branch(valid)
    failed_cost = g.branch(V(g.api('ARResourceBlueprintLibrary.TryConsumeResources', Target=mage, Cost=make_cost(g),
                                    Source=source(g, 'Spellbook'))))
    g.set('CastHandle', g.input('Handle'))
    g.set('Casting', True)
    if 'SpellReleased' in [str(n) for n in B.list_member_variable_names(runtime)]:
        g.set('SpellReleased', False)
    g.set('CurrentSpell', g.get('SpellOrder'))
    g.set('CastResonant', g.get('CurrentResonant'))
    g.own('AdvanceHand')
    g.set('SavedComboGrace', g.math('FMax', A=0, B=g.sub(g.get('ComboDeadline'), g.now())))
    g.set('CastDirection', g.math('Vector_Normal2D', A=aim_direction(g, mage)))
    g.set('RockPoint', V(rock_check, 'Point'))
    g.set('CastMap', V(rock_check, 'Runtime'))
    origin = actor_position(g, mage)
    for index, (clip, enhanced, cue, duration) in enumerate(SPELL_TIMING):
        later = g.branch(cmp_int(g, g.get('CurrentSpell'), index))
        g.own('PlaySpellPose', Duration=duration)
        selected = g.get(clip)
        if enhanced:
            choose = g.either(g.get('ProphecyReady') if index == 0 else cmp_int(g, g.get('Tier'), 3), g.get('CastResonant'))
            # Select by execution to keep the in-game flipbook reference strongly typed.
            normal = g.branch(choose)
            a = g.set('ActiveCastClip', g.get(enhanced))
            g.at(normal)
            g.set('ActiveCastClip', selected)
            selected = g.get('ActiveCastClip')
        offset = g.math('Multiply_VectorFloat', A=g.get('CastDirection'), B=65 if index == 0 else 18)
        at = g.math('Add_VectorVector', A=origin, B=offset)
        scale = {0: BEAM_ART_SCALE, 2: '(X=1.000000,Y=1.000000,Z=1.000000)'}.get(index)
        if index == 1:
            scale = g.math('SelectVector', A=BREATH_RESONANT_ART_SCALE, B=BREATH_ART_SCALE, bPickA=g.get('CastResonant'))
        drawn = effect(g, visual, at, mage, selected, g.get('CastDirection'), ArtScale=scale)
        if enhanced:
            need(V(a, 'then').handle().try_create_connection(pin(drawn, 'execute')), 'Spawn enhanced visual')
        g.set('CastArt', V(drawn))
        if cue is not None:
            timed(g, 'ReleaseSpell', cue)
        timed(g, 'CompleteSpell', duration)
        g.result()
        g.at(later)
    g.result()
    for failure in (failed_cost, invalid_target):
        g.at(failure)
        end_action(g, mage, g.input('Handle'))
        g.result()

    g = Graph(runtime, 'PlaySpellPose')
    node, failed = body(g, 'RequestWeaponBodyAnimation', controlled_owner(g), SourceWeapon=self_value(g),
                        Profile=g.get('BodyProfile'), Motion='Cast', Direction=g.get('CastDirection'),
                        Duration=g.input('Duration'), ActionHandle=g.get('CastHandle'), Loop=False)
    g.set('CastBodySerial', V(node, 'RequestSerial'))
    g.result()
    g.at(failed)
    g.result()

    g = Graph(runtime, 'StopSpell')
    inactive = g.branch(g.get('Casting'))
    g.set('Casting', False)
    g.set('ComboDeadline', g.add(g.now(), g.get('SavedComboGrace')))
    empty_grace = g.branch(g.no(g.gt(g.get('SavedComboGrace'), 0)))
    reset = g.set('Combo', 0)
    g.at(empty_grace)
    # v10: a spell that already went off keeps its art to the end (casting end / roll); only unreleased art is removed.
    destroy = g.own('DiscardCastArt') if B.find_graph(runtime, 'DiscardCastArt') else g.engine('Actor.K2_DestroyActor', self=g.get('CastArt'))
    need(V(reset, 'then').handle().try_create_connection(pin(destroy, 'execute')), 'End spell art after combo restoration')
    _, failed = body(g, 'StopWeaponBodyAnimation', controlled_owner(g), SourceWeapon=self_value(g),
                     ActionHandle=g.get('CastHandle'), RequestSerial=g.get('CastBodySerial'))
    g.result()
    for branch in (inactive, failed):
        g.at(branch)
        g.result()

    g = Graph(runtime, 'CompleteSpell')
    inactive = g.branch(g.get('Casting'))
    mage = controlled_owner(g)
    not_rock = g.branch(cmp_int(g, g.get('CurrentSpell'), 2))
    rt = g.get('CastMap')
    context = V(g.api('ARMapRuntimeComponent.GetContext', self=rt))
    def drop(x, y, delay):
        point = g.math('Add_VectorVector', A=g.get('RockPoint'), B=f'(X={x},Y={y},Z=0)')
        return spawn(g, rockfall, point, mage, Item=self_value(g), Cap=g.math('Add_IntInt', A=g.get('Tier'), B=2),
                     MapRuntime=rt, RoomAtCast=context, TargetClip=g.get('RockfallTarget'), ImpactDelay=ROCK_DELAY + delay)
    drop(0, 0, 0.)
    single = g.branch(g.get('CastResonant'))
    for x, y, delay in ROCK_RESONANT[1:]:
        drop(x, y, delay)
    joined = g.cursor
    g.at(not_rock)
    advance = g.own('AdvanceProphecy')
    for tail in (joined, single):
        need(tail.handle().try_create_connection(pin(advance, 'execute')), 'Count installed rockfall')
    g.own('StopSpell')
    end_action(g, mage, g.get('CastHandle'))
    g.result()
    g.at(inactive)
    g.result()


def write_prophecy(runtime):
    # v9 (random hand): three DIFFERENT spells within 10 s of the first one, in any order.
    g = Graph(runtime, 'AdvanceProphecy')
    lower = g.branch(cmp_int(g, g.get('Tier'), 3))
    spell = g.get('CurrentSpell')
    bit = pick(g, 'Int', 4, pick(g, 'Int', 2, 1, cmp_int(g, spell, 1)), cmp_int(g, spell, 2))
    fresh = g.no(g.lt(g.now(), g.get('ProphecyUntil')))
    g.set('ProphecyMask', pick(g, 'Int', bit, g.math('Or_IntInt', A=g.get('ProphecyMask'), B=bit), fresh))
    g.set('ProphecyUntil', pick(g, 'Float', g.add(g.now(), 10), g.get('ProphecyUntil'), fresh))
    mask = g.get('ProphecyMask')
    def has(b):
        return pick(g, 'Int', 1, 0, g.math('Greater_IntInt', A=g.math('And_IntInt', A=mask, B=b), B=0))
    g.set('ProphecyProgress', g.math('Add_IntInt', A=g.math('Add_IntInt', A=has(1), B=has(2)), B=has(4)))
    partial = g.branch(cmp_int(g, g.get('ProphecyProgress'), 3))
    g.set('ProphecyReady', True)
    g.set('ProphecyMask', 0)
    g.set('ProphecyUntil', 0)
    g.result()
    g.at(partial)
    g.result()
    g.at(lower)
    g.result()


def write_release(runtime, mark, visual):
    g = Graph(runtime, 'ReleaseSpell')
    inactive = g.branch(g.get('Casting'))
    if 'SpellReleased' in [str(n) for n in B.list_member_variable_names(runtime)]:
        g.set('SpellReleased', True)
    mage = controlled_owner(g)
    origin = actor_position(g, mage)
    direction = g.get('CastDirection')
    beam = set_local(g, 'IsBeam', 'bool', cmp_int(g, g.get('CurrentSpell'), 0))
    # Empowered beam: prophecy complete or a resonant (merged) card. Only the prophecy is consumed by it.
    prophecy = set_local(g, 'UsesProphecy', 'bool', g.yes(beam, g.get('ProphecyReady')))
    enhanced = set_local(g, 'IsEnhanced', 'bool', g.yes(beam, g.either(g.get('ProphecyReady'), g.get('CastResonant'))))
    target, done = actor_loop(g, unreal.ARBaseEnemy.static_class())
    g.branch(can_damage(g, mage, target))
    target_at = actor_position(g, target)
    delta = g.math('Subtract_VectorVector', A=planar_point(g, target_at, origin), B=origin)
    along = g.math('Dot_VectorVector', A=delta, B=direction)
    lateral = g.math('Subtract_VectorVector', A=delta, B=g.math('Multiply_VectorFloat', A=direction, B=along))
    radius = body_radius(g, target)
    width = g.add(pick(g, 'Float', BEAM_EMPOWERED_HALF_WIDTH, BEAM_HALF_WIDTH, enhanced), radius)
    in_beam = g.yes(g.ge(g.add(along, radius), 0), g.yes(g.no(g.gt(along, g.add(BEAM_LENGTH, radius))),
                                                         g.no(g.gt(g.math('VSizeXY', A=lateral), width))))
    facing = g.math('Dot_VectorVector', A=direction, B=g.math('Vector_Normal2D', A=delta))
    resonant = g.get('CastResonant')
    cone = pick(g, 'Float', BREATH_RESONANT_COS, BREATH_COS, resonant)
    reach = g.add(pick(g, 'Float', BREATH_RESONANT_RANGE, BREATH_RANGE, resonant), radius)
    # Bodies touching the cone edge count: widen the angle test by the body's angular size at that distance.
    distance = g.math('FMax', A=g.math('VSizeXY', A=delta), B=1)
    side = g.math('Abs', A=g.div(radius, distance))
    in_cone = g.yes(g.ge(g.add(facing, g.math('FMin', A=side, B=.5)), cone), g.no(g.gt(distance, reach)))
    g.branch(g.either(g.yes(beam, in_beam), g.yes(g.no(beam), in_cone)))
    g.branch(clear_line(g, origin, planar_point(g, target_at, origin)))
    # 2026-11-27: read the position before the hit; a killing hit leaves the target pending kill.
    target_at = set_local(g, 'HitAt', 'vector', target_at)
    base = pick(g, 'Float', 10, 1, cmp_int(g, g.get('Tier'), 1))
    breath = g.branch(beam)
    spell_hit(g, mage, target, 'ArcaneBeam', 1.9, stagger=.95, base=base)
    effect(g, visual, target_at, mage, g.get('BeamImpact'), direction)
    rune = V(g.own('FindProphecyMark', Target=target, Item=self_value(g)), 'Mark')
    g.branch(g.valid(rune))
    effect(g, visual, target_at, mage, g.get('ProphecyImpact'), '(X=0,Y=0,Z=0)')
    call_on(g, mark, 'PopMark', rune, Multiplier=pick(g, 'Float', 1.5, 1, enhanced))
    g.at(breath)
    spell_hit(g, mage, target, 'DragonBreath', 1.5, attribute='Fire', stagger=.75, base=base)
    g.branch(can_damage(g, mage, target))
    burn(g, mage, target)
    cap = g.math('Add_IntInt', A=g.get('Tier'), B=2)
    g.own('ApplyProphecyMark', Target=target, Item=self_value(g), Cap=cap,
          Amount=pick(g, 'Float', MARK_BREATH_RESONANT, MARK_BREATH, g.get('CastResonant')))
    g.at(done)
    no_proc = g.branch(prophecy)
    g.set('ProphecyReady', False)
    g.set('ProphecyProgress', 0)
    g.result()
    for branch in (no_proc, inactive):
        g.at(branch)
        g.result()


def configure_runtime(runtime, mark, visual, rockfall, assets):
    register_fields(runtime, [
        ('SpellOrder', 'int', '0', False), ('CurrentSpell', 'int', '0', False),
        ('Casting', 'bool', 'false', False), ('CastHandle', 'ARActionHandle', '', False),
        ('CastDirection', 'vector', '', False), ('ActiveCastClip', 'flipbook', '', False),
        ('CastArt', obj(class_of(visual)), '', False), ('CastBodySerial', 'int64', '0', False),
        ('CastMap', obj(unreal.ARMapRuntimeComponent), '', False), ('RockPoint', 'vector', '', False),
        ('SavedComboGrace', 'real', '0', False), ('ProphecyReady', 'bool', 'false', False),
        ('ProphecyProgress', 'int', '0', False), ('ProphecyUntil', 'real', '0', False),
        *[(name, 'flipbook', '', False) for name in SPELL_CLIPS],
    ], {'CheckRockTarget': ({}, {'Valid': 'bool', 'Point': 'vector', 'Runtime': obj(unreal.ARMapRuntimeComponent)}),
        'StartSpell': ({'Handle': 'ARActionHandle'}, {}), 'PlaySpellPose': ({'Duration': 'real'}, {}),
        'ReleaseSpell': ({}, {}), 'CompleteSpell': ({}, {}), 'StopSpell': ({}, {}), 'AdvanceProphecy': ({}, {})})
    install_mark_lookup(runtime, mark)
    write_rock_target(Graph(runtime, 'CheckRockTarget'))
    write_admission(runtime)
    write_cast(runtime, visual, rockfall)
    write_prophecy(runtime)
    write_release(runtime, mark, visual)
    install_events(runtime)
    compile_bp(runtime)
    for key in SPELL_CLIPS:
        cdo(runtime).set_editor_property(key, assets[key])
    save_blueprint(runtime)


def install_events(runtime):
    g = Graph(runtime, 'ExecuteItemSkill', event=True)
    other = g.branch(g.nameeq(g.input('SkillId'), 'BasicAttack'))
    g.own('StartBasic', Handle=g.input('ActionHandle'))
    g.at(other)
    next_skill = g.branch(g.nameeq(g.input('SkillId'), SPELL))
    if B.find_graph(runtime, 'CastStarBolts'):
        g.own('CastStarBolts', Handle=g.input('ActionHandle'))     # 2026-11-27: right click = homing stars
    else:
        # v9: a tap casts on release, holding swaps the current and next card (build_merlin_hand.py).
        g.own('BeginSpellPress' if B.find_graph(runtime, 'BeginSpellPress') else 'StartSpell', Handle=g.input('ActionHandle'))
    g.at(next_skill)
    if B.find_graph(runtime, 'ExecuteBarrier'):
        from build_merlin_barrier import BARRIER, RECAST
        recast = g.nameeq(g.input('SkillId'), RECAST)
        next_skill = g.branch(g.either(recast, g.nameeq(g.input('SkillId'), BARRIER)))
        # 2026-11-27: Shift = moon halo (build_merlin_moonhalo.py) on the barrier's skill rows.
        g.own('ExecuteHalo' if B.find_graph(runtime, 'ExecuteHalo') else 'ExecuteBarrier', Handle=g.input('ActionHandle'), Recast=recast)
        g.at(next_skill)
    if B.find_graph(runtime, 'ExecuteProphecy'):
        from build_merlin_prophecy import PROPHECY
        next_skill = g.branch(g.nameeq(g.input('SkillId'), PROPHECY))
        # 2026-11-27: Q = constellation (build_merlin_constellation.py) on the prophecy's skill row.
        g.own('ExecuteConstellation' if B.find_graph(runtime, 'ExecuteConstellation') else 'ExecuteProphecy', Handle=g.input('ActionHandle'))
        g.at(next_skill)
    if B.find_graph(runtime, 'ExecuteComet'):
        from build_merlin_comet import COMET
        g.branch(g.nameeq(g.input('SkillId'), COMET))
        # 2026-11-27: X = the sky opens (build_merlin_sky.py) on the comet's skill row.
        g.own('ExecuteSky' if B.find_graph(runtime, 'ExecuteSky') else 'ExecuteComet', Handle=g.input('ActionHandle'))
    g = Graph(runtime, 'ReceiveItemSkillCancelled', event=True)
    other = g.branch(g.nameeq(g.input('SkillId'), 'BasicAttack'))
    if B.find_graph(runtime, 'CancelBasic'):
        g.own('CancelBasic')      # 2026-11-27: a roll keeps the 3-hit cycle (build_merlin_staff.write_star_release)
    else:
        g.own('StopBasic')
        g.set('Combo', 0)
    g.at(other)
    other = g.branch(g.nameeq(g.input('SkillId'), SPELL))
    g.own('StopSpell')
    g.set('ProphecyProgress', 0)
    if B.find_graph(runtime, 'CancelSpellPress'):
        g.own('CancelSpellPress')
    g.at(other)
    if B.find_graph(runtime, 'CancelCometPose'):
        from build_merlin_comet import COMET
        g.branch(g.nameeq(g.input('SkillId'), COMET))
        g.own('CancelCometPose')
    if B.find_graph(runtime, 'ReleaseSpellPress') and not B.find_graph(runtime, 'CastStarBolts'):
        for event, fn in (('ReceiveItemSkillInputReleased', 'ReleaseSpellPress'), ('ReceiveItemSkillInputCancelled', 'CancelSpellPress')):
            g = Graph(runtime, event, event=True)
            g.branch(g.nameeq(g.input('SkillId'), SPELL))
            g.own(fn)
    library = B.find_graph(runtime, 'RecordLibraryFromDamage')
    comet = B.find_graph(runtime, 'CleanupComet')
    g = Graph(runtime, 'ReceiveItemUnregistered', event=True)
    g.own('StopBasic')
    g.own('StopSpell')
    if B.find_graph(runtime, 'RemoveSpellOrbs'):
        g.own('RemoveSpellOrbs')
    if B.find_graph(runtime, 'RemoveHeldStaff'):
        g.own('RemoveHeldStaff')
    if B.find_graph(runtime, 'RemoveCelestial'):
        g.own('RemoveCelestial')
    if B.find_graph(runtime, 'CleanupBarrier'):
        g.own('CleanupBarrier')
    if B.find_graph(runtime, 'CleanupHalo'):
        g.own('CleanupHalo')
    if B.find_graph(runtime, 'CleanupSky'):
        g.own('CleanupSky')
    if library:
        from build_merlin_library import library_events
        library_events(g, bind=False)
    if comet:
        from build_merlin_comet import combat_events
        g.own('CleanupComet')
        combat_events(g, bind=False)
    if library or comet:
        g = Graph(runtime, 'ReceiveItemRegistered', event=True)
        if library:
            # Every tier: library kill stacks and the current/next spell HUD.
            library_events(g, bind=True)
        if comet:
            g.branch(cmp_int(g, g.get('Tier'), 3))
            combat_events(g, bind=True)
            if B.find_graph(runtime, 'PublishCometHUD'):
                g.own('PublishCometHUD')


def skill_rows(definition):
    sword = A.load_asset(f'{ITEMS}/Excalibur/DA/DA_Excalibur')
    spell = next(row for row in sword.get_editor_property('skill_definitions')
                 if str(row.get_editor_property('skill_id')) == 'KnightSwordsmanship')
    action = spell.get_editor_property('action_request')
    rules = action.get_editor_property('cancel_rules')
    rules.set_editor_property('bCancelOnRoll', True)
    action.set_editor_property('cancel_rules', rules)
    action.set_editor_property('bBlockRollWhileActive', False)
    spell.set_editor_property('action_request', action)
    spell.set_editor_property('skill_id', SPELL)
    spell.set_editor_property('minimum_cooldown', 0.)
    spell.set_editor_property('skill_display_name', '멀린의 주문서')
    spell.set_editor_property('skill_description', '우클릭으로 비전 광선과 붉은 용의 숨결을 순환합니다. 2단계부터 예언된 낙석이 추가됩니다.')
    spell.set_editor_property('skill_icon', A.load_asset(ART + '/HUD/T_ArcaneBeam_Icon_32'))
    return [row for row in definition.get_editor_property('skill_definitions')
            if str(row.get_editor_property('skill_id')) != SPELL] + [spell]


def configure_volley(mark, visual):
    volley = basic.volley_blueprint()
    register_fields(volley, [
        ('SourceItem', obj(unreal.ARLoadoutItemInstance), '', True), ('MarkCap', 'int', '3', True),
        ('MarkedTargets', B.get_array_type(obj(unreal.Actor)), '', False),
    ], {'RecordProphecyHit': ({'Target': obj(unreal.Actor)}, {})})
    install_mark_lookup(volley, mark)
    g = Graph(volley, 'RecordProphecyHit')
    target = g.input('Target')
    mage = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('SourceItem')))
    # v9: every bolt that lands adds a mark (the AAA spread can stack several on one target).
    skip = g.branch(can_damage(g, mage, target))
    g.own('ApplyProphecyMark', Target=target, Item=g.get('SourceItem'), Cap=g.get('MarkCap'), Amount=1)
    g.result()
    g.at(skip)
    g.result()
    save_blueprint(volley)
    return volley, basic.bolt_blueprint(volley, visual)


def main():
    assets = json.loads((OUT / 'Import.json').read_text(encoding='utf-8'))['effects']
    clips = {key: A.load_asset(assets[key]) for key in SPELL_CLIPS}
    need(all(clips.values()), 'Imported spell flipbooks')
    mark = mark_blueprint()
    rune_clips = [A.load_asset(f'{ART}/Effects/Flipbooks/FB_ProphecyMark{cap}_{count}')
                  for cap in (3, 4, 5) for count in range(1, cap + 1)]
    need(all(rune_clips), 'Imported mark flipbooks')
    cdo(mark).set_editor_property('RuneClips', rune_clips)
    save(mark)
    visual = visual_blueprint()
    volley, bolt = configure_volley(mark, visual)
    rock = rockfall_blueprint(mark, visual)
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    need(runtime, 'Existing Merlin runtime')
    configure_runtime(runtime, mark, visual, rock, clips)
    basic.define_basic_phase(runtime, volley, bolt, visual)
    save_blueprint(runtime)
    for tier, stage in enumerate(('OakStaff', 'CrystalCaveStaff', 'MerlinStaff'), start=1):
        path = f'{ITEMS}/{stage}/DA/DA_{stage}'
        definition = A.load_asset(path)
        definition.set_editor_property('skill_definitions', skill_rows(definition))
        save(definition)
    return dict(success=True, runtime=runtime.get_path_name(), mark=mark.get_path_name(), rockfall=rock.get_path_name())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / 'Spellbook.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
