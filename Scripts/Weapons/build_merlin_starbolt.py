"""Merlin staff 'stars and moon' - step 3: right click = homing stars (2026-11-27, PLAN_KO_v2 section 3, VFX plan section 4).

- One stored charge = one gold star orbiting over the head (BP_MerlinCelestial). Right click: that star bursts into
  4 homing stars that fan out and curve into the 4 nearest enemies within 9 m (cursor point when none); SP x0.5 each,
  mark +1, star gauge +2 per hit. 8 MP. Charges 3/4/4 per tier, recharge 1.5/1.2/1.2 s (x3 while aligned,
  -0.2 s per left-click star bolt hit). A reticle marks each target.
- Starlight: a landing star splits into 2 small stars (SP x0.2) that jump to nearby enemies and leave a gold line
  between the targets for 0.45 s (a constellation).
- Uses the existing right-click skill slot (MerlinSpellbook id/input). The spellbook graphs and art stay, unused.
Phases (fresh editors): MERLIN_STARBOLT_PHASE=assets -> actors -> runtime.
"""

import json
import math
import os
import traceback

import unreal

from blueprint_tools import kind, pin
from build_merlin_staff import (
    A, ART, B, OUT, ROOT, TAG, Graph, V, actor_position, camera_basis, cdo, class_of, compile_bp, controlled_owner,
    damage, effect, fresh_blueprint, need, obj, save, save_blueprint, self_value, spawn, ITEMS,
)
from build_merlin_spells import SPELL, actor_loop, call_on, cast_to, end_action, library_mana, register_fields, set_local
from build_merlin_celestial import (CELESTIAL, STARMOON, billboard, clear_events, ensure_sprite, flip, place, sprite)

SEEKER = ROOT + '/Actors/BP_MerlinStarSeeker'
LINK = ROOT + '/Actors/BP_MerlinStarLink'
PIXEL = 100 / 32
RANGE = 900.                  # 9 m
SPLIT_RANGE = 130 * PIXEL
MANA = 8.
COEFFICIENT, SPLIT_COEFFICIENT = .5, .2
SPEED, SPLIT_SPEED = 430 * PIXEL, 380 * PIXEL
HIT_RADIUS = 11 * PIXEL
LIFE, SPLIT_LIFE = 1.6, 1.0
LINK_DOTS = 12
HUD_TAG = 'Item.State.MerlinStaff.StarCharges'

SEEKER_FIELDS = lambda runtime: [
    ('Item', obj(class_of(runtime)), '', True), ('Volley', obj(unreal.Actor), '', True), ('Target', obj(unreal.Actor), '', True),
    ('AimPoint', 'vector', '', True), ('Velocity', 'vector', '', True), ('Delay', 'real', '0', True),
    ('Split', 'bool', 'false', True), ('Link', obj(unreal.Actor), '', True), ('Ignore', obj(unreal.Actor), '', True),
    ('Done', 'bool', 'false', False), ('Age', 'real', '0', False), ('Prev1', 'vector', '', False), ('Prev2', 'vector', '', False), ('Frames', 'int', '0', False),
    ('HitClip', 'flipbook', '', False), ('WallClip', 'flipbook', '', False),
]
SEEKER_FUNCTIONS = {'TargetAlive': ({}, {'Alive': 'bool'}), 'GoalPoint': ({}, {'Point': 'vector'}),
                    'UpdateSeeker': ({'Delta': 'real'}, {}), 'Land': ({'Target': obj(unreal.Actor), 'Point': 'vector'}, {}),
                    'Fizzle': ({'Point': 'vector'}, {})}
LINK_FIELDS = [('From', 'vector', '', True), ('To', 'vector', '', True), ('ViewOwner', obj(unreal.ARPlayerCharacter), '', True),
               ('Done', 'bool', 'false', False), ('DoneAt', 'real', '0', False)]
LINK_FUNCTIONS = {'Finish': ({'End': 'vector'}, {}), 'Drop': ({}, {})}
RUNTIME_FUNCTIONS = {
    'CastStarBolts': ({'Handle': 'ARActionHandle'}, {}),
    'NearestEnemy': ({'From': 'vector', 'Range': 'real', 'Exclude': B.get_array_type(obj(unreal.Actor))}, {'Found': 'bool', 'Target': obj(unreal.Actor)}),
    'StarSeekerHit': ({'Target': obj(unreal.Actor), 'Point': 'vector', 'Split': 'bool'}, {}),
    'SplitStars': ({'Target': obj(unreal.Actor), 'Point': 'vector'}, {}),
    'PublishStarHUD': ({'Charges': 'int'}, {}),
}


def add_hud_tag():
    path = unreal.Paths.project_config_dir() + 'Tags/MerlinStaffTags.ini'
    with open(path, encoding='utf-8') as f:
        text = f.read()
    if HUD_TAG not in text:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(f'\nGameplayTagList=(Tag="{HUD_TAG}",DevComment="Stored right-click homing star charges (stars and moon, 2026-11-27).")\n')
    return HUD_TAG not in text


def assets_phase():
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    seeker, _ = fresh_blueprint(SEEKER, unreal.Actor)
    ensure_sprite(seeker, 'Art', unreal.PaperFlipbookComponent, art=flip('StarBolt'), priority=20)
    for i in (1, 2):
        ensure_sprite(seeker, f'Trail{i}', art=sprite('DustStar', 1 if i == 1 else 0), priority=19)
    register_fields(seeker, SEEKER_FIELDS(runtime), SEEKER_FUNCTIONS)
    A.set_metadata_tag(seeker, TAG, '1')
    save(seeker)
    link, _ = fresh_blueprint(LINK, unreal.Actor)
    for i in range(LINK_DOTS):
        ensure_sprite(link, f'D{i}', art=sprite('DustStar', 1), priority=18)
    register_fields(link, LINK_FIELDS, LINK_FUNCTIONS)
    A.set_metadata_tag(link, TAG, '1')
    save(link)
    from build_merlin_staff import use_effect_material
    for bp in (seeker, link):     # translucent sprite material (v10 rule)
        use_effect_material(bp)
        compile_bp(bp)
        save(bp)
    register_fields(runtime, [], RUNTIME_FUNCTIONS)
    save(runtime)
    return dict(seeker=seeker.get_path_name(), link=link.get_path_name(), tag_added=add_hud_tag())


# ---------------------------------------------------------------- actors
def write_seeker(bp, runtime, visual):
    from create_relic_projectile_batch import enemy_trace, wall_trace
    clear_events(bp)
    rt = class_of(runtime).get_path_name()
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.engine('Actor.SetActorHiddenInGame', bNewHidden=True)
    g.set('Prev1', actor_position(g))
    g.set('Prev2', actor_position(g))
    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('UpdateSeeker', Delta=g.input('DeltaSeconds'))

    # The target may be killed by another hit: check validity before anything reads it.
    g = Graph(bp, 'TargetAlive')
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    gone = g.branch(g.valid(g.get('Target')))
    g.result(Alive=V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=owner, Target=g.get('Target'))))
    g.at(gone)
    g.result(Alive=False)
    g = Graph(bp, 'GoalPoint')
    aim = g.branch(V(g.own('TargetAlive'), 'Alive'))
    g.result(Point=actor_position(g, g.get('Target')))
    g.at(aim)
    g.result(Point=g.get('AimPoint'))

    g = Graph(bp, 'UpdateSeeker')
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    running = g.branch(g.get('Done'))         # a landed star ends here (true path)
    g.result()
    g.at(running)
    alive = g.branch(g.yes(V(g.api('ARLoadoutItemInstance.IsRegistered', self=g.get('Item'))), g.valid(owner)))
    waiting = g.branch(g.gt(g.get('Delay'), 0))
    g.set('Delay', g.sub(g.get('Delay'), g.input('Delta')))
    g.engine('Actor.SetActorHiddenInGame', bNewHidden=g.gt(g.get('Delay'), 0))
    g.result()
    g.at(waiting)
    g.set('Age', g.add(g.get('Age'), g.input('Delta')))
    expired = g.branch(g.gt(g.get('Age'), g.math('SelectFloat', A=SPLIT_LIFE, B=LIFE, bPickA=g.get('Split'))))
    g.own('Fizzle', Point=actor_position(g))
    g.result()
    g.at(expired)
    # Steer: toward the live target, else the cursor point (main stars) / straight on (split stars).
    has_target = V(g.own('TargetAlive'), 'Alive')
    goal = V(g.own('GoalPoint'), 'Point')
    here = actor_position(g)
    to_goal = g.math('Subtract_VectorVector', A=goal, B=here)
    speed = g.math('SelectFloat', A=SPLIT_SPEED, B=SPEED, bPickA=g.get('Split'))
    want = g.math('Multiply_VectorFloat', A=g.math('Vector_Normal2D', A=to_goal), B=speed)
    turn = g.math('FMin', A=1., B=g.mul(g.input('Delta'), g.math('SelectFloat', A=14., B=g.add(2.5, g.mul(16., g.get('Age'))), bPickA=g.get('Split'))))
    steer = g.yes(g.either(has_target, g.no(g.get('Split'))), g.gt(g.math('VSizeXY', A=to_goal), 1.))
    blended = g.math('Add_VectorVector', A=g.get('Velocity'), B=g.math('Multiply_VectorFloat',
                     A=g.math('Subtract_VectorVector', A=want, B=g.get('Velocity')), B=turn))
    g.set('Velocity', g.math('SelectVector', A=blended, B=g.get('Velocity'), bPickA=steer))
    # Main stars without a target burst on the cursor point.
    arrived = g.branch(g.yes(g.yes(g.no(has_target), g.no(g.get('Split'))), g.lt(g.math('VSizeXY', A=to_goal), 25.)))
    g.own('Fizzle', Point=here)
    g.result()
    g.at(arrived)
    anchor = g.set('Frames', g.math('Add_IntInt', A=g.get('Frames'), B=1))
    origin = actor_position(g)
    end = g.math('Add_VectorVector', A=origin, B=g.math('Multiply_VectorFloat', A=g.get('Velocity'), B=g.input('Delta')))
    wall, clipped = wall_trace(g.ed, anchor, (origin.node, origin.name), (end.node, end.name), radius=6)
    loop, hit = enemy_trace(g.ed, wall, (origin.node, origin.name), (clipped, 'ReturnValue'), radius=HIT_RADIUS)
    g.at(V(loop, 'LoopBody'))
    target = V(hit, 'HitActor')
    # Split stars start inside the enemy they split from: never land on it again.
    g.branch(g.yes(V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=owner, Target=target)),
                   g.no(g.math('EqualEqual_ObjectObject', A=target, B=g.get('Ignore')))))
    g.own('Land', Target=target, Point=V(hit, 'ImpactPoint'))
    g.at(V(loop, 'Completed'))
    flying = g.branch(g.get('Done'))      # landed inside the loop: the star is already destroyed (true path ends)
    g.result()
    g.at(flying)
    blocked = g.branch(V(wall))
    g.own('Fizzle', Point=V(clipped))
    g.result()
    g.at(blocked)
    # Dotted tail: two dots at the positions of 2 and 4 frames ago.
    every = g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=g.get('Frames'), B=2), B=0)
    g.set('Prev2', g.math('SelectVector', A=g.get('Prev1'), B=g.get('Prev2'), bPickA=every))
    g.set('Prev1', g.math('SelectVector', A=origin, B=g.get('Prev1'), bPickA=every))
    g.engine('Actor.K2_SetActorLocation', NewLocation=V(clipped), bSweep=False, bTeleport=True)
    rot, _, _ = billboard(g, owner)
    place(g, g.get('Art'), V(clipped), rot)
    place(g, g.get('Trail1'), g.get('Prev1'), rot)
    place(g, g.get('Trail2'), g.get('Prev2'), rot)
    link_cls = class_of(A.load_asset(LINK))
    linked = g.branch(g.valid(g.get('Link')))
    holder, _ = cast_to(g, g.get('Link'), link_cls)
    g.node(g.ed.add_set_member_variable_node('To', link_cls.get_path_name()), self=holder, To=V(clipped))
    g.result()
    g.at(linked)
    g.result()
    g.at(alive)
    g.engine('Actor.K2_DestroyActor')
    g.result()

    g = Graph(bp, 'Land')
    g.set('Done', True)
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    miss = damage(g, owner, g.input('Target'), g.math('SelectFloat', A=SPLIT_COEFFICIENT, B=COEFFICIENT, bPickA=g.get('Split')), .25, 1)
    effect(g, visual, g.input('Point'), owner, g.get('HitClip'), g.get('Velocity'))
    g.call(rt + '.StarSeekerHit', self=g.get('Item'), Target=g.input('Target'), Point=g.input('Point'), Split=g.get('Split'))
    volley_cls = class_of(A.load_asset(ROOT + '/Actors/BP_MerlinVolley'))
    marks = g.branch(g.yes(g.no(g.get('Split')), g.valid(g.get('Volley'))))
    volley, _ = cast_to(g, g.get('Volley'), volley_cls)
    g.call(volley_cls.get_path_name() + '.RecordProphecyHit', self=volley, Target=g.input('Target'))
    finished = g.cursor
    g.at(marks)
    end_link(g, finished, g.input('Point'))
    g.at(miss)
    g.engine('Actor.K2_DestroyActor')
    g.result()

    g = Graph(bp, 'Fizzle')
    g.set('Done', True)
    owner = V(g.api('ARLoadoutItemInstance.GetItemOwner', self=g.get('Item')))
    effect(g, visual, g.input('Point'), owner, g.get('WallClip'), g.get('Velocity'))
    link_cls = class_of(A.load_asset(LINK))
    linked = g.branch(g.valid(g.get('Link')))
    holder, _ = cast_to(g, g.get('Link'), link_cls)
    call_on(g, A.load_asset(LINK), 'Drop', holder)
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(linked)
    g.engine('Actor.K2_DestroyActor')
    g.result()
    save_blueprint(bp)
    d = cdo(bp)
    d.set_editor_property('HitClip', flip('StarHit'))
    d.set_editor_property('WallClip', flip('WallHit'))
    save(bp)


def end_link(g, other_path, point):
    """Both paths (after the mark / without a mark) close the constellation line and destroy the star."""
    link_bp = A.load_asset(LINK)
    linked = g.branch(g.valid(g.get('Link')))
    need(other_path.handle().try_create_connection(pin(linked.node, 'execute')), 'Join the mark path')
    holder, _ = cast_to(g, g.get('Link'), class_of(link_bp))
    call_on(g, link_bp, 'Finish', holder, End=point)
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(linked)
    g.engine('Actor.K2_DestroyActor')
    g.result()


def write_link(bp):
    clear_events(bp)
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('To', g.get('From'))
    g = Graph(bp, 'ReceiveTick', event=True)
    over = g.branch(g.yes(g.get('Done'), g.gt(g.sub(g.now(), g.get('DoneAt')), .45)))
    g.engine('Actor.K2_DestroyActor')
    g.at(over)
    rot, _, _ = billboard(g, g.get('ViewOwner'))
    blink = g.yes(g.yes(g.get('Done'), g.gt(g.sub(g.now(), g.get('DoneAt')), .27)),
                  g.math('EqualEqual_IntInt', A=g.math('Percent_IntInt', A=g.math('FFloor', A=g.mul(g.now(), 20)), B=2), B=1))
    for i in range(LINK_DOTS):
        at = g.math('VLerp', A=g.get('From'), B=g.get('To'), Alpha=i / (LINK_DOTS - 1))
        place(g, g.get(f'D{i}'), g.math('Add_VectorVector', A=at, B=V(g.engine('KismetMathLibrary.MakeVector', X=0, Y=0, Z=8))), rot)
        g.engine('SceneComponent.SetVisibility', self=g.get(f'D{i}'), bNewVisibility=g.no(blink), bPropagateToChildren=False)
    g = Graph(bp, 'Finish')
    g.set('To', g.input('End'))
    g.set('Done', True)
    g.set('DoneAt', g.now())
    g.result()
    g = Graph(bp, 'Drop')
    g.engine('Actor.K2_DestroyActor')
    g.result()
    save_blueprint(bp)


def actors_phase():
    import build_merlin_staff as basic
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    need(B.find_graph(runtime, 'StarSeekerHit'), 'Run MERLIN_STARBOLT_PHASE=assets first')
    # Separate editors: rewriting one Blueprint's event graph and then creating promotable math nodes in another
    # crashes the editor (seen again here, 2026-11-27): MERLIN_STARBOLT_PHASE=link, then =actors.
    if os.getenv('MERLIN_STARBOLT_PHASE') == 'link':
        write_link(A.load_asset(LINK))
        return dict(link=True)
    write_seeker(A.load_asset(SEEKER), runtime, basic.visual_blueprint())
    return dict(seeker=True)


# ---------------------------------------------------------------- runtime
def write_runtime(runtime, visual):
    seeker, link, celestial = A.load_asset(SEEKER), A.load_asset(LINK), A.load_asset(CELESTIAL)
    volley = A.load_asset(ROOT + '/Actors/BP_MerlinVolley')
    cel = class_of(celestial)
    reticle = flip('Reticle')

    g = Graph(runtime, 'NearestEnemy')
    g.ed.add_local_variable('Best', kind(obj(unreal.Actor)))
    set_local(g, 'BestGap', 'real', g.input('Range'))
    mage = controlled_owner(g)
    enemy, done = actor_loop(g, unreal.ARBaseEnemy.static_class())
    gap = g.math('VSizeXY', A=g.math('Subtract_VectorVector', A=actor_position(g, enemy), B=g.input('From')))
    best_gap = V(g.node(g.ed.add_get_local_variable_node('BestGap')), 'BestGap')
    ok = g.yes(g.yes(V(g.api('ARCombatBlueprintLibrary.CanDamageTarget', Attacker=mage, Target=enemy)), g.lt(gap, best_gap)),
               g.no(V(g.engine('KismetArrayLibrary.Array_Contains', TargetArray=g.input('Exclude'), ItemToFind=enemy))))
    g.branch(ok)
    g.node(g.ed.add_set_local_variable_node('BestGap'), BestGap=gap)
    g.node(g.ed.add_set_local_variable_node('Best'), Best=enemy)
    g.at(done)
    best = V(g.node(g.ed.add_get_local_variable_node('Best')), 'Best')
    g.result(Found=g.valid(best), Target=best)

    g = Graph(runtime, 'CastStarBolts')
    mage = controlled_owner(g)
    end_action(g, mage, g.input('Handle'))
    gone = g.branch(g.valid(g.get('Celestial')))
    holder, _ = cast_to(g, g.get('Celestial'), cel)
    use = call_on(g, celestial, 'TryUseCharge', holder)
    empty = g.branch(V(use, 'Used'))
    cost = V(g.action('Utilities|Struct|MakeARResourceCost', Mana=library_mana(g, MANA, mage), Stamina=0), 'ARResourceCost')
    poor = g.branch(V(g.api('ARResourceBlueprintLibrary.TryConsumeResources', Target=mage, Cost=cost,
                            Source=V(g.action('Utilities|Struct|MakeARSourceInfo', Category='Weapon', SourceId='MerlinStaff.StarBolts'), 'ARSourceInfo'))))
    origin = V(use, 'From')
    me = actor_position(g, mage)
    aim_point = V(g.api('ARPlayerCharacter.GetAimWorldLocation', self=mage))
    aim = g.math('Vector_Normal2D', A=g.math('Subtract_VectorVector', A=aim_point, B=me))
    right, up = camera_basis(g, mage)
    current_volley = V(spawn(g, volley, origin, mage, ManaReward=0, SourceItem=self_value(g),
                             MarkCap=g.math('Add_IntInt', A=g.get('Tier'), B=2)))
    g.engine('Actor.SetLifeSpan', self=current_volley, InLifespan=3)
    effect(g, visual, origin, mage, flip('CastFlash'), right)
    # Four nearest enemies within 9 m (reused when fewer); a reticle on each.
    picks = []
    exclude = []
    g.ed.add_local_variable('Picked', kind(B.get_array_type(obj(unreal.Actor))))
    picked = lambda: V(g.node(g.ed.add_get_local_variable_node('Picked')), 'Picked')
    for i in range(4):
        found = g.own('NearestEnemy', From=me, Range=RANGE, Exclude=picked())
        skip = g.branch(V(found, 'Found'))
        g.engine('KismetArrayLibrary.Array_Add', TargetArray=picked(), NewItem=V(found, 'Target'))
        effect(g, visual, actor_position(g, V(found, 'Target')), mage, reticle, right, Layer=10)
        joined = g.cursor
        g.at(skip)
        nop = g.set('Celestial', g.get('Celestial'))     # join point (no-op): both paths continue here
        need(joined.handle().try_create_connection(pin(nop, 'execute')), 'Join reticle path')
    count = V(g.engine('KismetArrayLibrary.Array_Length', TargetArray=picked()))
    for i in range(4):
        index = g.math('Percent_IntInt', A=i, B=g.math('Max', A=count, B=1))
        target = g.arrayget(picked(), index)        # empty list -> no target: the star flies to the cursor point
        fan = g.math('RotateAngleAxis', InVect=aim, AngleDeg=(i - 1.5) * 31.5, Axis='(X=0,Y=0,Z=1)')
        velocity = g.math('Add_VectorVector', A=g.math('Multiply_VectorFloat', A=fan, B=260 * PIXEL),
                          B=g.math('Multiply_VectorFloat', A=up, B=120 * PIXEL))
        spawn(g, seeker, origin, mage, Item=self_value(g), Volley=current_volley, Target=target, AimPoint=aim_point,
              Velocity=velocity, Delay=i * .035, Split=False)
    g.result()
    for branch in (gone, empty, poor):
        g.at(branch)
        g.result()

    g = Graph(runtime, 'StarSeekerHit')
    split = g.branch(g.input('Split'))      # split stars add nothing (true path ends here)
    g.result()
    g.at(split)
    g.own('GaugeAdd', Moon=False, Amount=2, From=g.input('Point'), Count=2)
    high = V(g.own('StarHigh'), 'High')
    plain = g.branch(high)
    g.own('SplitStars', Target=g.input('Target'), Point=g.input('Point'))
    g.result()
    g.at(plain)
    g.result()

    g = Graph(runtime, 'SplitStars')
    mage = controlled_owner(g)
    g.ed.add_local_variable('Taken', kind(B.get_array_type(obj(unreal.Actor))))
    taken = lambda: V(g.node(g.ed.add_get_local_variable_node('Taken')), 'Taken')
    g.engine('KismetArrayLibrary.Array_Add', TargetArray=taken(), NewItem=g.input('Target'))
    right, up = camera_basis(g, mage)
    fails = []
    for side in (-1, 1):
        found = g.own('NearestEnemy', From=g.input('Point'), Range=SPLIT_RANGE, Exclude=taken())
        fails.append(g.branch(V(found, 'Found')))
        g.engine('KismetArrayLibrary.Array_Add', TargetArray=taken(), NewItem=V(found, 'Target'))
        line = V(spawn(g, link, g.input('Point'), mage, From=g.input('Point'), ViewOwner=mage))
        velocity = g.math('Add_VectorVector', A=g.math('Multiply_VectorFloat', A=right, B=side * 200 * PIXEL),
                          B=g.math('Multiply_VectorFloat', A=up, B=160 * PIXEL))
        spawn(g, seeker, g.input('Point'), mage, Item=self_value(g), Target=V(found, 'Target'), AimPoint=g.input('Point'),
              Velocity=velocity, Delay=0, Split=True, Link=line, Ignore=g.input('Target'))
    g.result()
    for f in fails:
        g.at(f)
        g.result()

    g = Graph(runtime, 'PublishStarHUD')
    g.api('ARLoadoutItemInstance.SetItemUIState', StateId=f'(TagName="{HUD_TAG}")',
          CurrentValue=g.math('Conv_IntToDouble', InInt=g.input('Charges')), MaximumValue=4)
    g.result()


def starbolt_admission(g):
    """Right click needs a stored star and 8 MP (checked before the old spellbook rule, which it replaces)."""
    other = g.branch(g.nameeq(g.input('SkillId'), SPELL))
    celestial = A.load_asset(CELESTIAL)
    member_get = g.ed.add_get_member_variable_node('StarCharges', class_of(celestial).get_path_name())
    holder, failed = cast_to(g, g.get('Celestial'), class_of(celestial))
    charges = V(g.node(member_get, self=holder), 'StarCharges')
    cost = V(g.action('Utilities|Struct|MakeARResourceCost', Mana=library_mana(g, MANA), Stamina=0), 'ARResourceCost')
    afford = V(g.api('ARResourceBlueprintLibrary.CanAffordResources', Target=controlled_owner(g), Cost=cost))
    g.result(ReturnValue=g.yes(g.math('Greater_IntInt', A=charges, B=0), afford))
    g.at(failed)
    g.result(ReturnValue=False)
    g.at(other)


def skill_row(definition):
    rows = list(definition.get_editor_property('skill_definitions'))
    for row in rows:
        if str(row.get_editor_property('skill_id')) == SPELL:
            row.set_editor_property('skill_display_name', '별 유도탄')
            row.set_editor_property('skill_description', '머리 위에 도는 별 하나가 별 4개로 터져 9m 안 가까운 적 4명을 따라가 맞힙니다(각 SP×0.5, 표식 +1). '
                                    '별 게이지 60 이상이면 맞은 별이 작은 별 2개로 쪼개져 근처 적에게 튑니다. 충전 3/4/4회, 1회 8MP.')
            row.set_editor_property('skill_icon', A.load_asset(STARMOON_ICON('Icon_StarBolt')))
    return rows


def STARMOON_ICON(name):
    return json.loads((OUT / 'StarMoon.json').read_text(encoding='utf-8'))['art'][name]['texture']


def assign_hud(definition):
    keep = [v for v in definition.get_editor_property('ui_state_display_definitions')
            if not str(unreal.GameplayTagLibrary.get_tag_name(v.state_id)).startswith('Item.State.MerlinStaff.Spell')
            and str(unreal.GameplayTagLibrary.get_tag_name(v.state_id)) != HUD_TAG]
    tag = unreal.GameplayTag()
    need(tag.import_text(f'(TagName="{HUD_TAG}")'), 'Star charge HUD tag (restart the editor after the assets phase)')
    entry = unreal.ARUIStateDisplayDefinition()
    for key, value in dict(state_id=tag, display_name='별 충전', display_type=unreal.ARItemUIStateDisplayType.SMALL_STACK,
                           placement=unreal.ARItemUIStatePlacement.HUD, hud_line=0, hud_skill_id=SPELL,
                           bHUDTimeSeconds=False, bHUDHideWhenZero=False, max_display_slots=4).items():
        entry.set_editor_property(key, value)
    definition.set_editor_property('ui_state_display_definitions', keep + [entry])


def runtime_phase():
    import build_merlin_staff as basic
    import build_merlin_hand as hand
    from build_merlin_spells import install_events, write_admission
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    write_runtime(runtime, basic.visual_blueprint())
    write_admission(runtime)
    install_events(runtime)
    hand.write_hand(runtime)
    save_blueprint(runtime)
    for stage in ('OakStaff', 'CrystalCaveStaff', 'MerlinStaff'):
        definition = A.load_asset(f'{ITEMS}/{stage}/DA/DA_{stage}')
        definition.set_editor_property('skill_definitions', skill_row(definition))
        assign_hud(definition)
        save(definition)
    return dict(runtime=True)


def main():
    phase = os.getenv('MERLIN_STARBOLT_PHASE', 'runtime')
    if phase == 'assets':
        return dict(success=True, phase=phase, **assets_phase())
    if phase in ('actors', 'link'):
        return dict(success=True, phase=phase, **actors_phase())
    return dict(success=True, phase=phase, **runtime_phase())


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / f"MerlinStarBolt_{os.getenv('MERLIN_STARBOLT_PHASE', 'runtime')}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
