"""Merlin staff held in the hand at all times (2026-11-27 playtest #6), the way Excalibur's sword is held.

Like BP_Excalibur_Visual, the weapon itself spawns a separate actor that draws the plain staff image (S_Staff of the
current tier, pivot at the grip 16,37) in the player's hand, rotated, in front of or behind the body. The player Blueprint
and the shared body animation system are only read, never changed.

v3 (2026-11-27, user: "turn exactly like the sword"): the hold is Excalibur's idle hold, unchanged: the body facing
as a screen angle turned at 900 deg/s, hand point (-10, 6) px turned with it, the staff tilted -60 deg from the aim with
the sword's 8 fps wobble, in front of the body for angles in [-157.5, 22.5). A 4x4 grip hand closes over the grip.
The artist's ActionFrames.json hold data is still stored on the actor (IdleHand/RunHand/...) but no longer drives it.

Hold data comes from the artist's ActionFrames.json (Idle / Run, 8 directions: hand point in the 96 px composite cell,
staff angle in degrees clockwise from straight up, BehindBody). The direction is the body facing the player already
draws (GetBodyFacingDirection: roll direction while rolling, movement, then aim). Idle sways +-1.9 deg over 3 s, running
+-3.4 deg over 0.67 s, matching the artist's frame ranges.
The held staff hides while a staff attack/cast pose plays (the pose art already contains the staff: RequestActive) and
when the body is dead. Rolling keeps it.

Run in fresh editors: declarations (MERLIN_HELD_PHASE=declare), the held-staff actor (MERLIN_HELD_PHASE=actor), then
graphs (no variable).
"""

import json
import math
import os
import traceback

import unreal

from blueprint_tools import kind
from build_merlin_staff import (
    A, ART, B, OUT, PROJECT, ROOT, Graph, V, actor_position, add_component, add_variable, camera_basis, cdo, class_of,
    compile_bp, controlled_owner, fresh_blueprint, need, obj, pin, put, save, save_blueprint, screen_index, self_value,
    spawn,
)
from build_merlin_spells import register_fields

HELD = ROOT + '/Actors/BP_MerlinHeldStaff'
PLAYER = '/Game/Game/Objects/Characters/Player/BP_Player_Pixel'
FRAMES = PROJECT / 'ArtSource/Items/Weapons/MerlinStaff/Production/20261126/StaffAndPlayerActions/FixedScale/ActionFrames.json'
STAGES = ('Oak', 'CrystalCave', 'Merlin')
PIXEL = 100 / 32                 # cm per art pixel (1 m = 32 px)
BODY_CENTER = 48                 # EquippedBodyTopLeft 32 + BodyCell 32 / 2, in the 96 px composite cell
DEPTH = 2.                       # cm toward (front) or away from (behind) the camera, relative to the body sprite
FRONT_PRIORITY, BACK_PRIORITY = 6, -4
IDLE_SWAY, IDLE_PERIOD, RUN_SWAY, RUN_PERIOD = 1.9, 3., 3.4, 8 / 12
MOVING_SPEED = 20.               # cm/s
TURN_SPEED = 900.                # deg/s, Excalibur's idle turn speed (IdleTurnSpeed)
HAND_LIFT = .05                  # cm in front of the staff
# v4 (2026-11-27, user choice C): hold the middle of the staff and keep the hand on the body outline.
STAFF_PIVOT_Y, GRIP_POINT_Y = 37, 31   # S_Staff pivot (shared with the pickup) / where the hand holds (visible 2..61)
HAND_REACH = .6                  # x the sword's hand distance (-10, 6) px
TILT_WOBBLE = 1.0313240312354817  # Excalibur ResetIdle: tilt = -60 + this x wobble
GRIP_HAND = PROJECT / 'ArtSource/Items/Weapons/MerlinStaff/Production/20261126/StaffAndPlayerActions/PlayerBody/GripHand_4x4.png'


def hold_data():
    """Per direction (N, NE, E, SE, S, SW, W, NW): hand offset from the body centre in art pixels, mean angle, behind."""
    data = json.loads(FRAMES.read_text(encoding='utf-8'))
    need(data['Directions'] == ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'], 'Direction order')
    out = {}
    for clip in ('Idle', 'Run'):
        hands, angles, behind = [], [], []
        for direction in data['Directions']:
            frames = data['Clips'][clip]['Directions'][direction]
            hx = sum(f['Hand'][0] for f in frames) / len(frames)
            hy = sum(f['Hand'][1] for f in frames) / len(frames)
            hands.append((round(hx - BODY_CENTER, 2), round(hy - BODY_CENTER, 2)))
            lo, hi = min(f['Angle'] for f in frames), max(f['Angle'] for f in frames)
            angles.append(round((lo + hi) / 2, 2))
            behind.append(bool(frames[0]['BehindBody']))
        out[clip] = dict(hands=hands, angles=angles, behind=behind)
    need(out['Idle']['behind'] == out['Run']['behind'], 'Idle/Run agree on behind-body')
    return out


def cast_player(g, value):
    """Checked cast to the pixel player (read-only use of its body state)."""
    player = class_of(A.load_asset(PLAYER))
    node = g.ed.create_node_from_name('Utilities|Casting|CastToActor', unreal.Vector2D(), [])
    need(node and g.ed.retarget_node_class(node, unreal.Actor.static_class(), player), 'Cast to pixel player')
    put(node, 'Object', value)
    need(g.cursor.handle().try_create_connection(pin(node, 'execute')), 'Run pixel player cast')
    converted = next(p for p in node.list_all_pins() if str(p.get_pin_name()).startswith('As'))
    g.at(V(node, 'then'))
    return V(node, str(converted.get_pin_name())), player


def member(g, value, name, klass_path):
    return V(g.node(g.ed.add_get_member_variable_node(name, klass_path), self=value), name)


def grip_hand_sprite():
    """The 4x4 hand that closes over the grip (same idea as Excalibur's S_excalibur_idle_hand_4x4)."""
    import import_merlin_staff as art
    folder = ART + '/Held'
    texture = art.texture(GRIP_HAND, folder + '/Textures', 'T_GripHand')
    return art.sprite(folder + '/Sprites', 'GripHand', texture, (4, 4), (0, 0), (2, 2),
                      A.load_asset(art.MATERIAL_PATH))


def held_blueprint(runtime):
    bp, created = fresh_blueprint(HELD, unreal.Actor)
    if created:
        component = add_component(bp, 'Staff', unreal.PaperSpriteComponent)
        component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    hand_sprite = grip_hand_sprite()
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    parts = [str(lib.get_variable_name(lib.get_data(h))) for h in sub.k2_gather_subobject_data_for_blueprint(bp)]
    if 'Hand' not in parts:
        component = add_component(bp, 'Hand', unreal.PaperSpriteComponent)
        component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        component.set_sprite(hand_sprite)
    names = [str(n) for n in B.list_member_variable_names(bp)]
    for name, typ, default, exposed in (
            ('Item', obj(class_of(runtime)), '', True), ('Mage', obj(unreal.ARPlayerCharacter), '', True),
            ('StaffSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
            ('IdleHand', kind('array:vector'), '', False), ('RunHand', kind('array:vector'), '', False),
            ('IdleAngle', kind('array:real'), '', False), ('RunAngle', kind('array:real'), '', False),
            ('Behind', kind('array:bool'), '', False),
            ('ShownAngle', 'real', '0', False), ('ShownAt', 'real', '0', False), ('ShownReady', 'bool', 'false', False)):
        if name not in names:
            add_variable(bp, name, typ, default, spawn=exposed)
    compile_bp(bp)
    item_class = class_of(runtime).get_path_name()
    # Rebuilds start from an empty event graph (only this script authors it).
    from blueprint_tools import G
    events = G.get_graph_editor(B.find_event_graph(bp))
    events.remove_nodes([n for n in events.list_all_nodes() if n.get_class().get_name() != 'K2Node_Event'])

    g = Graph(bp, 'ReceiveTick', event=True)
    g.branch(g.yes(g.valid(g.get('Mage')), g.valid(g.get('Item'))))
    player, player_class = cast_player(g, g.get('Mage'))
    path = player_class.get_path_name()
    hidden = g.either(member(g, player, 'RequestActive', path), member(g, player, 'BodyDead', path))
    for part in ('Staff', 'Hand'):
        g.engine('SceneComponent.SetVisibility', self=g.get(part), bNewVisibility=g.no(hidden), bPropagateToChildren=False)
    g.branch(g.no(hidden))
    # v3 (2026-11-27): exactly Excalibur's idle hold (BP_Excalibur_Visual ResetIdle / UpdateSmoothedIdleAngle /
    # UpdateBlade), so the staff turns with the mouse the same way the sword does.
    # 1) Screen angle of the body facing (0 = right, 90 = down), 90 when there is no facing.
    facing = V(g.call(path + '.GetBodyFacingDirection', self=player), 'Direction')
    right, up = camera_basis(g, g.get('Mage'))
    sx = g.math('Dot_VectorVector', A=right, B=facing)
    sy = g.mul(g.math('Dot_VectorVector', A=up, B=facing), -1)
    target = g.math('SelectFloat', A=g.math('DegAtan2', Y=sy, X=sx), B=90,
                    bPickA=g.gt(g.add(g.mul(sx, sx), g.mul(sy, sy)), .000001))
    # 2) Smoothed turn, IdleTurnSpeed 900 deg/s; snaps when not ready or after a gap over 0.2 s.
    now = g.now()
    dt = g.sub(now, g.get('ShownAt'))
    reset = g.either(g.no(g.get('ShownReady')), g.gt(dt, .2))
    limit = g.mul(TURN_SPEED, g.math('FClamp', Value=dt, Min=0, Max=.2))
    step = g.math('FClamp', Value=g.math('NormalizeAxis', Angle=g.sub(target, g.get('ShownAngle'))),
                  Min=g.mul(limit, -1), Max=limit)
    turned = g.math('NormalizeAxis', Angle=g.add(g.get('ShownAngle'), step))
    g.set('ShownAngle', g.math('SelectFloat', A=target, B=turned, bPickA=reset))
    g.set('ShownAt', now)
    g.set('ShownReady', True)
    angle = g.get('ShownAngle')
    # 3) Hand point (-10, 6) px with an 8 fps wobble, turned by the angle; weapon tilted -60 deg from the aim.
    delta = g.sub(angle, 90)
    c, s = g.math('DegCos', A=delta), g.math('DegSin', A=delta)
    frame = g.math('Conv_IntToDouble', InInt=g.math('FTrunc', A=g.mul(now, 8)))
    wobble = g.math('DegSin', A=g.mul(frame, 15))
    # v4 (user choice C): the sword's hand point scaled to HAND_REACH, so the hand sits on the body outline.
    bx = g.mul(g.sub(-10, g.mul(.3, wobble)), HAND_REACH)
    by = g.mul(g.add(6, g.mul(.5, wobble)), HAND_REACH)
    hx = g.sub(g.mul(c, bx), g.mul(s, by))            # screen right, art pixels
    hy = g.add(g.mul(s, bx), g.mul(c, by))            # screen down, art pixels
    yaw_offset = g.add(g.add(-60, g.mul(TILT_WOBBLE, wobble)), delta)   # = SwordAngle - 90
    # 4) Same transform as the sword's Blade: actor at the player, actor yaw = camera yaw, relative (0, yaw, -90).
    camera = V(g.api('ARPlayerCharacter.GetTopDownCamera', self=g.get('Mage')))
    camera_yaw = V(g.engine('KismetMathLibrary.BreakRotator',
                            InRot=V(g.engine('SceneComponent.K2_GetComponentRotation', self=camera))), 'Yaw')
    rotation = g.math('ComposeRotators', A=g.math('MakeRotator', Roll=-90, Pitch=0, Yaw=yaw_offset),
                      B=g.math('MakeRotator', Roll=0, Pitch=0, Yaw=camera_yaw))
    front = g.yes(g.ge(angle, -157.5), g.lt(angle, 22.5))     # Excalibur IdleGripFront
    body = member(g, g.get('Mage'), 'Sprite', '/Script/Paper2D.PaperCharacter')
    body_z = V(g.engine('KismetMathLibrary.BreakVector', InVec=V(g.engine('SceneComponent.K2_GetComponentLocation', self=body))), 'Z')
    base = g.engine('KismetMathLibrary.BreakVector', InVec=actor_position(g, g.get('Mage')))
    offset = g.math('Add_VectorVector', A=g.math('Multiply_VectorFloat', A=right, B=g.mul(hx, PIXEL)),
                    B=g.math('Multiply_VectorFloat', A=up, B=g.mul(hy, -PIXEL)))
    split = g.engine('KismetMathLibrary.BreakVector', InVec=offset)
    at = V(g.engine('KismetMathLibrary.MakeVector', X=g.add(V(base, 'X'), V(split, 'X')), Y=g.add(V(base, 'Y'), V(split, 'Y')),
                    Z=g.add(body_z, g.math('SelectFloat', A=DEPTH, B=-DEPTH, bPickA=front))))
    # v4 (user choice C): the hand holds the middle of the staff (GRIP_POINT) instead of the sprite pivot (16,37):
    # slide the staff along its own axis so that point lands in the hand. S_Staff is shared with the pickup, so its
    # pivot stays.
    axis = g.math('GetUpVector', InRot=rotation)                 # image up = toward the staff head
    staff_at = g.math('Subtract_VectorVector', A=at, B=g.math('Multiply_VectorFloat', A=axis, B=(STAFF_PIVOT_Y - GRIP_POINT_Y) * PIXEL))
    g.engine('SceneComponent.K2_SetWorldLocationAndRotation', self=g.get('Staff'), NewLocation=staff_at, NewRotation=rotation,
             bSweep=False, bTeleport=True)
    priority = g.math('SelectInt', A=FRONT_PRIORITY, B=BACK_PRIORITY, bPickA=front)
    g.engine('PrimitiveComponent.SetTranslucentSortPriority', self=g.get('Staff'), NewTranslucentSortPriority=priority)
    # The hand closes over the grip, just in front of the staff (Excalibur: hand +0.05 cm, priority +1).
    hand_at = g.math('Add_VectorVector', A=at, B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=HAND_LIFT)))
    g.engine('SceneComponent.K2_SetWorldLocationAndRotation', self=g.get('Hand'), NewLocation=hand_at, NewRotation=rotation,
             bSweep=False, bTeleport=True)
    g.engine('PrimitiveComponent.SetTranslucentSortPriority', self=g.get('Hand'),
             NewTranslucentSortPriority=g.math('Add_IntInt', A=priority, B=1))
    tier = member(g, g.get('Item'), 'Tier', item_class)
    sprite = g.arrayget(g.get('StaffSprites'), g.math('Clamp', Value=g.math('Subtract_IntInt', A=tier, B=1), Min=0, Max=2))
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Staff'), NewSprite=sprite)
    save_blueprint(bp)

    data = hold_data()
    sprites = [A.load_asset(f'{ART}/{stage}/Sprites/S_Staff') for stage in STAGES]
    need(all(sprites), 'Staff sprites')
    defaults = cdo(bp)
    # Place the staff after the player has moved this frame, or it trails the body by a frame while running.
    tick = defaults.get_editor_property('primary_actor_tick')
    tick.set_editor_property('tick_group', unreal.TickingGroup.TG_POST_UPDATE_WORK)
    defaults.set_editor_property('primary_actor_tick', tick)
    defaults.set_editor_property('StaffSprites', sprites)
    for clip in ('Idle', 'Run'):
        defaults.set_editor_property(clip + 'Hand', [unreal.Vector(x, y, 0) for x, y in data[clip]['hands']])
        defaults.set_editor_property(clip + 'Angle', data[clip]['angles'])
    defaults.set_editor_property('Behind', data['Idle']['behind'])
    save(bp)
    return bp, data


def write_runtime(runtime, held):
    g = Graph(runtime, 'SpawnHeldStaff')
    mage = controlled_owner(g)
    exists = g.branch(g.yes(g.no(g.valid(g.get('HeldStaff'))), g.valid(mage)))
    g.set('HeldStaff', V(spawn(g, held, actor_position(g, mage), mage, Item=self_value(g), Mage=mage)))
    g.result()
    g.at(exists)
    g.result()

    g = Graph(runtime, 'RemoveHeldStaff')
    gone = g.branch(g.valid(g.get('HeldStaff')))
    g.engine('Actor.K2_DestroyActor', self=g.get('HeldStaff'))
    g.result()
    g.at(gone)
    g.result()


def main():
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    need(runtime and B.find_graph(runtime, 'InitHand'), 'Existing Merlin runtime with the v9 hand')
    phase = os.getenv('MERLIN_HELD_PHASE', 'graphs')
    if phase == 'declare':
        register_fields(runtime, [('HeldStaff', obj(unreal.Actor), '', False)],
                        {'SpawnHeldStaff': ({}, {}), 'RemoveHeldStaff': ({}, {})})
        save(runtime)
        return dict(success=True, phase='declare')
    if phase == 'actor':
        bp, data = held_blueprint(runtime)
        return dict(success=True, phase='actor', held=bp.get_path_name(), hold=data)
    held = A.load_asset(HELD)
    need(held, 'Held staff actor (run MERLIN_HELD_PHASE=actor first)')
    import build_merlin_hand as hand
    from build_merlin_spells import install_events
    write_runtime(runtime, held)
    hand.write_hand(runtime)      # InitHand also spawns the held staff
    install_events(runtime)       # unregister also removes it
    save_blueprint(runtime)
    return dict(success=True, phase='graphs')


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / 'MerlinHeld.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
