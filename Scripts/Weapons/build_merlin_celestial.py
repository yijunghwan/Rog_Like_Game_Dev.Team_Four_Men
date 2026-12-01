"""Merlin staff 'stars and moon' - step 2: star / moon gauges and the new left click (2026-11-27).

Design: C:/rog_ai/MerlinStarMoon_v1/PLAN_KO_v2.md (approved), VFX_PLAN_KO_v1.md, PLAN_KO_v3_CHANGES.md, demo Demo_v3.
- Gauges (0..100): star = left-click star bolt hit +3, homing star hit +2; moon = halo block +15, halo wave hit +6,
  crescent hit +5. 3 s without filling -> -5/s. 60+: starlight (left click attack speed +20%, homing stars split) /
  moonlight (damage taken -15%, mana regen x2, crescent returns). Both 100: 8 s celestial alignment (both effects), then 0.
- Under the feet: 5 star pips (left) and 5 moon pips (right, crescent -> full shapes), empty / filled / glowing; dust flies
  from a hit into the pip it fills; pips blink before decay; the alignment sigil under the feet shrinks with the time left.
- Left click: hits 1-2 shoot one star bolt (13.5 m), hit 3 throws a piercing crescent (9 m, returns under moonlight).
  v3 fix (user: the basic attack does not go exactly toward the mouse): every shot aims from its own spawn point (the staff
  tip) to the aim world location; only within 0.75 m of the tip the body aim direction is used.

The player Blueprint, C++ and shared systems are only read. Hit stop is not used (user decision 2026-11-27).
Phases (fresh editors): MERLIN_CELESTIAL_PHASE=assets -> actors -> runtime.
"""

import json
import math
import os
import traceback

import unreal

from blueprint_tools import G, kind
from build_merlin_staff import (
    A, ART, B, OUT, ROOT, TAG, Graph, V, actor_position, add_component, add_variable, camera_basis, cdo, class_of,
    compile_bp, controlled_owner, damage, effect, fresh_blueprint, need, obj, pin, put, save, save_blueprint,
    self_value, spawn,
)
from build_merlin_spells import call_on, cast_to, register_fields, source
from build_merlin_held import HELD, member
GOLD_RGB, SILVER_RGB, WHITE_RGB = (1., .78, .3), (.72, .82, 1.), (1.6, 1.6, 1.6)


def spawn_ring(*args, **kwargs):      # build_merlin_polish imports this module: import it lazily
    from build_merlin_polish import spawn_ring as ring
    return ring(*args, **kwargs)


def spawn_glyph(*args, **kwargs):
    from build_merlin_polish import spawn_glyph as glyph
    return glyph(*args, **kwargs)

CELESTIAL = ROOT + '/Actors/BP_MerlinCelestial'
DUST = ROOT + '/Actors/BP_MerlinDust'
CRESCENT = ROOT + '/Actors/BP_MerlinCrescent'
SHAKE = ROOT + '/Actors/BP_MerlinShakeLight'
STARMOON = json.loads((OUT / 'StarMoon.json').read_text(encoding='utf-8'))['art']
PIXEL = 100 / 32
DECAY_DELAY, DECAY_RATE, HIGH, FULL, ALIGN_SECONDS = 3., 5., 60., 100., 8.
STAR_PIPS = [(round(22 * math.cos(math.radians(100 + 24 * i)), 2), round(15 + 8 * math.sin(math.radians(100 + 24 * i)), 2)) for i in range(5)]
MOON_PIPS = [(round(22 * math.cos(math.radians(80 - 24 * i)), 2), round(15 + 8 * math.sin(math.radians(80 - 24 * i)), 2)) for i in range(5)]
PIP_DEPTH, HALO_DEPTH, SIGIL_DEPTH = -30., -35., -40.     # cm relative to the body sprite (camera looks straight down)
STAFF_TIP = 33                                            # px from the staff sprite pivot (16,37) toward the head
CRESCENT_SPEED = 420 * PIXEL                              # cm/s
CRESCENT_RANGE_PER_STAT = 9.                              # range 100 = 9 m
CRESCENT_RADIUS = 14 * PIXEL
CRESCENT_COEFFICIENT = (1.23, 1.23, 1.25)                 # = the old third hit's total per tier (3 x .41, 3 x .41, 5 x .25)
STAR_BOLT_COEFFICIENT = .95
AIM_FALLBACK = 24 * PIXEL                                 # aim closer than this to the tip: use the body aim direction
STARLIGHT_SPEED = 1.2


def sprite(name, frame=0):
    return A.load_asset(STARMOON[name]['sprites'][frame])


def flip(name):
    return A.load_asset(STARMOON[name]['flipbook'])


def light_shake():
    parent = unreal.load_class(None, '/Script/EngineCameras.LegacyCameraShake')
    bp, created = fresh_blueprint(SHAKE, parent)
    if created:
        data = cdo(bp)
        for key, value in (('oscillation_duration', .14), ('oscillation_blend_in_time', .01), ('oscillation_blend_out_time', .1)):
            data.set_editor_property(key, value)
        offset = data.get_editor_property('loc_oscillation')
        for axis, strength, frequency in (('y', 4., 90.), ('z', 3., 120.)):
            curve = offset.get_editor_property(axis)
            curve.set_editor_property('amplitude', strength)
            curve.set_editor_property('frequency', frequency)
            offset.set_editor_property(axis, curve)
        data.set_editor_property('loc_oscillation', offset)
        A.set_metadata_tag(bp, TAG, '1')
        save(bp)
    return bp


def components(bp):
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    out = {}
    for h in sub.k2_gather_subobject_data_for_blueprint(bp):
        data = lib.get_data(h)
        out[str(lib.get_variable_name(data))] = lib.get_object_for_blueprint(data, bp)
    return out


def ensure_sprite(bp, name, cls=unreal.PaperSpriteComponent, art=None, priority=None):
    have = components(bp)
    comp = have.get(name) or add_component(bp, name, cls)
    comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    if art is not None:
        comp.set_sprite(art) if cls is unreal.PaperSpriteComponent else comp.set_flipbook(art)
    if priority is not None:
        comp.set_editor_property('translucency_sort_priority', priority)
    return comp


def clear_events(bp):
    events = G.get_graph_editor(B.find_event_graph(bp))
    events.remove_nodes([n for n in events.list_all_nodes() if n.get_class().get_name() != 'K2Node_Event'])


def post_update_tick(bp):
    defaults = cdo(bp)
    tick = defaults.get_editor_property('primary_actor_tick')
    tick.set_editor_property('tick_group', unreal.TickingGroup.TG_POST_UPDATE_WORK)
    defaults.set_editor_property('primary_actor_tick', tick)


# ---------------------------------------------------------------- assets (BPs, fields, components)
RUNTIME_CLASS = lambda: class_of(A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W'))
CELESTIAL_FIELDS = lambda: [
    ('Item', obj(RUNTIME_CLASS()), '', True), ('Mage', obj(unreal.ARPlayerCharacter), '', True),
    ('Star', 'real', '0', False), ('Moon', 'real', '0', False), ('StarAt', 'real', '-99', False), ('MoonAt', 'real', '-99', False),
    ('AlignLeft', 'real', '0', False), ('AlignMax', 'real', '8', False), ('AlignHold', 'bool', 'false', False),
    ('StarHighWas', 'bool', 'false', False), ('MoonHighWas', 'bool', 'false', False), ('MoonlightOn', 'bool', 'false', False),
    ('AlignRegenOn', 'bool', 'false', False),
    ('StarFullWas', 'int', '0', False), ('MoonFullWas', 'int', '0', False),
    ('PopStarAt', 'real', '-99', False), ('PopMoonAt', 'real', '-99', False),
    ('DustBudget', 'int', '6', False), ('DustAt', 'real', '0', False),
    ('StarPipSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
    ('MoonPipSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
    ('SigilSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
    ('TipSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
    ('StarPipScreen', kind('array:vector'), '', False), ('MoonPipScreen', kind('array:vector'), '', False),
    ('DustClips', B.get_array_type(obj(unreal.PaperFlipbook)), '', False),
    # step 3: right-click star charges (tier 3/4/4, recharge 1.5/1.2/1.2 s, x3 while aligned, -0.2 s per star bolt hit)
    ('StarCharges', 'int', '0', False), ('MaxCharges', 'int', '4', False), ('RechargeTime', 'real', '1.2', False),
    ('Recharge', 'real', '0', False),
    ('EdgeLight', obj(class_of(A.load_asset(ROOT + '/Actors/BP_MerlinCometLighting'))), '', False),
    ('FxDustStar', 'flipbook', '', False), ('FxDustMoon', 'flipbook', '', False), ('FxWallHit', 'flipbook', '', False),
    ('FxCastFlash', 'flipbook', '', False), ('FxSigil', 'flipbook', '', False), ('FxStarHit', 'flipbook', '', False),
]
CELESTIAL_FUNCTIONS = {
    'AddStar': ({'Amount': 'real', 'From': 'vector'}, {}),
    'AddMoon': ({'Amount': 'real', 'From': 'vector', 'Count': 'int'}, {}),
    'IsStarHigh': ({}, {'High': 'bool'}), 'IsMoonHigh': ({}, {'High': 'bool'}), 'IsAligned': ({}, {'Aligned': 'bool'}),
    'StartAlign': ({'Seconds': 'real'}, {}), 'CheckAlign': ({}, {}), 'EndAlignFx': ({}, {}),
    'PipLocation': ({'Kind': 'int', 'Index': 'int'}, {'Location': 'vector'}),
    'ScreenPoint': ({'X': 'real', 'Y': 'real', 'Depth': 'real'}, {'Location': 'vector'}),
    'SpawnDust': ({'Kind': 'int', 'From': 'vector', 'Count': 'int'}, {}),
    'UpdateCelestial': ({'Delta': 'real'}, {}), 'TickGauges': ({'Delta': 'real'}, {}), 'TickEvents': ({}, {}),
    'DropIf': ({'Kind': 'int', 'Do': 'bool', 'Index': 'int'}, {}), 'StarlightBurstIf': ({'Do': 'bool'}, {}),
    'MoonlightBurstIf': ({'Do': 'bool'}, {}), 'SetMoonlight': ({'On': 'bool'}, {}), 'SetAlignRegen': ({'On': 'bool'}, {}),
    'DrawGauges': ({}, {}), 'DrawStarTip': ({}, {}), 'Shutdown': ({}, {}),
    'SetupCharges': ({'Max': 'int', 'Seconds': 'real'}, {}), 'TryUseCharge': ({}, {'Used': 'bool', 'From': 'vector'}),
    'ReduceRecharge': ({'Seconds': 'real'}, {}), 'TickCharges': ({'Delta': 'real'}, {}), 'PublishCharges': ({}, {}),
    'OrbLocation': ({'Index': 'int', 'Count': 'int'}, {'Location': 'vector'}), 'DrawOrbit': ({}, {}),
    'MoonBreakIf': ({'Do': 'bool'}, {}), 'EdgeDark': ({}, {}),
    'Hurt': ({'Subject': obj(unreal.Actor), 'Result': 'ARCombatDamageResult'}, {}),
    'BodyPoint': ({'Depth': 'real'}, {'Location': 'vector'}),
    'SkyAlign': ({'Seconds': 'real'}, {}), 'FinishAlign': ({}, {}),
    'DebugGauges': ({'NewStar': 'real', 'NewMoon': 'real', 'SecondsAgo': 'real', 'NewAlignLeft': 'real'}, {}),
}
DUST_FIELDS = [
    ('Celestial', obj(unreal.Actor), '', True), ('Kind', 'int', '0', True), ('PipIndex', 'int', '0', True),
    ('From', 'vector', '', True), ('Ctrl', 'vector', '', True), ('Duration', 'real', '.33', True), ('Delay', 'real', '0', True),
    ('Clip', 'flipbook', '', True), ('ViewOwner', obj(unreal.ARPlayerCharacter), '', True), ('Born', 'real', '0', False),
]
CRESCENT_FIELDS = lambda: [
    ('Item', obj(RUNTIME_CLASS()), '', True), ('Volley', obj(unreal.Actor), '', True),
    ('Direction', 'vector', '', True), ('DistanceLeft', 'real', '0', True), ('Coefficient', 'real', '1', True),
    ('StaggerBase', 'real', '1', True), ('CanReturn', 'bool', 'false', True), ('Delay', 'real', '0', True),
    ('Returning', 'bool', 'false', False), ('Pause', 'real', '0', False), ('Hits', B.get_array_type(obj(unreal.Actor)), '', False),
    ('SlashClip', 'flipbook', '', False), ('BreakClip', 'flipbook', '', False), ('CatchClip', 'flipbook', '', False),
    ('BackSprite', obj(unreal.PaperSprite), '', False), ('SparkAt', 'real', '0', False), ('SparkClip', 'flipbook', '', False),
]
CRESCENT_FUNCTIONS = {'UpdateCrescent': ({'Delta': 'real'}, {}), 'Finish': ({'Wall': 'vector'}, {}), 'TurnBack': ({}, {}),
                      'HitTarget': ({'Target': obj(unreal.Actor), 'Point': 'vector'}, {}), 'PlaceGhosts': ({}, {}),
                      'FirstShake': ({}, {}), 'Sparkle': ({}, {})}


def assets_phase():
    light_shake()
    celestial, _ = fresh_blueprint(CELESTIAL, unreal.Actor)
    for i in range(5):
        ensure_sprite(celestial, f'PipS{i}', art=sprite('GaugeStar'), priority=-6)
        ensure_sprite(celestial, f'PipM{i}', art=sprite('GaugeMoon', i), priority=-6)
    ensure_sprite(celestial, 'Halo', art=sprite('MoonHalo'), priority=-7)
    ensure_sprite(celestial, 'Sigil', art=sprite('Sigil', 4), priority=-8)
    ensure_sprite(celestial, 'TipStar', art=sprite('StarBolt'), priority=8)
    for i in range(4):
        ensure_sprite(celestial, f'Orb{i}', art=sprite('StarBolt'), priority=7)
    for i in range(2):      # two bright points circling the moon halo (moonlight)
        ensure_sprite(celestial, f'HaloDot{i}', art=sprite('DustMoon', i), priority=-6)
    register_fields(celestial, CELESTIAL_FIELDS(), CELESTIAL_FUNCTIONS)
    A.set_metadata_tag(celestial, TAG, '1')
    save(celestial)
    dust, _ = fresh_blueprint(DUST, unreal.Actor)
    ensure_sprite(dust, 'Art', unreal.PaperFlipbookComponent, priority=9)
    register_fields(dust, DUST_FIELDS, {})
    A.set_metadata_tag(dust, TAG, '1')
    save(dust)
    crescent, _ = fresh_blueprint(CRESCENT, unreal.Actor)
    ensure_sprite(crescent, 'Art', unreal.PaperFlipbookComponent, art=flip('Crescent'), priority=20)
    for i in (1, 2):
        ensure_sprite(crescent, f'Ghost{i}', art=sprite('CrescentGhost'), priority=19 - i)
    register_fields(crescent, CRESCENT_FIELDS(), CRESCENT_FUNCTIONS)
    A.set_metadata_tag(crescent, TAG, '1')
    save(crescent)
    # Every Merlin effect sprite uses the translucent sprite material (v10 rule; flipbook components default to masked).
    from build_merlin_staff import use_effect_material
    for bp in (celestial, dust, crescent):
        use_effect_material(bp)
        compile_bp(bp)
        save(bp)
    bolt = A.load_asset(ROOT + '/Actors/BP_MerlinBolt')
    for i in (1, 2):
        ensure_sprite(bolt, f'Trail{i}', art=sprite('StarTrail', i - 1), priority=19 - i)
    use_effect_material(bolt)
    compile_bp(bolt)
    save(bolt)
    return dict(celestial=celestial.get_path_name(), dust=dust.get_path_name(), crescent=crescent.get_path_name())


# ---------------------------------------------------------------- celestial graphs
def billboard(g, owner):
    right, up = camera_basis(g, owner)
    return g.math('MakeRotFromXZ', X=right, Z=up), right, up


def body_z(g, mage):
    body = member(g, mage, 'Sprite', '/Script/Paper2D.PaperCharacter')
    return V(g.engine('KismetMathLibrary.BreakVector', InVec=V(g.engine('SceneComponent.K2_GetComponentLocation', self=body))), 'Z')


def place(g, comp, at, rotation):
    g.engine('SceneComponent.K2_SetWorldLocationAndRotation', self=comp, NewLocation=at, NewRotation=rotation, bSweep=False, bTeleport=True)


def write_celestial(bp, dust, visual):
    register_fields(bp, CELESTIAL_FIELDS(), CELESTIAL_FUNCTIONS)
    clear_events(bp)
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('UpdateCelestial', Delta=g.input('DeltaSeconds'))
    # moonlight hit flash: listen to the player's damage while this actor lives
    from build_merlin_moonhalo import bind_damage
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    bind_damage(g, True, 'Hurt')

    for name, field, out in (('IsStarHigh', 'Star', 'High'), ('IsMoonHigh', 'Moon', 'High')):
        g = Graph(bp, name)
        g.result(**{out: g.either(g.ge(g.get(field), HIGH), g.gt(g.get('AlignLeft'), 0))})
    g = Graph(bp, 'IsAligned')
    g.result(Aligned=g.gt(g.get('AlignLeft'), 0))

    # Screen point (art px right / down of the feet centre) at a depth relative to the body sprite.
    g = Graph(bp, 'ScreenPoint')
    right, up = camera_basis(g, g.get('Mage'))
    base = g.engine('KismetMathLibrary.BreakVector', InVec=actor_position(g, g.get('Mage')))
    off = g.engine('KismetMathLibrary.BreakVector', InVec=g.math('Add_VectorVector',
                   A=g.math('Multiply_VectorFloat', A=right, B=g.mul(g.input('X'), PIXEL)),
                   B=g.math('Multiply_VectorFloat', A=up, B=g.mul(g.input('Y'), -PIXEL))))
    g.result(Location=V(g.engine('KismetMathLibrary.MakeVector', X=g.add(V(base, 'X'), V(off, 'X')), Y=g.add(V(base, 'Y'), V(off, 'Y')),
                                 Z=g.add(body_z(g, g.get('Mage')), g.input('Depth')))))

    # the body sprite's centre (the actor location is the capsule centre, not where the body is drawn)
    g = Graph(bp, 'BodyPoint')
    body = member(g, g.get('Mage'), 'Sprite', '/Script/Paper2D.PaperCharacter')
    at = g.engine('KismetMathLibrary.BreakVector', InVec=V(g.engine('SceneComponent.K2_GetComponentLocation', self=body)))
    g.result(Location=V(g.engine('KismetMathLibrary.MakeVector', X=V(at, 'X'), Y=V(at, 'Y'), Z=g.add(V(at, 'Z'), g.input('Depth')))))

    g = Graph(bp, 'PipLocation')
    index = g.math('Clamp', Value=g.input('Index'), Min=0, Max=4)
    moon = g.math('EqualEqual_IntInt', A=g.input('Kind'), B=1)
    screen = g.math('SelectVector', A=g.arrayget(g.get('MoonPipScreen'), index), B=g.arrayget(g.get('StarPipScreen'), index), bPickA=moon)
    xy = g.engine('KismetMathLibrary.BreakVector', InVec=screen)
    point = g.own('ScreenPoint', X=V(xy, 'X'), Y=V(xy, 'Y'), Depth=PIP_DEPTH)
    g.result(Location=V(point, 'Location'))

    # Dust: a few grains fly from the hit into the pip being filled (at most 6 per 0.1 s).
    g = Graph(bp, 'SpawnDust')
    moon = g.math('EqualEqual_IntInt', A=g.input('Kind'), B=1)
    value = g.math('SelectFloat', A=g.get('Moon'), B=g.get('Star'), bPickA=moon)
    pip = g.math('Clamp', Value=g.math('FFloor', A=g.div(value, 20)), Min=0, Max=4)
    clip = g.arrayget(g.get('DustClips'), g.input('Kind'))
    right, up = camera_basis(g, g.get('Mage'))
    fails = []
    for i in range(5):
        fails.append(g.branch(g.yes(g.math('Greater_IntInt', A=g.input('Count'), B=i), g.math('Greater_IntInt', A=g.get('DustBudget'), B=0))))
        g.set('DustBudget', g.math('Subtract_IntInt', A=g.get('DustBudget'), B=1))
        ctrl = g.math('Add_VectorVector', A=g.math('Multiply_VectorFloat', A=right, B=g.math('RandomFloatInRange', Min=-50 * PIXEL, Max=50 * PIXEL)),
                      B=g.math('Multiply_VectorFloat', A=up, B=g.math('RandomFloatInRange', Min=20 * PIXEL, Max=60 * PIXEL)))
        spawn(g, dust, g.input('From'), g.get('Mage'), Celestial=self_value(g), Kind=g.input('Kind'), PipIndex=pip, From=g.input('From'),
              Ctrl=ctrl, Duration=g.math('RandomFloatInRange', Min=.28, Max=.38), Delay=i * .04, Clip=clip, ViewOwner=g.get('Mage'))
    g.result()
    for f in fails:
        g.at(f)
        g.result()

    for name, field, at, pop in (('AddStar', 'Star', 'StarAt', 'PopStarAt'), ('AddMoon', 'Moon', 'MoonAt', 'PopMoonAt')):
        g = Graph(bp, name)
        count = g.input('Count') if name == 'AddMoon' else g.math('SelectInt', A=3, B=2, bPickA=g.ge(g.input('Amount'), 3))
        g.own('SpawnDust', Kind=1 if name == 'AddMoon' else 0, From=g.input('From'), Count=count)
        open_ = g.branch(g.gt(g.get('AlignLeft'), 0))
        g.result()
        g.at(open_)
        g.set(field, g.math('FMin', A=g.add(g.get(field), g.input('Amount')), B=FULL))
        g.set(at, g.now())
        g.set(pop, g.add(g.now(), .33))
        g.own('CheckAlign')
        g.result()

    g = Graph(bp, 'CheckAlign')
    skip = g.branch(g.yes(g.yes(g.ge(g.get('Star'), FULL), g.ge(g.get('Moon'), FULL)), g.no(g.gt(g.get('AlignLeft'), 0))))
    g.own('StartAlign', Seconds=ALIGN_SECONDS)
    g.result()
    g.at(skip)
    g.result()

    g = Graph(bp, 'StartAlign')
    g.set('AlignLeft', g.input('Seconds'))
    g.set('AlignMax', g.input('Seconds'))
    rot, right, up = billboard(g, g.get('Mage'))
    feet = V(g.own('BodyPoint', Depth=0), 'Location')
    effect(g, visual, feet, g.get('Mage'), g.get('FxSigil'), right, Layer=SIGIL_DEPTH)
    effect(g, visual, actor_position(g, g.get('Mage')), g.get('Mage'), g.get('FxStarHit'), right)
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(A.load_asset(SHAKE)))
    # gold-silver flash over the room and two rings
    lighting = A.load_asset(ROOT + '/Actors/BP_MerlinCometLighting')
    flash = V(spawn(g, lighting, actor_position(g, g.get('Mage')), g.get('Mage')))
    g.call(class_of(lighting).get_path_name() + '.SetLight', self=flash, Tint=g.math('MakeColor', R=1, G=.93, B=.75, A=1), Radius=-1, Strength=.45)
    g.engine('Actor.SetLifeSpan', self=flash, InLifespan=.08)
    spawn_ring(g, g.get('Mage'), 10, 52, .35, GOLD_RGB, follow=g.get('Mage'))
    spawn_ring(g, g.get('Mage'), 6, 44, .35, (1.4, 1.5, 1.7), follow=g.get('Mage'))
    g.result()

    g = Graph(bp, 'EndAlignFx')
    for i in range(8):
        a = i * math.pi / 4
        at = V(g.own('ScreenPoint', X=round(44 * math.cos(a), 2), Y=round(10 + 44 * math.sin(a), 2), Depth=6), 'Location')
        right, _ = camera_basis(g, g.get('Mage'))
        effect(g, visual, at, g.get('Mage'), g.get('FxDustMoon' if i % 2 else 'FxDustStar'), right)
    g.result()

    g = Graph(bp, 'UpdateCelestial')
    g.branch(g.yes(g.valid(g.get('Mage')), g.valid(g.get('Item'))))
    g.engine('Actor.K2_SetActorLocation', NewLocation=actor_position(g, g.get('Mage')), bSweep=False, bTeleport=True)
    g.own('TickGauges', Delta=g.input('Delta'))
    g.own('TickEvents')
    g.own('DrawGauges')
    g.own('DrawStarTip')
    g.own('TickCharges', Delta=g.input('Delta'))
    g.own('DrawOrbit')
    g.own('EdgeDark')
    g.result()

    g = Graph(bp, 'TickGauges')
    now = g.now()
    refill = g.gt(g.sub(now, g.get('DustAt')), .1)
    g.set('DustBudget', g.math('SelectInt', A=6, B=g.get('DustBudget'), bPickA=refill))
    g.set('DustAt', g.math('SelectFloat', A=now, B=g.get('DustAt'), bPickA=refill))
    decay = g.branch(g.gt(g.get('AlignLeft'), 0))
    # Aligned: count down (the ultimate holds it), then both gauges reset with a burst of dust.
    g.set('AlignLeft', g.math('SelectFloat', A=g.get('AlignLeft'), B=g.sub(g.get('AlignLeft'), g.input('Delta')), bPickA=g.get('AlignHold')))
    alive = g.branch(g.math('LessEqual_DoubleDouble', A=g.get('AlignLeft'), B=0))
    g.set('Star', 0)
    g.set('Moon', 0)
    g.own('EndAlignFx')
    g.result()
    g.at(alive)
    g.result()
    g.at(decay)
    for field, at in (('Star', 'StarAt'), ('Moon', 'MoonAt')):
        late = g.gt(g.sub(now, g.get(at)), DECAY_DELAY)
        g.set(field, g.math('SelectFloat', A=g.math('FMax', A=0, B=g.sub(g.get(field), g.mul(g.input('Delta'), DECAY_RATE))), B=g.get(field), bPickA=late))
    g.result()

    g = Graph(bp, 'TickEvents')
    quiet = g.gt(g.get('AlignLeft'), 0)
    for kind_, field, was in ((0, 'Star', 'StarFullWas'), (1, 'Moon', 'MoonFullWas')):
        full = g.math('FFloor', A=g.add(g.div(g.get(field), 20), .000001))
        g.own('DropIf', Kind=kind_, Do=g.math('Less_IntInt', A=full, B=g.get(was)), Index=full)
        g.set(was, g.math('FFloor', A=g.add(g.div(g.get(field), 20), .000001)))
    star = g.ge(g.get('Star'), HIGH)
    g.own('StarlightBurstIf', Do=g.yes(g.yes(star, g.no(g.get('StarHighWas'))), g.no(quiet)))
    g.set('StarHighWas', g.ge(g.get('Star'), HIGH))
    moon = g.ge(g.get('Moon'), HIGH)
    g.own('MoonlightBurstIf', Do=g.yes(g.yes(moon, g.no(g.get('MoonHighWas'))), g.no(g.gt(g.get('AlignLeft'), 0))))
    g.own('MoonBreakIf', Do=g.yes(g.yes(g.no(g.ge(g.get('Moon'), HIGH)), g.get('MoonHighWas')), g.no(g.gt(g.get('AlignLeft'), 0))))
    g.set('MoonHighWas', g.ge(g.get('Moon'), HIGH))
    high = V(g.own('IsMoonHigh'), 'High')
    g.own('SetMoonlight', On=high)
    g.own('SetAlignRegen', On=V(g.own('IsAligned'), 'Aligned'))
    g.result()

    g = Graph(bp, 'DropIf')
    skip = g.branch(g.input('Do'))
    at = V(g.own('PipLocation', Kind=g.input('Kind'), Index=g.input('Index')), 'Location')
    right, _ = camera_basis(g, g.get('Mage'))
    clip = g.arrayget(g.get('DustClips'), g.input('Kind'))
    effect(g, visual, at, g.get('Mage'), clip, right, Layer=0)
    g.result()
    g.at(skip)
    g.result()

    g = Graph(bp, 'StarlightBurstIf')
    skip = g.branch(g.input('Do'))
    for i in range(6):
        a = i * math.pi / 3
        at = V(g.own('ScreenPoint', X=round(26 * math.cos(a), 2), Y=round(-4 + 18 * math.sin(a), 2), Depth=6), 'Location')
        right, _ = camera_basis(g, g.get('Mage'))
        effect(g, visual, at, g.get('Mage'), g.get('FxWallHit'), right)
    spawn_glyph(g, g.get('Mage'), g.get('Mage'), sprite('StarBolt'), lift=50., rise=6., duration=1.)
    g.result()
    g.at(skip)
    g.result()

    g = Graph(bp, 'MoonlightBurstIf')
    skip = g.branch(g.input('Do'))
    for i in range(6):
        a = i * math.pi / 3 + .5
        at = V(g.own('ScreenPoint', X=round(30 * math.cos(a), 2), Y=round(4 + 22 * math.sin(a), 2), Depth=6), 'Location')
        right, _ = camera_basis(g, g.get('Mage'))
        effect(g, visual, at, g.get('Mage'), g.get('FxDustMoon'), right)
    spawn_ring(g, g.get('Mage'), 8, 40, .35, (1.4, 1.5, 1.7), follow=g.get('Mage'), depth=-20)
    spawn_ring(g, g.get('Mage'), 6, 34, .35, SILVER_RGB, follow=g.get('Mage'), depth=-20)
    spawn_glyph(g, g.get('Mage'), g.get('Mage'), sprite('Crescent'), lift=56., rise=6., duration=1.)
    g.result()
    g.at(skip)
    g.result()

    # Moonlight: damage taken -15% and mana regen x2 while the moon is high (or aligned).
    g = Graph(bp, 'SetMoonlight')
    same = g.branch(g.math('NotEqual_BoolBool', A=g.input('On'), B=g.get('MoonlightOn')))
    g.set('MoonlightOn', g.input('On'))
    off = g.branch(g.input('On'))
    for stat, op, value in (('OverallDamageReduction', 'IndependentDamageReduction', 15), ('ManaRecoveryPerSecond', 'AdditivePercent', 100)):
        spec = V(g.action('Utilities|Struct|MakeARStatModifierSpec', StatType=stat, Operation=op, Value=value, Duration=-1,
                          Source=source(g, 'Moonlight'), HUDDisplay='Hidden'), 'ARStatModifierSpec')
        g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=g.get('Mage'), Spec=spec)
    g.result()
    g.at(off)
    g.api('ARStatsBlueprintLibrary.RemoveStatModifiersBySource', Target=g.get('Mage'), Category='Weapon', SourceId='MerlinStaff.Moonlight')
    g.result()
    g.at(same)
    g.result()

    # Celestial alignment: mana regen +100% of its own (adds to moonlight's +100%: x3 while aligned).
    g = Graph(bp, 'SetAlignRegen')
    same = g.branch(g.math('NotEqual_BoolBool', A=g.input('On'), B=g.get('AlignRegenOn')))
    g.set('AlignRegenOn', g.input('On'))
    off = g.branch(g.input('On'))
    spec = V(g.action('Utilities|Struct|MakeARStatModifierSpec', StatType='ManaRecoveryPerSecond', Operation='AdditivePercent', Value=100,
                      Duration=-1, Source=source(g, 'Alignment'), HUDDisplay='Hidden'), 'ARStatModifierSpec')
    g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=g.get('Mage'), Spec=spec)
    g.result()
    g.at(off)
    g.api('ARStatsBlueprintLibrary.RemoveStatModifiersBySource', Target=g.get('Mage'), Category='Weapon', SourceId='MerlinStaff.Alignment')
    g.result()
    g.at(same)
    g.result()

    # ---- right-click star charges: one orbiting star per stored charge
    g = Graph(bp, 'OrbLocation')
    count = g.math('Conv_IntToDouble', InInt=g.math('Max', A=g.input('Count'), B=1))
    a = g.add(g.mul(g.now(), 149.), g.div(g.mul(g.math('Conv_IntToDouble', InInt=g.input('Index')), 360.), count))
    sin = g.math('DegSin', A=a)
    point = g.own('ScreenPoint', X=g.mul(g.math('DegCos', A=a), 13.), Y=g.add(-30., g.mul(sin, 4.)),
                  Depth=g.math('SelectFloat', A=-3., B=8., bPickA=g.lt(sin, 0)))
    g.result(Location=V(point, 'Location'))

    g = Graph(bp, 'DrawOrbit')
    rot, _, _ = billboard(g, g.get('Mage'))
    for i in range(4):
        comp = g.get(f'Orb{i}')
        g.engine('SceneComponent.SetVisibility', self=comp, bNewVisibility=g.math('Greater_IntInt', A=g.get('StarCharges'), B=i),
                 bPropagateToChildren=False)
        place(g, comp, V(g.own('OrbLocation', Index=i, Count=g.get('StarCharges')), 'Location'), rot)
        frame = g.math('Percent_IntInt', A=g.math('Add_IntInt', A=g.math('FFloor', A=g.mul(g.now(), 9)), B=i), B=3)
        g.engine('PaperSpriteComponent.SetSprite', self=comp, NewSprite=g.arrayget(g.get('TipSprites'), frame))
    g.result()

    g = Graph(bp, 'SetupCharges')
    g.set('MaxCharges', g.input('Max'))
    g.set('RechargeTime', g.input('Seconds'))
    g.set('StarCharges', g.input('Max'))
    g.set('Recharge', 0)
    g.own('PublishCharges')
    g.result()

    g = Graph(bp, 'TryUseCharge')
    empty = g.branch(g.math('Greater_IntInt', A=g.get('StarCharges'), B=0))
    at = V(g.own('OrbLocation', Index=g.math('Subtract_IntInt', A=g.get('StarCharges'), B=1), Count=g.get('StarCharges')), 'Location')
    g.set('StarCharges', g.math('Subtract_IntInt', A=g.get('StarCharges'), B=1))
    g.own('PublishCharges')
    g.result(Used=True, From=at)
    g.at(empty)
    g.result(Used=False, From=actor_position(g))

    g = Graph(bp, 'ReduceRecharge')
    g.set('Recharge', g.add(g.get('Recharge'), g.input('Seconds')))
    g.result()

    g = Graph(bp, 'TickCharges')
    full = g.branch(g.math('Less_IntInt', A=g.get('StarCharges'), B=g.get('MaxCharges')))
    speed = g.math('SelectFloat', A=3., B=1., bPickA=g.gt(g.get('AlignLeft'), 0))
    g.set('Recharge', g.add(g.get('Recharge'), g.mul(g.input('Delta'), speed)))
    wait = g.branch(g.ge(g.get('Recharge'), g.get('RechargeTime')))
    g.set('Recharge', g.sub(g.get('Recharge'), g.get('RechargeTime')))
    g.set('StarCharges', g.math('Add_IntInt', A=g.get('StarCharges'), B=1))
    right, _ = camera_basis(g, g.get('Mage'))
    effect(g, visual, V(g.own('OrbLocation', Index=g.math('Subtract_IntInt', A=g.get('StarCharges'), B=1), Count=g.get('StarCharges')), 'Location'),
           g.get('Mage'), g.get('FxCastFlash'), right, Layer=0)
    g.own('PublishCharges')
    g.result()
    g.at(wait)
    g.result()
    g.at(full)
    g.set('Recharge', 0)
    g.result()

    g = Graph(bp, 'PublishCharges')
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    if B.find_graph(runtime, 'PublishStarHUD'):
        g.call(class_of(runtime).get_path_name() + '.PublishStarHUD', self=g.get('Item'), Charges=g.get('StarCharges'))
    g.result()

    g = Graph(bp, 'MoonBreakIf')      # the moon halo breaks when moonlight ends
    skip = g.branch(g.input('Do'))
    spawn_ring(g, g.get('Mage'), 28, 36, .3, SILVER_RGB, follow=g.get('Mage'), dashed=True, depth=-20)
    g.result()
    g.at(skip)
    g.result()

    g = Graph(bp, 'Hurt')             # moonlight flashes white when it softens a hit
    hit = g.split('ARCombatDamageResult', g.input('Result'))
    me = g.math('EqualEqual_ObjectObject', A=g.input('Subject'), B=g.get('Mage'))
    high = V(g.own('IsMoonHigh'), 'High')
    skip = g.branch(g.yes(g.yes(me, g.gt(hit('HealthDamage'), 0)), high))
    spawn_ring(g, g.get('Mage'), 27, 29, .15, WHITE_RGB, follow=g.get('Mage'), depth=-15)
    g.result()
    g.at(skip)
    g.result()

    g = Graph(bp, 'EdgeDark')         # celestial alignment darkens the room edges (the ultimate has its own night)
    lighting = A.load_asset(ROOT + '/Actors/BP_MerlinCometLighting')
    light_cls = class_of(lighting).get_path_name()
    sky = member(g, g.get('Item'), 'ActiveSky', class_of(A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')).get_path_name())
    want = g.yes(g.gt(g.get('AlignLeft'), 0), g.no(g.valid(sky)))
    off = g.branch(want)
    absent = g.branch(g.valid(g.get('EdgeLight')))
    g.call(light_cls + '.SetLight', self=g.get('EdgeLight'), Tint=g.math('MakeColor', R=.03, G=.02, B=.08, A=1), Radius=380, Strength=.35)
    g.engine('Actor.K2_SetActorLocation', self=g.get('EdgeLight'), NewLocation=actor_position(g, g.get('Mage')), bSweep=False, bTeleport=True)
    g.result()
    g.at(absent)
    g.set('EdgeLight', V(spawn(g, lighting, actor_position(g, g.get('Mage')), g.get('Mage'))))
    g.result()
    g.at(off)
    none = g.branch(g.valid(g.get('EdgeLight')))
    g.engine('Actor.K2_DestroyActor', self=g.get('EdgeLight'))
    g.result()
    g.at(none)
    g.result()

    g = Graph(bp, 'SkyAlign')
    g.set('Star', FULL)
    g.set('Moon', FULL)
    g.own('StartAlign', Seconds=g.input('Seconds'))
    g.result()

    g = Graph(bp, 'FinishAlign')
    g.set('AlignLeft', 0)
    g.set('Star', 0)
    g.set('Moon', 0)
    g.own('EndAlignFx')
    g.result()

    # Test hook (PIE checks): set both gauges, how long ago they were last filled and the alignment time left.
    g = Graph(bp, 'DebugGauges')
    g.set('Star', g.input('NewStar'))
    g.set('Moon', g.input('NewMoon'))
    g.set('StarAt', g.sub(g.now(), g.input('SecondsAgo')))
    g.set('MoonAt', g.sub(g.now(), g.input('SecondsAgo')))
    g.set('AlignLeft', g.input('NewAlignLeft'))
    g.result()

    g = Graph(bp, 'Shutdown')
    from build_merlin_moonhalo import bind_damage as unbind
    unbind(g, False, 'Hurt')
    lit = g.branch(g.valid(g.get('EdgeLight')))
    g.engine('Actor.K2_DestroyActor', self=g.get('EdgeLight'))
    joined = g.cursor
    g.at(lit)
    rest = g.set('MoonlightOn', g.get('MoonlightOn'))
    need(joined.handle().try_create_connection(pin(rest, 'execute')), 'Join after the edge light')
    g.api('ARStatsBlueprintLibrary.RemoveStatModifiersBySource', Target=g.get('Mage'), Category='Weapon', SourceId='MerlinStaff.Moonlight')
    g.set('MoonlightOn', False)
    g.api('ARStatsBlueprintLibrary.RemoveStatModifiersBySource', Target=g.get('Mage'), Category='Weapon', SourceId='MerlinStaff.Alignment')
    g.set('AlignRegenOn', False)
    g.engine('Actor.K2_DestroyActor')
    g.result()

    g = Graph(bp, 'DrawGauges')
    now = g.now()
    rot, right, up = billboard(g, g.get('Mage'))
    aligned = g.gt(g.get('AlignLeft'), 0)
    blink = g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(now, 10)), B=2), B=1)
    star_high = V(g.own('IsStarHigh'), 'High')
    moon_high = V(g.own('IsMoonHigh'), 'High')
    for kind_, field, at, pop, high, prefix in ((0, 'Star', 'StarAt', 'PopStarAt', star_high, 'PipS'), (1, 'Moon', 'MoonAt', 'PopMoonAt', moon_high, 'PipM')):
        warn = g.yes(g.yes(g.no(aligned), g.gt(g.get(field), 0)), g.yes(g.gt(g.sub(now, g.get(at)), DECAY_DELAY - .5), blink))
        full = g.math('FFloor', A=g.add(g.div(g.get(field), 20), .000001))
        popping = g.lt(g.math('Abs', A=g.sub(now, g.get(pop))), .1)
        for i in range(5):
            on = g.yes(g.math('Greater_IntInt', A=full, B=i), g.no(warn))
            glow = g.either(high, g.yes(popping, g.math('EqualEqual_IntInt', A=full, B=i + 1)))
            state = g.math('SelectInt', A=g.math('SelectInt', A=2, B=1, bPickA=glow), B=0, bPickA=on)
            index = state if kind_ == 0 else g.math('Add_IntInt', A=g.math('Multiply_IntInt', A=state, B=5), B=i)
            sprites = g.get('StarPipSprites' if kind_ == 0 else 'MoonPipSprites')
            comp = g.get(f'{prefix}{i}')
            g.engine('PaperSpriteComponent.SetSprite', self=comp, NewSprite=g.arrayget(sprites, index))
            place(g, comp, V(g.own('PipLocation', Kind=kind_, Index=i), 'Location'), rot)
    g.engine('SceneComponent.SetVisibility', self=g.get('Halo'), bNewVisibility=moon_high, bPropagateToChildren=False)
    place(g, g.get('Halo'), V(g.own('ScreenPoint', X=0, Y=2, Depth=HALO_DEPTH), 'Location'), rot)
    for i in range(2):
        a = g.add(g.mul(now, 92.), i * 180.)
        dot = g.get(f'HaloDot{i}')
        g.engine('SceneComponent.SetVisibility', self=dot, bNewVisibility=moon_high, bPropagateToChildren=False)
        place(g, dot, V(g.own('ScreenPoint', X=g.mul(g.math('DegCos', A=a), 28.), Y=g.add(2., g.mul(g.math('DegSin', A=a), 28.)), Depth=HALO_DEPTH + 1), 'Location'), rot)
    left = g.div(g.get('AlignLeft'), g.math('FMax', A=g.get('AlignMax'), B=.01))
    frame = g.math('Clamp', Value=g.math('Subtract_IntInt', A=g.math('FCeil', A=g.mul(left, 5)), B=1), Min=0, Max=4)
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Sigil'), NewSprite=g.arrayget(g.get('SigilSprites'), frame))
    shown = g.yes(aligned, g.no(g.yes(g.lt(g.get('AlignLeft'), 2), g.math('EqualEqual_IntInt',
                  A=g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(now, 8)), B=2), B=1))))
    g.engine('SceneComponent.SetVisibility', self=g.get('Sigil'), bNewVisibility=shown, bPropagateToChildren=False)
    place(g, g.get('Sigil'), V(g.own('BodyPoint', Depth=SIGIL_DEPTH), 'Location'), rot)   # centred on the body sprite
    g.result()

    # Starlight: a small gold star twinkles on the held staff's head (the held staff hides during cast poses).
    g = Graph(bp, 'DrawStarTip')
    runtime_class = class_of(A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')).get_path_name()
    hide = lambda: g.engine('SceneComponent.SetVisibility', self=g.get('TipStar'), bNewVisibility=False, bPropagateToChildren=False)
    held = member(g, g.get('Item'), 'HeldStaff', runtime_class)
    held_cls = class_of(A.load_asset(HELD))
    node = g.ed.create_node_from_name('Utilities|Casting|CastToActor', unreal.Vector2D(), [])
    need(node and g.ed.retarget_node_class(node, unreal.Actor.static_class(), held_cls), 'Cast to held staff')
    put(node, 'Object', held)
    need(g.cursor.handle().try_create_connection(pin(node, 'execute')), 'Run held staff cast')
    staff_holder = V(node, str(next(p for p in node.list_all_pins() if str(p.get_pin_name()).startswith('As')).get_pin_name()))
    g.at(V(node, 'CastFailed'))
    hide()
    g.result()
    g.at(V(node, 'then'))
    staff = member(g, staff_holder, 'Staff', held_cls.get_path_name())
    show = g.yes(V(g.own('IsStarHigh'), 'High'), V(g.engine('SceneComponent.IsVisible', self=staff)))
    g.engine('SceneComponent.SetVisibility', self=g.get('TipStar'), bNewVisibility=show, bPropagateToChildren=False)
    turn = V(g.engine('SceneComponent.K2_GetComponentRotation', self=staff))
    tip = g.math('Add_VectorVector', A=V(g.engine('SceneComponent.K2_GetComponentLocation', self=staff)),
                 B=g.math('Add_VectorVector', A=g.math('Multiply_VectorFloat', A=g.math('GetUpVector', InRot=turn), B=STAFF_TIP * PIXEL),
                          B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=1))))
    rot, _, _ = billboard(g, g.get('Mage'))
    place(g, g.get('TipStar'), tip, rot)
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('TipStar'),
             NewSprite=g.arrayget(g.get('TipSprites'), g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(g.now(), 10)), B=3)))
    g.result()
    save_blueprint(bp)
    d = cdo(bp)
    d.set_editor_property('StarPipSprites', [sprite('GaugeStar', i) for i in range(3)])
    d.set_editor_property('MoonPipSprites', [sprite('GaugeMoon', i) for i in range(15)])
    d.set_editor_property('SigilSprites', [sprite('Sigil', i) for i in range(5)])
    d.set_editor_property('TipSprites', [sprite('StarBolt', i) for i in range(3)])
    d.set_editor_property('DustClips', [flip('DustStar'), flip('DustMoon')])
    d.set_editor_property('StarPipScreen', [unreal.Vector(x, y, 0) for x, y in STAR_PIPS])
    d.set_editor_property('MoonPipScreen', [unreal.Vector(x, y, 0) for x, y in MOON_PIPS])
    for field, name in (('FxDustStar', 'DustStar'), ('FxDustMoon', 'DustMoon'), ('FxWallHit', 'WallHit'), ('FxCastFlash', 'CastFlash'),
                        ('FxSigil', 'Sigil'), ('FxStarHit', 'StarHit')):
        d.set_editor_property(field, flip(name))
    post_update_tick(bp)
    save(bp)


def write_dust(bp, celestial):
    clear_events(bp)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    rot, _, _ = billboard(g, g.get('ViewOwner'))
    g.engine('SceneComponent.K2_SetWorldRotation', self=g.get('Art'), NewRotation=rot)
    g.engine('PaperFlipbookComponent.SetFlipbook', self=g.get('Art'), NewFlipbook=g.get('Clip'))
    g.engine('PaperFlipbookComponent.SetLooping', self=g.get('Art'), bNewLooping=True)
    g.engine('PaperFlipbookComponent.PlayFromStart', self=g.get('Art'))
    g.engine('SceneComponent.SetVisibility', self=g.get('Art'), bNewVisibility=False, bPropagateToChildren=False)
    g.set('Born', g.now())
    g = Graph(bp, 'ReceiveTick', event=True)
    age = g.sub(g.sub(g.now(), g.get('Born')), g.get('Delay'))
    gone = g.branch(g.yes(g.valid(g.get('Celestial')), g.lt(age, g.get('Duration'))))
    g.engine('SceneComponent.SetVisibility', self=g.get('Art'), bNewVisibility=g.ge(age, 0), bPropagateToChildren=False)
    k = g.math('FClamp', Value=g.div(age, g.get('Duration')), Min=0, Max=1)
    holder, _ = cast_to(g, g.get('Celestial'), class_of(celestial))
    target = V(call_on(g, celestial, 'PipLocation', holder, Kind=g.get('Kind'), Index=g.get('PipIndex')), 'Location')
    a = g.sub(1, k)
    p0 = g.math('Multiply_VectorFloat', A=g.get('From'), B=g.mul(a, a))
    p1 = g.math('Multiply_VectorFloat', A=g.math('Add_VectorVector', A=g.get('From'), B=g.get('Ctrl')), B=g.mul(2, g.mul(a, k)))
    p2 = g.math('Multiply_VectorFloat', A=target, B=g.mul(k, k))
    g.engine('Actor.K2_SetActorLocation', NewLocation=g.math('Add_VectorVector', A=g.math('Add_VectorVector', A=p0, B=p1), B=p2),
             bSweep=False, bTeleport=True)
    g.at(gone)
    g.engine('Actor.K2_DestroyActor')
    save_blueprint(bp)


def write_crescent(bp, runtime, visual):
    """Third left-click hit: a crescent that pierces for 9 m (range 100), and comes back once under moonlight."""
    from create_relic_projectile_batch import enemy_trace, wall_trace
    clear_events(bp)
    runtime_cls = class_of(runtime)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.engine('Actor.SetActorHiddenInGame', bNewHidden=True)
    g.engine('PaperFlipbookComponent.SetLooping', self=g.get('Art'), bNewLooping=True)
    g.engine('PaperFlipbookComponent.PlayFromStart', self=g.get('Art'))
    g.own('PlaceGhosts')
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('UpdateCrescent', Delta=g.input('DeltaSeconds'))

    g = Graph(bp, 'PlaceGhosts')
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    rot, _, _ = billboard(g, owner)
    for part, back in (('Art', 0), ('Ghost1', 22), ('Ghost2', 44)):
        at = g.math('Subtract_VectorVector', A=actor_position(g), B=g.math('Multiply_VectorFloat', A=g.get('Direction'), B=back))
        place(g, g.get(part), at, rot)
    g.result()

    g = Graph(bp, 'UpdateCrescent')
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    alive = g.branch(g.yes(V(g.api('ARLoadoutItemInstance.IsRegistered', self=g.get('Item'))), g.valid(owner)))
    waiting = g.branch(g.gt(g.get('Delay'), 0))
    g.set('Delay', g.sub(g.get('Delay'), g.input('Delta')))
    g.engine('Actor.SetActorHiddenInGame', bNewHidden=g.gt(g.get('Delay'), 0))
    g.result()
    g.at(waiting)
    paused = g.branch(g.gt(g.get('Pause'), 0))
    g.set('Pause', g.sub(g.get('Pause'), g.input('Delta')))
    g.result()
    g.at(paused)
    g.own('Sparkle')
    # Returning: fly back to the caster; caught within 0.4 m.
    home = g.math('Subtract_VectorVector', A=actor_position(g, owner), B=actor_position(g))
    back_dir = g.math('Vector_Normal2D', A=home)
    g.set('Direction', g.math('SelectVector', A=back_dir, B=g.get('Direction'), bPickA=g.get('Returning')))
    caught = g.branch(g.yes(g.get('Returning'), g.lt(g.math('VSizeXY', A=home), 40)))
    effect(g, visual, actor_position(g, owner), owner, g.get('CatchClip'), g.get('Direction'))
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(caught)
    # wall_trace wires its previous node's 'then' pin, so anchor it on a plain node (not the branch's false pin).
    anchor = g.set('Pause', 0)
    origin = actor_position(g)
    step = g.math('FMin', A=g.math('SelectFloat', A=99999, B=g.get('DistanceLeft'), bPickA=g.get('Returning')), B=g.mul(g.input('Delta'), CRESCENT_SPEED))
    end = g.math('Add_VectorVector', A=origin, B=g.math('Multiply_VectorFloat', A=g.get('Direction'), B=step))
    wall, clipped = wall_trace(g.ed, anchor, (origin.node, origin.name), (end.node, end.name), radius=8)
    loop, hit = enemy_trace(g.ed, wall, (origin.node, origin.name), (clipped, 'ReturnValue'), radius=CRESCENT_RADIUS)
    g.at(V(loop, 'LoopBody'))
    target = V(hit, 'HitActor')
    fresh = g.yes(V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=owner, Target=target)),
                  g.no(V(g.engine('KismetArrayLibrary.Array_Contains', TargetArray=g.get('Hits'), ItemToFind=target))))
    g.branch(fresh)
    g.own('HitTarget', Target=target, Point=V(hit, 'ImpactPoint'))
    g.at(V(loop, 'Completed'))
    g.engine('Actor.K2_SetActorLocation', NewLocation=V(clipped), bSweep=False, bTeleport=True)
    g.own('PlaceGhosts')
    g.set('DistanceLeft', g.math('SelectFloat', A=g.get('DistanceLeft'), B=g.sub(g.get('DistanceLeft'), step), bPickA=g.get('Returning')))
    over = g.either(V(wall), g.yes(g.no(g.get('Returning')), g.math('LessEqual_DoubleDouble', A=g.get('DistanceLeft'), B=0)))
    flying = g.branch(over)
    turn = g.branch(g.yes(g.get('CanReturn'), g.no(g.get('Returning'))))
    g.own('TurnBack')
    g.result()
    g.at(turn)
    g.own('Finish', Wall=V(clipped))
    g.result()
    g.at(flying)
    g.result()
    g.at(alive)
    g.engine('Actor.K2_DestroyActor')
    g.result()

    g = Graph(bp, 'TurnBack')
    g.set('Returning', True)
    g.set('Pause', .1)
    g.engine('KismetArrayLibrary.Array_Clear', TargetArray=g.get('Hits'))
    g.engine('PaperFlipbookComponent.Stop', self=g.get('Art'))
    g.engine('PaperFlipbookComponent.SetSpriteColor', self=g.get('Art'), NewColor=g.math('MakeColor', R=1.15, G=1.2, B=1.3, A=1))
    g.result()

    g = Graph(bp, 'Finish')
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    effect(g, visual, g.input('Wall'), owner, g.get('BreakClip'), g.get('Direction'))
    g.engine('Actor.K2_DestroyActor')
    g.result()

    g = Graph(bp, 'HitTarget')
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Hits'), NewItem=g.input('Target'))
    g.own('FirstShake')
    miss = damage(g, owner, g.input('Target'), g.get('Coefficient'), g.mul(g.get('Coefficient'), .5), g.get('StaggerBase'))
    effect(g, visual, g.input('Point'), owner, g.get('SlashClip'), g.get('Direction'))
    g.call(runtime_cls.get_path_name() + '.CrescentHit', self=g.get('Item'), Point=g.input('Point'))
    volley_cls = class_of(A.load_asset(ROOT + '/Actors/BP_MerlinVolley'))
    volley, _ = cast_to(g, g.get('Volley'), volley_cls)
    g.call(volley_cls.get_path_name() + '.RewardFirstHit', self=volley)
    g.call(volley_cls.get_path_name() + '.RecordProphecyHit', self=volley, Target=g.input('Target'))
    g.result()
    g.at(miss)
    g.result()
    g = Graph(bp, 'FirstShake')
    later = g.branch(g.math('EqualEqual_IntInt', A=V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=g.get('Hits'))), B=1))
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(A.load_asset(SHAKE)))
    g.result()
    g.at(later)
    g.result()

    g = Graph(bp, 'Sparkle')
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    star = V(g.call(runtime_cls.get_path_name() + '.StarHigh', self=g.get('Item')), 'High')
    moon = V(g.call(runtime_cls.get_path_name() + '.MoonHigh', self=g.get('Item')), 'High')
    quiet = g.branch(g.yes(g.yes(star, moon), g.gt(g.sub(g.now(), g.get('SparkAt')), .05)))
    g.set('SparkAt', g.now())
    jitter = V(g.engine('KismetMathLibrary.MakeVector', X=g.math('RandomFloatInRange', Min=-18, Max=18), Y=g.math('RandomFloatInRange', Min=-18, Max=18), Z=0))
    right, _ = camera_basis(g, owner)
    effect(g, visual, g.math('Add_VectorVector', A=actor_position(g), B=jitter), owner, g.get('SparkClip'), right, Layer=8)
    g.result()
    g.at(quiet)
    g.result()
    save_blueprint(bp)
    d = cdo(bp)
    d.set_editor_property('SparkClip', flip('DustStar'))
    for field, name in (('SlashClip', 'MoonSlash'), ('BreakClip', 'CrescentBreak'), ('CatchClip', 'CastFlash')):
        d.set_editor_property(field, flip(name))
    save(bp)


def actors_phase():
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    need(B.find_graph(runtime, 'CrescentHit'), 'Run MERLIN_CELESTIAL_PHASE=declare first')
    import build_merlin_staff as basic
    visual = basic.visual_blueprint()
    celestial, dust, crescent = (A.load_asset(p) for p in (CELESTIAL, DUST, CRESCENT))
    write_celestial(celestial, dust, visual)
    write_dust(dust, celestial)
    write_crescent(crescent, runtime, visual)
    return dict(celestial=True, dust=True, crescent=True)


# ---------------------------------------------------------------- runtime
RUNTIME_FIELDS = [('Celestial', obj(unreal.Actor), '', False)]
RUNTIME_FUNCTIONS = {'SpawnCelestial': ({}, {}), 'RemoveCelestial': ({}, {}),
                     'StarBoltHit': ({'Point': 'vector'}, {}), 'CrescentHit': ({'Point': 'vector'}, {}),
                     'StarHigh': ({}, {'High': 'bool'}), 'MoonHigh': ({}, {'High': 'bool'}),
                     'GaugeAdd': ({'Moon': 'bool', 'Amount': 'real', 'From': 'vector', 'Count': 'int'}, {})}


def declare_phase():
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    register_fields(runtime, RUNTIME_FIELDS, RUNTIME_FUNCTIONS)
    save(runtime)
    return dict(declared=True)


def write_runtime(runtime, celestial):
    cel = class_of(celestial)

    def holder(g):
        return cast_to(g, g.get('Celestial'), cel)[0]

    g = Graph(runtime, 'SpawnCelestial')
    mage = controlled_owner(g)
    exists = g.branch(g.yes(g.no(g.valid(g.get('Celestial'))), g.valid(mage)))
    g.set('Celestial', V(spawn(g, celestial, actor_position(g, mage), mage, Item=self_value(g), Mage=mage)))
    # Right-click star charges per tier: 3 / 4 / 4, one back every 1.5 / 1.2 / 1.2 s.
    tier1 = g.math('EqualEqual_IntInt', A=g.get('Tier'), B=1)
    call_on(g, celestial, 'SetupCharges', holder(g), Max=g.math('SelectInt', A=3, B=4, bPickA=tier1),
            Seconds=g.math('SelectFloat', A=1.5, B=1.2, bPickA=tier1))
    g.result()
    g.at(exists)
    g.result()

    g = Graph(runtime, 'RemoveCelestial')
    gone = g.branch(g.valid(g.get('Celestial')))
    call_on(g, celestial, 'Shutdown', holder(g))
    g.result()
    g.at(gone)
    g.result()

    g = Graph(runtime, 'GaugeAdd')
    missing = g.branch(g.valid(g.get('Celestial')))
    h = holder(g)
    star = g.branch(g.input('Moon'))
    call_on(g, celestial, 'AddMoon', h, Amount=g.input('Amount'), From=g.input('From'), Count=g.input('Count'))
    g.result()
    g.at(star)
    call_on(g, celestial, 'AddStar', h, Amount=g.input('Amount'), From=g.input('From'))
    g.result()
    g.at(missing)
    g.result()

    g = Graph(runtime, 'StarBoltHit')
    g.own('GaugeAdd', Moon=False, Amount=3, From=g.input('Point'), Count=3)
    missing = g.branch(g.valid(g.get('Celestial')))
    call_on(g, celestial, 'ReduceRecharge', holder(g), Seconds=.2)     # a star bolt hit speeds the right click up
    g.result()
    g.at(missing)
    g.result()
    g = Graph(runtime, 'CrescentHit')
    g.own('GaugeAdd', Moon=True, Amount=5, From=g.input('Point'), Count=2)
    g.result()

    for name, fn in (('StarHigh', 'IsStarHigh'), ('MoonHigh', 'IsMoonHigh')):
        g = Graph(runtime, name)
        missing = g.branch(g.valid(g.get('Celestial')))
        g.result(High=V(call_on(g, celestial, fn, holder(g)), 'High'))
        g.at(missing)
        g.result(High=False)


def runtime_phase():
    import build_merlin_staff as basic
    import build_merlin_hand as hand
    from build_merlin_spells import install_events
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    celestial = A.load_asset(CELESTIAL)
    crescent = A.load_asset(CRESCENT)
    need(runtime and celestial and crescent, 'Merlin runtime and the celestial / crescent actors')
    write_runtime(runtime, celestial)
    visual = basic.visual_blueprint()
    volley = A.load_asset(ROOT + '/Actors/BP_MerlinVolley')
    bolt = basic.bolt_blueprint(volley, visual, runtime)
    cdo(bolt).set_editor_property('SparkClip', flip('DustStar'))
    save(bolt)
    basic.define_basic_phase(runtime, volley, bolt, visual, crescent)
    hand.write_hand(runtime)      # InitHand also spawns the celestial actor
    install_events(runtime)       # unregister also removes it
    save_blueprint(runtime)
    # Every tier: star bolts and the star-moon clips (the per-tier arrays keep the 8-direction layout of the old bolts).
    star = sprite('StarBolt')
    for stage in ('Oak', 'CrystalCave', 'Merlin'):
        path = ROOT + '/RunTime/BP_MerlinStaff_W' if stage == 'Merlin' else f'/Game/Game/Objects/Items/Weapons/{stage}Staff/RunTime/BP_{stage}Staff_W'
        bp = A.load_asset(path)
        d = cdo(bp)
        for attack in ('A', 'AA', 'AAA'):
            d.set_editor_property('Art_' + attack, [star] * 8)
        for field, name in (('MuzzleClip', 'CastFlash'), ('HitClip', 'StarHit'), ('WallClip', 'WallHit')):
            d.set_editor_property(field, flip(name))
        if 'GatherClip' in [str(n) for n in B.list_member_variable_names(bp)]:
            d.set_editor_property('GatherClip', flip('CrescentGather'))
        save(bp)
    return dict(runtime=True)


def main():
    phase = os.getenv('MERLIN_CELESTIAL_PHASE', 'runtime')
    if phase == 'assets':
        return dict(success=True, phase=phase, **assets_phase())
    if phase == 'declare':
        return dict(success=True, phase=phase, **declare_phase())
    if phase == 'actors':
        return dict(success=True, phase=phase, **actors_phase())
    return dict(success=True, phase=phase, **runtime_phase())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / f"MerlinCelestial_{os.getenv('MERLIN_CELESTIAL_PHASE', 'runtime')}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
