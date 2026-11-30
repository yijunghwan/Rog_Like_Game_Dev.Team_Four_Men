"""Merlin staff 'stars and moon' - shared presentation actors (2026-11-27, Q v4 presentation + the demo effects that were
still missing in the game). Pixel effects are drawn with the existing 2x2 star / moon dust sprites (no enlarged art).

- BP_MerlinRing:  a ring of 32 dots growing from R0 to R1 px around a point or a followed actor (optional dashes, tint).
- BP_MerlinGlyph: one sprite rising over an actor and blinking out (the star / moon sign over the head).
- BP_MerlinQLine: a constellation line of 32 dots (+32 brighter dots when wide); reveal, flash and shatter (dots fall).
- BP_MerlinQNode: the big star over a linked enemy (cast-flash frames, pulsing; a flash frame during the shine).
Phases (fresh editors): MERLIN_POLISH_PHASE=assets -> ring -> glyph -> line -> node.
"""

import json
import os
import traceback

import unreal

from blueprint_tools import kind
from build_merlin_staff import (A, B, OUT, ROOT, TAG, Graph, V, actor_position, camera_basis, cdo, class_of, compile_bp,
                                fresh_blueprint, need, obj, save, save_blueprint, use_effect_material)
from build_merlin_spells import register_fields
from build_merlin_celestial import billboard, clear_events, ensure_sprite, place, sprite

RING = ROOT + '/Actors/BP_MerlinRing'
GLYPH = ROOT + '/Actors/BP_MerlinGlyph'
QLINE = ROOT + '/Actors/BP_MerlinQLine'
QNODE = ROOT + '/Actors/BP_MerlinQNode'
PIXEL = 100 / 32
RING_DOTS, LINE_DOTS = 32, 32
COLOR = unreal.BlueprintEditorLibrary.get_struct_type(unreal.load_object(None, '/Script/CoreUObject.LinearColor'))

RING_FIELDS = [('Center', 'vector', '', True), ('Follow', obj(unreal.Actor), '', True), ('ViewOwner', obj(unreal.ARPlayerCharacter), '', True),
               ('R0', 'real', '8', True), ('R1', 'real', '40', True), ('Duration', 'real', '.3', True),
               ('Dashed', 'bool', 'false', True), ('Tint', COLOR, '(R=1,G=1,B=1,A=1)', True), ('Depth', 'real', '8', True),
               ('Hold', 'bool', 'false', True), ('Started', 'real', '0', False)]
GLYPH_FIELDS = [('Sign', obj(unreal.PaperSprite), '', True), ('Follow', obj(unreal.Actor), '', True),
                ('ViewOwner', obj(unreal.ARPlayerCharacter), '', True), ('LiftPx', 'real', '40', True), ('RisePx', 'real', '6', True),
                ('Duration', 'real', '1', True), ('Started', 'real', '0', False)]
LINE_FIELDS = [('From', 'vector', '', True), ('To', 'vector', '', True), ('ViewOwner', obj(unreal.ARPlayerCharacter), '', True),
               ('Reveal', 'real', '0', False), ('Wide', 'bool', 'false', False), ('Flash', 'bool', 'false', False),
               ('Shatter', 'bool', 'false', False), ('ShatterAt', 'real', '0', False)]
NODE_FIELDS = [('ViewOwner', obj(unreal.ARPlayerCharacter), '', True), ('Frames', B.get_array_type(obj(unreal.PaperSprite)), '', False),
               ('LitAt', 'real', '0', False), ('Flash', 'bool', 'false', False)]


def assets_phase():
    made = {}
    for path, fields, comps in ((RING, RING_FIELDS, [(f'D{i}', sprite('DustMoon', 1)) for i in range(RING_DOTS)]),
                                (GLYPH, GLYPH_FIELDS, [('Art', sprite('StarBolt'))]),
                                (QLINE, LINE_FIELDS, [(f'C{i}', sprite('DustStar', 1)) for i in range(LINE_DOTS)] +
                                 [(f'W{i}', sprite('DustMoon', 1)) for i in range(LINE_DOTS)]),
                                (QNODE, NODE_FIELDS, [('Art', sprite('CastFlash', 1))])):
        bp, _ = fresh_blueprint(path, unreal.Actor)
        for name, art in comps:
            ensure_sprite(bp, name, art=art, priority=24)
        functions = {'Finish': ({'End': 'vector'}, {})} if path == QLINE else {'CenterPoint': ({}, {'Point': 'vector'})} if path == RING else {}
        register_fields(bp, fields, functions)
        use_effect_material(bp)
        compile_bp(bp)
        A.set_metadata_tag(bp, TAG, '1')
        save(bp)
        made[path.rsplit('/', 1)[1]] = True
    return made


def lifted(g, at, depth):
    return g.math('Add_VectorVector', A=at, B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=depth)))


def write_ring(bp):
    clear_events(bp)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('Started', g.now())
    for i in range(RING_DOTS):      # silver dots tinted: white, gold (1, .78, .3), violet (.7, .5, 1) ...
        comp = g.get(f'D{i}')
        g.engine('PaperSpriteComponent.SetSpriteColor', self=comp, NewColor=g.get('Tint'))
        if i % 2:
            g.engine('SceneComponent.SetVisibility', self=comp, bNewVisibility=g.no(g.get('Dashed')), bPropagateToChildren=False)
    g = Graph(bp, 'ReceiveTick', event=True)
    age = g.sub(g.now(), g.get('Started'))
    over = g.branch(g.yes(g.no(g.get('Hold')), g.ge(age, g.get('Duration'))))
    g.engine('Actor.K2_DestroyActor')
    g.at(over)
    k = g.math('FClamp', Value=g.div(age, g.math('FMax', A=g.get('Duration'), B=.01)), Min=0, Max=1)
    r = g.add(g.get('R0'), g.mul(g.sub(g.get('R1'), g.get('R0')), k))
    center = V(g.own('CenterPoint'), 'Point')
    rot, right, up = billboard(g, g.get('ViewOwner'))
    import math
    for i in range(RING_DOTS):
        a = i * 360. / RING_DOTS
        off = g.math('Add_VectorVector', A=g.math('Multiply_VectorFloat', A=right, B=g.mul(r, PIXEL * math.cos(math.radians(a)))),
                     B=g.math('Multiply_VectorFloat', A=up, B=g.mul(r, PIXEL * math.sin(math.radians(a)))))
        place(g, g.get(f'D{i}'), lifted(g, g.math('Add_VectorVector', A=center, B=off), g.get('Depth')), rot)
    # read the followed actor only when there is one (fixed rings have none)
    g = Graph(bp, 'CenterPoint')
    fixed = g.branch(g.valid(g.get('Follow')))
    g.result(Point=actor_position(g, g.get('Follow')))
    g.at(fixed)
    g.result(Point=g.get('Center'))
    save_blueprint(bp)


def write_glyph(bp):
    clear_events(bp)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('Started', g.now())
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Art'), NewSprite=g.get('Sign'))
    g = Graph(bp, 'ReceiveTick', event=True)
    age = g.sub(g.now(), g.get('Started'))
    over = g.branch(g.yes(g.valid(g.get('Follow')), g.lt(age, g.get('Duration'))))
    rot, right, up = billboard(g, g.get('ViewOwner'))
    k = g.div(age, g.math('FMax', A=g.get('Duration'), B=.01))
    lift = g.add(g.get('LiftPx'), g.mul(g.get('RisePx'), k))
    at = g.math('Add_VectorVector', A=actor_position(g, g.get('Follow')), B=g.math('Multiply_VectorFloat', A=up, B=g.mul(lift, PIXEL)))
    place(g, g.get('Art'), lifted(g, at, 12), rot)
    # blink out over the last quarter
    late = g.gt(k, .75)
    blink = g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(g.now(), 16)), B=2), B=1)
    g.engine('SceneComponent.SetVisibility', self=g.get('Art'), bNewVisibility=g.no(g.yes(late, blink)), bPropagateToChildren=False)
    g.at(over)
    g.engine('Actor.K2_DestroyActor')
    save_blueprint(bp)


def write_line(bp):
    import math
    clear_events(bp)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('To', g.get('From'))
    g = Graph(bp, 'Finish')
    g.set('To', g.input('End'))
    g.result()
    g = Graph(bp, 'ReceiveTick', event=True)
    rot, right, up = billboard(g, g.get('ViewOwner'))
    fall = g.math('FMax', A=0., B=g.sub(g.now(), g.get('ShatterAt')))
    shattering = g.get('Shatter')
    core_tint = g.math('SelectColor', A=g.math('MakeColor', R=2.2, G=2.2, B=2.2, A=1), B=g.math('MakeColor', R=1, G=1, B=1, A=1), bPickA=g.get('Flash'))
    for i in range(LINE_DOTS):
        k = i / (LINE_DOTS - 1)
        at = g.math('VLerp', A=g.get('From'), B=g.get('To'), Alpha=k)
        # shatter: each dot drifts sideways and falls with gravity (fixed per-dot drift), and blinks
        drift = ((i * 37) % 13 - 6) * 2.2
        off = g.math('SelectVector', A=g.math('Add_VectorVector', A=g.math('Multiply_VectorFloat', A=right, B=g.mul(fall, drift * PIXEL)),
                                              B=g.math('Multiply_VectorFloat', A=up, B=g.add(g.mul(fall, -10 * PIXEL), g.mul(g.mul(fall, fall), -110 * PIXEL)))),
                     B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=0)), bPickA=shattering)
        dot = lifted(g, g.math('Add_VectorVector', A=at, B=off), 10)
        shown = g.math('LessEqual_DoubleDouble', A=k, B=g.get('Reveal'))
        blink = g.yes(shattering, g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=g.math('Add_IntInt', A=g.math('FFloor', A=g.mul(g.now(), 20)), B=i), B=3), B=0))
        place(g, g.get(f'C{i}'), dot, rot)
        g.engine('SceneComponent.SetVisibility', self=g.get(f'C{i}'), bNewVisibility=g.yes(shown, g.no(blink)), bPropagateToChildren=False)
        g.engine('PaperSpriteComponent.SetSpriteColor', self=g.get(f'C{i}'), NewColor=core_tint)
        wide_at = g.math('Add_VectorVector', A=dot, B=g.math('Multiply_VectorFloat', A=up, B=PIXEL))
        place(g, g.get(f'W{i}'), lifted(g, wide_at, .2), rot)
        g.engine('SceneComponent.SetVisibility', self=g.get(f'W{i}'), bNewVisibility=g.yes(g.yes(shown, g.get('Wide')), g.no(shattering)),
                 bPropagateToChildren=False)
        g.engine('PaperSpriteComponent.SetSpriteColor', self=g.get(f'W{i}'), NewColor=core_tint)
    save_blueprint(bp)


def write_node(bp):
    clear_events(bp)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('LitAt', g.now())
    g = Graph(bp, 'ReceiveTick', event=True)
    rot, _, _ = billboard(g, g.get('ViewOwner'))
    place(g, g.get('Art'), lifted(g, actor_position(g), 14), rot)
    pulse = g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(g.sub(g.now(), g.get('LitAt')), 10)), B=2)
    frame = g.math('SelectInt', A=2, B=pulse, bPickA=g.get('Flash'))
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Art'), NewSprite=g.arrayget(g.get('Frames'), frame))
    save_blueprint(bp)
    d = cdo(bp)
    d.set_editor_property('Frames', [sprite('CastFlash', i) for i in range(3)])
    save(bp)


def main():
    phase = os.getenv('MERLIN_POLISH_PHASE', 'assets')
    if phase == 'assets':
        return dict(success=True, phase=phase, **assets_phase())
    fn = dict(ring=(RING, write_ring), glyph=(GLYPH, write_glyph), line=(QLINE, write_line), node=(QNODE, write_node))[phase]
    fn[1](A.load_asset(fn[0]))
    return dict(success=True, phase=phase)


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / f"MerlinPolish_{os.getenv('MERLIN_POLISH_PHASE', 'assets')}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()


# ---------------------------------------------------------------- spawn helpers used by the skill scripts
def spawn_ring(g, owner, r0, r1, duration, rgb=(1, 1, 1), at=None, follow=None, dashed=False, depth=8., hold=False):
    from build_merlin_staff import spawn
    color = g.math('MakeColor', R=rgb[0], G=rgb[1], B=rgb[2], A=1)
    where = at if at is not None else actor_position(g, follow)
    params = dict(Center=where, ViewOwner=owner, R0=r0, R1=r1, Duration=duration, Dashed=dashed, Tint=color, Depth=depth, Hold=hold)
    if follow is not None:
        params['Follow'] = follow
    return V(spawn(g, A.load_asset(RING), where, owner, **params))


def spawn_glyph(g, owner, follow, sign, lift=40., rise=6., duration=1.):
    from build_merlin_staff import spawn
    return V(spawn(g, A.load_asset(GLYPH), actor_position(g, follow), owner, Sign=sign, Follow=follow, ViewOwner=owner,
                   LiftPx=lift, RisePx=rise, Duration=duration))


GOLD_RGB, SILVER_RGB, WHITE_RGB, VIOLET_RGB = (1., .78, .3), (.72, .82, 1.), (1.6, 1.6, 1.6), (.7, .45, 1.)
