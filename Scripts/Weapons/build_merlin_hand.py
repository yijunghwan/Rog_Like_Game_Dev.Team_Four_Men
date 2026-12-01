"""Merlin v9 (2026-11-26 playtest): the 'prophecy hand' for the right-click spellbook, and the rebuild of every graph the
v9 tuning touches.

Hand: the HUD shows the current card (SpellOrder) and the next card (NextSpell). A tap of the right button casts the
current card on release; the next card moves up and a new next card is drawn at random from the tier's spells
(tier 1: beam/breath, tier 2-3: + rockfall). When the current and next cards are the same, they merge into one
resonant card (CurrentResonant) and a new next card is drawn at once. Holding the button for SWAP_HOLD swaps the two
cards (SWAP_COOLDOWN). Resonant casts are empowered (build_merlin_spells.py) and cost RESONANCE_MANA x.
Swap and merge play a sound and a burst on the caster; the run HUD animates the cards (FARUIStateDisplayDefinition).

Run in fresh editors: declarations (MERLIN_HAND_DECLARE=1), v10 effect assets (MERLIN_HAND_PHASE=assets), the spell
orbs (MERLIN_HAND_PHASE=orbs), then graphs (no variable).
"""

import json
import os
import traceback

import unreal

import build_merlin_staff as staff
from build_merlin_staff import (
    A, ART, B, OUT, ROOT, Graph, V, actor_position, add_component, add_variable, camera_basis, cdo, class_of, cmp_int,
    controlled_owner, effect, fresh_blueprint, need, obj, save, save_blueprint, self_value, spawn, timed,
    use_effect_material, visual_blueprint,
)
from build_merlin_spells import (
    configure_volley, end_action, install_events, mark_blueprint, pick, register_fields, rockfall_blueprint, set_local,
    write_admission, write_cast, write_prophecy, write_release, write_rock_target,
)
import build_merlin_comet as comet
import build_merlin_library as library

SWAP_HOLD, SWAP_COOLDOWN = .22, 2.
SWAP_SOUND = '/Game/Game/Art/Shared/Audio/SFX_UI_Click'   # temporary shared sounds until Merlin has its own
MERGE_SOUND = '/Game/Game/Art/Shared/Audio/SFX_R02'
SWAP, MERGE = 1, 2

FIELDS = [
    ('NextSpell', 'int', '0'), ('CurrentResonant', 'bool', 'false'), ('NextResonant', 'bool', 'false'),
    ('CastResonant', 'bool', 'false'), ('HandReady', 'bool', 'false'), ('Pressing', 'bool', 'false'),
    ('PressHandle', 'ARActionHandle', ''), ('PressStarted', 'real', '0'), ('SwapReadyAt', 'real', '0'),
    ('ProphecyMask', 'int', '0'), ('HUDSpellResonant', 'real', '-1'), ('HUDCharges', 'real', '-1'),
    # v10
    ('SpellReleased', 'bool', 'false'), ('CometCharge', 'int', '0'), ('Orbs', obj(unreal.Actor), ''),
]
FUNCTIONS = {
    'DrawSpell': ({}, {'Spell': 'int'}), 'InitHand': ({}, {}), 'ResolveHand': ({'Feedback': 'bool'}, {}),
    'AdvanceHand': ({}, {}), 'SwapHand': ({}, {}), 'HandFeedback': ({'Kind': 'int'}, {}),
    'BeginSpellPress': ({'Handle': 'ARActionHandle'}, {}), 'CheckSpellHold': ({}, {}),
    'ReleaseSpellPress': ({}, {}), 'CancelSpellPress': ({}, {}),
    'PublishSpellResonant': ({'Value': 'real'}, {}), 'PublishCometCharges': ({'Value': 'real'}, {}),
    # Test hook (like GrantCometUses): put a known hand in place.
    'DebugSetHand': ({'Current': 'int', 'Next': 'int', 'Resonant': 'bool'}, {}),
    # v10
    'DiscardCastArt': ({}, {}), 'SpawnSpellOrbs': ({}, {}), 'RemoveSpellOrbs': ({}, {}),
    'ChargeCometStar': ({'Subject': obj(unreal.Actor), 'Result': 'ARCombatDamageResult'}, {}),
}

# v10 (2026-11-27 playtest: the hand was only readable in the top-left HUD). The current card (big) and the next card
# (small) float over the caster. Resonant current card: gold pulse. Prophecy complete (tier 3): pale blue. Changes pop.
ORB_ICONS = ('ArcaneBeam', 'RedDragonBreath', 'PropheticRockfall')
ORBS = ROOT + '/Actors/BP_MerlinSpellOrbs'
ORB_NOW, ORB_NEXT, ORB_DEPTH = (0, 118, .5), (42, 112, .5), 25.   # (right cm, up cm, scale 0.5 = whole pixels); depth cm
EFFECT_ACTORS = ('BP_MerlinBolt', 'BP_MerlinCometFX', 'BP_MerlinProphecyBurst', 'BP_MerlinCrystalBarrier', 'BP_MerlinProphecyMark')


def draw(g):
    return V(g.own('DrawSpell'), 'Spell')


def write_hand(runtime):
    g = Graph(runtime, 'DrawSpell')
    count = pick(g, 'Int', 2, 3, cmp_int(g, g.get('Tier'), 1))
    g.result(Spell=g.math('RandomIntegerInRange', Min=0, Max=g.math('Subtract_IntInt', A=count, B=1)))

    g = Graph(runtime, 'InitHand')
    g.set('SpellOrder', draw(g))
    g.set('NextSpell', draw(g))
    for name, value in (('CurrentResonant', False), ('NextResonant', False), ('Pressing', False), ('HandReady', True)):
        g.set(name, value)
    g.set('SwapReadyAt', 0)
    stars = B.find_graph(runtime, 'CastStarBolts')     # 2026-11-27: the right click is the homing stars, no cards
    g.own('ResolveHand', Feedback=False)
    if not stars:
        g.own('PublishSpellHUD')
    if B.find_graph(runtime, 'SpawnSpellOrbs') and not stars:
        g.own('SpawnSpellOrbs')
    if B.find_graph(runtime, 'SpawnHeldStaff'):
        g.own('SpawnHeldStaff')   # build_merlin_held.py: staff in the hand at all times
    if B.find_graph(runtime, 'SpawnCelestial'):
        g.own('SpawnCelestial')   # build_merlin_celestial.py: star / moon gauges under the feet
    g.result()

    # Two identical plain cards fuse into one resonant card; a new next card is dealt immediately.
    g = Graph(runtime, 'ResolveHand')
    same = g.yes(g.yes(cmp_int(g, g.get('SpellOrder'), g.get('NextSpell')), g.no(g.get('CurrentResonant'))), g.no(g.get('NextResonant')))
    skip = g.branch(same)
    g.set('CurrentResonant', True)
    g.set('NextSpell', draw(g))
    quiet = g.branch(g.input('Feedback'))
    g.own('HandFeedback', Kind=MERGE)
    g.result()
    for branch in (quiet, skip):
        g.at(branch)
        g.result()

    g = Graph(runtime, 'AdvanceHand')
    g.set('SpellOrder', g.get('NextSpell'))
    g.set('CurrentResonant', g.get('NextResonant'))
    g.set('NextResonant', False)
    g.set('NextSpell', draw(g))
    g.own('ResolveHand', Feedback=True)
    g.own('PublishSpellHUD')
    g.result()

    g = Graph(runtime, 'SwapHand')
    card = set_local(g, 'HeldCard', 'int', g.get('SpellOrder'))
    resonant = set_local(g, 'HeldResonant', 'bool', g.get('CurrentResonant'))
    g.set('SpellOrder', g.get('NextSpell'))
    g.set('CurrentResonant', g.get('NextResonant'))
    g.set('NextSpell', card)
    g.set('NextResonant', resonant)
    g.set('SwapReadyAt', g.add(g.now(), SWAP_COOLDOWN))
    g.own('HandFeedback', Kind=SWAP)
    g.own('ResolveHand', Feedback=True)
    g.own('PublishSpellHUD')
    g.result()

    g = Graph(runtime, 'HandFeedback')
    mage = controlled_owner(g)
    at = actor_position(g, mage)
    swap = g.branch(cmp_int(g, g.input('Kind'), MERGE))
    effect(g, staff.visual_blueprint(), at, mage, g.get('ProphecyImpact'), '(X=0,Y=0,Z=0)')
    g.engine('GameplayStatics.PlaySound2D', Sound=A.load_asset(MERGE_SOUND))
    g.result()
    g.at(swap)
    effect(g, staff.visual_blueprint(), at, mage, g.get('BeamImpact'), '(X=0,Y=0,Z=0)')
    g.engine('GameplayStatics.PlaySound2D', Sound=A.load_asset(SWAP_SOUND))
    g.result()

    # Right button: tap = cast on release, hold = swap.
    g = Graph(runtime, 'BeginSpellPress')
    g.set('Pressing', True)
    g.set('PressHandle', g.input('Handle'))
    g.set('PressStarted', g.now())
    timed(g, 'CheckSpellHold', SWAP_HOLD)
    g.result()

    g = Graph(runtime, 'CheckSpellHold')
    mage = controlled_owner(g)
    held = g.yes(g.get('Pressing'), g.ge(g.sub(g.now(), g.get('PressStarted')), SWAP_HOLD - .02))
    skip = g.branch(held)
    g.set('Pressing', False)
    cooling = g.branch(g.ge(g.now(), g.get('SwapReadyAt')))
    g.own('SwapHand')
    end_action(g, mage, g.get('PressHandle'))
    g.result()
    g.at(cooling)
    end_action(g, mage, g.get('PressHandle'))
    g.result()
    g.at(skip)
    g.result()

    g = Graph(runtime, 'ReleaseSpellPress')
    skip = g.branch(g.get('Pressing'))
    g.set('Pressing', False)
    g.own('StartSpell', Handle=g.get('PressHandle'))
    g.result()
    g.at(skip)
    g.result()

    g = Graph(runtime, 'CancelSpellPress')
    g.set('Pressing', False)
    g.result()

    g = Graph(runtime, 'DebugSetHand')
    g.set('SpellOrder', g.input('Current'))
    g.set('NextSpell', g.input('Next'))
    g.set('CurrentResonant', g.input('Resonant'))
    g.set('NextResonant', False)
    g.set('SwapReadyAt', 0)
    g.set('HandReady', True)
    g.own('PublishSpellHUD')
    g.result()


def orb_sprites():
    """Paper sprites of the existing HUD spell icons (32 px current, 18 px next) for the world orbs."""
    folder = ART + '/HUD/Sprites'
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    out = {}
    for prefix, suffix, size in (('Now', 'Icon_32', 32), ('Next', 'Next_18', 18)):
        out[prefix] = []
        for name in ORB_ICONS:
            path = f'{folder}/S_Orb{prefix}_{name}'
            sprite = A.load_asset(path) if A.does_asset_exist(path) else tools.create_asset(
                f'S_Orb{prefix}_{name}', folder, unreal.PaperSprite, unreal.PaperSpriteFactory())
            texture = A.load_asset(f'{ART}/HUD/T_{name}_{suffix}')
            need(sprite and texture, 'Orb sprite ' + name)
            for key, value in (('source_texture', texture), ('source_uv', unreal.Vector2D(0, 0)),
                               ('source_dimension', unreal.Vector2D(size, size)), ('pixels_per_unreal_unit', .32),
                               ('sprite_collision_domain', unreal.SpriteCollisionMode.NONE),
                               ('pivot_mode', unreal.SpritePivotMode.CENTER_CENTER)):
                sprite.set_editor_property(key, value)
            save(sprite)
            out[prefix].append(sprite)
    return out


def orbs_blueprint(runtime):
    bp, created = fresh_blueprint(ORBS, unreal.Actor)
    if created:
        for name, priority in (('Now', 40), ('Next', 39)):
            component = add_component(bp, name, unreal.PaperSpriteComponent)
            component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            component.set_editor_property('translucency_sort_priority', priority)
    names = [str(n) for n in B.list_member_variable_names(bp)]
    for name, typ, default, exposed in (
            ('Item', obj(class_of(runtime)), '', True), ('Mage', obj(unreal.ARPlayerCharacter), '', True),
            ('NowSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
            ('NextSprites', B.get_array_type(obj(unreal.PaperSprite)), '', False),
            ('ShownNow', 'int', '-1', False), ('ShownNext', 'int', '-1', False),
            ('ShownRes', 'bool', 'false', False), ('ChangedAt', 'real', '-10', False)):
        if name not in names:
            add_variable(bp, name, typ, default, spawn=exposed)
    use_effect_material(bp)
    staff.compile_bp(bp)
    item_class = class_of(runtime).get_path_name()

    def item_var(g, name):
        return V(g.node(g.ed.add_get_member_variable_node(name, item_class), self=g.get('Item')), name)

    # One straight tick: place both cards over the caster facing the camera, refresh their icons, then animate.
    g = Graph(bp, 'ReceiveTick', event=True)
    g.branch(g.yes(g.valid(g.get('Mage')), g.valid(g.get('Item'))))
    right, up = camera_basis(g, g.get('Mage'))
    base = actor_position(g, g.get('Mage'))
    face = g.math('MakeRotFromXZ', X=right, Z=up)
    for name, (x, y, _) in (('Now', ORB_NOW), ('Next', ORB_NEXT)):
        offset = g.math('Add_VectorVector', A=g.math('Multiply_VectorFloat', A=right, B=x), B=g.math('Multiply_VectorFloat', A=up, B=y))
        at = g.math('Add_VectorVector', A=g.math('Add_VectorVector', A=base, B=offset), B=f'(X=0,Y=0,Z={ORB_DEPTH})')
        g.engine('SceneComponent.K2_SetWorldLocationAndRotation', self=g.get(name), NewLocation=at, NewRotation=face,
                 bSweep=False, bTeleport=True)
    order, following, resonant = item_var(g, 'SpellOrder'), item_var(g, 'NextSpell'), item_var(g, 'CurrentResonant')
    same = g.yes(g.yes(cmp_int(g, order, g.get('ShownNow')), cmp_int(g, following, g.get('ShownNext'))),
                 g.math('EqualEqual_BoolBool', A=resonant, B=g.get('ShownRes')))
    g.set('ChangedAt', g.math('SelectFloat', A=g.get('ChangedAt'), B=g.now(), bPickA=same))
    g.set('ShownNow', order)
    g.set('ShownNext', following)
    g.set('ShownRes', resonant)
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Now'), NewSprite=g.arrayget(g.get('NowSprites'), g.get('ShownNow')))
    g.engine('PaperSpriteComponent.SetSprite', self=g.get('Next'), NewSprite=g.arrayget(g.get('NextSprites'), g.get('ShownNext')))
    age = g.sub(g.now(), g.get('ChangedAt'))
    pop = g.add(1, g.mul(.6, g.math('FMax', A=0, B=g.sub(1, g.div(age, .25)))))
    pulse = g.add(.5, g.mul(.5, g.math('Sin', A=g.mul(g.now(), 8))))
    glow = g.get('ShownRes')
    big = g.mul(g.mul(ORB_NOW[2], pop), g.math('SelectFloat', A=g.add(1.15, g.mul(.08, pulse)), B=1, bPickA=glow))
    g.engine('SceneComponent.SetWorldScale3D', self=g.get('Now'), NewScale=g.math('Conv_DoubleToVector', InDouble=big))
    g.engine('SceneComponent.SetWorldScale3D', self=g.get('Next'),
             NewScale=g.math('Conv_DoubleToVector', InDouble=g.mul(ORB_NEXT[2], pop)))
    gold = g.math('MakeColor', R=1, G=g.add(.72, g.mul(.2, pulse)), B=.32, A=1)
    blue = g.math('MakeColor', R=.62, G=.9, B=1, A=1)
    white = g.math('MakeColor', R=1, G=1, B=1, A=1)
    tint = g.math('SelectColor', A=gold, B=g.math('SelectColor', A=blue, B=white, bPickA=item_var(g, 'ProphecyReady')), bPickA=glow)
    g.engine('PaperSpriteComponent.SetSpriteColor', self=g.get('Now'), NewColor=tint)
    save_blueprint(bp)
    sprites = orb_sprites()
    cdo(bp).set_editor_property('NowSprites', sprites['Now'])
    cdo(bp).set_editor_property('NextSprites', sprites['Next'])
    save(bp)
    return bp


def write_v10(runtime, orbs):
    # Casting end / roll only removes art of a spell that never went off; released art plays to its end.
    g = Graph(runtime, 'DiscardCastArt')
    keep = g.branch(g.no(g.get('SpellReleased')))
    g.engine('Actor.K2_DestroyActor', self=g.get('CastArt'))
    g.result()
    g.at(keep)
    g.result()

    g = Graph(runtime, 'SpawnSpellOrbs')
    mage = controlled_owner(g)
    exists = g.branch(g.yes(g.no(g.valid(g.get('Orbs'))), g.valid(mage)))
    g.set('Orbs', V(spawn(g, orbs, actor_position(g, mage), mage, Item=self_value(g), Mage=mage)))
    g.result()
    g.at(exists)
    g.result()

    g = Graph(runtime, 'RemoveSpellOrbs')
    gone = g.branch(g.valid(g.get('Orbs')))
    g.engine('Actor.K2_DestroyActor', self=g.get('Orbs'))
    g.result()
    g.at(gone)
    g.result()

    # The comet star grows from the caster's own hits on enemies inside its circle.
    g = Graph(runtime, 'ChargeCometStar')
    mage = controlled_owner(g)
    hit = g.split('ARCombatDamageResult', g.input('Result'))
    context = g.split('ARDamageHitContext', hit('HitContext'))
    subject = g.input('Subject')
    mine = g.yes(comet.same(g, context('Attacker'), mage), g.no(comet.same(g, subject, mage)))
    # A killing hit leaves the subject pending kill: only read its position while it is still valid (2026-11-27).
    other = g.branch(g.yes(g.yes(comet.phase(g, comet.STAR), mine), g.valid(subject)))
    gap = g.math('VSizeXY', A=g.math('Subtract_VectorVector', A=actor_position(g, subject), B=g.get('CometPoint')))
    outside = g.branch(g.no(g.gt(gap, comet.STAR_RADIUS)))
    g.set('CometCharge', g.math('Add_IntInt', A=g.get('CometCharge'), B=1))
    g.result()
    for skipped in (other, outside):
        g.at(skipped)
        g.result()


def settle_source_control(runtime, seconds=6.):
    """The first save of a session starts the editor's background 'uncontrolled asset discovery'. When it finishes in
    the middle of graph editing, the next promotable-operator node (Add_VectorVector, Add_DoubleDouble...) crashed the
    graph editor library (2026-11-27). Start it with a harmless save and let it finish before editing any graph."""
    import time
    save(runtime)
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        staff.compile_bp(runtime)   # compiling pumps the game-thread tasks that complete the discovery


def main():
    runtime = A.load_asset(ROOT + '/RunTime/BP_MerlinStaff_W')
    need(runtime and B.find_graph(runtime, 'StartSpell') and B.find_graph(runtime, 'ExecuteComet'), 'Existing Merlin runtime')
    declare_only = os.getenv('MERLIN_HAND_DECLARE') == '1' or not B.find_graph(runtime, 'InitHand')
    register_fields(runtime, [(*field, False) for field in FIELDS], FUNCTIONS)
    if declare_only:
        save(runtime)
        return dict(success=True, phase='declarations')
    settle_source_control(runtime)
    if os.getenv('MERLIN_HAND_PHASE') == 'assets':
        # v10: effect Blueprint upgrade, translucent effect sprites and the spell orbs run in their own editor session;
        # rewriting BP_MerlinEffect and then the other graphs in one session crashed the graph editor library.
        visual = visual_blueprint(upgrade=True)   # depth layer, art scale, translucent material
        use_effect_material(visual)
        save_blueprint(visual)
        materials = {}
        for name in EFFECT_ACTORS:                # flicker: translucent effect sprites everywhere
            bp = A.load_asset(ROOT + '/Actors/' + name)
            need(bp, name)
            materials[name] = use_effect_material(bp)
            save_blueprint(bp)
        return dict(success=True, phase='assets', translucent=materials)
    if os.getenv('MERLIN_HAND_PHASE') == 'orbs':
        # Own session too: after the BP_MerlinEffect graph rewrite, the next math node in another Blueprint crashed.
        return dict(success=True, phase='orbs', orbs=orbs_blueprint(runtime).get_path_name())
    visual = visual_blueprint()
    orbs = A.load_asset(ORBS)
    need(orbs, 'Spell orbs (run MERLIN_HAND_PHASE=orbs first)')
    mark = mark_blueprint()                       # v9/v10: 10 s marks, at the feet in front of the body
    volley, bolt = configure_volley(mark, visual)  # v9: a mark per landed bolt; bolt hit radius 30
    rock = rockfall_blueprint(mark, visual)       # v9: radius 3 m, 0.8 s, 3 marks, ImpactDelay
    write_v10(runtime, orbs)
    write_rock_target(Graph(runtime, 'CheckRockTarget'))
    write_hand(runtime)
    write_admission(runtime)
    write_cast(runtime, visual, rock)
    write_prophecy(runtime)
    write_release(runtime, mark, visual)
    staff.define_basic_phase(runtime, volley, bolt, visual)   # v9: range x1.5, release 2/2/4 frames
    comet.write_cast(runtime)                                 # v10: the star charge resets with each star
    comet.write_update(runtime)                               # v10: the star falls by itself after 8 s (was 6)
    volley = comet.write_charge(runtime)                      # v9/v10: kill +4, 1% HP lost +1, one stored use
    comet.write_damage(runtime, mark)                         # v10: SP x3.0, stages 1.0 / 1.5 / 2.2
    comet.write_hud_readout(runtime)
    from build_merlin_comet_fx import prepare_art, write_art
    art, _, _ = prepare_art(author=False)
    write_art(runtime, mark, art)                             # v10: star stage from hits, not time
    library.write_hud(runtime)                                # + resonance border state
    install_events(runtime)
    save_blueprint(runtime)
    save_blueprint(volley)
    saved = []
    for tier, stage in enumerate(('OakStaff', 'CrystalCaveStaff', 'MerlinStaff'), start=1):
        definition = A.load_asset(f'/Game/Game/Objects/Items/Weapons/{stage}/DA/DA_{stage}')
        library.assign_hud(definition, tier)
        if tier == 3:
            comet.assign_hud(definition)
        save(definition)
        saved.append(definition.get_path_name())
    errors = unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog()
    need(errors is not None and not errors, str(errors))
    return dict(success=True, phase='graphs', definitions=saved)


if __name__ == '__main__':
    try:
        report = main()
    except Exception:
        report = dict(success=False, error=traceback.format_exc())
        unreal.log_error(report['error'])
    (OUT / 'MerlinHand.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
