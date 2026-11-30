"""Merlin staff 'stars and moon' - Q = constellation (2026-11-27, user choice A; replaces Prophecy Realized).

Q (tier 2+, 8 s, 20 MP; 16 at 100 library stacks, paid by the runtime since 2026-11-28): every marked enemy in the current room is linked into a constellation, nearest
first starting from the caster. Every 0.08 s the next gold line is drawn (BP_MerlinStarLink) and that enemy's mark
detonates (the existing PopMark; 3+ marks still stun 0.5 s) with a star burst. Detonations are stronger with more
linked enemies (+10% per linked enemy), and enemies a line passes through (not linked) take SP x0.3 once.
The marks themselves are now rows of gold star points (1..5 of the cap) instead of the purple runes.
The prophecy script and art stay, unused. Phases (fresh editors): MERLIN_Q_PHASE=assets -> actor -> runtime.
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
from build_merlin_spells import (actor_loop, call_on, can_damage, cast_to, end_action, get_owner, library_mana, map_runtime,
                                 register_fields, set_local, source)
from build_merlin_prophecy import MARK, PROPHECY, array_loop, external
from build_merlin_celestial import billboard, clear_events, flip, place
from build_merlin_starbolt import LINK
from build_merlin_polish import QLINE, QNODE, spawn_ring, GOLD_RGB, WHITE_RGB

CONSTELLATION = ROOT + '/Actors/BP_MerlinConstellation'
# Q_V4 presentation (2026-11-27): cast, draw, shine, detonate, shatter
CAST, SEG, SHINE, DET, SHATTER, FLASH = .15, .1, .28, .07, .45, .07
NIGHT = .32
LIGHTING = ROOT + '/Actors/BP_MerlinCometLighting'
LINE_COEFFICIENT, PER_LINK = .3, .1
LINE_RADIUS = 30.
MANA = 20.


def fields(runtime, mark):
    return [
        ('Item', obj(class_of(runtime)), '', True), ('Mage', obj(unreal.ARPlayerCharacter), '', True),
        ('Marks', B.get_array_type(obj(class_of(mark))), '', True),
        ('Chain', B.get_array_type(obj(class_of(mark))), '', False), ('Points', kind('array:vector'), '', False),
        ('Linked', B.get_array_type(obj(unreal.Actor)), '', False), ('Hit', B.get_array_type(obj(unreal.Actor)), '', False),
        ('Start', 'vector', '', False), ('Next', 'int', '0', False), ('Began', 'real', '0', False),
        ('StarClip', 'flipbook', '', False),
        ('Lines', B.get_array_type(obj(class_of(A.load_asset(QLINE)))), '', False),
        ('Nodes', B.get_array_type(obj(class_of(A.load_asset(QNODE)))), '', False),
        ('Light', obj(class_of(A.load_asset(LIGHTING))), '', False), ('Arrived', 'int', '0', False), ('Detonated', 'int', '0', False),
        ('Shone', 'bool', 'false', False), ('Ended', 'bool', 'false', False), ('SparkAt', 'real', '0', False),
        ('SparkClip', 'flipbook', '', False), ('CastClip', 'flipbook', '', False), ('CrossClip', 'flipbook', '', False),
    ]


FUNCTIONS = {'Order': ({}, {}), 'Advance': ({}, {}), 'Strike': ({'Index': 'int'}, {}),
             'LineHits': ({'From': 'vector', 'To': 'vector'}, {}), 'Arrive': ({'Index': 'int'}, {}), 'Detonate': ({'Index': 'int'}, {}),
             'Shine': ({}, {}), 'Unflash': ({}, {}), 'Shatter': ({}, {}), 'Draw': ({'Elapsed': 'real'}, {}), 'Dim': ({'Strength': 'real'}, {}),
             'Cleanup': ({}, {}), 'SegmentStart': ({'Index': 'int'}, {'Point': 'vector'})}


def assets_phase():
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    mark = A.load_asset(MARK)
    bp, _ = fresh_blueprint(CONSTELLATION, unreal.Actor)
    from build_merlin_celestial import ensure_sprite, sprite
    ensure_sprite(bp, 'Mote', art=sprite('StarBolt'), priority=26)
    register_fields(bp, fields(runtime, mark), FUNCTIONS)
    use_effect_material(bp)
    compile_bp(bp)
    A.set_metadata_tag(bp, TAG, '1')
    save(bp)
    register_fields(runtime, [], {'ExecuteConstellation': ({'Handle': 'ARActionHandle'}, {})})
    save(runtime)
    # marks: rows of gold star points (same order as the rune clips: caps 3/4/5, counts 1..cap)
    import build_merlin_spells as spells
    clear_events(mark)
    spells.mark_blueprint()
    mark = A.load_asset(MARK)
    clips = [flip(f'Mark{cap}_{count}') for cap in (3, 4, 5) for count in range(1, cap + 1)]
    need(all(clips) and len(clips) == 12, 'Star-point mark flipbooks')
    cdo(mark).set_editor_property('RuneClips', clips)
    save(mark)
    return dict(constellation=bp.get_path_name(), mark_clips=len(clips))


def write_actor(bp, runtime, visual):
    from create_relic_projectile_batch import enemy_trace
    mark = A.load_asset(MARK)
    link = A.load_asset(LINK)
    mark_cls = class_of(mark)
    clear_events(bp)
    lighting = A.load_asset(LIGHTING)
    line_bp, node_bp = A.load_asset(QLINE), A.load_asset(QNODE)
    line_cls, node_cls = class_of(line_bp).get_path_name(), class_of(node_bp).get_path_name()
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('Began', g.now())
    _, up0 = camera_basis(g, g.get('Mage'))
    g.set('Start', g.math('Add_VectorVector', A=actor_position(g, g.get('Mage')), B=g.math('Multiply_VectorFloat', A=up0, B=26 * 100 / 32)))
    g.own('Order')
    # ① cast: staff flash, two gold rings, the room starts to dim
    right0, _ = camera_basis(g, g.get('Mage'))
    effect(g, visual, g.get('Start'), g.get('Mage'), g.get('CastClip'), right0, Layer=10)
    spawn_ring(g, g.get('Mage'), 8, 70, .3, GOLD_RGB, follow=g.get('Mage'))
    spawn_ring(g, g.get('Mage'), 6, 58, .3, (1.3, 1.1, .6), follow=g.get('Mage'))
    g.set('Light', V(spawn(g, lighting, actor_position(g, g.get('Mage')), g.get('Mage'))))
    # one hidden line per link, revealed while it is drawn
    loop_count = V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=g.get('Points')))
    loop = g.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop')
    from blueprint_tools import put
    put(loop, 'FirstIndex', V(g.engine('KismetSystemLibrary.MakeLiteralInt', Value=0)))
    put(loop, 'LastIndex', g.math('Subtract_IntInt', A=loop_count, B=1))
    need(g.cursor.handle().try_create_connection(pin(loop, 'execute')), 'Line loop')
    g.at(V(loop, 'LoopBody'))
    from_ = V(g.own('SegmentStart', Index=V(loop, 'Index')), 'Point')
    line = V(spawn(g, line_bp, from_, g.get('Mage'), From=from_, ViewOwner=g.get('Mage')))
    g.call(line_cls + '.Finish', self=line, End=g.arrayget(g.get('Points'), V(loop, 'Index')))
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Lines'), NewItem=line)
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('Advance')

    g = Graph(bp, 'SegmentStart')
    i = g.input('Index')
    g.result(Point=g.math('SelectVector', A=g.get('Start'), B=g.arrayget(g.get('Points'), g.math('Max', A=g.math('Subtract_IntInt', A=i, B=1), B=0)),
                          bPickA=g.math('EqualEqual_IntInt', A=i, B=0)))

    g = Graph(bp, 'Dim')
    gone = g.branch(g.valid(g.get('Light')))
    g.call(class_of(lighting).get_path_name() + '.SetLight', self=g.get('Light'), Tint=g.math('MakeColor', R=.05, G=.04, B=.14, A=1),
           Radius=-1, Strength=g.input('Strength'))
    g.engine('Actor.K2_SetActorLocation', self=g.get('Light'), NewLocation=actor_position(g, g.get('Mage')), bSweep=False, bTeleport=True)
    g.result()
    g.at(gone)
    g.result()

    # ② drawing: the growing line, the travelling mote and sparkles behind it
    g = Graph(bp, 'Draw')
    n = g.math('Conv_IntToDouble', InInt=V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=g.get('Points'))))
    t = g.sub(g.input('Elapsed'), CAST)
    drawing = g.yes(g.ge(t, 0), g.lt(t, g.mul(n, SEG)))
    g.engine('SceneComponent.SetVisibility', self=g.get('Mote'), bNewVisibility=drawing, bPropagateToChildren=False)
    idle = g.branch(drawing)
    index = g.math('FFloor', A=g.div(t, SEG))
    k = g.math('FClamp', Value=g.sub(g.div(t, SEG), g.math('Conv_IntToDouble', InInt=index)), Min=0, Max=1)
    line = g.arrayget(g.get('Lines'), index)
    g.node(g.ed.add_set_member_variable_node('Reveal', line_cls), self=line, Reveal=k)
    a = V(g.own('SegmentStart', Index=index), 'Point')
    b = g.arrayget(g.get('Points'), index)
    at = g.math('VLerp', A=a, B=b, Alpha=k)
    rot, right, _ = billboard(g, g.get('Mage'))
    place(g, g.get('Mote'), g.math('Add_VectorVector', A=at, B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=14))), rot)
    no_spark = g.branch(g.gt(g.sub(g.now(), g.get('SparkAt')), .03))
    g.set('SparkAt', g.now())
    jitter = V(g.engine('KismetMathLibrary.MakeVector', X=g.math('RandomFloatInRange', Min=-9, Max=9), Y=g.math('RandomFloatInRange', Min=-9, Max=9), Z=0))
    effect(g, visual, g.math('Add_VectorVector', A=at, B=jitter), g.get('Mage'), g.get('SparkClip'), right, Layer=9)
    g.result()
    g.at(no_spark)
    g.result()
    g.at(idle)
    g.result()

    g = Graph(bp, 'Advance')
    gone = g.branch(g.valid(g.get('Mage')))
    total = V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=g.get('Points')))
    n = g.math('Conv_IntToDouble', InInt=total)
    t = g.sub(g.now(), g.get('Began'))
    drawn = g.add(CAST, g.mul(n, SEG))
    det0 = g.add(drawn, SHINE)
    over = g.add(g.add(det0, g.mul(n, DET)), .12)
    # dimming: up over the cast, held, then lifted over 0.3 s after the shatter starts
    lift = g.math('FClamp', Value=g.div(g.sub(t, over), .3), Min=0, Max=1)
    g.own('Dim', Strength=g.mul(NIGHT, g.mul(g.math('FMin', A=1., B=g.div(t, CAST)), g.sub(1., lift))))
    g.own('Draw', Elapsed=t)
    arrive = g.branch(g.yes(g.math('Less_IntInt', A=g.get('Arrived'), B=total),
                            g.ge(t, g.add(CAST, g.mul(SEG, g.math('Conv_IntToDouble', InInt=g.math('Add_IntInt', A=g.get('Arrived'), B=1)))))))
    g.own('Arrive', Index=g.get('Arrived'))
    g.set('Arrived', g.math('Add_IntInt', A=g.get('Arrived'), B=1))
    g.result()
    g.at(arrive)
    shine = g.branch(g.yes(g.no(g.get('Shone')), g.ge(t, drawn)))
    g.own('Shine')
    g.result()
    g.at(shine)
    unflash = g.branch(g.yes(g.get('Shone'), g.yes(g.ge(t, g.add(drawn, FLASH)), g.lt(t, g.add(drawn, FLASH + .05)))))
    g.own('Unflash')
    g.result()
    g.at(unflash)
    detonate = g.branch(g.yes(g.math('Less_IntInt', A=g.get('Detonated'), B=total),
                              g.ge(t, g.add(det0, g.mul(DET, g.math('Conv_IntToDouble', InInt=g.get('Detonated')))))))
    g.own('Detonate', Index=g.get('Detonated'))
    g.set('Detonated', g.math('Add_IntInt', A=g.get('Detonated'), B=1))
    g.result()
    g.at(detonate)
    shatter = g.branch(g.yes(g.no(g.get('Ended')), g.ge(t, over)))
    g.own('Shatter')
    g.result()
    g.at(shatter)
    finished = g.branch(g.ge(t, g.add(over, SHATTER)))
    g.own('Cleanup')
    g.result()
    g.at(finished)
    g.result()
    g.at(gone)
    g.own('Cleanup')
    g.result()

    # arrival: the big star over the enemy, a white ring, the mark goes into it, the line hits who it passes through
    g = Graph(bp, 'Arrive')
    i = g.input('Index')
    to = g.arrayget(g.get('Points'), i)
    g.node(g.ed.add_set_member_variable_node('Reveal', line_cls), self=g.arrayget(g.get('Lines'), i), Reveal=1.)
    node = V(spawn(g, node_bp, g.math('Add_VectorVector', A=to, B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=0))), g.get('Mage'),
                   ViewOwner=g.get('Mage')))
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Nodes'), NewItem=node)
    spawn_ring(g, g.get('Mage'), 4, 18, .2, WHITE_RGB, at=to, depth=16)
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(A.load_asset(ROOT + '/Actors/BP_MerlinShakeLight')))
    g.own('LineHits', From=V(g.own('SegmentStart', Index=i), 'Point'), To=to)
    rune = g.arrayget(g.get('Chain'), i)
    skip = g.branch(g.valid(rune))
    g.engine('Actor.SetActorHiddenInGame', self=rune, bNewHidden=True)
    g.result()
    g.at(skip)
    g.result()

    # ③ shine: every line widens and flashes, the nodes flash, a star burst at the centre
    g = Graph(bp, 'Shine')
    g.set('Shone', True)
    line, done = array_loop(g, g.get('Lines'))
    g.node(g.ed.add_set_member_variable_node('Wide', line_cls), self=line, Wide=True)
    g.node(g.ed.add_set_member_variable_node('Flash', line_cls), self=line, Flash=True)
    g.at(done)
    node, done = array_loop(g, g.get('Nodes'))
    g.branch(g.valid(node))
    g.node(g.ed.add_set_member_variable_node('Flash', node_cls), self=node, Flash=True)
    g.at(done)
    total = V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=g.get('Points')))
    last = g.arrayget(g.get('Points'), g.math('Subtract_IntInt', A=total, B=1))
    centre = g.math('VLerp', A=g.arrayget(g.get('Points'), 0), B=last, Alpha=.5)
    right, _ = camera_basis(g, g.get('Mage'))
    effect(g, visual, centre, g.get('Mage'), g.get('StarClip'), right, Layer=12)
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(A.load_asset(ROOT + '/Actors/BP_MerlinShakeLight')))
    g.result()

    g = Graph(bp, 'Unflash')
    line, done = array_loop(g, g.get('Lines'))
    g.node(g.ed.add_set_member_variable_node('Flash', line_cls), self=line, Flash=False)
    g.at(done)
    node, done = array_loop(g, g.get('Nodes'))
    g.branch(g.valid(node))
    g.node(g.ed.add_set_member_variable_node('Flash', node_cls), self=node, Flash=False)
    g.at(done)
    g.result()

    # ⑤ shatter: the lines fall apart as dust
    g = Graph(bp, 'Shatter')
    g.set('Ended', True)
    line, done = array_loop(g, g.get('Lines'))
    g.node(g.ed.add_set_member_variable_node('ShatterAt', line_cls), self=line, ShatterAt=g.now())
    g.node(g.ed.add_set_member_variable_node('Shatter', line_cls), self=line, Shatter=True)
    g.at(done)
    g.result()

    g = Graph(bp, 'Cleanup')
    line, done = array_loop(g, g.get('Lines'))
    g.engine('Actor.K2_DestroyActor', self=line)
    g.at(done)
    node, done = array_loop(g, g.get('Nodes'))
    g.branch(g.valid(node))
    g.engine('Actor.K2_DestroyActor', self=node)
    g.at(done)
    lit = g.branch(g.valid(g.get('Light')))
    g.engine('Actor.K2_DestroyActor', self=g.get('Light'))
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(lit)
    g.engine('Actor.K2_DestroyActor')
    g.result()

    # Nearest-neighbour chain from the caster.
    g = Graph(bp, 'Order')
    g.ed.add_local_variable('Remaining', kind(B.get_array_type(obj(mark_cls))))
    remaining = lambda: V(g.node(g.ed.add_get_local_variable_node('Remaining')), 'Remaining')
    g.node(g.ed.add_set_local_variable_node('Remaining'), Remaining=g.get('Marks'))
    set_local(g, 'From', 'vector', g.get('Start'))
    count = V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=g.get('Marks')))
    loop = g.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop')
    from blueprint_tools import put
    put(loop, 'FirstIndex', V(g.engine('KismetSystemLibrary.MakeLiteralInt', Value=0)))
    put(loop, 'LastIndex', g.math('Subtract_IntInt', A=count, B=1))
    need(g.cursor.handle().try_create_connection(pin(loop, 'execute')), 'Order loop')
    g.at(V(loop, 'LoopBody'))
    set_local(g, 'BestGap', 'real', 1e9)
    g.ed.add_local_variable('Best', kind(obj(mark_cls)))
    g.node(g.ed.add_set_local_variable_node('Best'))
    candidate, done = array_loop(g, remaining())
    owner = get_owner(g, candidate)
    best_gap = V(g.node(g.ed.add_get_local_variable_node('BestGap')), 'BestGap')
    here = V(g.node(g.ed.add_get_local_variable_node('From')), 'From')
    gap = g.math('VSizeXY', A=g.math('Subtract_VectorVector', A=actor_position(g, owner), B=here))
    g.branch(g.yes(g.valid(owner), g.lt(gap, best_gap)))
    g.node(g.ed.add_set_local_variable_node('BestGap'), BestGap=gap)
    g.node(g.ed.add_set_local_variable_node('Best'), Best=candidate)
    g.at(done)
    best = V(g.node(g.ed.add_get_local_variable_node('Best')), 'Best')
    g.branch(g.valid(best))
    best_owner = get_owner(g, best)
    at = actor_position(g, best_owner)
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Chain'), NewItem=best)
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Points'), NewItem=at)
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Linked'), NewItem=best_owner)
    g.engine('KismetArrayLibrary.Array_RemoveItem', TargetArray=remaining(), Item=best)
    g.node(g.ed.add_set_local_variable_node('From'), From=at)
    g.at(V(loop, 'Completed'))
    g.result()

    g = Graph(bp, 'Strike')
    g.result()

    # ④ detonation in link order: star burst, gold + white rings, the mark pops (3+ marks stun), shake every second star
    g = Graph(bp, 'Detonate')
    index = g.input('Index')
    to = g.arrayget(g.get('Points'), index)
    right, _ = camera_basis(g, g.get('Mage'))
    effect(g, visual, to, g.get('Mage'), g.get('StarClip'), right, Layer=12)
    spawn_ring(g, g.get('Mage'), 6, 30, .25, GOLD_RGB, at=to, depth=14)
    spawn_ring(g, g.get('Mage'), 4, 22, .25, WHITE_RGB, at=to, depth=15)
    node = g.arrayget(g.get('Nodes'), index)
    no_node = g.branch(g.valid(node))
    g.engine('Actor.K2_DestroyActor', self=node)
    joined = g.cursor
    g.at(no_node)
    even = g.set('Next', g.get('Next'))
    need(joined.handle().try_create_connection(pin(even, 'execute')), 'Join after the node')
    odd = g.branch(g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=index, B=2), B=0))
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    shook = g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(A.load_asset(ROOT + '/Actors/BP_MerlinShakeLight')))
    g.at(odd)
    rest = g.set('Next', g.get('Next'))
    need(V(shook, 'then').handle().try_create_connection(pin(rest, 'execute')), 'Join after the shake')
    rune = g.arrayget(g.get('Chain'), index)
    g.branch(g.valid(rune))
    target = get_owner(g, rune)
    g.branch(g.yes(g.valid(target), can_damage(g, g.get('Mage'), target)))
    count = external(g, rune, mark, 'Count')
    no_stun = g.branch(g.ge(count, 3))
    stun = g.api('ARCombatBlueprintLibrary.ApplyCrowdControl', Target=target, CCType='Stun', Duration=.5,
                 bAffectedByTenacity=False, Source=source(g, 'Constellation'))
    g.at(no_stun)
    linked = g.math('Conv_IntToDouble', InInt=V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=g.get('Chain'))))
    popped = call_on(g, mark, 'PopMark', rune, Multiplier=g.add(1., g.mul(PER_LINK, linked)))
    need(V(stun, 'then').handle().try_create_connection(pin(popped, 'execute')), 'Detonate after the stun')
    g.result()

    # Enemies a line passes through (and not linked themselves) take SP x0.3 once.
    g = Graph(bp, 'LineHits')
    anchor = g.set('Next', g.get('Next'))
    a, b = g.input('From'), g.input('To')
    loop, hit = enemy_trace(g.ed, anchor, (a.node, a.name), (b.node, b.name), radius=LINE_RADIUS)
    g.at(V(loop, 'LoopBody'))
    target = V(hit, 'HitActor')
    fresh = g.yes(g.yes(can_damage(g, g.get('Mage'), target),
                        g.no(V(g.engine('KismetArrayLibrary.Array_Contains', TargetArray=g.get('Linked'), ItemToFind=target)))),
                  g.no(V(g.engine('KismetArrayLibrary.Array_Contains', TargetArray=g.get('Hit'), ItemToFind=target))))
    g.branch(fresh)
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('Hit'), NewItem=target)
    spot = set_local(g, 'HitAt', 'vector', actor_position(g, target))
    damage(g, g.get('Mage'), target, LINE_COEFFICIENT, .25, 1)
    right, _ = camera_basis(g, g.get('Mage'))
    effect(g, visual, spot, g.get('Mage'), g.get('CrossClip'), right, Layer=10)
    g.at(V(loop, 'Completed'))
    g.result()
    save_blueprint(bp)
    d = cdo(bp)
    d.set_editor_property('StarClip', flip('StarHit'))
    for field, name in (('SparkClip', 'DustStar'), ('CastClip', 'CastFlash'), ('CrossClip', 'WallHit')):
        d.set_editor_property(field, flip(name))
    save(bp)


def write_runtime(runtime):
    bp = A.load_asset(CONSTELLATION)
    g = Graph(runtime, 'ExecuteConstellation')
    mage = controlled_owner(g)
    end_action(g, mage, g.input('Handle'))
    # the cost (the skill row's is 0): 20 MP, 16 at 100 library stacks - paid even when no enemy is marked, as before
    paid = g.api('ARResourceBlueprintLibrary.TryConsumeMana', Target=mage, Amount=library_mana(g, MANA, mage), Source=source(g, 'Constellation'))
    poor = g.branch(V(paid))
    marks = V(g.own('CollectRoomProphecyMarks', Runtime=map_runtime(g)), 'Marks')
    none = g.branch(g.math('Greater_IntInt', A=V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=marks)), B=0))
    spawn(g, bp, actor_position(g, mage), mage, Item=self_value(g), Mage=mage, Marks=marks)
    g.result()
    for path in (none, poor):
        g.at(path)
        g.result()


def constellation_admission(g):
    """Q needs its MP (20, or 16 with the library's 100 stacks); the loadout still checks the 8 s cooldown."""
    other = g.branch(g.nameeq(g.input('SkillId'), PROPHECY))
    cost = V(g.action('Utilities|Struct|MakeARResourceCost', Mana=library_mana(g, MANA), Stamina=0), 'ARResourceCost')
    g.result(ReturnValue=V(g.api('ARResourceBlueprintLibrary.CanAffordResources', Target=controlled_owner(g), Cost=cost)))
    g.at(other)


def skill_rows(definition):
    icon = A.load_asset(json.loads((OUT / 'StarMoon.json').read_text(encoding='utf-8'))['art']['Icon_StarMoon']['texture'])
    rows = list(definition.get_editor_property('skill_definitions'))
    for row in rows:
        if str(row.get_editor_property('skill_id')) == PROPHECY:
            row.set_editor_property('skill_display_name', '별자리 완성')
            row.set_editor_property('skill_description', '방 안에서 표식(금별)이 있는 적을 가까운 순서로 금선으로 이어 별자리를 만들고, 차례로 표식을 터뜨립니다. '
                                    '이어진 적 1명당 기폭 피해 +10%, 표식 3개 이상은 0.5초 기절. 선이 지나간 다른 적은 SP×0.3.')
            row.set_editor_property('skill_icon', icon)
            row.set_editor_property('resource_cost', unreal.ARResourceCost(mana=0, stamina=0))   # paid in ExecuteConstellation
    return rows


def runtime_phase():
    from build_merlin_spells import install_events, write_admission
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    write_runtime(runtime)
    write_admission(runtime)
    install_events(runtime)
    save_blueprint(runtime)
    for stage in ('CrystalCaveStaff', 'MerlinStaff'):
        definition = A.load_asset(f'{ITEMS}/{stage}/DA/DA_{stage}')
        definition.set_editor_property('skill_definitions', skill_rows(definition))
        save(definition)
    return dict(runtime=True)


def main():
    phase = os.getenv('MERLIN_Q_PHASE', 'runtime')
    if phase == 'assets':
        return dict(success=True, phase=phase, **assets_phase())
    if phase == 'actor':
        import build_merlin_staff as basic
        write_actor(A.load_asset(CONSTELLATION), A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W'), basic.visual_blueprint())
        return dict(success=True, phase=phase)
    return dict(success=True, phase=phase, **runtime_phase())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / f"MerlinConstellation_{os.getenv('MERLIN_Q_PHASE', 'runtime')}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
