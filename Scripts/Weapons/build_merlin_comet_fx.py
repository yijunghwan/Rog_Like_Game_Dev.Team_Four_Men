"""Import approved comet artwork and author its Player-clock presentation."""

import unreal

from build_merlin_staff import (
    A, ART, B, ROOT, Graph, V, actor_position, add_component, camera_basis, cdo, class_of,
    cmp_int, controlled_owner, fresh_blueprint, need, obj, pin, put, save_blueprint, spawn,
)
from build_merlin_spells import actor_loop, call_on, get_owner, register_fields, set_local
from build_merlin_prophecy import array_loop, external
from build_merlin_comet_lighting import impact_shake, lighting_blueprint, silhouette_blueprint
from import_merlin_staff import MATERIAL_PATH, SOURCE, effect_atlas, flipbook

FOLDER = ART + '/Effects/PendragonComet'
STAGE_ART = ('Circle', 'Star', 'Ray')
ACTIVE_ART = STAGE_ART + ('FallingHead', 'FallingTail', 'Shadow', 'Crater', 'ScarEdge')


def prepare_art(author):
    sprites = SOURCE / 'PendragonComet_V2/Sprites'
    specs = {
        'Ray1': ('Star_Ray_2x96', (2, 96), (1, 96), 1, 1),
        'Ray3': ('Tier3_Starlight_12x96', (12, 96), (6, 96), 1, 1),
        'Head': ('Comet_Fall_Open_Bite_3f_128', (128, 128), (64, 105), 3, 7.5),
        'Tail': ('Comet_UpperTail_92x300', (92, 300), (46, 300), 1, 1),
        'Wave': ('Impact_RoomWave_768', (768, 768), (384, 384), 1, 1),
        'Dust': ('Impact_Dust_640', (640, 640), (320, 320), 1, 1),
        'Embers': ('Impact_Embers_192x184', (192, 184), (96, 140), 1, 1),
        'Pillar': ('Impact_Pillar_3f_96x192', (96, 192), (48, 192), 3, 12),
        'Meteor': ('Mark_Meteor_30x102', (30, 102), (15, 96), 1, 1),
        'MeteorHit': ('Mark_MeteorHit_64', (64, 64), (32, 50), 1, 1),
        'Omen': ('Mark_OmenGold_8f_28x12', (28, 12), (14, 6), 8, 30),
        'CraterLoop': ('Crater_Burn_4f_160', (160, 160), (80, 80), 4, 8),
        'BurnEdge': ('Aftermath_BurnEdge_160', (160, 160), (80, 80), 1, 1),
        'Dragon': ('Aftermath_Dragon_4f_112x154', (112, 154), (56, 149), 4, 6.67),
    }
    for tier, size in enumerate((16, 24, 32), 1):
        specs['Circle' + str(tier)] = (f'StarlightCircle_T{tier}_256', (256, 256), (128, 128), 1, 1)
        specs['Star' + str(tier)] = (f'Star_T{tier}_{size}', (size, size), (size // 2, size // 2), 1, 1)
    clips = {}
    material = A.load_asset(MATERIAL_PATH) if author else None
    silhouette = silhouette_blueprint(author, material)
    for key, (filename, size, pivot, count, fps) in specs.items():
        if author:
            asset = A.load_asset(effect_atlas(FOLDER, key, sprites / (filename + '.png'), size, count, fps, pivot, material))
            clips[key] = flipbook(FOLDER + '/Flipbooks', key, [asset], 1) if count == 1 else asset
        else:
            clips[key] = A.load_asset(FOLDER + '/Flipbooks/FB_' + key)
        need(clips[key], 'Comet art ' + key)
    fx_path = ROOT + '/Actors/BP_MerlinCometFX'
    bp = sprite_blueprint() if author and not A.does_asset_exist(fx_path) else A.load_asset(fx_path)
    lighting = lighting_blueprint(author)
    shake = impact_shake(author)
    need(bp and lighting and shake and silhouette, 'Comet FX, lighting, silhouettes and camera shake')
    klass = obj(class_of(bp))
    fields = [(key + 'Clip', 'flipbook', '', False) for key in clips]
    fields += [(key + 'FX', klass, '', False) for key in ACTIVE_ART]
    fields.append(('CometLight', obj(class_of(lighting)), '', False))
    fields.append(('CometTimedFX', B.get_array_type(klass), '', False))
    functions = {name: ({}, {}) for name in (
        'ShowCometStar', 'ShowCometFall', 'ShowCometImpact', 'ShowCometOmen', 'CleanupComet', 'RemoveCometStar',
        'ShowCometDragon', 'ShowCometCrater', 'ShowCometSilhouettes',
    )}
    functions['UpdateCometStarArt'] = ({'Elapsed': 'real'}, {})
    functions['ShowCometMarkHit'] = ({'Target': obj(unreal.Actor), 'Count': 'int'}, {})
    return (bp, clips, lighting, shake, silhouette), fields, functions


def move(g, component, point):
    return g.engine('SceneComponent.K2_SetWorldLocation', self=component, NewLocation=point,
                    bSweep=False, bTeleport=True)


def offset(g, point, direction, size):
    return g.math('Add_VectorVector', A=point, B=g.math('Multiply_VectorFloat', A=direction, B=size))


def style(g, component, width, height, alpha):
    scale = g.math('MakeVector', X=width, Y=1, Z=height)
    first = g.engine('SceneComponent.SetWorldScale3D', self=component, NewScale=scale)
    color = g.math('MakeColor', R=1, G=1, B=1, A=alpha)
    g.engine('PaperFlipbookComponent.SetSpriteColor', self=component, NewColor=color)
    return first


def sprite_blueprint():
    bp, created = fresh_blueprint(ROOT + '/Actors/BP_MerlinCometFX', unreal.Actor)
    if created:
        art = add_component(bp, 'CometArt', unreal.PaperFlipbookComponent)
        art.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    params = {
        'ViewOwner': (obj(unreal.ARPlayerCharacter), ''), 'Clip': ('flipbook', ''),
        'Tracking': (obj(unreal.Actor), ''), 'Duration': ('real', '0'),
        'Delay': ('real', '0'), 'TravelTime': ('real', '0'), 'Height': ('real', '0'), 'DropHeight': ('real', '0'),
        'FromScale': ('real', '1'), 'ToScale': ('real', '1'), 'Alpha': ('real', '1'),
        'WidthFactor': ('real', '1'), 'Layer': ('int', '21'), 'Looping': ('bool', 'false'),
        'Fade': ('bool', 'false'), 'HitStop': ('bool', 'false'),
    }
    fields = [(key, typ, default, True) for key, (typ, default) in params.items()]
    fields += [(key, typ, default, False) for key, typ, default in (
        ('Began', 'real', '0'), ('FXPoint', 'vector', ''), ('ImpactRealStart', 'real', '0'),
        ('PreviousWorld', 'real', '1'), ('PreviousPlayer', 'real', '1'), ('PulseActive', 'bool', 'false'),
    )]
    register_fields(bp, fields, {name: ({}, {}) for name in ('Advance', 'StartPulse', 'RestorePulse')})
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    g.set('Began', g.now())
    g.set('FXPoint', actor_position(g))
    right, up = camera_basis(g, g.get('ViewOwner'))
    rotation = g.math('MakeRotFromXZ', X=right, Z=up)
    g.engine('SceneComponent.K2_SetWorldRotation', self=g.get('CometArt'), NewRotation=rotation)
    g.engine('PrimitiveComponent.SetTranslucentSortPriority', self=g.get('CometArt'), NewTranslucentSortPriority=g.get('Layer'))
    g.engine('PaperFlipbookComponent.SetFlipbook', self=g.get('CometArt'), NewFlipbook=g.get('Clip'))
    g.engine('PaperFlipbookComponent.Stop', self=g.get('CometArt'))
    g.own('Advance')
    g.engine('Actor.SetActorTickEnabled', bEnabled=True)
    g.branch(g.get('HitStop'))
    g.own('StartPulse')

    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('Advance')
    g = Graph(bp, 'ReceiveEndPlay', event=True)
    g.own('RestorePulse')

    g = Graph(bp, 'Advance')
    waiting_real = g.branch(g.get('PulseActive'))
    now_real = V(g.engine('GameplayStatics.GetRealTimeSeconds'))
    not_expired = g.branch(g.ge(g.sub(now_real, g.get('ImpactRealStart')), .17))
    restored = g.own('RestorePulse')
    g.at(waiting_real)
    tracking = g.branch(g.valid(g.get('Tracking')))
    need(not_expired.handle().try_create_connection(pin(tracking.node, 'execute')), 'Update during slow motion')
    need(V(restored, 'then').handle().try_create_connection(pin(tracking.node, 'execute')), 'Update after slow motion')
    tracked = g.set('FXPoint', actor_position(g, g.get('Tracking')))
    g.at(tracking)
    art = g.get('CometArt')
    elapsed = g.sub(g.sub(g.now(), g.get('Began')), g.get('Delay'))
    invisible = g.branch(g.ge(elapsed, 0))
    need(V(tracked, 'then').handle().try_create_connection(pin(invisible.node, 'execute')), 'Draw on tracked point')
    duration = g.get('Duration')
    expired = g.branch(g.yes(g.gt(duration, 0), g.ge(elapsed, duration)))
    g.engine('Actor.K2_DestroyActor')
    g.result()
    g.at(expired)
    g.engine('SceneComponent.SetVisibility', self=art, bNewVisibility=True)
    _, up = camera_basis(g, g.get('ViewOwner'))
    t = g.math('FClamp', Value=g.div(elapsed, g.math('FMax', A=.001, B=duration)), Min=0, Max=1)
    travel_time = g.math('SelectFloat', A=g.get('TravelTime'), B=duration, bPickA=g.gt(g.get('TravelTime'), 0))
    travel = g.math('FClamp', Value=g.div(elapsed, g.math('FMax', A=.001, B=travel_time)), Min=0, Max=1)
    ease = g.mul(travel, travel)
    point = offset(g, g.get('FXPoint'), up, g.add(g.get('Height'), g.mul(g.get('DropHeight'), g.sub(1, ease))))
    # Stationary art follows its actor's location, which the weapon updates while the star chases aim.
    if_fixed = g.branch(g.gt(duration, 0))
    placed = move(g, art, point)
    g.at(if_fixed)
    size = g.math('Lerp', A=g.get('FromScale'), B=g.get('ToScale'), Alpha=travel)
    remaining = g.math('SelectFloat', A=g.sub(1, t), B=1, bPickA=g.get('Fade'))
    styled = style(g, art, g.mul(size, g.get('WidthFactor')), size, g.mul(g.get('Alpha'), remaining))
    need(V(placed, 'then').handle().try_create_connection(pin(styled, 'execute')), 'Style the approaching effect')
    total = V(g.engine('PaperFlipbook.GetTotalDuration', self=g.get('Clip')))
    playback = g.math('SelectFloat', A=g.math('Percent_FloatFloat', A=elapsed, B=g.math('FMax', A=.001, B=total)),
                      B=elapsed, bPickA=g.get('Looping'))
    g.engine('PaperFlipbookComponent.SetPlaybackPosition', self=art, NewPosition=playback, bFireEvents=False)
    g.result()
    g.at(invisible)
    g.engine('SceneComponent.SetVisibility', self=art, bNewVisibility=False)
    g.result()

    g = Graph(bp, 'StartPulse')
    rates = {group: V(g.api('ARTimeBlueprintLibrary.GetTimeGroupRate', TimeGroup=group)) for group in ('World', 'Player')}
    blocked = g.branch(g.yes(g.gt(rates['World'], .05), g.gt(rates['Player'], .05)))
    for group, old in rates.items():
        g.set('Previous' + group, old)
        g.api('ARTimeBlueprintLibrary.SetTimeGroupRate', TimeGroup=group, Rate=.05)
    g.set('ImpactRealStart', V(g.engine('GameplayStatics.GetRealTimeSeconds')))
    g.set('PulseActive', True)
    g.result()
    g.at(blocked)
    g.result()

    g = Graph(bp, 'RestorePulse')
    off = g.branch(g.get('PulseActive'))
    g.set('PulseActive', False)
    for group in ('World', 'Player'):
        rate = V(g.api('ARTimeBlueprintLibrary.GetTimeGroupRate', TimeGroup=group))
        changed = g.branch(g.lt(g.math('Abs', A=g.sub(rate, .05)), .0001))
        applied = g.api('ARTimeBlueprintLibrary.SetTimeGroupRate', TimeGroup=group, Rate=g.get('Previous' + group))
        g.at(changed)
        # Continue from both branches without resetting a rate owned by a later effect.
        gate = g.engine('KismetSystemLibrary.PrintString', InString='', bPrintToScreen=False, bPrintToLog=False)
        need(V(applied, 'then').handle().try_create_connection(pin(gate, 'execute')), 'Restore captured time group')
    g.result()
    g.at(off)
    g.result()
    save_blueprint(bp)
    return bp


def place(g, bp, key, **kwargs):
    mage = controlled_owner(g)
    at = kwargs.pop('at', None) or g.get('CometPoint')
    keep_until_cleanup = kwargs.pop('tracked', False)
    actor = V(spawn(g, bp, at, mage, ViewOwner=mage, Clip=g.get(key + 'Clip'), **kwargs))
    if keep_until_cleanup:
        g.engine('KismetArrayLibrary.Array_Add', TargetArray=g.get('CometTimedFX'), NewItem=actor)
    return actor


def destroy(g, field):
    actor = g.get(field)
    gone = g.branch(g.valid(actor))
    destroyed = g.engine('Actor.K2_DestroyActor', self=actor)
    g.at(gone)
    cleared = g.set(field, 'None')
    need(V(destroyed, 'then').handle().try_create_connection(pin(cleared, 'execute')), 'Clear ' + field)


def write_art(runtime, mark, art):
    from build_merlin_comet import IDLE

    bp, clips, lighting, shake, silhouette = art
    for key, clip in clips.items():
        cdo(runtime).set_editor_property(key + 'Clip', clip)
    g = Graph(runtime, 'RemoveCometStar')
    for item in STAGE_ART:
        destroy(g, item + 'FX')
    g.result()

    g = Graph(runtime, 'ShowCometStar')
    g.own('RemoveCometStar')
    mage = controlled_owner(g)
    _, up = camera_basis(g, mage)
    point = g.get('CometPoint')
    no_light = g.branch(g.valid(g.get('CometLight')))
    initialized = g.cursor
    g.at(no_light)
    created = g.set('CometLight', V(spawn(g, lighting, point, mage)))
    g.at(initialized)
    light_moved = g.engine('Actor.K2_SetActorLocation', self=g.get('CometLight'), NewLocation=point,
                           bSweep=False, bTeleport=True)
    need(V(created, 'then').handle().try_create_connection(pin(light_moved, 'execute')), 'Track room lighting')
    for tier in range(1, 4):
        later = g.branch(cmp_int(g, g.get('CometStage'), tier))
        g.set('CircleFX', place(g, bp, f'Circle{tier}', Layer=-5))
        g.set('StarFX', place(g, bp, f'Star{tier}', at=offset(g, point, up, 300)))
        ray = 'Ray3' if tier == 3 else 'Ray1'
        g.set('RayFX', place(g, bp, ray, WidthFactor=(1, 2, .67)[tier - 1], Layer=20))
        if tier > 1:
            place(g, bp, f'Circle{tier}', Tracking=g.get('CircleFX'), Duration=.23, FromScale=1.,
                  ToScale=1.14, Alpha=.55, Fade=True, Layer=-4, tracked=True)
        g.result()
        g.at(later)
    g.result()

    g = Graph(runtime, 'UpdateCometStarArt')
    elapsed = g.input('Elapsed')
    # v10: the star grows from the caster's hits inside its circle (build_merlin_comet.STAR_CHARGE_STAGES).
    charge = g.get('CometCharge')
    stage = set_local(g, 'NewStarStage', 'int', g.math('Add_IntInt', A=1, B=g.math('Add_IntInt',
                      A=g.math('SelectInt', A=1, B=0, bPickA=g.math('GreaterEqual_IntInt', A=charge, B=15)),
                      B=g.math('SelectInt', A=1, B=0, bPickA=g.math('GreaterEqual_IntInt', A=charge, B=35)))))
    unchanged = g.branch(g.no(cmp_int(g, stage, g.get('CometStage'))))
    g.set('CometStage', stage)
    redraw = g.own('ShowCometStar')
    g.at(unchanged)
    _, up = camera_basis(g, controlled_owner(g))
    point = g.get('CometPoint')
    for field, location in (('CircleFX', point), ('StarFX', offset(g, point, up, 300)), ('RayFX', point), ('CometLight', point)):
        moved = g.engine('Actor.K2_SetActorLocation', self=g.get(field), NewLocation=location,
                         bSweep=False, bTeleport=True)
        if field == 'CircleFX':
            need(V(redraw, 'then').handle().try_create_connection(pin(moved, 'execute')), 'Place refreshed star')
    g.result()

    g = Graph(runtime, 'ShowCometFall')
    destroy(g, 'StarFX')
    destroy(g, 'RayFX')
    call_on(g, lighting, 'Approach', g.get('CometLight'))
    size = g.add(.5, g.mul(.25, g.sub(g.get('CometStage'), 1)))
    g.set('FallingHeadFX', place(g, bp, 'Head', Duration=.58, TravelTime=.4, DropHeight=450,
                                FromScale=g.mul(size, .45), ToScale=size, Layer=82))
    g.set('FallingTailFX', place(g, bp, 'Tail', Duration=.40, DropHeight=450, Height=200,
                                 FromScale=g.mul(size, .65), ToScale=size, Alpha=.8, Layer=81))
    g.set('ShadowFX', place(g, bp, 'Dust', Duration=.4, FromScale=.02, ToScale=.4, Alpha=.45, Layer=-6))
    g.result()

    g = Graph(runtime, 'ShowCometOmen')
    marks = V(g.own('CollectRoomProphecyMarks', Runtime=g.get('CometMap')), 'Marks')
    rune, done = array_loop(g, marks)
    g.branch(g.valid(rune))
    target = get_owner(g, rune)
    point = actor_position(g, target)
    count = external(g, rune, mark, 'Count')
    size = g.math('SelectFloat', A=1., B=g.math('SelectFloat', A=.8, B=.6, bPickA=g.ge(count, 3)), bPickA=g.ge(count, 5))
    for key, duration, rise, fall in (('Omen', .25, 140, 0), ('Meteor', .25, 12, 420)):
        place(g, bp, key, at=point, Tracking=target, Duration=duration, Height=rise,
              DropHeight=fall, FromScale=size, ToScale=size, Layer=81, tracked=True)
    g.at(done)
    g.result()

    g = Graph(runtime, 'ShowCometMarkHit')
    size = g.add(.5, g.mul(g.input('Count'), .1))
    place(g, bp, 'MeteorHit', at=actor_position(g, g.input('Target')), Duration=.3,
          FromScale=size, ToScale=size, Fade=True, tracked=True, Layer=81)
    g.result()

    g = Graph(runtime, 'ShowCometSilhouettes')
    actor, done = actor_loop(g, unreal.ARBaseCharacter.static_class())
    g.branch(V(g.own('IsInProphecyRoom', Runtime=g.get('CometMap'), Target=actor), 'InRoom'))
    sprite = V(g.engine('Actor.GetComponentByClass', self=actor, ComponentClass=unreal.PaperFlipbookComponent.static_class()))
    g.branch(g.valid(sprite))
    g.branch(V(g.engine('SceneComponent.IsVisible', self=sprite)))
    clip = V(g.engine('PaperFlipbookComponent.GetFlipbook', self=sprite))
    g.branch(g.valid(clip))
    spawn(g, silhouette, actor_position(g, actor), controlled_owner(g), BodySource=sprite)
    g.at(done)
    g.result()

    g = Graph(runtime, 'ShowCometImpact')
    for key in ('Circle', 'FallingTail', 'Shadow'):
        destroy(g, key + 'FX')
    call_on(g, lighting, 'Impact', g.get('CometLight'))
    place(g, bp, 'Pillar', Duration=.25, HitStop=True, tracked=True)
    camera = V(g.engine('GameplayStatics.GetPlayerCameraManager', PlayerIndex=0))
    g.engine('PlayerCameraManager.StartCameraShake', self=camera, ShakeClass=class_of(shake))
    place(g, bp, 'Wave', Delay=.03, Duration=.71, FromScale=.12, ToScale=1.36, Layer=81, Fade=True, tracked=True)
    place(g, bp, 'Dust', Duration=.8, FromScale=.2, ToScale=1.25, Layer=-5, Fade=True, tracked=True)
    place(g, bp, 'Embers', Duration=.9, FromScale=.6, ToScale=1.1, Fade=True, tracked=True)
    g.own('ShowCometCrater')
    g.own('ShowCometDragon')
    g.result()

    g = Graph(runtime, 'ShowCometCrater')
    g.set('CraterFX', place(g, bp, 'CraterLoop', Delay=.4, Duration=2.0, Looping=True, Layer=-7))
    g.set('ScarEdgeFX', place(g, bp, 'BurnEdge', Delay=.4, Duration=2.3, Layer=-6, Fade=True))
    g.result()

    g = Graph(runtime, 'ShowCometDragon')
    place(g, bp, 'Dragon', Delay=.39, Duration=.6, Fade=True, tracked=True)
    g.result()

    g = Graph(runtime, 'CleanupComet')
    g.set('CometPhase', IDLE)
    for key in ACTIVE_ART:
        destroy(g, key + 'FX')
    destroy(g, 'CometLight')
    component, done = array_loop(g, g.get('CometTimedFX'))
    g.branch(g.valid(component))
    g.engine('Actor.K2_DestroyActor', self=component)
    g.at(done)
    g.engine('KismetArrayLibrary.Array_Clear', TargetArray=g.get('CometTimedFX'))
    g.result()
