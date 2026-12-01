"""Author the three-tier Crystal Barrier using the existing item and shield APIs."""

import json
import traceback

import unreal

from build_merlin_staff import (
    A, ART, B, EXCALIBUR, ITEMS, OUT, ROOT, Graph, V, actor_position, add_component,
    camera_basis, cdo, class_of, cmp_int, compile_bp, controlled_owner, fresh_blueprint,
    kind, need, obj, save, save_blueprint, self_value, spawn,
)
from build_merlin_spells import (
    actor_loop, call_on, can_damage, caster_alive, end_action, install_events, pick,
    register_fields, set_local, source, visual_blueprint, write_admission, spell_hit,
)


BARRIER = 'CrystalBarrier'
RECAST = 'CrystalBarrierRelease'
ACTOR = ROOT + '/Actors/BP_MerlinCrystalBarrier'
DURATION = 3.0
COOLDOWN = 20.0
OPEN_TIME = 10 / 30
SHATTER_TIME = 16 / 30
LEAVES = ('Back', 'Front')
TIERS = ('Base', 'Tier3')
FILLS = ('empty', 'mid', 'full')


def readable_barrier(g, holder, klass):
    return V(g.node(g.ed.add_get_member_variable_node('Holding', klass.get_path_name()), self=holder), 'Holding')


def barrier_admission(g):
    remainders = g.branch(g.nameeq(g.input('SkillId'), RECAST))
    holder = g.get('ActiveBarrier')
    fallback = g.branch(g.valid(holder))
    klass = unreal.load_class(None, ACTOR + '.BP_MerlinCrystalBarrier_C')
    not_holding = g.branch(readable_barrier(g, holder, klass))
    g.result(ReturnValue=True)
    g.at(fallback)
    loadout = V(g.api('ARPlayerCharacter.GetLoadoutComponent', self=controlled_owner(g)))
    definition = V(g.api('ARLoadoutItemInstance.GetItemDefinition'))
    ready = V(g.api('ARLoadoutComponent.GetRememberedItemSkillCooldown', self=loadout,
                    Definition=definition, SkillId=BARRIER), 'bReady')
    result = g.result(ReturnValue=ready)
    need(not_holding.handle().try_create_connection(result.find_input_pin('execute')), 'Check cooldown after visual release')
    g.at(remainders)


def stat(g, target, typ):
    return V(g.api('ARStatsBlueprintLibrary.GetFinalStat', Target=target, StatType=typ))


def asset_fields():
    return ['FloorOpen', 'FloorHold', 'Shockwave', 'Counter', 'Frost'] + [side + phase
           for side in LEAVES for phase in ('Raise', 'Hold', 'Shatter')]


def add_visual_components(bp):
    for name, priority in [('Floor', -8), ('Back', -2), ('Front', 20), ('Wave', -7), ('CounterFlash', -6)]:
        art = add_component(bp, name, unreal.PaperFlipbookComponent)
        art.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        art.set_editor_property('translucency_sort_priority', priority)


# v9 (2026-11-26 playtest: the barrier flickered). All layers sat at the player's capsule centre with masked materials,
# so they z-fought with each other and with the body. Separate them in depth; the camera looks straight down, so the
# screen position does not change. Offsets are relative to the actor, which follows the player's capsule centre and
# is rotated to face the camera (X = screen right, Z = screen up), so depth is the actor's Y axis (+Y = toward camera).
LAYER_DEPTHS = {'Floor': -72., 'Wave': -71., 'Back': -4., 'Front': 4., 'CounterFlash': 6.}


def apply_layer_depths(bp):
    subsystem = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    library = unreal.SubobjectDataBlueprintFunctionLibrary
    done = []
    for handle in subsystem.k2_gather_subobject_data_for_blueprint(bp):
        data = library.get_data(handle)
        name = str(library.get_variable_name(data))
        if name in LAYER_DEPTHS:
            component = library.get_object_for_blueprint(data, bp)
            component.set_editor_property('relative_location', unreal.Vector(0, LAYER_DEPTHS[name], 0))
            done.append(name)
    need(sorted(set(done)) == sorted(LAYER_DEPTHS), 'Barrier layers ' + str(done))


def set_clip(g, component, sequence, elapsed, loop=False):
    image = g.get(component)
    g.engine('PaperFlipbookComponent.SetFlipbook', self=image, NewFlipbook=sequence)
    g.engine('PaperFlipbookComponent.Stop', self=image)
    if loop:
        seconds = V(g.engine('PaperFlipbook.GetTotalDuration', self=sequence))
        elapsed = g.math('Percent_FloatFloat', A=elapsed, B=seconds)
    g.engine('PaperFlipbookComponent.SetPlaybackPosition', self=image, NewPosition=elapsed, bFireEvents=False)


def tier_index(g):
    return pick(g, 'Int', 1, 0, cmp_int(g, g.get('BarrierTier'), 3))


def fill_index(g, absorbed):
    level = pick(g, 'Int', 2, 1, g.ge(absorbed, g.mul(g.get('ShieldStart'), .5)))
    level = pick(g, 'Int', level, 0, g.yes(g.gt(g.get('BarrierTier'), 1), g.gt(absorbed, .01)))
    return g.math('Add_IntInt', A=g.math('Multiply_IntInt', A=tier_index(g), B=3), B=level)


def bind_asset_defaults(bp, paths):
    defaults = cdo(bp)
    for name in ('FloorOpen', 'FloorHold', 'Shockwave', 'Counter', 'Frost'):
        clip = A.load_asset(paths['Barrier' + name])
        need(clip, name)
        defaults.set_editor_property(name, clip)
    for side in LEAVES:
        for phase in ('Raise', 'Hold', 'Shatter'):
            clips = [A.load_asset(paths['Barrier' + phase + side + tier + fill])
                     for tier in TIERS for fill in (('',) if phase == 'Raise' else FILLS)]
            need(all(clips), side + phase)
            defaults.set_editor_property(side + phase, clips)


def write_begin(bp):
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    mage = g.get('Mage')
    g.set('PhaseStarted', g.now())
    hp = stat(g, mage, 'MaxHealth')
    g.set('ShieldStart', g.add(g.get('ManaPaid'), g.mul(hp, .15)))
    boost = g.add(1, g.div(stat(g, mage, 'RecoveryPower'), 100))
    expected_amount = g.div(g.get('ShieldStart'), g.math('FMax', A=.001, B=boost))
    # Keep the shield until the actor explicitly removes its own handle. This gives
    # the exact unspent amount even when other, newer shields take damage first.
    spec = V(g.action('Utilities|Struct|MakeARShieldSpec', Amount=expected_amount,
                      Duration=-1, Source=source(g, BARRIER)), 'ARShieldSpec')
    applied = g.api('ARResourceBlueprintLibrary.ApplyShield', Target=mage, Spec=spec)
    g.set('ShieldHandle', V(applied))
    g.set('HasShield', V(applied, 'bSuccess'))
    resist = V(g.action('Utilities|Struct|MakeARStatModifierSpec', StatType='StaggerResistance',
                        Operation='Multiplicative', Value=2, Duration=-1, Source=source(g, BARRIER)), 'ARStatModifierSpec')
    applied = g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=mage, Spec=resist)
    g.set('ResistHandle', V(applied))
    g.set('HasResist', V(applied, 'bSuccess'))
    normal_tier = g.branch(cmp_int(g, g.get('BarrierTier'), 3))
    immunity = V(g.action('Utilities|Struct|MakeARCCImmunitySpec', Duration=-1, Source=source(g, BARRIER)), 'ARCCImmunitySpec')
    applied = g.api('ARCombatBlueprintLibrary.ApplyCCImmunity', Target=mage, Spec=immunity)
    modifier = g.set('ImmunityHandle', V(applied))
    g.at(normal_tier)
    active = g.set('Holding', True)
    need(V(modifier, 'then').handle().try_create_connection(active.find_input_pin('execute')), 'Start tier three barrier')
    g.own('FollowMage')
    g.own('DrawHolding')
    g.engine('Actor.SetActorTickEnabled', bEnabled=True)


def write_lifetime(bp):
    g = Graph(bp, 'FollowMage')
    mage = g.get('Mage')
    g.engine('Actor.K2_SetActorLocation', NewLocation=actor_position(g, mage))
    right, up = camera_basis(g, mage)
    face = g.math('MakeRotFromXZ', X=right, Z=up)
    g.engine('Actor.K2_SetActorRotation', NewRotation=face, bTeleportPhysics=True)
    g.result()

    g = Graph(bp, 'ReceiveTick', event=True)
    invalid = g.branch(caster_alive(g, g.get('Item'), g.get('Mage')))
    breaking = g.branch(g.get('Holding'))
    g.own('FollowMage')
    expired = g.branch(g.ge(g.now(), g.add(g.get('PhaseStarted'), DURATION)))
    g.own('BreakBarrier')
    g.at(expired)
    g.own('DrawHolding')
    g.at(breaking)
    g.branch(g.get('Shattering'))
    wait = g.branch(g.ge(g.now(), g.add(g.get('PhaseStarted'), SHATTER_TIME)))
    g.engine('Actor.K2_DestroyActor')
    g.at(wait)
    g.own('DrawShatter')
    g.at(invalid)
    g.engine('Actor.K2_DestroyActor')

    g = Graph(bp, 'ReceiveEndPlay', event=True)
    g.branch(g.valid(g.get('Mage')))
    g.own('RemoveProtection')


def write_presentation(bp):
    g = Graph(bp, 'DrawHolding')
    elapsed = g.sub(g.now(), g.get('PhaseStarted'))
    hold = g.branch(g.lt(elapsed, OPEN_TIME))
    set_clip(g, 'Floor', g.get('FloorOpen'), elapsed)
    for side in LEAVES:
        set_clip(g, side, g.arrayget(g.get(side + 'Raise'), tier_index(g)), elapsed)
    g.result()
    g.at(hold)
    health = V(g.api('ARBaseCharacter.GetHealthComponent', self=g.get('Mage')))
    total = V(g.api('ARHealthComponent.GetCurrentShield', self=health))
    # Total shield is a lower bound for how much of this layer has been consumed.
    # Once removed, shatter uses the exact value returned by the shield handle.
    absorbed = g.math('FMax', A=0, B=g.sub(g.get('ShieldStart'), total))
    elapsed = g.sub(elapsed, OPEN_TIME)
    set_clip(g, 'Floor', g.get('FloorHold'), elapsed, loop=True)
    for side in LEAVES:
        set_clip(g, side, g.arrayget(g.get(side + 'Hold'), fill_index(g, absorbed)), elapsed, loop=True)
    g.result()

    g = Graph(bp, 'DrawShatter')
    elapsed = g.sub(g.now(), g.get('PhaseStarted'))
    g.engine('SceneComponent.SetVisibility', self=g.get('Floor'), bNewVisibility=False)
    set_clip(g, 'Wave', g.get('Shockwave'), elapsed)
    for side in LEAVES:
        set_clip(g, side, g.arrayget(g.get(side + 'Shatter'), fill_index(g, g.get('Absorbed'))), elapsed)
    no_counter = g.branch(g.yes(g.gt(g.get('BarrierTier'), 1), g.gt(g.get('Absorbed'), .01)))
    set_clip(g, 'CounterFlash', g.get('Counter'), elapsed)
    g.result()
    g.at(no_counter)
    g.result()


def write_break(bp, visual):
    g = Graph(bp, 'RemoveProtection')
    mage = g.get('Mage')
    without_shield = g.branch(g.get('HasShield'))
    g.set('HasShield', False)
    removed = g.api('ARResourceBlueprintLibrary.RemoveShield', Target=mage, Handle=g.get('ShieldHandle'))
    consumed = g.math('FMax', A=0, B=g.sub(g.get('ShieldStart'), V(removed, 'RemovedAmount')))
    absorbed = g.set('Absorbed', consumed)
    g.at(without_shield)
    no_resist = g.branch(g.get('HasResist'))
    need(V(absorbed, 'then').handle().try_create_connection(no_resist.node.find_input_pin('execute')), 'Remove barrier resistance')
    g.set('HasResist', False)
    resist = g.api('ARStatsBlueprintLibrary.RemoveStatModifier', Target=mage, Handle=g.get('ResistHandle'))
    g.at(no_resist)
    not_tier_three = g.branch(cmp_int(g, g.get('BarrierTier'), 3))
    need(V(resist, 'then').handle().try_create_connection(not_tier_three.node.find_input_pin('execute')), 'Remove barrier immunity')
    g.api('ARCombatBlueprintLibrary.RemoveCCImmunity', Target=mage, Handle=g.get('ImmunityHandle'))
    g.result()
    g.at(not_tier_three)
    g.result()

    g = Graph(bp, 'BreakBarrier')
    spent = g.branch(g.get('Holding'))
    g.set('Holding', False)
    g.set('Shattering', True)
    g.set('PhaseStarted', g.now())
    g.own('RemoveProtection')
    g.own('DrawShatter')
    g.own('ReleaseCounter')
    g.result()
    g.at(spent)
    g.result()

    g = Graph(bp, 'ReleaseCounter')
    mage = g.get('Mage')
    target, done = actor_loop(g, unreal.ARBaseEnemy.static_class())
    point = actor_position(g, target)
    delta = g.math('Subtract_VectorVector', A=point, B=actor_position(g))
    g.branch(g.yes(can_damage(g, mage, target), g.no(g.gt(g.math('VSizeXY', A=delta), 250))))
    coeff = g.add(.5, g.mul(1.5, g.div(g.get('ManaPaid'), 50)))
    spell_hit(g, mage, target, BARRIER, coeff)
    living = g.branch(can_damage(g, mage, target))
    spec = V(g.action('Utilities|Struct|MakeARStatModifierSpec', StatType='MoveSpeed', Operation='Multiplicative',
                      Value=.6, Duration=2, Source=source(g, 'CrystalFrost')), 'ARStatModifierSpec')
    g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=target, Spec=spec)
    spawn(g, visual, point, mage, Clip=g.get('Frost'), Direction='(X=0,Y=0,Z=0)', ViewOwner=mage)
    no_counter = g.branch(g.yes(g.gt(g.get('BarrierTier'), 1), g.gt(g.get('Absorbed'), 0)))
    if not living.handle().try_create_connection(no_counter.node.find_input_pin('execute')):
        raise RuntimeError('Continue to counter after a lethal barrier hit')
    g.branch(can_damage(g, mage, target))
    request = V(g.action('Utilities|Struct|MakeARCombatDamageRequest', Attacker=mage, Target=target,
                       Attribute='Magic', BaseDamage=g.mul(g.get('Absorbed'), .5), Source=source(g, 'CrystalCounter'),
                       DamageName='MerlinStaff.CrystalCounter', bApplyOnHitEffects=False, bApplyEvasion=False,
                       bCanCrit=False, bApplyGroggyDamage=False, bIgnoreDamageNameInterval=True), 'ARCombatDamageRequest')
    g.api('ARCombatBlueprintLibrary.ApplyCombatDamage', Request=request)
    g.at(done)
    g.result()


def barrier_actor(assets):
    bp, created = fresh_blueprint(ACTOR, unreal.Actor)
    if created:
        add_visual_components(bp)
    apply_layer_depths(bp)
    fields = [
        ('Mage', obj(unreal.ARPlayerCharacter), '', True), ('Item', obj(unreal.ARLoadoutItemInstance), '', True),
        ('BarrierTier', 'int', '1', True), ('ManaPaid', 'real', '0', True), ('PhaseStarted', 'real', '0', False),
        ('Holding', 'bool', 'false', False), ('Shattering', 'bool', 'false', False),
        ('ShieldStart', 'real', '0', False), ('Absorbed', 'real', '0', False),
        ('HasShield', 'bool', 'false', False), ('HasResist', 'bool', 'false', False),
        ('ShieldHandle', 'ARShieldHandle', '', False), ('ResistHandle', 'ARStatModifierHandle', '', False),
        ('ImmunityHandle', 'ARCCImmunityHandle', '', False),
    ]
    fields.extend((name, B.get_array_type(kind('flipbook')) if name.startswith(LEAVES) else 'flipbook', '', False)
                  for name in asset_fields())
    register_fields(bp, fields, {name: ({}, {}) for name in ('FollowMage', 'DrawHolding', 'DrawShatter',
                                                            'RemoveProtection', 'BreakBarrier', 'ReleaseCounter')})
    write_begin(bp)
    write_lifetime(bp)
    write_presentation(bp)
    write_break(bp, visual_blueprint())
    compile_bp(bp)
    bind_asset_defaults(bp, assets)
    save_blueprint(bp)
    return bp


def configure_runtime(runtime, actor):
    register_fields(runtime, [('ActiveBarrier', obj(class_of(actor)), '', False)], {
        'ExecuteBarrier': ({'Handle': 'ARActionHandle', 'Recast': 'bool'}, {}), 'CleanupBarrier': ({}, {})})
    g = Graph(runtime, 'ExecuteBarrier')
    mage = controlled_owner(g)
    original = g.branch(g.input('Recast'))
    active = g.get('ActiveBarrier')
    absent = g.branch(g.valid(active))
    call_on(g, actor, 'BreakBarrier', active)
    end_action(g, mage, g.input('Handle'))
    # The early-priority release row is also accepted alongside the ready cast row.
    # It has no effect until an active barrier exists.
    g.result()
    g.at(absent)
    end_action(g, mage, g.input('Handle'))
    g.result()
    g.at(original)
    mana = g.api('ARResourceBlueprintLibrary.GetCurrentResource', Target=mage, ResourceType='Mana')
    amount = g.math('FMin', A=g.mul(V(mana, 'Current'), .5), B=50)
    # The resource node changes current MP. Keep the original amount for the shield and counter.
    cost = set_local(g, 'PaidMana', 'real', amount)
    debit = g.api('ARResourceBlueprintLibrary.TryConsumeMana', Target=mage, Amount=cost, Source=source(g, BARRIER))
    failed = g.branch(g.either(V(debit), g.no(g.gt(cost, 0))))
    placed = spawn(g, actor, actor_position(g, mage), mage, Mage=mage, Item=self_value(g),
                   BarrierTier=g.get('Tier'), ManaPaid=cost)
    g.set('ActiveBarrier', V(placed))
    end_action(g, mage, g.input('Handle'))
    g.result()
    g.at(failed)
    end_action(g, mage, g.input('Handle'))
    g.result()

    g = Graph(runtime, 'CleanupBarrier')
    inactive = g.branch(g.valid(g.get('ActiveBarrier')))
    g.engine('Actor.K2_DestroyActor', self=g.get('ActiveBarrier'))
    g.result()
    g.at(inactive)
    g.result()
    write_admission(runtime)
    install_events(runtime)
    save_blueprint(runtime)


def barrier_skill_rows(definition):
    sword = A.load_asset(EXCALIBUR + '/DA/DA_Excalibur')
    template = next(row for row in sword.get_editor_property('skill_definitions') if str(row.get_editor_property('skill_id')) == 'TorchLight')
    items = [row for row in definition.get_editor_property('skill_definitions') if str(row.get_editor_property('skill_id')) not in (BARRIER, RECAST)]
    for name, shown, cooldown, priority in [(BARRIER, True, COOLDOWN, 0), (RECAST, False, 0., -1)]:
        row = unreal.ARSkillDefinition()
        action = template.get_editor_property('action_request')
        action.set_editor_property('bBlockRollWhileActive', False)
        action.set_editor_property('bBlockBasicMovementWhileActive', False)
        action.set_editor_property('bAllowOtherSkillActionsWhileActive', True)
        for prop, value in dict(skill_id=name, input_tag=template.get_editor_property('input_tag'), input_priority=priority,
                                base_cooldown=cooldown, minimum_cooldown=0., bApplyCooldownReduction=False,
                                cooldown_time_group=unreal.ARTimeGroup.PLAYER, action_request=action,
                                skill_display_name='수정 결계', bShowOnHUD=shown,
                                skill_description='3초 동안 보호막을 얻습니다. Shift를 다시 누르면 결계를 터뜨립니다.',
                                skill_icon=A.load_asset(ART + '/HUD/T_CrystalBarrier_Icon_32'), hud_sort_order=2).items():
            row.set_editor_property(prop, value)
        items.append(row)
    return items


def main():
    assets = json.loads((OUT / 'Import.json').read_text(encoding='utf-8'))['effects']
    actor = barrier_actor(assets)
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    need(runtime and B.find_graph(runtime, 'StartSpell'), 'Existing spellbook runtime')
    configure_runtime(runtime, actor)
    for stage in ('OakStaff', 'CrystalCaveStaff', 'MerlinStaff'):
        definition = A.load_asset(f'{ITEMS}/{stage}/DA/DA_{stage}')
        definition.set_editor_property('skill_definitions', barrier_skill_rows(definition))
        save(definition)
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    need(errors is not None and not errors, str(errors))
    return dict(success=True, runtime=runtime.get_path_name(), barrier=actor.get_path_name())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / 'CrystalBarrier.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
