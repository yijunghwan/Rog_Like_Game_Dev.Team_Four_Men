"""Merlin staff 'stars and moon' - step 4: Shift = moon halo (2026-11-27, PLAN_KO_v3_CHANGES.md section 2, user choice A).

A halo of six moon beads guards the whole body for 1.5 s (a large shield from the existing shield API, like the crystal
barrier). Every hit it takes counts as a block: moon gauge +15, the beads wax one phase (crescent -> half -> gibbous ->
full -> gold rim, max 4). Shift again or the end of the 1.5 s: the halo bursts outward as a round moonlight wave,
radius 2.5 m + 0.5 m per block, SP x (1.0 + 0.5 per block); enemies are hit as the wave reaches them (moon +6 each).
Cooldown 6 s, 15 MP. Uses the crystal barrier's Shift skill ids and input rows; the barrier script/art stay, unused.
Phases (fresh editors): MERLIN_HALO_PHASE=assets -> actor -> runtime.
"""

import json
import math
import os
import traceback

import unreal

from blueprint_tools import kind, pin, put
from build_merlin_staff import (
    A, ART, B, OUT, ROOT, TAG, Graph, V, actor_position, camera_basis, cdo, class_of, compile_bp, controlled_owner,
    damage, effect, fresh_blueprint, need, obj, save, save_blueprint, self_value, spawn, ITEMS, use_effect_material,
)
from build_merlin_spells import actor_loop, call_on, cast_to, end_action, library_mana, register_fields, source
from build_merlin_barrier import BARRIER, RECAST
from build_merlin_celestial import SHAKE, billboard, body_z, clear_events, ensure_sprite, flip, place, sprite
from build_merlin_held import member
from build_merlin_polish import spawn_ring, GOLD_RGB, WHITE_RGB

HALO = ROOT + '/Actors/BP_MerlinMoonHalo'
PIXEL = 100 / 32
HALO_PX, HOLD, BURST, BEADS, DOTS = 80, 1.5, .3, 6, 24
MANA, COOLDOWN = 15., 6.
SPIN = 74.5                    # deg/s (1.3 rad/s)
DEPTH_RING, DEPTH_BEAD = -20., 7.

FIELDS = lambda runtime: [
    ('Mage', obj(unreal.ARPlayerCharacter), '', True), ('Item', obj(class_of(runtime)), '', True),
    ('Stacks', 'int', '0', False), ('Started', 'real', '0', False), ('Holding', 'bool', 'true', False),
    ('ReleasedAt', 'real', '0', False), ('BurstPx', 'real', '80', False), ('FlashUntil', 'real', '-1', False),
    ('ShieldHandle', 'ARShieldHandle', '', False), ('Hits', B.get_array_type(obj(unreal.Actor)), '', False),
    ('BeadSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
    ('ShardClip', 'flipbook', '', False), ('SlashClip', 'flipbook', '', False), ('StarClip', 'flipbook', '', False),
]
FUNCTIONS = {
    'UpdateHalo': ({'Delta': 'real'}, {}), 'Point': ({'X': 'real', 'Y': 'real', 'Depth': 'real'}, {'Location': 'vector'}),
    'Release': ({}, {}), 'Dismiss': ({}, {}), 'Absorb': ({'Subject': obj(unreal.Actor), 'Result': 'ARCombatDamageResult'}, {}),
    'Block': ({'From': 'vector'}, {}), 'DrawRing': ({'Radius': 'real', 'BeadRadius': 'real', 'Left': 'real'}, {}),
    'BurstHits': ({'Radius': 'real'}, {}), 'BindDamage': ({'Bind': 'bool'}, {}), 'GoldBurst': ({}, {}),
}


def assets_phase():
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    bp, _ = fresh_blueprint(HALO, unreal.Actor)
    for i in range(BEADS):
        ensure_sprite(bp, f'Bead{i}', art=sprite('MoonBead'), priority=9)
    for i in range(DOTS):
        ensure_sprite(bp, f'Ring{i}', art=sprite('DustMoon', 1), priority=-5)
        ensure_sprite(bp, f'Time{i}', art=sprite('DustMoon', 1), priority=-5)
    register_fields(bp, FIELDS(runtime), FUNCTIONS)
    use_effect_material(bp)
    compile_bp(bp)
    A.set_metadata_tag(bp, TAG, '1')
    save(bp)
    register_fields(runtime, [('ActiveHalo', obj(class_of(bp)), '', False)],
                    {'ExecuteHalo': ({'Handle': 'ARActionHandle', 'Recast': 'bool'}, {}), 'CleanupHalo': ({}, {})})
    save(runtime)
    return dict(halo=bp.get_path_name())


def bind_damage(g, bind, function):
    names = [n for n in g.ed.list_available_nodes([]) if n.endswith('|GetARCombatSubsystem')]
    need(len(names) == 1, 'Combat subsystem getter')
    subsystem = V(g.action(names[0]))
    skip = g.branch(g.valid(subsystem))
    binding = g.action('AR|Combat|' + ('BindEventto' if bind else 'UnbindEventfrom') + 'OnDamageReceived', self=subsystem)
    target = pin(binding, 'Delegate')
    names = [n for n in g.ed.list_available_nodes([target]) if n.startswith('EventDispatchers|')]
    need(len(names) == 1, 'Combat delegate node')
    delegate = g.ed.create_node_from_name(names[0], unreal.Vector2D(), [target])
    put(binding, 'Delegate', V(delegate, 'OutputDelegate'))
    B.set_create_delegate_function(delegate, function)
    need(str(B.get_create_delegate_function(delegate)) == function, 'Bind ' + function)
    return skip


def write_halo(bp, runtime, visual):
    clear_events(bp)
    rt = class_of(runtime).get_path_name()

    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('Started', g.now())
    g.set('Holding', True)
    spec = V(g.action('Utilities|Struct|MakeARShieldSpec', Amount=99999., Duration=-1, Source=source(g, 'MoonHalo')), 'ARShieldSpec')
    g.set('ShieldHandle', V(g.api('ARResourceBlueprintLibrary.ApplyShield', Target=g.get('Mage'), Spec=spec)))
    g.own('BindDamage', Bind=True)
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('UpdateHalo', Delta=g.input('DeltaSeconds'))

    g = Graph(bp, 'BindDamage')
    on = g.branch(g.input('Bind'))
    skip = bind_damage(g, True, 'Absorb')
    g.result()
    g.at(skip)
    g.result()
    g.at(on)
    skip = bind_damage(g, False, 'Absorb')
    g.result()
    g.at(skip)
    g.result()

    g = Graph(bp, 'Point')
    right, up = camera_basis(g, g.get('Mage'))
    base = g.engine('KismetMathLibrary.BreakVector', InVec=actor_position(g, g.get('Mage')))
    off = g.engine('KismetMathLibrary.BreakVector', InVec=g.math('Add_VectorVector',
                   A=g.math('Multiply_VectorFloat', A=right, B=g.mul(g.input('X'), PIXEL)),
                   B=g.math('Multiply_VectorFloat', A=up, B=g.mul(g.input('Y'), -PIXEL))))
    g.result(Location=V(g.engine('KismetMathLibrary.MakeVector', X=g.add(V(base, 'X'), V(off, 'X')), Y=g.add(V(base, 'Y'), V(off, 'Y')),
                                 Z=g.add(body_z(g, g.get('Mage')), g.input('Depth')))))

    g = Graph(bp, 'UpdateHalo')
    gone = g.branch(g.yes(g.valid(g.get('Mage')), g.valid(g.get('Item'))))
    g.engine('Actor.K2_SetActorLocation', NewLocation=actor_position(g, g.get('Mage')), bSweep=False, bTeleport=True)
    held = g.sub(g.now(), g.get('Started'))
    bursting = g.branch(g.get('Holding'))
    over = g.branch(g.ge(held, HOLD))
    g.own('Release')
    g.result()
    g.at(over)
    grow = g.math('FMin', A=1., B=g.div(held, .12))
    radius = g.add(16., g.mul(HALO_PX - 16, grow))
    g.own('DrawRing', Radius=radius, BeadRadius=radius, Left=g.math('FMax', A=0., B=g.sub(1., g.div(held, HOLD))))
    g.result()
    g.at(bursting)
    k = g.math('FMin', A=1., B=g.div(g.sub(g.now(), g.get('ReleasedAt')), BURST))
    ring = g.add(20., g.mul(g.sub(g.get('BurstPx'), 20.), k))
    g.own('DrawRing', Radius=ring, BeadRadius=g.add(HALO_PX, g.mul(g.add(g.sub(g.get('BurstPx'), HALO_PX), 6.), k)), Left=-1.)
    g.own('BurstHits', Radius=ring)
    done = g.branch(g.ge(k, 1.))
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(done)
    g.result()
    g.at(gone)
    g.own('Dismiss')
    g.result()

    # Ring of dots (dashed, turning), the time-left arc outside it (Left < 0 hides it), and the six beads.
    g = Graph(bp, 'DrawRing')
    rot, _, _ = billboard(g, g.get('Mage'))
    spin = g.mul(g.sub(g.now(), g.get('Started')), SPIN)
    now = g.now()
    flash = g.lt(now, g.get('FlashUntil'))
    warn = g.yes(g.yes(g.get('Holding'), g.gt(g.sub(now, g.get('Started')), HOLD - .3)),
                 g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(now, 16)), B=2), B=1))
    bright = g.either(flash, warn)
    tint = g.math('SelectColor', A=g.math('MakeColor', R=2.6, G=2.6, B=2.6, A=1), B=g.math('MakeColor', R=1, G=1, B=1, A=1), bPickA=bright)
    phase = g.arrayget(g.get('BeadSprites'), g.math('Min', A=g.get('Stacks'), B=4))
    burst_fade = g.yes(g.no(g.get('Holding')), g.gt(g.sub(now, g.get('ReleasedAt')), BURST * .75))
    for i in range(BEADS):
        a = g.add(spin, i * 360. / BEADS)
        at = V(g.own('Point', X=g.mul(g.math('DegCos', A=a), g.input('BeadRadius')), Y=g.mul(g.math('DegSin', A=a), g.input('BeadRadius')),
                     Depth=DEPTH_BEAD), 'Location')
        comp = g.get(f'Bead{i}')
        place(g, comp, at, rot)
        g.engine('PaperSpriteComponent.SetSprite', self=comp, NewSprite=phase)
        g.engine('PaperSpriteComponent.SetSpriteColor', self=comp, NewColor=tint)
        g.engine('SceneComponent.SetVisibility', self=comp, bNewVisibility=g.no(burst_fade), bPropagateToChildren=False)
    for i in range(DOTS):
        a = g.add(spin, i * 360. / DOTS)
        at = V(g.own('Point', X=g.mul(g.math('DegCos', A=a), g.input('Radius')), Y=g.mul(g.math('DegSin', A=a), g.input('Radius')),
                     Depth=DEPTH_RING), 'Location')
        place(g, g.get(f'Ring{i}'), at, rot)
        g.engine('PaperSpriteComponent.SetSpriteColor', self=g.get(f'Ring{i}'), NewColor=tint)      # the whole halo flashes on a block
        b = -90. + i * 360. / DOTS
        at = V(g.own('Point', X=g.mul(math.cos(math.radians(b)), g.add(g.input('Radius'), 4.)),
                     Y=g.mul(math.sin(math.radians(b)), g.add(g.input('Radius'), 4.)), Depth=DEPTH_RING), 'Location')
        place(g, g.get(f'Time{i}'), at, rot)
        g.engine('SceneComponent.SetVisibility', self=g.get(f'Time{i}'), bNewVisibility=g.lt(i / DOTS, g.input('Left')),
                 bPropagateToChildren=False)
    g.result()

    g = Graph(bp, 'Absorb')
    hit = g.split('ARCombatDamageResult', g.input('Result'))
    context = g.split('ARDamageHitContext', hit('HitContext'))
    me = g.math('EqualEqual_ObjectObject', A=g.input('Subject'), B=g.get('Mage'))
    skip = g.branch(g.yes(g.yes(g.get('Holding'), me), g.gt(hit('ShieldDamage'), 0)))
    attacker = context('Attacker')
    from_ = g.math('SelectVector', A=actor_position(g, attacker), B=g.math('Add_VectorVector', A=actor_position(g, g.get('Mage')),
                   B=V(g.engine('KismetMathLibrary.MakeVector', X=100, Y=0, Z=0))), bPickA=g.valid(attacker))
    g.own('Block', From=from_)
    g.result()
    g.at(skip)
    g.result()

    g = Graph(bp, 'Block')
    g.set('Stacks', g.math('Min', A=g.math('Add_IntInt', A=g.get('Stacks'), B=1), B=4))
    g.set('FlashUntil', g.add(g.now(), .08))
    mage_at = actor_position(g, g.get('Mage'))
    toward = g.math('Vector_Normal2D', A=g.math('Subtract_VectorVector', A=g.input('From'), B=mage_at))
    edge = g.math('Add_VectorVector', A=mage_at, B=g.math('Multiply_VectorFloat', A=toward, B=HALO_PX * PIXEL))
    right, _ = camera_basis(g, g.get('Mage'))
    effect(g, visual, edge, g.get('Mage'), g.get('ShardClip'), right, Layer=8)
    spawn_ring(g, g.get('Mage'), 4, 16, .2, WHITE_RGB, at=edge, depth=10)      # a ripple where it was blocked
    g.call(rt + '.GaugeAdd', self=g.get('Item'), Moon=True, Amount=15., From=edge, Count=5)
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(A.load_asset(SHAKE)))
    g.result()

    g = Graph(bp, 'Release')
    already = g.branch(g.get('Holding'))
    g.set('Holding', False)
    g.set('ReleasedAt', g.now())
    g.set('BurstPx', g.add(HALO_PX, g.mul(16., g.math('Conv_IntToDouble', InInt=g.get('Stacks')))))
    g.own('GoldBurst')
    g.api('ARResourceBlueprintLibrary.RemoveShield', Target=g.get('Mage'), Handle=g.get('ShieldHandle'))
    g.own('BindDamage', Bind=False)
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(A.load_asset(SHAKE)))
    g.result()
    g.at(already)
    g.result()

    g = Graph(bp, 'GoldBurst')        # four blocks: a gold ring rides the burst
    skip = g.branch(g.math('GreaterEqual_IntInt', A=g.get('Stacks'), B=4))
    spawn_ring(g, g.get('Mage'), 20, g.get('BurstPx'), BURST, GOLD_RGB, follow=g.get('Mage'), depth=-15)
    g.result()
    g.at(skip)
    g.result()

    g = Graph(bp, 'Dismiss')
    holding = g.branch(g.get('Holding'))
    g.api('ARResourceBlueprintLibrary.RemoveShield', Target=g.get('Mage'), Handle=g.get('ShieldHandle'))
    g.own('BindDamage', Bind=False)
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(holding)
    g.engine('Actor.K2_DestroyActor')
    g.result()

    # The wave hits each enemy once, when its edge reaches it.
    g = Graph(bp, 'BurstHits')
    mage = g.get('Mage')
    enemy, done = actor_loop(g, unreal.ARBaseEnemy.static_class())
    gap = g.math('VSizeXY', A=g.math('Subtract_VectorVector', A=actor_position(g, enemy), B=actor_position(g, mage)))
    fresh = g.yes(g.yes(V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=mage, Target=enemy)),
                        g.math('LessEqual_DoubleDouble', A=gap, B=g.mul(g.input('Radius'), PIXEL))),
                  g.no(V(g.engine('KismetArrayLibrary.Array_Contains', TargetArray=g.get('Hits'), ItemToFind=enemy))))
    g.branch(fresh)
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Hits'), NewItem=enemy)
    from build_merlin_spells import set_local
    spot = set_local(g, 'HitAt', 'vector', actor_position(g, enemy))     # the wave may kill it: keep the place
    coefficient = g.add(1., g.mul(.5, g.math('Conv_IntToDouble', InInt=g.get('Stacks'))))
    miss = damage(g, mage, enemy, coefficient, .5, 10)
    right, _ = camera_basis(g, mage)
    effect(g, visual, spot, mage, g.get('SlashClip'), right)
    g.call(rt + '.GaugeAdd', self=g.get('Item'), Moon=True, Amount=6., From=spot, Count=2)
    full = g.branch(g.math('GreaterEqual_IntInt', A=g.get('Stacks'), B=4))
    effect(g, visual, spot, mage, g.get('StarClip'), right, Layer=9)
    g.at(done)
    g.result()
    save_blueprint(bp)
    d = cdo(bp)
    d.set_editor_property('BeadSprites', [sprite('MoonBead', i) for i in range(5)])
    for field, name in (('ShardClip', 'ArrowShards'), ('SlashClip', 'MoonSlash'), ('StarClip', 'StarHit')):
        d.set_editor_property(field, flip(name))
    tick = d.get_editor_property('primary_actor_tick')
    tick.set_editor_property('tick_group', unreal.TickingGroup.TG_POST_UPDATE_WORK)
    d.set_editor_property('primary_actor_tick', tick)
    save(bp)


def actor_phase():
    import build_merlin_staff as basic
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    need(B.find_graph(runtime, 'ExecuteHalo'), 'Run MERLIN_HALO_PHASE=assets first')
    write_halo(A.load_asset(HALO), runtime, basic.visual_blueprint())
    return dict(actor=True)


def halo_admission(g):
    """Shift: cast when no halo is up and 15 MP are there (the skill cooldown is checked by the loadout); the hidden
    release row (same input, lower priority) is admitted only while the halo is held."""
    other = g.branch(g.either(g.nameeq(g.input('SkillId'), RECAST), g.nameeq(g.input('SkillId'), BARRIER)))
    halo_cls = class_of(A.load_asset(HALO)).get_path_name()
    cost = V(g.action('Utilities|Struct|MakeARResourceCost', Mana=library_mana(g, MANA), Stamina=0), 'ARResourceCost')
    afford = V(g.api('ARResourceBlueprintLibrary.CanAffordResources', Target=controlled_owner(g), Cost=cost))
    cast = g.branch(g.nameeq(g.input('SkillId'), RECAST))
    # The release row (priority -1) is checked first. Like the crystal barrier, it is also admitted when no halo is up
    # (cast ready), so the cast row behind it can run; ExecuteHalo ignores a release without a halo.
    absent = g.branch(g.valid(g.get('ActiveHalo')))
    g.result(ReturnValue=member(g, g.get('ActiveHalo'), 'Holding', halo_cls))
    g.at(absent)
    loadout = V(g.api('ARPlayerCharacter.GetLoadoutComponent', self=controlled_owner(g)))
    definition = V(g.api('ARLoadoutItemInstance.GetItemDefinition'))
    ready = V(g.api('ARLoadoutComponent.GetRememberedItemSkillCooldown', self=loadout, Definition=definition, SkillId=BARRIER), 'bReady')
    g.result(ReturnValue=g.yes(ready, afford))
    g.at(cast)
    free = g.branch(g.valid(g.get('ActiveHalo')))
    g.result(ReturnValue=g.yes(g.no(member(g, g.get('ActiveHalo'), 'Holding', halo_cls)), afford))
    g.at(free)
    g.result(ReturnValue=afford)
    g.at(other)


def write_runtime(runtime):
    halo = A.load_asset(HALO)
    g = Graph(runtime, 'ExecuteHalo')
    mage = controlled_owner(g)
    cast = g.branch(g.input('Recast'))
    absent = g.branch(g.valid(g.get('ActiveHalo')))
    call_on(g, halo, 'Release', g.get('ActiveHalo'))
    end_action(g, mage, g.input('Handle'))
    g.result()
    g.at(absent)
    end_action(g, mage, g.input('Handle'))
    g.result()
    g.at(cast)
    paid = g.api('ARResourceBlueprintLibrary.TryConsumeMana', Target=mage, Amount=library_mana(g, MANA, mage), Source=source(g, 'MoonHalo'))
    failed = g.branch(V(paid))
    g.set('ActiveHalo', V(spawn(g, halo, actor_position(g, mage), mage, Mage=mage, Item=self_value(g))))
    end_action(g, mage, g.input('Handle'))
    g.result()
    g.at(failed)
    end_action(g, mage, g.input('Handle'))
    g.result()

    g = Graph(runtime, 'CleanupHalo')
    gone = g.branch(g.valid(g.get('ActiveHalo')))
    call_on(g, halo, 'Dismiss', g.get('ActiveHalo'))
    g.result()
    g.at(gone)
    g.result()


def skill_rows(definition):
    icon = A.load_asset(json.loads((OUT / 'StarMoon.json').read_text(encoding='utf-8'))['art']['Icon_MoonHalo']['texture'])
    rows = list(definition.get_editor_property('skill_definitions'))
    for row in rows:
        sid = str(row.get_editor_property('skill_id'))
        if sid == BARRIER:
            row.set_editor_property('base_cooldown', COOLDOWN)
        if sid in (BARRIER, RECAST):
            row.set_editor_property('skill_display_name', '달무리 결계')
            row.set_editor_property('skill_description', '1.5초 동안 몸 둘레의 달무리가 모든 방향의 공격을 막습니다. 막을 때마다 달 게이지 +15, '
                                    '구슬이 보름달로 차오릅니다. Shift를 다시 누르거나 끝나면 원형 달빛 파동으로 터집니다(막은 1회마다 넓고 강해짐). 15MP.')
            row.set_editor_property('skill_icon', icon)
    return rows


def runtime_phase():
    from build_merlin_spells import install_events, write_admission
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    write_runtime(runtime)
    write_admission(runtime)
    install_events(runtime)
    save_blueprint(runtime)
    for stage in ('OakStaff', 'CrystalCaveStaff', 'MerlinStaff'):
        definition = A.load_asset(f'{ITEMS}/{stage}/DA/DA_{stage}')
        definition.set_editor_property('skill_definitions', skill_rows(definition))
        save(definition)
    return dict(runtime=True)


def main():
    phase = os.getenv('MERLIN_HALO_PHASE', 'runtime')
    if phase == 'assets':
        return dict(success=True, phase=phase, **assets_phase())
    if phase == 'actor':
        return dict(success=True, phase=phase, **actor_phase())
    return dict(success=True, phase=phase, **runtime_phase())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / f"MerlinMoonHalo_{os.getenv('MERLIN_HALO_PHASE', 'runtime')}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
