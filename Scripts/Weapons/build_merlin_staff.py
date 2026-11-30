"""Author the Merlin weapon family with the existing item, action and Paper2D APIs."""

import json
from pathlib import Path
import sys
import traceback

import unreal


PROJECT = Path(unreal.Paths.project_dir()).resolve()
sys.path[:0] = [str(PROJECT / 'Scripts/Player'), str(PROJECT / 'Scripts/Relics')]
from blueprint_tools import A, B, Graph, V, compile_bp, declare, kind, need, pin, put, save, tidy, variable
from create_relic_projectile_batch import enemy_trace, self_ref, wall_trace

ITEMS = '/Game/Game/Objects/Items/Weapons'
ROOT = ITEMS + '/MerlinStaff'
ART = '/Game/Game/Art/Items/Weapons/MerlinStaff'
EXCALIBUR = '/Game/Game/Objects/Items/Weapons/Excalibur'
ANIMATION = '/Game/Game/Objects/Characters/Player/Animation'
OUT = PROJECT / 'Saved/MerlinUnrealIntegration_20261126'
TAG = 'MerlinStaffAuthoring'
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
STAGES = ('Oak', 'CrystalCave', 'Merlin')
LABELS = ('떡갈나무 지팡이', '수정 동굴의 지팡이', '멀린의 지팡이')
ANGLES = {1: (0,), 3: (-9, 0, 9), 5: (-18, -9, 0, 9, 18)}
STATS = '/Script/Action_RogueLike.ARStatsBlueprintLibrary.GetFinalStat'
# (motion, step, cycle seconds at attack speed 100, release frame of 12, MP refund, bolts per tier, coefficients)
# 2026-11-26 v9 playtest: release frames 5/6/10 -> 2/2/4 (0.12/0.12/0.24 s at attack speed 140).
ATTACKS = (
    ('Slash', 'A', 1., 2, 4, (1, 1, 1), (.95, .95, .95)),
    ('ReverseSlash', 'AA', 1., 2, 4, (1, 3, 3), (.95, .95, .95)),
    ('Thrust', 'AAA', 1.5, 4, 8, (3, 3, 5), (.41, .41, .25)),
)
BOLT_RANGE_PER_STAT = 13.5   # v9: x1.5 (range 100 = 13.5 m)
BOLT_HIT_RADIUS = 30         # v9: 10 -> 30 cm sweep against enemy bodies
TIER2_STATS = [('SPELL_POWER', 100), ('ATTACK_SPEED', 70)]   # crystal cave staff equip stats (+ max HP -10% like every tier)


def class_of(asset):
    return B.generated_class(asset)


def obj(cls):
    return B.get_object_reference_type(cls)


def fresh_blueprint(path, parent):
    if A.does_asset_exist(path):
        existing = A.load_asset(path)
        need(A.get_metadata_tag(existing, TAG) == '1', 'Unexpected existing Blueprint ' + path)
        return existing, False
    bp = B.create_blueprint_asset_with_parent(path, parent)
    need(bp, 'Create ' + path)
    return bp, True


def prune_event_graph(bp):
    """2026-11-28: rewriting an event (Graph(event=True)) relinks its 'then' pin and leaves the old chain behind, unlinked.
    Remove every event-graph node no event reaches: exec links forward from the events, data links backward from what is
    reached. Returns the number removed."""
    G = unreal.BlueprintGraphEditor
    ed = G.get_graph_editor(B.find_event_graph(bp))
    nodes = list(ed.list_all_nodes())
    key = lambda n: n.get_path_name()

    def is_exec(p):
        return 'PinCategory="exec"' in p.get_pin_type().export_text()
    reached = {key(n): n for n in nodes if n.get_class().get_name() in ('K2Node_Event', 'K2Node_CustomEvent', 'K2Node_ComponentBoundEvent')}
    todo = list(reached.values())
    while todo:
        n = todo.pop()
        for p in n.list_all_pins():
            out = p.get_pin_direction() == unreal.EdGraphPinDirection.EGPD_OUTPUT
            if out != is_exec(p):       # follow exec outputs and data inputs only
                continue
            for other in p.list_connected_pins():
                o = other.get_owning_node()
                if key(o) not in reached:
                    reached[key(o)] = o
                    todo.append(o)
    dead = [n for n in nodes if key(n) not in reached]
    if dead:
        ed.remove_nodes(dead)
    return len(dead)


def save_blueprint(bp):
    prune_event_graph(bp)
    tidy(bp)
    compile_bp(bp)
    A.set_metadata_tag(bp, TAG, '1')
    save(bp)


def cdo(bp):
    return unreal.get_default_object(class_of(bp))


def self_value(g):
    return V(self_ref(g.ed), 'self')


def body(g, name, target, **inputs):
    # The existing editor helper for interface messages is restricted to Excalibur.
    # Call the implementation through a checked cast without editing the player asset.
    player = class_of(A.load_asset('/Game/Game/Objects/Characters/Player/BP_Player_Pixel'))
    cast = g.ed.create_node_from_name('Utilities|Casting|CastToActor', unreal.Vector2D(), [])
    need(cast and g.ed.retarget_node_class(cast, unreal.Actor.static_class(), player), 'Cast to pixel player')
    put(cast, 'Object', target)
    need(g.cursor.handle().try_create_connection(pin(cast, 'execute')), 'Run pixel player cast')
    converted = next(p for p in cast.list_all_pins() if str(p.get_pin_name()).startswith('As'))
    g.at(V(cast, 'then'))
    result = g.call(f'{player.get_path_name()}.{name}', self=V(cast, str(converted.get_pin_name())), **inputs)
    return result, V(cast, 'CastFailed')


def add_variable(bp, name, typ, default='', spawn=False):
    variable(bp, name, typ, default)
    B.set_blueprint_variable_category(bp, name, '멀린 지팡이')
    if spawn:
        B.set_blueprint_variable_instance_editable(bp, name, True)
        B.set_blueprint_variable_expose_on_spawn(bp, name, True)


def add_component(bp, name, cls):
    subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    library = unreal.SubobjectDataBlueprintFunctionLibrary
    handles = subsystem.k2_gather_subobject_data_for_blueprint(bp)
    root = next(handle for handle in handles if library.is_root_component(library.get_data(handle)))
    handle, error = subsystem.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=cls, blueprint_context=bp))
    need(library.is_handle_valid(handle), str(error))
    need(subsystem.rename_subobject(handle, unreal.Text(name)), name)
    return library.get_associated_object(library.get_data(handle))


def spawn(g, bp, location, owner, **parameters):
    transform = V(g.engine('KismetMathLibrary.MakeTransform', Location=location))
    node = g.ed.create_node_from_name('Game|SpawnActorfromClass', unreal.Vector2D(), [])
    need(node, 'Spawn actor node')
    put(node, 'Class', class_of(bp))
    return g.node(node, SpawnTransform=transform, CollisionHandlingOverride='AlwaysSpawn', Owner=owner, **parameters)


def controlled_owner(g):
    return V(g.api('ARLoadoutItemInstance.GetItemOwner'))


def aim_direction(g, actor):
    return V(g.api('ARBaseCharacter.GetAimDirection', self=actor))


def actor_position(g, actor=None):
    return V(g.engine('Actor.K2_GetActorLocation', **({'self': actor} if actor else {})))


def camera_basis(g, owner):
    camera = V(g.api('ARPlayerCharacter.GetTopDownCamera', self=owner))
    rotation = V(g.engine('SceneComponent.K2_GetComponentRotation', self=camera))
    return g.math('GetRightVector', InRot=rotation), g.math('GetUpVector', InRot=rotation)


def screen_index(g, direction, right, up):
    x = g.math('Dot_VectorVector', A=direction, B=right)
    y = g.mul(g.math('Dot_VectorVector', A=direction, B=up), -1)
    sector = g.math('Round', A=g.div(g.add(g.math('DegAtan2', Y=y, X=x), 90), 45))
    return g.math('Percent_IntInt', A=g.math('Add_IntInt', A=sector, B=8), B=8)


# v10 (2026-11-27 playtest: most skills flickered). Every Merlin effect sprite uses the translucent sprite material, so
# the authored translucency sort priorities order overlapping effects instead of masked depth fighting.
EFFECT_MATERIAL = '/Paper2D/TranslucentUnlitSpriteMaterial'
EFFECT_LAYER_FRONT, EFFECT_LAYER_GROUND = 6., -45.   # cm along world Z (the game camera looks straight down)


def visual_blueprint(upgrade=False):
    bp, created = fresh_blueprint(ROOT + '/Actors/BP_MerlinEffect', unreal.Actor)
    if not created and not upgrade:
        return bp
    if created:
        for name, typ in [('Clip', 'flipbook'), ('Direction', 'vector'), ('ViewOwner', obj(unreal.ARPlayerCharacter))]:
            add_variable(bp, name, typ, spawn=True)
        component = add_component(bp, 'Art', unreal.PaperFlipbookComponent)
        component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        component.set_editor_property('translucency_sort_priority', 21)
    names = [str(n) for n in B.list_member_variable_names(bp)]
    if 'Layer' not in names:
        add_variable(bp, 'Layer', 'real', str(EFFECT_LAYER_FRONT), spawn=True)
    if 'ArtScale' not in names:
        add_variable(bp, 'ArtScale', 'vector', '(X=1.000000,Y=1.000000,Z=1.000000)', spawn=True)
    compile_bp(bp)
    begin = Graph(bp, 'ReceiveBeginPlay', event=True)
    right, up = camera_basis(begin, begin.get('ViewOwner'))
    aim = begin.get('Direction')
    x = begin.math('Dot_VectorVector', A=aim, B=right)
    y = begin.math('Dot_VectorVector', A=aim, B=up)
    angle = begin.math('DegAtan2', Y=y, X=x)
    normal = begin.math('Cross_VectorVector', A=right, B=up)
    art_right = begin.math('RotateAngleAxis', InVect=right, AngleDeg=angle, Axis=normal)
    art_up = begin.math('RotateAngleAxis', InVect=up, AngleDeg=angle, Axis=normal)
    rotation = begin.math('MakeRotFromXZ', X=art_right, Z=art_up)
    begin.engine('SceneComponent.K2_SetWorldRotation', self=begin.get('Art'), NewRotation=rotation)
    # Depth layer (front of bodies / on the floor) plus a sub-centimetre jitter so two equal effects never tie.
    lift = begin.add(begin.get('Layer'), begin.math('RandomFloatInRange', Min=0, Max=1.5))
    begin.engine('SceneComponent.K2_SetRelativeLocation', self=begin.get('Art'),
                 NewLocation=V(begin.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=lift)), bSweep=False, bTeleport=True)
    begin.engine('SceneComponent.SetRelativeScale3D', self=begin.get('Art'), NewScale3D=begin.get('ArtScale'))
    begin.engine('PaperFlipbookComponent.SetFlipbook', self=begin.get('Art'), NewFlipbook=begin.get('Clip'))
    begin.engine('PaperFlipbookComponent.SetLooping', self=begin.get('Art'), bNewLooping=False)
    begin.engine('PaperFlipbookComponent.PlayFromStart', self=begin.get('Art'))
    duration = V(begin.engine('PaperFlipbook.GetTotalDuration', self=begin.get('Clip')))
    begin.engine('Actor.SetLifeSpan', InLifespan=duration)
    save_blueprint(bp)
    return bp


def effect(g, visual, at, owner, clip, direction, **extra):
    return spawn(g, visual, at, owner, Clip=clip, Direction=direction, ViewOwner=owner, **extra)


def use_effect_material(bp):
    """Translucent sprite material on every Paper2D sprite/flipbook template of a Merlin effect Blueprint."""
    subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    library = unreal.SubobjectDataBlueprintFunctionLibrary
    material = A.load_asset(EFFECT_MATERIAL)
    changed = []
    for handle in subsystem.k2_gather_subobject_data_for_blueprint(bp):
        component = library.get_object_for_blueprint(library.get_data(handle), bp)
        if isinstance(component, (unreal.PaperFlipbookComponent, unreal.PaperSpriteComponent)):
            current = component.get_material(0)
            # Only the default masked sprite material is swapped; custom materials (silhouettes, lighting) stay.
            if current is None or 'Masked' in current.get_name() or 'DefaultSprite' in current.get_name():
                component.set_material(0, material)
                changed.append(component.get_name())
    return changed


def spell_source(g):
    return V(g.action('Utilities|Struct|MakeARSourceInfo', Category='Weapon', SourceId='MerlinStaff'), 'ARSourceInfo')


def cmp_int(g, left, right):
    return g.math('EqualEqual_IntInt', A=left, B=right)


def damage(g, owner, target, coefficient, stagger, stagger_base):
    request = g.action('Utilities|Struct|MakeARCombatDamageRequest', Attacker=owner, Target=target,
                       Attribute='Magic', SpellPowerCoefficient=coefficient, DamageName='MerlinStaff.Basic',
                       Source=spell_source(g), bIgnoreDamageNameInterval=True, bApplyOnHitEffects=True)
    applied = g.api('ARCombatBlueprintLibrary.ApplyCombatDamage', Request=V(request, 'ARCombatDamageRequest'))
    result = g.action('Utilities|Struct|BreakARCombatDamageResult', ARCombatDamageResult=V(applied))
    outcome = V(result, 'Outcome')
    ok = V(g.engine('KismetMathLibrary.EqualEqual_ByteByte', A=outcome, B=str(unreal.ARDamageOutcome.APPLIED.value)))
    miss = g.branch(ok)
    g.api('ARCombatBlueprintLibrary.ApplyStaggerAndGroggyDamageFromResult', DamageResult=V(applied),
          BaseStaggerDamage=stagger_base, StaggerMultiplier=stagger, Source=spell_source(g), EffectName='MerlinStaff.Basic')
    return miss


def volley_blueprint():
    bp, created = fresh_blueprint(ROOT + '/Actors/BP_MerlinVolley', unreal.Actor)
    if not created:
        return bp
    add_variable(bp, 'ManaReward', 'real', '0', spawn=True)
    add_variable(bp, 'Refunded', 'bool', 'false')
    declare(bp, 'RewardFirstHit')
    compile_bp(bp)
    g = Graph(bp, 'RewardFirstHit')
    refund = g.branch(g.no(g.get('Refunded')))
    g.set('Refunded', True)
    g.api('ARResourceBlueprintLibrary.RestoreMana', Target=V(g.engine('Actor.GetOwner')),
          Amount=g.get('ManaReward'), Source=spell_source(g))
    g.result()
    g.at(refund)
    g.result()
    save_blueprint(bp)
    return bp


def bolt_blueprint(volley, visual, runtime=None):
    """runtime (2026-11-27 stars and moon, build_merlin_celestial.py): bolts report hits to the staff (star gauge +3)
    and draw two trailing star copies (Trail1/Trail2) behind them."""
    bp, created = fresh_blueprint(ROOT + '/Actors/BP_MerlinBolt', unreal.Actor)
    if runtime is not None and 'Runtime' not in B.list_member_variable_names(bp, False):
        add_variable(bp, 'Runtime', obj(class_of(runtime)), spawn=True)
        compile_bp(bp)
    if runtime is not None and 'SparkAt' not in B.list_member_variable_names(bp, False):
        add_variable(bp, 'SparkAt', 'real', '0')
        add_variable(bp, 'SparkClip', 'flipbook')
        declare(bp, 'Sparkle')
        compile_bp(bp)
    if created:
        for name, typ in [('Item', obj(unreal.ARLoadoutItemInstance)), ('Volley', obj(class_of(volley))),
                          ('Direction', 'vector'), ('DistanceLeft', 'real'), ('Coefficient', 'real'),
                          ('StaggerBase', 'real'), ('BoltDirections', B.get_array_type(obj(unreal.PaperSprite)))]:
            add_variable(bp, name, typ, spawn=True)
        add_variable(bp, 'Consumed', 'bool', 'false')
        canvas = add_component(bp, 'BoltImage', unreal.PaperSpriteComponent)
        canvas.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        canvas.set_editor_property('translucency_sort_priority', 20)
        declare(bp, 'UpdateBolt', {'Delta': 'real'})
    fields = B.list_member_variable_names(bp, False)
    if 'HitClip' not in fields:
        add_variable(bp, 'HitClip', 'flipbook', spawn=True)
        add_variable(bp, 'WallClip', 'flipbook', spawn=True)
    compile_bp(bp)

    begin = Graph(bp, 'ReceiveBeginPlay', event=True)
    # Use the player camera to pick the nearest of the eight baked pixel directions.
    owner = V(begin.api('ARLoadoutItemInstance.GetItemOwner', self=begin.get('Item')))
    right, up = camera_basis(begin, owner)
    billboard = begin.math('MakeRotFromXZ', X=right, Z=up)
    index = screen_index(begin, begin.get('Direction'), right, up)
    begin.engine('PaperSpriteComponent.SetSprite', self=begin.get('BoltImage'), NewSprite=begin.arrayget(begin.get('BoltDirections'), index))
    begin.engine('SceneComponent.K2_SetWorldRotation', self=begin.get('BoltImage'), NewRotation=billboard)
    if runtime is not None:
        for index, back in ((1, 10 * 100 / 32), (2, 20 * 100 / 32)):
            begin.engine('SceneComponent.K2_SetRelativeLocationAndRotation', self=begin.get(f'Trail{index}'),
                         NewLocation=begin.math('Multiply_VectorFloat', A=begin.get('Direction'), B=-back), NewRotation=billboard,
                         bSweep=False, bTeleport=True)
    begin.engine('Actor.SetActorTickEnabled', bEnabled=True)
    tick = Graph(bp, 'ReceiveTick', event=True)
    tick.own('UpdateBolt', Delta=tick.input('DeltaSeconds'))

    g = Graph(bp, 'UpdateBolt')
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    active = g.yes(V(g.api('ARLoadoutItemInstance.IsRegistered', self=g.get('Item'))), g.gt(g.get('DistanceLeft'), 0))
    inactive = g.branch(g.yes(active, g.valid(owner)))
    g.at(inactive)
    g.engine('Actor.K2_DestroyActor')
    g.at(V(inactive.node, 'then'))
    if runtime is not None:
        g.own('Sparkle')
    origin = actor_position(g)
    distance = g.math('FMin', A=g.get('DistanceLeft'), B=g.mul(g.input('Delta'), 1800))
    step = g.math('Multiply_VectorFloat', A=g.get('Direction'), B=distance)
    end = g.math('Add_VectorVector', A=origin, B=step)
    build_bolt_sweep(g, origin, end, distance, volley, visual, runtime)
    if runtime is not None:
        # starlight (2026-11-27 demo): gold sparkles stay behind the star bolt
        g = Graph(bp, 'Sparkle')
        quiet = g.branch(g.yes(g.valid(g.get('Runtime')), g.gt(g.sub(g.now(), g.get('SparkAt')), .05)))
        high = V(g.call(class_of(runtime).get_path_name() + '.StarHigh', self=g.get('Runtime')), 'High')
        dull = g.branch(high)
        g.set('SparkAt', g.now())
        owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
        right, _ = camera_basis(g, owner)
        effect(g, visual, actor_position(g), owner, g.get('SparkClip'), right)
        g.result()
        for path in (quiet, dull):
            g.at(path)
            g.result()
    save_blueprint(bp)
    return bp


def build_bolt_sweep(g, origin, end, distance, volley, visual, runtime=None):
    # Relic projectiles already resolve a swept segment with these wall/enemy channels.
    wall, clipped = wall_trace(g.ed, g.cursor.node, (origin.node, origin.name), (end.node, end.name), radius=8)
    loop, hit = enemy_trace(g.ed, wall, (origin.node, origin.name), (clipped, 'ReturnValue'), radius=BOLT_HIT_RADIUS)
    g.at(V(loop, 'LoopBody'))
    target = V(hit, 'HitActor')
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    g.branch(V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=owner, Target=target)))
    g.set('Consumed', True)
    miss = damage(g, owner, target, g.get('Coefficient'), g.mul(g.get('Coefficient'), .5), g.get('StaggerBase'))
    effect(g, visual, V(hit, 'ImpactPoint'), owner, g.get('HitClip'), g.get('Direction'))
    pending_skip = None
    if runtime is not None:
        # Star gauge +3 (build_merlin_celestial.py); without a staff reference both paths join at the volley reward.
        pending_skip = g.branch(g.valid(g.get('Runtime')))
        g.call(class_of(runtime).get_path_name() + '.StarBoltHit', self=g.get('Runtime'), Point=V(hit, 'ImpactPoint'))
    rewarded = g.call(class_of(volley).get_path_name() + '.RewardFirstHit', self=g.get('Volley'))
    if pending_skip is not None:
        need(pending_skip.handle().try_create_connection(pin(rewarded, 'execute')), 'Skip star gauge without runtime')
    if B.find_graph(volley, 'RecordProphecyHit'):
        rewarded = g.call(class_of(volley).get_path_name() + '.RecordProphecyHit', self=g.get('Volley'), Target=target)
    need(V(rewarded, 'then').handle().try_create_connection(pin(loop, 'Break')), 'End bolt on hit')
    need(miss.handle().try_create_connection(pin(loop, 'Break')), 'End bolt on missed damage')
    g.at(V(loop, 'Completed'))
    hit_wall = g.branch(g.get('Consumed'))
    g.engine('Actor.K2_DestroyActor')
    g.at(hit_wall)
    travel = g.branch(V(wall))
    effect(g, visual, V(clipped), owner, g.get('WallClip'), g.get('Direction'))
    g.engine('Actor.K2_DestroyActor')
    g.at(travel)
    g.set('DistanceLeft', g.sub(g.get('DistanceLeft'), distance))
    g.engine('Actor.K2_SetActorLocation', NewLocation=V(clipped))


def timed(g, function, delay):
    node = g.api('ARLoadoutItemInstance.SetGroupedItemTimerByEvent', Time=delay, TimeGroup='Player', bLooping=False)
    names = [name for name in g.ed.list_available_nodes([pin(node, 'Event')]) if name.startswith('EventDispatchers|')]
    need(len(names) == 1, 'Create item timer delegate')
    create = g.ed.create_node_from_name(names[0], unreal.Vector2D(), [pin(node, 'Event')])
    put(node, 'Event', V(create, 'OutputDelegate'))
    B.set_create_delegate_function(create, function)


def add_runtime_fields(bp, profile):
    for name, typ, default in [('Tier', 'int', '3'), ('BodyProfile', obj(profile), ''),
                               ('BasicHandle', 'ARActionHandle', ''), ('BodySerial', 'int64', '0'),
                               ('Combo', 'int', '0'), ('ComboDeadline', 'real', '0'),
                               ('AttackDirection', 'vector', ''), ('Attacking', 'bool', 'false')]:
        add_variable(bp, name, typ, default)
    for _, attack, _, _, _, _, _ in ATTACKS:
        add_variable(bp, 'Art_' + attack, B.get_array_type(obj(unreal.PaperSprite)))
    for name in ['FinishBasic', 'ReleaseBasic', 'StopBasic', 'CancelBasic']:
        declare(bp, name)
    declare(bp, 'StartBasic', {'Handle': 'ARActionHandle'})
    declare(bp, 'PlayBasicPose', {'Motion': 'name', 'Duration': 'real'})
    compile_bp(bp)


def define_basic_phase(bp, volley, bolt, visual, crescent=None):
    """crescent (2026-11-27 stars and moon): hits 1-2 shoot one star bolt, hit 3 throws the crescent, starlight
    speeds the left click up by 20%, and every shot aims from its spawn point to the aim world location."""
    if crescent is not None and 'GatherClip' not in B.list_member_variable_names(bp, False):
        add_variable(bp, 'GatherClip', 'flipbook')
        compile_bp(bp)
    if crescent is not None and 'BasicFired' not in B.list_member_variable_names(bp, False):
        add_variable(bp, 'BasicFired', 'bool', 'false')
        declare(bp, 'CancelBasic')
        compile_bp(bp)
    g = Graph(bp, 'PlayBasicPose')
    request, failed = body(g, 'RequestWeaponBodyAnimation', controlled_owner(g), SourceWeapon=self_value(g),
                           Profile=g.get('BodyProfile'), Motion=g.input('Motion'), Direction=g.get('AttackDirection'),
                           Duration=g.input('Duration'), ActionHandle=g.get('BasicHandle'), Loop=False)
    g.set('BodySerial', V(request, 'RequestSerial'))
    g.result()
    g.at(failed)
    g.result()

    g = Graph(bp, 'StartBasic')
    expired = g.branch(g.gt(g.now(), g.get('ComboDeadline')))
    reset = g.set('Combo', 0)
    g.at(expired)
    handle = g.set('BasicHandle', g.input('Handle'))
    need(V(reset, 'then').handle().try_create_connection(pin(handle, 'execute')), 'Continue after combo timeout')
    owner = controlled_owner(g)
    g.set('AttackDirection', g.math('Vector_Normal2D', A=aim_direction(g, owner)))
    g.set('Attacking', True)
    if crescent is not None:
        g.set('BasicFired', False)
    starlight = V(g.own('StarHigh'), 'High') if crescent is not None else None
    for index, (motion, _, duration, release, _, _, _) in enumerate(ATTACKS):
        other = g.branch(cmp_int(g, g.get('Combo'), index))
        speed = g.math('FMax', A=g.pure(STATS, Target=owner, StatType='AttackSpeed'), B=1.)
        if starlight is not None:
            speed = g.mul(speed, g.math('SelectFloat', A=1.2, B=1., bPickA=starlight))
        length = g.div(duration * 100, speed)
        g.api('ARLoadoutItemInstance.SetItemSkillCooldown', SkillId='BasicAttack', CooldownSeconds=length)
        g.own('PlayBasicPose', Motion=motion, Duration=length)
        timed(g, 'ReleaseBasic', g.div(release / 12 * 100, speed))
        timed(g, 'FinishBasic', length)
        g.result()
        g.at(other)
    g.result()

    if crescent is not None:
        write_star_release(bp, volley, bolt, visual, crescent)
    else:
        write_bolt_release(bp, volley, bolt, visual)

    g = Graph(bp, 'StopBasic')
    g.set('Attacking', False)
    _, failed = body(g, 'StopWeaponBodyAnimation', controlled_owner(g), SourceWeapon=self_value(g),
                     ActionHandle=g.get('BasicHandle'), RequestSerial=g.get('BodySerial'))
    g.result()
    g.at(failed)
    g.result()

    g = Graph(bp, 'FinishBasic')
    other = g.branch(g.get('Attacking'))
    g.own('StopBasic')
    g.set('Combo', g.math('Percent_IntInt', A=g.math('Add_IntInt', A=g.get('Combo'), B=1), B=3))
    g.set('ComboDeadline', g.add(g.now(), .5))
    actions = V(g.api('ARBaseCharacter.GetActionComponent', self=controlled_owner(g)))
    g.api('ARActionComponent.EndAction', self=actions, Handle=g.get('BasicHandle'))
    g.result()
    g.at(other)
    g.result()


def write_bolt_release(bp, volley, bolt, visual):
    g = Graph(bp, 'ReleaseBasic')
    inactive = g.branch(g.get('Attacking'))
    g.at(inactive)
    g.result()
    g.at(V(inactive.node, 'then'))
    owner = controlled_owner(g)
    origin = actor_position(g, owner)
    right, up = camera_basis(g, owner)
    distance = g.mul(g.math('FMax', A=g.pure(STATS, Target=owner, StatType='Range'), B=0.), BOLT_RANGE_PER_STAT)
    for index, (_, attack, _, _, refund, counts, coefficients) in enumerate(ATTACKS):
        next_attack = g.branch(cmp_int(g, g.get('Combo'), index))
        direction_index = screen_index(g, g.get('AttackDirection'), right, up)
        # Tip offsets are pixels from the same atlas pivot used by the body flipbook.
        tip = g.engine('KismetMathLibrary.BreakVector', InVec=g.arrayget(g.get('Tip_' + attack), direction_index))
        x = g.math('Multiply_VectorFloat', A=right, B=V(tip, 'X'))
        y = g.math('Multiply_VectorFloat', A=up, B=V(tip, 'Y'))
        cast_from = g.math('Add_VectorVector', A=origin, B=g.math('Add_VectorVector', A=x, B=y))
        wall, clipped = wall_trace(g.ed, g.cursor.node, (origin.node, origin.name), (cast_from.node, cast_from.name), radius=8)
        g.at(V(wall, 'then'))
        clear_muzzle = g.branch(g.no(V(wall)))
        effect(g, visual, cast_from, owner, g.get('MuzzleClip'), g.get('AttackDirection'))
        for tier, (count, coefficient) in enumerate(zip(counts, coefficients), start=1):
            next_tier = g.branch(cmp_int(g, g.get('Tier'), tier))
            props = {'SourceItem': self_value(g), 'MarkCap': tier + 2} if B.find_graph(volley, 'RecordProphecyHit') else {}
            current_volley = V(spawn(g, volley, cast_from, owner, ManaReward=refund, **props))
            g.engine('Actor.SetLifeSpan', self=current_volley, InLifespan=g.add(g.div(distance, 1800), .25))
            for angle in ANGLES[count]:
                direction = g.math('RotateAngleAxis', InVect=g.get('AttackDirection'), AngleDeg=angle, Axis='(X=0,Y=0,Z=1)')
                spawn(g, bolt, cast_from, owner, Item=self_value(g), Volley=current_volley, Direction=direction,
                      DistanceLeft=distance, Coefficient=coefficient, StaggerBase=10 if tier == 1 else 1,
                      BoltDirections=g.get('Art_' + attack), HitClip=g.get('HitClip'), WallClip=g.get('WallClip'))
            g.result()
            g.at(next_tier)
        g.result()
        g.at(clear_muzzle)
        effect(g, visual, V(clipped), owner, g.get('WallClip'), g.get('AttackDirection'))
        g.result()
        g.at(next_attack)
    g.result()


# 2026-11-27 stars and moon (build_merlin_celestial.py)
CRESCENT_COEFFICIENT = (1.23, 1.23, 1.25)   # the old third hit's total per tier (3 x .41, 3 x .41, 5 x .25)
CRESCENT_RANGE_PER_STAT = 9.                # range 100 = 9 m
STAR_BOLT_COEFFICIENT = .95
AIM_FALLBACK = 24 * 100 / 32                # aim closer than 0.75 m to the tip: use the body aim direction


def write_star_release(bp, volley, bolt, visual, crescent):
    # 2026-11-27 (user: rolling after a basic attack should not reset the cycle): a cancel (roll) keeps the cycle.
    g = Graph(bp, 'CancelBasic')
    g.own('StopBasic')
    fired = g.branch(g.get('BasicFired'))
    g.set('Combo', g.math('Percent_IntInt', A=g.math('Add_IntInt', A=g.get('Combo'), B=1), B=3))
    g.set('ComboDeadline', g.add(g.now(), 1.))
    g.set('BasicFired', False)
    g.result()
    g.at(fired)
    g.set('ComboDeadline', g.add(g.now(), 1.))
    g.result()

    g = Graph(bp, 'ReleaseBasic')
    inactive = g.branch(g.get('Attacking'))
    g.at(inactive)
    g.result()
    g.at(V(inactive.node, 'then'))
    g.set('BasicFired', True)
    owner = controlled_owner(g)
    origin = actor_position(g, owner)
    right, up = camera_basis(g, owner)
    reach = g.math('FMax', A=g.pure(STATS, Target=owner, StatType='Range'), B=0.)
    moonlight = V(g.own('MoonHigh'), 'High')
    aim_point = V(g.api('ARPlayerCharacter.GetAimWorldLocation', self=owner))
    for index, (_, attack, _, _, refund, _, _) in enumerate(ATTACKS):
        next_attack = g.branch(cmp_int(g, g.get('Combo'), index))
        direction_index = screen_index(g, g.get('AttackDirection'), right, up)
        tip = g.engine('KismetMathLibrary.BreakVector', InVec=g.arrayget(g.get('Tip_' + attack), direction_index))
        x = g.math('Multiply_VectorFloat', A=right, B=V(tip, 'X'))
        y = g.math('Multiply_VectorFloat', A=up, B=V(tip, 'Y'))
        cast_from = g.math('Add_VectorVector', A=origin, B=g.math('Add_VectorVector', A=x, B=y))
        wall, clipped = wall_trace(g.ed, g.cursor.node, (origin.node, origin.name), (cast_from.node, cast_from.name), radius=8)
        g.at(V(wall, 'then'))
        clear_muzzle = g.branch(g.no(V(wall)))
        # v3 fix (user: the basic attack does not go exactly toward the mouse): aim from the spawn point (staff tip) to
        # the aim point; aiming along the body -> aim line made a parallel path that missed the cursor by ~0.6 m.
        to_aim = g.math('Subtract_VectorVector', A=aim_point, B=cast_from)
        aimed = g.math('SelectVector', A=g.math('Vector_Normal2D', A=to_aim), B=g.get('AttackDirection'),
                       bPickA=g.gt(g.math('VSizeXY', A=to_aim), AIM_FALLBACK))
        effect(g, visual, cast_from, owner, g.get('GatherClip' if index == 2 else 'MuzzleClip'), aimed)
        for tier in (1, 2, 3):
            next_tier = g.branch(cmp_int(g, g.get('Tier'), tier))
            current_volley = V(spawn(g, volley, cast_from, owner, ManaReward=refund, SourceItem=self_value(g), MarkCap=tier + 2))
            if index < 2:
                g.engine('Actor.SetLifeSpan', self=current_volley, InLifespan=g.add(g.div(g.mul(reach, BOLT_RANGE_PER_STAT), 1800), .25))
                spawn(g, bolt, cast_from, owner, Item=self_value(g), Volley=current_volley, Direction=aimed,
                      DistanceLeft=g.mul(reach, BOLT_RANGE_PER_STAT), Coefficient=STAR_BOLT_COEFFICIENT, StaggerBase=10 if tier == 1 else 1,
                      BoltDirections=g.get('Art_' + attack), HitClip=g.get('HitClip'), WallClip=g.get('WallClip'), Runtime=self_value(g))
            else:
                g.engine('Actor.SetLifeSpan', self=current_volley, InLifespan=6)
                spawn(g, crescent, cast_from, owner, Item=self_value(g), Volley=current_volley, Direction=aimed,
                      DistanceLeft=g.mul(reach, CRESCENT_RANGE_PER_STAT), Coefficient=CRESCENT_COEFFICIENT[tier - 1],
                      StaggerBase=10 if tier == 1 else 1, CanReturn=moonlight, Delay=.12)
            g.result()
            g.at(next_tier)
        g.result()
        g.at(clear_muzzle)
        effect(g, visual, V(clipped), owner, g.get('WallClip'), g.get('AttackDirection'))
        g.result()
        g.at(next_attack)
    g.result()


def runtime_blueprint(volley, bolt, visual):
    bp, created = fresh_blueprint(ROOT + '/RunTime/BP_MerlinStaff_W', unreal.ARLoadoutItemInstance)
    if created:
        add_runtime_fields(bp, class_of(A.load_asset(ANIMATION + '/BP_BodyAnimationProfile')))
    if 'MuzzleClip' not in B.list_member_variable_names(bp, False):
        for name in ('MuzzleClip', 'HitClip', 'WallClip'):
            add_variable(bp, name, 'flipbook')
        for _, attack, *_ in ATTACKS:
            add_variable(bp, 'Tip_' + attack, B.get_array_type(kind('vector')))
        compile_bp(bp)
    define_basic_phase(bp, volley, bolt, visual)
    if B.find_graph(bp, 'StartSpell'):
        save_blueprint(bp)
        return bp
    execute = Graph(bp, 'ExecuteItemSkill', event=True)
    execute.branch(execute.nameeq(execute.input('SkillId'), 'BasicAttack'))
    execute.own('StartBasic', Handle=execute.input('ActionHandle'))
    cancelled = Graph(bp, 'ReceiveItemSkillCancelled', event=True)
    cancelled.branch(cancelled.nameeq(cancelled.input('SkillId'), 'BasicAttack'))
    cancelled.own('StopBasic')
    cancelled.set('Combo', 0)
    removed = Graph(bp, 'ReceiveItemUnregistered', event=True)
    removed.own('StopBasic')
    save_blueprint(bp)
    return bp


def build_definition(stage, tier, runtime, icon, inventory):
    original = A.load_asset(EXCALIBUR + '/DA/DA_Excalibur')
    folder = f'{ITEMS}/{stage}Staff/DA'
    name = f'DA_{stage}Staff'
    path = f'{folder}/{name}'
    if A.does_asset_exist(path):
        result = A.load_asset(path)
        need(A.get_metadata_tag(result, TAG) == '1', 'Unexpected existing definition ' + path)
    else:
        factory = unreal.DataAssetFactory()
        factory.set_editor_property('data_asset_class', unreal.ARItemDefinition)
        result = TOOLS.create_asset(name, folder, unreal.ARItemDefinition, factory)
        need(result, 'Create ' + path)
    skill = next(row for row in original.get_editor_property('skill_definitions')
                 if str(row.get_editor_property('skill_id')) == 'BasicAttack')
    pattern = [attack[5][tier - 1] for attack in ATTACKS]
    skill.set_editor_property('skill_icon', icon)
    from build_merlin_passives import BASIC_TEXT, SHORT_TEXT     # 2026-11-28: star-moon texts
    skill.set_editor_property('skill_description', BASIC_TEXT)
    stats = []
    if tier == 3:
        stats = list(original.get_editor_property('default_stat_modifiers'))
    else:
        # Tier 1 50/40. Tier 2: 2026-11-27 decision (the Caliburn DA it used to copy has no equip stats -> SP 0).
        for stat, value in ([('SPELL_POWER', 50), ('ATTACK_SPEED', 40)] if tier == 1 else TIER2_STATS):
            row = unreal.ARStatModifierSpec()
            row.set_editor_property('stat_type', getattr(unreal.ARStatType, stat))
            row.set_editor_property('value', value)
            stats.append(row)
    hp = unreal.ARStatModifierSpec()
    hp.set_editor_property('stat_type', unreal.ARStatType.MAX_HEALTH)
    hp.set_editor_property('operation', unreal.ARStatModifierOperation.ADDITIVE_PERCENT)
    hp.set_editor_property('value', -10.)
    stats.append(hp)
    other_skills = [row for row in result.get_editor_property('skill_definitions')
                    if str(row.get_editor_property('skill_id')) != 'BasicAttack']
    for key, value in dict(item_type_tag=original.get_editor_property('item_type_tag'), item_id=tier + 1,
                           additional_tags=['MerlinStaff'], display_name=LABELS[tier - 1],
                           short_description=SHORT_TEXT, icon=icon,
                           inventory_preview_texture=inventory, runtime_behavior_class=class_of(runtime),
                           default_stat_modifiers=stats, skill_definitions=[skill] + other_skills,
                           evolution_group_id='MerlinStaff', evolution_stage=tier).items():
        result.set_editor_property(key, value)
    A.set_metadata_tag(result, TAG, '1')
    save(result)
    return result


def build_pickup(stage, sprite, definition):
    path = f'{ITEMS}/{stage}Staff/BP_{stage}Staff_Pickup'
    if A.does_asset_exist(path):
        bp = A.load_asset(path)
        need(A.get_metadata_tag(bp, TAG) == '1', 'Unexpected existing pickup ' + path)
    else:
        bp = A.duplicate_asset(EXCALIBUR + '/BP_Excalibur_Pickup', path)
        need(bp, 'Create ' + path)
    subobjects = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    library = unreal.SubobjectDataBlueprintFunctionLibrary
    for handle in subobjects.k2_gather_subobject_data_for_blueprint(bp):
        component = library.get_associated_object(library.get_data(handle))
        if isinstance(component, unreal.PaperSpriteComponent):
            component.set_sprite(sprite)
            # The imported staff sprite already uses the world scale of 32px per meter.
            component.set_editor_property('relative_scale3d', unreal.Vector(1, 1, 1))
    compile_bp(bp)
    cdo(bp).set_editor_property('item_definition', definition)
    A.set_metadata_tag(bp, TAG, '1')
    save(bp)
    return bp.get_path_name()


def main():
    art = json.loads((OUT / 'Import.json').read_text(encoding='utf-8'))
    need(art['success'], 'Import the approved sprite sheets first')
    volley = volley_blueprint()
    visual = visual_blueprint()
    bolt = bolt_blueprint(volley, visual)
    base = runtime_blueprint(volley, bolt, visual)
    definitions = []
    pickups = []
    for tier, stage in enumerate(STAGES, start=1):
        if tier == 3:
            bp = base
        else:
            bp, _ = fresh_blueprint(f'{ITEMS}/{stage}Staff/RunTime/BP_{stage}Staff_W', class_of(base))
            compile_bp(bp)
        source = art['stages'][stage]
        cdo(bp).set_editor_property('Tier', tier)
        cdo(bp).set_editor_property('BodyProfile', A.load_asset(source['body_profile']))
        for attack, paths in source['bolts'].items():
            cdo(bp).set_editor_property('Art_' + attack, [A.load_asset(path) for path in paths])
            cdo(bp).set_editor_property('Tip_' + attack, [unreal.Vector((x - 48) / .32, (48 - y) / .32, 0) for x, y in source['tips'][attack]])
        for field, name in [('MuzzleClip', stage + 'Muzzle'), ('HitClip', stage + 'BoltHit'), ('WallClip', 'BoltWallHit')]:
            cdo(bp).set_editor_property(field, A.load_asset(art['effects'][name]))
        A.set_metadata_tag(bp, TAG, '1')
        save(bp)
        definition = build_definition(stage, tier, bp, A.load_asset(source['icon']), A.load_asset(source['inventory']))
        definitions.append(definition)
        pickups.append(build_pickup(stage, A.load_asset(source['staff']), definition))
    for index, definition in enumerate(definitions):
        definition.set_editor_property('next_evolution_candidates', definitions[index + 1:index + 2])
        save(definition)
    return dict(success=True, definitions=[item.get_path_name() for item in definitions], pickups=pickups,
                bolts=bolt.get_path_name(), volley=volley.get_path_name())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / 'Build.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
