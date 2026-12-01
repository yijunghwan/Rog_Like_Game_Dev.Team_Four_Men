"""Merlin staff 'stars and moon' - step 5: X = 'The sky opens' (2026-11-27, PLAN_KO_v2 section 5, VFX plan section 6).

Charging is the comet's (kills / health lost fill the gauge, 1 use stored, tier 3). Timeline (BP_MerlinSky):
- raise 0.4 s: a light pillar over the staff, the room darkens in 3 steps (the comet's room lighting actor), sigil.
- sky 10 s: celestial alignment held at full gauges; the moon hangs over the player and grows 64 -> 96 -> 128 px
  (0-4 / 4-7 / 7+ s); a shooting star strikes a random enemy every 0.3 s (SP x0.4, mark +1).
- X again (after 0.5 s) or 10 s: the moon's shadow grows at the aim point for 0.5 s, the moon drops for 0.2 s.
- impact (2026-11-28, demo v7 'the floor breaks'): white flash (the lighting actor's impact), strong shake, silver / white /
  gold dot rings sweep out, the moon breaks into 6 pieces, the floor breaks under it (FloorBreak: cracks spread 0.1 s,
  moonlight in the cracks, settles, blinks out at 2.6 s; only the floor tile colours + moonlight), 14 floor slabs fly in
  arcs, 10 dust puffs ring out, 6 moonlight motes rise (BP_MerlinDebris). Every enemy is hit from the nearest outward
  (SP x4.0, x1.5 within 3 m) with a star burst and a silver slash (gold / white rings within 3 m); the room's marks are
  popped; both gauges reset to 0; mana regen stops for 5 s; the night lifts at 1.7 s. No purple anywhere.
Uses the comet's skill row (PendragonComet, X). The comet scripts/art stay, unused.
Phases (fresh editors): MERLIN_SKY_PHASE=assets -> debris -> star -> sky -> runtime.
"""

import json
import os
import traceback

import unreal

from blueprint_tools import kind, pin
from build_merlin_staff import (
    A, B, OUT, ROOT, TAG, Graph, V, actor_position, camera_basis, cdo, class_of, compile_bp, controlled_owner,
    damage, effect, fresh_blueprint, need, obj, save, save_blueprint, self_value, spawn, ITEMS, use_effect_material,
)
from build_merlin_spells import actor_loop, call_on, cast_to, end_action, map_runtime, register_fields, set_local, source
from build_merlin_comet import COMET, COMET_MAX_USES
from build_merlin_celestial import CELESTIAL, SHAKE, billboard, body_z, clear_events, ensure_sprite, flip, place, sprite
from build_merlin_polish import spawn_ring, GOLD_RGB, SILVER_RGB, WHITE_RGB

SKY = ROOT + '/Actors/BP_MerlinSky'
STAR = ROOT + '/Actors/BP_MerlinFallingStar'
LIGHTING = ROOT + '/Actors/BP_MerlinCometLighting'
COMET_SHAKE = ROOT + '/Actors/BP_MerlinCometShake'
DEBRIS = ROOT + '/Actors/BP_MerlinDebris'
PIXEL = 100 / 32
RAISE, SKY_SECONDS, SHADOW, DROP, AFTER = .4, 10., .5, .2, 2.6
NIGHT_AFTER = 1.7                       # the night lifts; the broken floor stays until AFTER
SHOOT_EVERY, STAR_FALL = .3, .42
STAR_COEFFICIENT, MOON_COEFFICIENT, NEAR_BONUS, NEAR_CM = .4, 4.0, 1.5, 300.
NIGHT = .55
NIGHT_STARS, ARC_DOTS = 30, 24

STAR_FIELDS = lambda runtime: [
    ('Item', obj(class_of(runtime)), '', True), ('Mage', obj(unreal.ARPlayerCharacter), '', True),
    ('Volley', obj(unreal.Actor), '', True), ('Target', obj(unreal.Actor), '', True),
    ('Began', 'real', '0', False), ('Last', 'vector', '', False),
    ('HitClip', 'flipbook', '', False), ('MissClip', 'flipbook', '', False),
]
SKY_FIELDS = lambda runtime: [
    ('Item', obj(class_of(runtime)), '', True), ('Mage', obj(unreal.ARPlayerCharacter), '', True),
    ('Phase', 'int', '1', False), ('PhaseAt', 'real', '0', False), ('NextShoot', 'real', '0', False),
    ('FallPoint', 'vector', '', False), ('Light', obj(unreal.Actor), '', False), ('Volley', obj(unreal.Actor), '', False),
    ('Targets', B.get_array_type(obj(unreal.Actor)), '', False), ('Delays', kind('array:real'), '', False),
    ('MoonSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
    ('ShadowSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
    ('SigilClip', 'flipbook', '', False), ('CrackClip', 'flipbook', '', False), ('StarClip', 'flipbook', '', False),
    ('StarSpots', kind('array:vector'), '', False), ('MoonStep', 'int', '0', False),
    ('BreakClip', 'flipbook', '', False), ('SlashClip', 'flipbook', '', False),
]
# A floor slab, dust puff or moonlight mote flung from the impact (screen px around Origin; blinks out after BlinkAt).
DEBRIS_FIELDS = [
    ('ViewOwner', obj(unreal.ARPlayerCharacter), '', True), ('Origin', 'vector', '', True),
    ('Art', obj(unreal.PaperSprite), '', True), ('Art2', obj(unreal.PaperSprite), '', True), ('Swap', 'bool', 'false', True),
    ('Angle', 'real', '0', True), ('R0', 'real', '0', True), ('R1', 'real', '0', True), ('Squash', 'real', '1', True),
    ('EaseOut', 'bool', 'false', True), ('Up', 'real', '0', True), ('Gravity', 'real', '0', True), ('Rise', 'real', '0', True),
    ('Life', 'real', '.6', True), ('Delay', 'real', '0', True), ('BlinkAt', 'real', '.75', True), ('Depth', 'real', '20', True),
    ('Born', 'real', '0', False),
]
SKY_FUNCTIONS = {
    'UpdateSky': ({'Delta': 'real'}, {}), 'Point': ({'X': 'real', 'Y': 'real', 'Depth': 'real'}, {'Location': 'vector'}),
    'Enter': ({'Next': 'int'}, {}), 'Fall': ({}, {}), 'CanFall': ({}, {'Ready': 'bool'}), 'Shoot': ({}, {}),
    'Impact': ({}, {}), 'Chain': ({'Elapsed': 'real'}, {}), 'Night': ({'Strength': 'real'}, {}), 'Finish': ({}, {}),
    'Draw': ({}, {}), 'MoonStepIf': ({'Step': 'int', 'At': 'vector', 'Radius': 'real'}, {}),
    'Debris': ({}, {}), 'LiftNight': ({'Elapsed': 'real'}, {}),
}


def assets_phase():
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    star, _ = fresh_blueprint(STAR, unreal.Actor)
    ensure_sprite(star, 'Art', unreal.PaperFlipbookComponent, art=flip('ShootingStar'), priority=30)
    register_fields(star, STAR_FIELDS(runtime), {'UpdateStar': ({'Delta': 'real'}, {}), 'TargetAlive': ({}, {'Alive': 'bool'})})
    sky, _ = fresh_blueprint(SKY, unreal.Actor)
    for name, art, cls, priority in (('Moon', sprite('SkyMoon64'), unreal.PaperSpriteComponent, 40),
                                     ('Shadow', sprite('MoonShadow64'), unreal.PaperSpriteComponent, -30),
                                     ('Pillar', sprite('StaffPillar'), unreal.PaperSpriteComponent, 35),
                                     ('Falling', flip('FallingMoon'), unreal.PaperFlipbookComponent, 41),
                                     ('Crater', flip('FloorBreak'), unreal.PaperFlipbookComponent, -29)):
        ensure_sprite(sky, name, cls, art=art, priority=priority)
    wave = ensure_sprite(sky, 'Wave', priority=31)       # v7: no void wave (kept hidden, no art)
    wave.set_sprite(None)
    debris, _ = fresh_blueprint(DEBRIS, unreal.Actor)
    ensure_sprite(debris, 'Piece', art=sprite('FloorRubble'), priority=34)
    register_fields(debris, DEBRIS_FIELDS, {'UpdateDebris': ({'Delta': 'real'}, {})})
    for i in range(NIGHT_STARS):        # small stars twinkling in the night sky
        ensure_sprite(sky, f'Star{i}', art=sprite('DustStar' if i % 3 == 0 else 'DustMoon', 1), priority=-28)
    for i in range(ARC_DOTS):           # time left, around the moon
        ensure_sprite(sky, f'Arc{i}', art=sprite('DustMoon', 1), priority=42)
    register_fields(sky, SKY_FIELDS(runtime), SKY_FUNCTIONS)
    for bp in (star, sky, debris):
        use_effect_material(bp)
        compile_bp(bp)
        A.set_metadata_tag(bp, TAG, '1')
        save(bp)
    register_fields(runtime, [('ActiveSky', obj(class_of(sky)), '', False)],
                    {'ExecuteSky': ({'Handle': 'ARActionHandle'}, {}), 'CleanupSky': ({}, {})})
    save(runtime)
    return dict(star=star.get_path_name(), sky=sky.get_path_name(), debris=debris.get_path_name())


def write_star(bp, runtime, visual):
    clear_events(bp)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('Began', g.now())
    g.engine('PaperFlipbookComponent.SetLooping', self=g.get('Art'), bNewLooping=True)
    g.engine('PaperFlipbookComponent.PlayFromStart', self=g.get('Art'))
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('UpdateStar', Delta=g.input('DeltaSeconds'))

    g = Graph(bp, 'TargetAlive')
    dead = g.branch(g.valid(g.get('Target')))
    g.result(Alive=V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=g.get('Mage'), Target=g.get('Target'))))
    g.at(dead)
    g.result(Alive=False)

    g = Graph(bp, 'UpdateStar')
    gone = g.branch(g.valid(g.get('Mage')))
    k = g.math('FMin', A=1., B=g.div(g.sub(g.now(), g.get('Began')), STAR_FALL))
    alive = V(g.own('TargetAlive'), 'Alive')
    follow = g.branch(alive)
    g.set('Last', actor_position(g, g.get('Target')))
    moved = g.cursor
    g.at(follow)
    rest_point = g.set('Last', g.get('Last'))
    need(moved.handle().try_create_connection(pin(rest_point, 'execute')), 'Join after following the target')
    alive = V(g.own('TargetAlive'), 'Alive')
    rot, right, up = billboard(g, g.get('Mage'))
    rest = g.sub(1., k)
    at = g.math('Add_VectorVector', A=g.get('Last'), B=g.math('Add_VectorVector',
                A=g.math('Multiply_VectorFloat', A=right, B=g.mul(rest, -90 * PIXEL)),
                B=g.math('Multiply_VectorFloat', A=up, B=g.mul(rest, 260 * PIXEL))))
    lifted = g.math('Add_VectorVector', A=at, B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=30)))
    place(g, g.get('Art'), lifted, rot)
    landed = g.branch(g.ge(k, 1.))
    missed = g.branch(alive)
    miss = damage(g, g.get('Mage'), g.get('Target'), STAR_COEFFICIENT, .25, 1)
    effect(g, visual, g.get('Last'), g.get('Mage'), g.get('HitClip'), right, Layer=8)
    volley_cls = class_of(A.load_asset(ROOT + '/Actors/BP_MerlinVolley'))
    volley, failed = cast_to(g, g.get('Volley'), volley_cls)
    g.call(volley_cls.get_path_name() + '.RecordProphecyHit', self=volley, Target=g.get('Target'))
    g.engine('Actor.K2_DestroyActor')
    g.result()
    for path in (failed, miss):
        g.at(path)
        g.engine('Actor.K2_DestroyActor')
        g.result()
    g.at(missed)
    effect(g, visual, g.get('Last'), g.get('Mage'), g.get('MissClip'), right, Layer=-40)
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(landed)
    g.result()
    g.at(gone)
    g.engine('Actor.K2_DestroyActor')
    g.result()
    save_blueprint(bp)
    d = cdo(bp)
    d.set_editor_property('HitClip', flip('StarHit'))
    d.set_editor_property('MissClip', flip('WallHit'))
    save(bp)


def write_debris(bp):
    clear_events(bp)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('Born', g.now())
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Piece'), NewSprite=g.get('Art'))
    g.engine('SceneComponent.SetVisibility', self=g.get('Piece'), bNewVisibility=False, bPropagateToChildren=False)
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('UpdateDebris', Delta=g.input('DeltaSeconds'))

    g = Graph(bp, 'UpdateDebris')
    gone = g.branch(g.valid(g.get('ViewOwner')))
    age = lambda: g.sub(g.sub(g.now(), g.get('Born')), g.get('Delay'))
    wait = g.branch(g.ge(age(), 0.))
    k = lambda: g.div(age(), g.math('FMax', A=g.get('Life'), B=.01))
    over = g.branch(g.lt(k(), 1.))
    rest = g.sub(1., k())
    kr = g.math('SelectFloat', A=g.sub(1., g.mul(rest, rest)), B=k(), bPickA=g.get('EaseOut'))
    r = g.add(g.get('R0'), g.mul(g.sub(g.get('R1'), g.get('R0')), kr))
    t = age()
    h = g.add(g.math('FMax', A=0., B=g.sub(g.mul(g.get('Up'), t), g.mul(g.get('Gravity'), g.mul(t, t)))), g.mul(g.get('Rise'), k()))
    sx = g.mul(g.math('DegCos', A=g.get('Angle')), r)
    sy = g.sub(g.mul(g.mul(g.math('DegSin', A=g.get('Angle')), r), g.get('Squash')), h)        # screen px, down
    rot, right, up = billboard(g, g.get('ViewOwner'))
    at = g.math('Add_VectorVector', A=g.get('Origin'), B=g.math('Add_VectorVector',
                A=g.math('Multiply_VectorFloat', A=right, B=g.mul(sx, PIXEL)), B=g.math('Multiply_VectorFloat', A=up, B=g.mul(sy, -PIXEL))))
    place(g, g.get('Piece'), g.math('Add_VectorVector', A=at, B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=g.get('Depth')))), rot)
    blink = g.yes(g.gt(k(), g.get('BlinkAt')), g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(k(), 30.)), B=2), B=1))
    g.engine('SceneComponent.SetVisibility', self=g.get('Piece'), bNewVisibility=g.no(blink), bPropagateToChildren=False)
    keep = g.branch(g.yes(g.get('Swap'), g.gt(k(), .5)))
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Piece'), NewSprite=g.get('Art2'))
    g.result()
    g.at(keep)
    g.result()
    g.at(wait)
    g.result()
    for path in (over, gone):
        g.at(path)
        g.engine('Actor.K2_DestroyActor')
        g.result()
    save_blueprint(bp)


def write_sky(bp, runtime, visual):
    clear_events(bp)
    rt = class_of(runtime).get_path_name()
    celestial = A.load_asset(CELESTIAL)
    lighting = A.load_asset(LIGHTING)
    star = A.load_asset(STAR)
    volley = A.load_asset(ROOT + '/Actors/BP_MerlinVolley')
    cel_cls = class_of(celestial)

    def celestial_call(g, fn, **args):
        holder = member_get(g, g.get('Item'), 'Celestial', rt)
        h, failed = cast_to(g, holder, cel_cls)
        call_on(g, celestial, fn, h, **args)
        return failed

    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('PhaseAt', g.now())
    g.set('Phase', 1)
    for part in ('Moon', 'Shadow', 'Wave', 'Falling', 'Crater'):
        g.engine('SceneComponent.SetVisibility', self=g.get(part), bNewVisibility=False, bPropagateToChildren=False)
    g.set('Light', V(spawn(g, lighting, actor_position(g, g.get('Mage')), g.get('Mage'))))
    g.set('Volley', V(spawn(g, volley, actor_position(g, g.get('Mage')), g.get('Mage'), ManaReward=0, SourceItem=g.get('Item'), MarkCap=5)))
    right, _ = camera_basis(g, g.get('Mage'))
    body = V(g.engine('SceneComponent.K2_GetComponentLocation', self=V(g.node(g.ed.add_get_member_variable_node('Sprite', '/Script/Paper2D.PaperCharacter'), self=g.get('Mage')), 'Sprite')))
    effect(g, visual, body, g.get('Mage'), g.get('SigilClip'), right, Layer=-40)      # centred on the body sprite
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(A.load_asset(SHAKE)))
    # night stars: fixed spots around the player when the sky opens
    right_s, up_s = camera_basis(g, g.get('Mage'))
    for i in range(NIGHT_STARS):
        spot = g.math('Add_VectorVector', A=actor_position(g, g.get('Mage')), B=g.math('Add_VectorVector',
                      A=g.math('Multiply_VectorFloat', A=right_s, B=g.math('RandomFloatInRange', Min=-360 * PIXEL, Max=360 * PIXEL)),
                      B=g.math('Multiply_VectorFloat', A=up_s, B=g.math('RandomFloatInRange', Min=-210 * PIXEL, Max=210 * PIXEL))))
        g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('StarSpots'), NewItem=spot)
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('UpdateSky', Delta=g.input('DeltaSeconds'))

    g = Graph(bp, 'Point')
    right, up = camera_basis(g, g.get('Mage'))
    base = g.engine('KismetMathLibrary.BreakVector', InVec=actor_position(g, g.get('Mage')))
    off = g.engine('KismetMathLibrary.BreakVector', InVec=g.math('Add_VectorVector',
                   A=g.math('Multiply_VectorFloat', A=right, B=g.mul(g.input('X'), PIXEL)),
                   B=g.math('Multiply_VectorFloat', A=up, B=g.mul(g.input('Y'), -PIXEL))))
    g.result(Location=V(g.engine('KismetMathLibrary.MakeVector', X=g.add(V(base, 'X'), V(off, 'X')), Y=g.add(V(base, 'Y'), V(off, 'Y')),
                                 Z=g.add(body_z(g, g.get('Mage')), g.input('Depth')))))

    g = Graph(bp, 'Night')
    gone = g.branch(g.valid(g.get('Light')))
    h, failed = cast_to(g, g.get('Light'), class_of(lighting))
    call_on(g, lighting, 'SetLight', h, Tint=g.math('MakeColor', R=.03, G=.05, B=.2, A=1), Radius=-1, Strength=g.input('Strength'))
    g.engine('Actor.K2_SetActorLocation', self=g.get('Light'), NewLocation=actor_position(g, g.get('Mage')), bSweep=False, bTeleport=True)
    g.result()
    for path in (gone, failed):
        g.at(path)
        g.result()

    g = Graph(bp, 'Enter')
    g.set('Phase', g.input('Next'))
    g.set('PhaseAt', g.now())
    g.result()

    g = Graph(bp, 'CanFall')
    g.result(Ready=g.yes(g.math('EqualEqual_IntInt', A=g.get('Phase'), B=2), g.gt(g.sub(g.now(), g.get('PhaseAt')), .5)))

    g = Graph(bp, 'Fall')
    skip = g.branch(g.math('EqualEqual_IntInt', A=g.get('Phase'), B=2))
    g.set('FallPoint', V(g.api('ARPlayerCharacter.GetAimWorldLocation', self=g.get('Mage'))))
    g.own('Enter', Next=3)
    spawn_ring(g, g.get('Mage'), 96, 96, SHADOW + DROP, SILVER_RGB, at=g.get('FallPoint'), dashed=True, depth=-30)   # the 3 m impact area
    g.engine('SceneComponent.SetVisibility', self=g.get('Moon'), bNewVisibility=False, bPropagateToChildren=False)
    g.result()
    g.at(skip)
    g.result()

    # A shooting star at a random enemy that can be hit.
    g = Graph(bp, 'Shoot')
    g.ed.add_local_variable('Pool', kind(B.get_array_type(obj(unreal.Actor))))
    pool = lambda: V(g.node(g.ed.add_get_local_variable_node('Pool')), 'Pool')
    enemy, done = actor_loop(g, unreal.ARBaseEnemy.static_class())
    g.branch(V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=g.get('Mage'), Target=enemy)))
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=pool(), NewItem=enemy)
    g.at(done)
    count = V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=pool()))
    empty = g.branch(g.math('Greater_IntInt', A=count, B=0))
    target = g.arrayget(pool(), g.math('RandomIntegerInRange', Min=0, Max=g.math('Subtract_IntInt', A=count, B=1)))
    spawn(g, star, actor_position(g, target), g.get('Mage'), Item=g.get('Item'), Mage=g.get('Mage'), Volley=g.get('Volley'), Target=target)
    g.result()
    g.at(empty)
    g.result()

    g = Graph(bp, 'UpdateSky')
    gone = g.branch(g.yes(g.valid(g.get('Mage')), g.valid(g.get('Item'))))
    g.engine('Actor.K2_SetActorLocation', NewLocation=actor_position(g, g.get('Mage')), bSweep=False, bTeleport=True)
    t = g.sub(g.now(), g.get('PhaseAt'))
    phase = lambda n: g.math('EqualEqual_IntInt', A=g.get('Phase'), B=n)
    g.own('Draw')
    # 1 raise
    not1 = g.branch(phase(1))
    g.own('Night', Strength=g.mul(NIGHT, g.div(g.math('Conv_IntToDouble', InInt=g.math('Min', A=g.math('FFloor', A=g.div(t, .13)), B=3)), 3.)))
    wait1 = g.branch(g.ge(t, RAISE))
    g.own('Enter', Next=2)
    g.set('NextShoot', g.add(g.now(), .2))
    failed = celestial_call(g, 'SkyAlign', Seconds=SKY_SECONDS + .1)
    g.result()
    for path in (wait1, failed):
        g.at(path)
        g.result()
    # 2 sky: shooting stars, then the fall by itself
    g.at(not1)
    not2 = g.branch(phase(2))
    g.own('Night', Strength=NIGHT)
    no_shot = g.branch(g.ge(g.now(), g.get('NextShoot')))
    g.set('NextShoot', g.add(g.now(), SHOOT_EVERY))
    g.own('Shoot')
    joined = g.cursor
    g.at(no_shot)
    stay = g.set('NextShoot', g.get('NextShoot'))      # join
    need(joined.handle().try_create_connection(pin(stay, 'execute')), 'Join after a shot')
    over = g.branch(g.ge(t, SKY_SECONDS))
    g.own('Fall')
    g.result()
    g.at(over)
    g.result()
    # 3 shadow
    g.at(not2)
    not3 = g.branch(phase(3))
    g.own('Night', Strength=NIGHT)
    wait3 = g.branch(g.ge(t, SHADOW))
    g.own('Enter', Next=4)
    g.result()
    g.at(wait3)
    g.result()
    # 4 drop
    g.at(not3)
    not4 = g.branch(phase(4))
    wait4 = g.branch(g.ge(t, DROP))
    g.own('Impact')
    g.result()
    g.at(wait4)
    g.result()
    # 5 after: chain, then the night lifts
    g.at(not4)
    g.own('Chain', Elapsed=t)
    g.own('LiftNight', Elapsed=t)
    end = g.branch(g.ge(t, AFTER))
    g.own('Finish')
    g.result()
    g.at(end)
    g.result()
    g.at(gone)
    g.own('Finish')
    g.result()

    g = Graph(bp, 'Draw')
    rot, right, up = billboard(g, g.get('Mage'))
    t = g.sub(g.now(), g.get('PhaseAt'))
    phase = lambda n: g.math('EqualEqual_IntInt', A=g.get('Phase'), B=n)
    # pillar over the staff while raising
    g.engine('SceneComponent.SetVisibility', self=g.get('Pillar'), bNewVisibility=phase(1), bPropagateToChildren=False)
    place(g, g.get('Pillar'), V(g.own('Point', X=6, Y=-14, Depth=12), 'Location'), rot)
    # moon over the player: grows 64 / 96 / 128 with the sky time, rises in over 0.4 s, trembles after 8 s
    size = g.math('SelectInt', A=0, B=g.math('SelectInt', A=1, B=2, bPickA=g.lt(t, 7.)), bPickA=g.lt(t, 4.))
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Moon'), NewSprite=g.arrayget(g.get('MoonSprites'), size))
    rise = g.math('FMin', A=1., B=g.div(t, .4))
    jitter = g.math('SelectFloat', A=g.math('SelectFloat', A=1., B=-1., bPickA=g.math('EqualEqual_IntInt',
                    A=g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(g.now(), 30)), B=2), B=0)), B=0., bPickA=g.gt(t, 8.))
    g.engine('SceneComponent.SetVisibility', self=g.get('Moon'), bNewVisibility=phase(2), bPropagateToChildren=False)
    moon_at = V(g.own('Point', X=jitter, Y=g.sub(-40., g.mul(rise, 70.)), Depth=12), 'Location')   # low depth: the perspective camera pushes raised sprites off screen
    place(g, g.get('Moon'), moon_at, rot)
    size_px = g.math('SelectFloat', A=64., B=g.math('SelectFloat', A=96., B=128., bPickA=g.lt(t, 7.)), bPickA=g.lt(t, 4.))
    g.own('MoonStepIf', Step=size, At=moon_at, Radius=g.add(g.div(size_px, 2.), 3.))
    left = g.sub(1., g.div(t, SKY_SECONDS))
    arc_r = g.mul(g.add(g.div(size_px, 2.), 5.), PIXEL)
    for i in range(ARC_DOTS):
        a = -90. + i * 360. / ARC_DOTS
        import math
        off = g.math('Add_VectorVector', A=g.math('Multiply_VectorFloat', A=right, B=g.mul(arc_r, math.cos(math.radians(a)))),
                     B=g.math('Multiply_VectorFloat', A=up, B=g.mul(arc_r, -math.sin(math.radians(a)))))
        place(g, g.get(f'Arc{i}'), g.math('Add_VectorVector', A=moon_at, B=off), rot)
        g.engine('SceneComponent.SetVisibility', self=g.get(f'Arc{i}'), bNewVisibility=g.yes(phase(2), g.lt(i / ARC_DOTS, left)),
                 bPropagateToChildren=False)
    night = g.either(g.either(phase(2), phase(3)), phase(4))
    for i in range(NIGHT_STARS):
        twinkle = g.no(g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=g.math('Add_IntInt', A=g.math('FFloor', A=g.mul(g.now(), 4)), B=i * 3), B=5), B=0))
        place(g, g.get(f'Star{i}'), g.arrayget(g.get('StarSpots'), i), rot)
        g.engine('SceneComponent.SetVisibility', self=g.get(f'Star{i}'), bNewVisibility=g.yes(night, twinkle), bPropagateToChildren=False)
    # shadow (phase 3 grows, phase 4 full) and the falling moon (phase 4)
    shadow_on = g.either(phase(3), phase(4))
    step = g.math('SelectInt', A=g.math('Min', A=g.math('FFloor', A=g.div(t, .17)), B=2), B=2, bPickA=phase(3))
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Shadow'), NewSprite=g.arrayget(g.get('ShadowSprites'), step))
    g.engine('SceneComponent.SetVisibility', self=g.get('Shadow'), bNewVisibility=shadow_on, bPropagateToChildren=False)
    place(g, g.get('Shadow'), g.math('Add_VectorVector', A=g.get('FallPoint'), B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=-40))), rot)
    k = g.math('FMin', A=1., B=g.div(t, DROP))
    drop = g.math('Multiply_VectorFloat', A=up, B=g.mul(g.sub(1., g.mul(k, k)), 340 * PIXEL))
    g.engine('SceneComponent.SetVisibility', self=g.get('Falling'), bNewVisibility=phase(4), bPropagateToChildren=False)
    place(g, g.get('Falling'), g.math('Add_VectorVector', A=g.math('Add_VectorVector', A=g.get('FallPoint'), B=drop),
                                      B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=60))), rot)
    # the broken floor: cracks spread (frames 0 / 1 in 0.1 s), moonlight in them until 0.9 s, settled, blinks out at the end
    frame = g.math('SelectInt', A=0, B=g.math('SelectInt', A=1, B=g.math('SelectInt', A=2, B=3, bPickA=g.lt(t, .9)), bPickA=g.lt(t, .1)),
                   bPickA=g.lt(t, .05))
    # the middle of the frame (FloorBreak is 8 fps): an exact frame boundary can round down to the previous frame
    middle = g.div(g.add(g.math('Conv_IntToDouble', InInt=frame), .5), 8.)
    g.engine('PaperFlipbookComponent.SetPlaybackPosition', self=g.get('Crater'), NewPosition=middle, bFireEvents=False)
    blink = g.yes(g.gt(t, AFTER * .85), g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(t, 15.)), B=2), B=1))
    g.engine('SceneComponent.SetVisibility', self=g.get('Crater'), bNewVisibility=g.yes(phase(5), g.no(blink)), bPropagateToChildren=False)
    place(g, g.get('Crater'), g.math('Add_VectorVector', A=g.get('FallPoint'), B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=-38))), rot)
    g.result()

    g = Graph(bp, 'MoonStepIf')        # a white ring flashes when the moon grows
    same = g.branch(g.yes(g.math('EqualEqual_IntInt', A=g.get('Phase'), B=2), g.math('NotEqual_IntInt', A=g.input('Step'), B=g.get('MoonStep'))))
    g.set('MoonStep', g.input('Step'))
    spawn_ring(g, g.get('Mage'), g.input('Radius'), g.add(g.input('Radius'), 8.), .12, WHITE_RGB, at=g.input('At'), depth=14)
    g.result()
    g.at(same)
    g.result()

    g = Graph(bp, 'Impact')
    g.own('Enter', Next=5)
    # silver / white / gold dot rings sweep out (one after another: each a little slower and smaller), a silver 3 m ring
    for r0, r1, seconds, rgb in ((18, 300, .6, SILVER_RGB), (16, 270, .66, WHITE_RGB), (14, 240, .72, GOLD_RGB), (20, 96, .3, SILVER_RGB)):
        spawn_ring(g, g.get('Mage'), r0, r1, seconds, rgb, at=g.get('FallPoint'), depth=25)
    right, _ = camera_basis(g, g.get('Mage'))
    effect(g, visual, g.math('Add_VectorVector', A=g.get('FallPoint'), B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=60))),
           g.get('Mage'), g.get('BreakClip'), right, Layer=45)          # the moon breaks into six pieces
    g.own('Debris')
    lit = g.branch(g.valid(g.get('Light')))
    h, failed = cast_to(g, g.get('Light'), class_of(lighting))
    call_on(g, lighting, 'Impact', h)
    joined = g.cursor
    g.at(lit)
    after_light = g.set('Phase', 5)
    need(joined.handle().try_create_connection(pin(after_light, 'execute')), 'Join after the flash')
    need(failed.handle().try_create_connection(pin(after_light, 'execute')), 'Join after the flash (cast)')
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(A.load_asset(COMET_SHAKE)))
    g.engine('PaperFlipbookComponent.Stop', self=g.get('Crater'))       # frames are picked by time in Draw
    g.engine('PaperFlipbookComponent.SetPlaybackPositionInFrames', self=g.get('Crater'), NewFramePosition=0, bFireEvents=False)
    # every enemy, nearest first: delay grows with the distance from the impact
    enemy, done = actor_loop(g, unreal.ARBaseEnemy.static_class())
    g.branch(V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=g.get('Mage'), Target=enemy)))
    gap = g.math('VSizeXY', A=g.math('Subtract_VectorVector', A=actor_position(g, enemy), B=g.get('FallPoint')))
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Targets'), NewItem=enemy)
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Delays'), NewItem=g.add(.1, g.div(gap, 2000.)))
    g.at(done)
    # the room's marks are popped (the comet's routine), the gauges reset, mana regen stops for 5 s
    g.call(rt + '.PopSkyMarks', self=g.get('Item'))
    failed = celestial_call(g, 'FinishAlign')
    recoil = V(g.action('Utilities|Struct|MakeARStatModifierSpec', StatType='ManaRecoveryPerSecond', Operation='Multiplicative', Value=0,
                        Duration=5, Source=source(g, 'SkyRecoil'), HUDDisplay='Hidden'), 'ARStatModifierSpec')
    after = g.api('ARStatsBlueprintLibrary.ApplyStatModifier', Target=g.get('Mage'), Spec=recoil)
    need(failed.handle().try_create_connection(pin(after, 'execute')), 'Recoil without a celestial actor')
    g.result()

    g = Graph(bp, 'Chain')
    loop = g.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop')
    from blueprint_tools import put
    put(loop, 'Array', g.get('Delays'))
    need(g.cursor.handle().try_create_connection(pin(loop, 'Exec')), 'Chain loop')
    g.at(V(loop, 'LoopBody'))
    delay = V(loop, 'ArrayElement')
    index = V(loop, 'ArrayIndex')
    g.branch(g.yes(g.ge(delay, 0), g.ge(g.input('Elapsed'), delay)))
    g.engine('KismetArrayLibrary.Array_Set', TargetArray=g.get('Delays'), Index=index, Item=-1., bSizeToFit=False)
    target = g.arrayget(g.get('Targets'), index)
    g.branch(g.yes(g.valid(target), V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=g.get('Mage'), Target=target))))
    spot = set_local(g, 'HitAt', 'vector', actor_position(g, target))   # the moon may kill it: keep the place
    near = g.lt(g.math('VSizeXY', A=g.math('Subtract_VectorVector', A=spot, B=g.get('FallPoint'))), NEAR_CM)
    damage(g, g.get('Mage'), target, g.mul(MOON_COEFFICIENT, g.math('SelectFloat', A=NEAR_BONUS, B=1., bPickA=near)), 3., 1)
    right, up = camera_basis(g, g.get('Mage'))
    effect(g, visual, spot, g.get('Mage'), g.get('StarClip'), right, Layer=22)
    turn = g.math('Multiply_VectorFloat', A=g.math('SelectVector', A=right, B=up, bPickA=g.math('RandomBool')),
                  B=g.math('SelectFloat', A=1., B=-1., bPickA=g.math('RandomBool')))
    effect(g, visual, spot, g.get('Mage'), g.get('SlashClip'), turn, Layer=24)
    far = g.branch(g.lt(g.math('VSizeXY', A=g.math('Subtract_VectorVector', A=spot, B=g.get('FallPoint'))), NEAR_CM))
    spawn_ring(g, g.get('Mage'), 6, 30, .25, GOLD_RGB, at=spot, depth=20)
    spawn_ring(g, g.get('Mage'), 4, 22, .25, WHITE_RGB, at=spot, depth=20)
    g.at(far)
    g.at(V(loop, 'Completed'))
    g.result()

    # 14 floor slabs fly out in arcs, 10 dust puffs ring out from the rim, 6 moonlight motes rise from the centre
    debris = A.load_asset(DEBRIS)
    g = Graph(bp, 'Debris')
    rnd = lambda lo, hi: g.math('RandomFloatInRange', Min=lo, Max=hi)
    for i in range(14):
        spawn(g, debris, g.get('FallPoint'), g.get('Mage'), ViewOwner=g.get('Mage'), Origin=g.get('FallPoint'), Art=sprite('FloorRubble', i % 4),
              Angle=rnd(0., 360.), R0=0., R1=rnd(55., 125.), Squash=.6, Up=rnd(50., 90.), Gravity=220., Life=rnd(.6, .9), BlinkAt=.75, Depth=30.)
    for i in range(10):
        spawn(g, debris, g.get('FallPoint'), g.get('Mage'), ViewOwner=g.get('Mage'), Origin=g.get('FallPoint'), Art=sprite('FloorDust', i % 4),
              Angle=rnd(i * 36. - 8., i * 36. + 8.), R0=34., R1=64., Squash=.8, EaseOut=True, Rise=6., Life=.65, Delay=rnd(0., .08),
              BlinkAt=.6, Depth=28.)
    for i in range(6):
        spawn(g, debris, g.get('FallPoint'), g.get('Mage'), ViewOwner=g.get('Mage'), Origin=g.get('FallPoint'), Art=sprite('DustMoon', 0),
              Art2=sprite('DustMoon', 1), Swap=True, Angle=rnd(0., 360.), R0=rnd(0., 6.), R1=rnd(0., 6.), Rise=22., Life=.6,
              Delay=rnd(.1, .6), BlinkAt=2., Depth=32.)
    g.result()

    g = Graph(bp, 'LiftNight')
    keep = g.branch(g.yes(g.ge(g.input('Elapsed'), NIGHT_AFTER), g.valid(g.get('Light'))))
    g.engine('Actor.K2_DestroyActor', self=g.get('Light'))
    g.result()
    g.at(keep)
    g.result()

    g = Graph(bp, 'Finish')
    alive = g.branch(g.valid(g.get('Light')))
    g.engine('Actor.K2_DestroyActor', self=g.get('Light'))
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(alive)
    g.engine('Actor.K2_DestroyActor')
    g.result()
    save_blueprint(bp)
    d = cdo(bp)
    d.set_editor_property('MoonSprites', [sprite(f'SkyMoon{s}') for s in (64, 96, 128)])
    d.set_editor_property('ShadowSprites', [sprite(f'MoonShadow{s}') for s in (64, 96, 128)])
    for field, name in (('SigilClip', 'Sigil'), ('StarClip', 'StarHit'), ('BreakClip', 'MoonBreak'), ('SlashClip', 'MoonSlash')):
        d.set_editor_property(field, flip(name))
    d.set_editor_property('CrackClip', None)           # v7: no void crack
    tick = d.get_editor_property('primary_actor_tick')
    tick.set_editor_property('tick_group', unreal.TickingGroup.TG_POST_UPDATE_WORK)
    d.set_editor_property('primary_actor_tick', tick)
    save(bp)


def member_get(g, value, name, klass_path):
    return V(g.node(g.ed.add_get_member_variable_node(name, klass_path), self=value), name)


def sky_admission(g):
    other = g.branch(g.nameeq(g.input('SkillId'), COMET))
    sky = A.load_asset(SKY)
    tier3 = g.math('EqualEqual_IntInt', A=g.get('Tier'), B=3)
    up = g.branch(g.valid(g.get('ActiveSky')))
    g.result(ReturnValue=V(call_on(g, sky, 'CanFall', g.get('ActiveSky')), 'Ready'))
    g.at(up)
    g.result(ReturnValue=g.yes(tier3, g.math('Greater_IntInt', A=g.get('CometUses'), B=0)))
    g.at(other)


def write_runtime(runtime):
    sky = A.load_asset(SKY)
    g = Graph(runtime, 'ExecuteSky')
    mage = controlled_owner(g)
    end_action(g, mage, g.input('Handle'))
    fresh = g.branch(g.valid(g.get('ActiveSky')))
    call_on(g, sky, 'Fall', g.get('ActiveSky'))
    g.result()
    g.at(fresh)
    none_left = g.branch(g.math('Greater_IntInt', A=g.get('CometUses'), B=0))
    g.set('CometUses', g.math('Subtract_IntInt', A=g.get('CometUses'), B=1))
    g.set('CometMap', map_runtime(g))
    g.set('ActiveSky', V(spawn(g, sky, actor_position(g, mage), mage, Item=self_value(g), Mage=mage)))
    if B.find_graph(runtime, 'PublishCometHUD'):
        g.own('PublishCometHUD')
    g.result()
    g.at(none_left)
    g.result()

    g = Graph(runtime, 'PopSkyMarks')
    g.own('PopCometRoomMarks')
    g.result()

    g = Graph(runtime, 'CleanupSky')
    gone = g.branch(g.valid(g.get('ActiveSky')))
    call_on(g, sky, 'Finish', g.get('ActiveSky'))
    g.result()
    g.at(gone)
    g.result()


def skill_rows(definition):
    icon = A.load_asset(json.loads((OUT / 'StarMoon.json').read_text(encoding='utf-8'))['art']['Icon_Sky']['texture'])
    rows = list(definition.get_editor_property('skill_definitions'))
    for row in rows:
        if str(row.get_editor_property('skill_id')) == COMET:
            row.set_editor_property('skill_display_name', '하늘이 열린다')
            row.set_editor_property('skill_description', '10초 동안 천구 정렬 상태가 되고 별똥별이 적에게 쏟아집니다(각 SP×0.4, 표식 +1). '
                                    'X를 다시 누르거나 10초가 지나면 커서 위치에 달이 떨어져 방 안 모든 적에게 SP×4.0(3m 안 1.5배), '
                                    '방 안 표식을 모두 터뜨립니다. 그 뒤 두 게이지는 0, 5초 동안 마나 자연 회복 0.')
            row.set_editor_property('skill_icon', icon)
    return rows


def runtime_phase():
    from build_merlin_spells import install_events, write_admission
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    write_runtime(runtime)
    write_admission(runtime)
    install_events(runtime)
    save_blueprint(runtime)
    definition = A.load_asset(f'{ITEMS}/MerlinStaff/DA/DA_MerlinStaff')
    definition.set_editor_property('skill_definitions', skill_rows(definition))
    save(definition)
    return dict(runtime=True)


def main():
    phase = os.getenv('MERLIN_SKY_PHASE', 'runtime')
    import build_merlin_staff as basic
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    if phase == 'assets':
        register_fields(runtime, [], {'PopSkyMarks': ({}, {})})
        return dict(success=True, phase=phase, **assets_phase())
    if phase == 'debris':
        write_debris(A.load_asset(DEBRIS))
        return dict(success=True, phase=phase)
    if phase == 'star':
        write_star(A.load_asset(STAR), runtime, basic.visual_blueprint())
        return dict(success=True, phase=phase)
    if phase == 'sky':
        write_sky(A.load_asset(SKY), runtime, basic.visual_blueprint())
        return dict(success=True, phase=phase)
    return dict(success=True, phase=phase, **runtime_phase())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / f"MerlinSky_{os.getenv('MERLIN_SKY_PHASE', 'runtime')}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
