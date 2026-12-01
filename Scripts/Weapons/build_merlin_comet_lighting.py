"""Comet-only lighting. A camera-facing room mask leaves the hit ring clear."""

import unreal

from build_merlin_staff import A, ART, ROOT, TAG, Graph, V, add_component, cdo, fresh_blueprint, need, obj, save, save_blueprint
from build_merlin_spells import register_fields

LIGHTING = ROOT + '/Actors/BP_MerlinCometLighting'
MASK = ART + '/Effects/PendragonComet/M_RoomLightMask'
PLANE = '/Engine/BasicShapes/Plane'


def room_mask():
    existing = A.load_asset(MASK)
    if existing:
        return existing
    directory, name = MASK.rsplit('/', 1)
    factory = unreal.AssetToolsHelpers.get_asset_tools()
    material = factory.create_asset(name, directory, unreal.Material, unreal.MaterialFactoryNew())
    edit = unreal.MaterialEditingLibrary
    material.set_editor_property('blend_mode', unreal.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property('two_sided', True)
    material.set_editor_property('disable_depth_test', True)

    def node(klass):
        return edit.create_material_expression(material, klass)

    uv = node(unreal.MaterialExpressionTextureCoordinate)
    tint = node(unreal.MaterialExpressionVectorParameter)
    tint.set_editor_property('parameter_name', 'Tint')
    tint.set_editor_property('default_value', unreal.LinearColor(0, 0, 0, 1))
    parameters = {}
    for key, value in (('Radius', 400), ('Strength', .44)):
        scalar = node(unreal.MaterialExpressionScalarParameter)
        scalar.set_editor_property('parameter_name', key)
        scalar.set_editor_property('default_value', value)
        parameters[key] = scalar
    mask = node(unreal.MaterialExpressionCustom)
    mask.set_editor_property('code', '''
if (Radius < 0.0) return Strength;
float2 cell = (floor((UV - 0.5) * (8192.0 / 3.125)) + 0.5) * 3.125;
return step(Radius, length(cell)) * Strength;
''')
    mask.set_editor_property('output_type', unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    inputs = []
    for name in ('UV', 'Radius', 'Strength'):
        port = unreal.CustomInput()
        port.set_editor_property('input_name', name)
        inputs.append(port)
    mask.set_editor_property('inputs', inputs)
    for name, expression in {'UV': uv, **parameters}.items():
        need(edit.connect_material_expressions(expression, '', mask, name), 'Connect mask ' + name)
    need(edit.connect_material_property(tint, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR), 'Mask tint')
    need(edit.connect_material_property(mask, '', unreal.MaterialProperty.MP_OPACITY), 'Mask opacity')
    edit.layout_material_expressions(material)
    edit.recompile_material(material)
    save(material)
    return material


def lighting_blueprint(author):
    if not author:
        return A.load_asset(LIGHTING)
    material = room_mask()
    bp, created = fresh_blueprint(LIGHTING, unreal.Actor)
    if created:
        plane = add_component(bp, 'RoomPlane', unreal.StaticMeshComponent)
        plane.set_mobility(unreal.ComponentMobility.MOVABLE)
        plane.set_editor_property('static_mesh', A.load_asset(PLANE))
        plane.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        plane.set_editor_property('cast_shadow', False)
        plane.set_editor_property('translucency_sort_priority', 80)
    fields = [
        ('Mask', obj(unreal.MaterialInstanceDynamic), '', False), ('LightPhase', 'int', '0', False),
        ('ImpactReal', 'real', '0', False), ('ImpactPlayer', 'real', '0', False),
    ]
    register_fields(bp, fields, {
        'Approach': ({}, {}), 'Impact': ({}, {}), 'UpdateLight': ({}, {}),
        'SetLight': ({'Tint': unreal.BlueprintEditorLibrary.get_struct_type(unreal.load_object(None, '/Script/CoreUObject.LinearColor')),
                      'Radius': 'real', 'Strength': 'real'}, {}),
    })
    if created:
        save(bp)

    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    part = g.get('RoomPlane')
    g.engine('SceneComponent.SetWorldScale3D', self=part, NewScale='(X=81.92,Y=81.92,Z=1)')
    mid = g.engine('PrimitiveComponent.CreateDynamicMaterialInstance', self=part, ElementIndex=0, SourceMaterial=material)
    g.set('Mask', V(mid))
    g.own('SetLight', Tint=g.math('MakeColor', R=0, G=0, B=0, A=1), Radius=400, Strength=.42)
    g.engine('Actor.SetActorTickEnabled', bEnabled=True)

    g = Graph(bp, 'ReceiveTick', event=True)
    g.own('UpdateLight')

    g = Graph(bp, 'SetLight')
    mid = g.get('Mask')
    for field, fn in (('Tint', 'SetVectorParameterValue'), ('Radius', 'SetScalarParameterValue'),
                      ('Strength', 'SetScalarParameterValue')):
        g.engine('MaterialInstanceDynamic.' + fn, self=mid, ParameterName=field, Value=g.input(field))
    g.result()

    g = Graph(bp, 'Approach')
    g.set('LightPhase', 1)
    g.own('SetLight', Tint=g.math('MakeColor', R=0, G=0, B=0, A=1), Radius=400, Strength=.82)
    g.result()

    g = Graph(bp, 'Impact')
    g.set('LightPhase', 2)
    g.set('ImpactReal', V(g.engine('GameplayStatics.GetRealTimeSeconds')))
    g.set('ImpactPlayer', g.now())
    g.engine('PrimitiveComponent.SetTranslucentSortPriority', self=g.get('RoomPlane'), NewTranslucentSortPriority=100)
    g.own('SetLight', Tint=g.math('MakeColor', R=1, G=1, B=1, A=1), Radius=-1, Strength=1)
    g.result()

    g = Graph(bp, 'UpdateLight')
    not_hit = g.branch(g.ge(g.get('LightPhase'), 2))
    age = g.sub(V(g.engine('GameplayStatics.GetRealTimeSeconds')), g.get('ImpactReal'))
    first_frame = g.branch(g.ge(age, .017))
    whiteout = g.branch(g.ge(age, .05))
    g.engine('PrimitiveComponent.SetTranslucentSortPriority', self=g.get('RoomPlane'), NewTranslucentSortPriority=80)
    elapsed = g.sub(g.now(), g.get('ImpactPlayer'))
    fade = g.math('FClamp', Value=g.div(elapsed, 2.4), Min=0, Max=1)
    g.own('SetLight', Tint=g.math('MakeColor', R=0, G=0, B=0, A=1), Radius=400, Strength=g.mul(.62, g.sub(1, fade)))
    g.result()
    g.at(whiteout)
    g.own('SetLight', Tint=g.math('MakeColor', R=1, G=.79, B=.48, A=1), Radius=-1, Strength=.82)
    g.result()
    for skipped in (not_hit, first_frame):
        g.at(skipped)
        g.result()
    save_blueprint(bp)
    return bp


def silhouette_blueprint(author, material):
    path = ROOT + '/Actors/BP_MerlinCometSilhouette'
    if not author:
        return A.load_asset(path)
    bp, created = fresh_blueprint(path, unreal.Actor)
    if not created:
        return bp
    silhouette = add_component(bp, 'OutlineImage', unreal.PaperFlipbookComponent)
    silhouette.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    silhouette.set_editor_property('translucency_sort_priority', 110)
    register_fields(bp, [
        ('BodySource', obj(unreal.PaperFlipbookComponent), '', True), ('EndsAt', 'real', '0', False),
    ], {})
    g = Graph(bp, 'ReceiveBeginPlay', event=True)
    original, image = g.get('BodySource'), g.get('OutlineImage')
    clip = V(g.engine('PaperFlipbookComponent.GetFlipbook', self=original))
    transform = V(g.engine('SceneComponent.K2_GetComponentToWorld', self=original))
    position = V(g.engine('PaperFlipbookComponent.GetPlaybackPosition', self=original))
    g.engine('PaperFlipbookComponent.SetFlipbook', self=image, NewFlipbook=clip)
    g.engine('PrimitiveComponent.SetMaterial', self=image, ElementIndex=0, Material=material)
    g.engine('PaperFlipbookComponent.Stop', self=image)
    g.engine('PaperFlipbookComponent.SetPlaybackPosition', self=image, NewPosition=position, bFireEvents=False)
    g.engine('SceneComponent.K2_SetWorldTransform', self=image, NewTransform=transform, bTeleport=True)
    g.engine('PaperFlipbookComponent.SetSpriteColor', self=image, NewColor=g.math('MakeColor', R=0, G=0, B=0, A=1))
    g.set('EndsAt', g.add(V(g.engine('GameplayStatics.GetRealTimeSeconds')), .017))
    g.engine('Actor.SetActorTickEnabled', bEnabled=True)
    g = Graph(bp, 'ReceiveTick', event=True)
    g.branch(g.ge(V(g.engine('GameplayStatics.GetRealTimeSeconds')), g.get('EndsAt')))
    g.engine('Actor.K2_DestroyActor')
    save_blueprint(bp)
    return bp


def impact_shake(author):
    path = ROOT + '/Actors/BP_MerlinCometShake'
    if not author:
        return A.load_asset(path)
    parent = unreal.load_class(None, '/Script/EngineCameras.LegacyCameraShake')
    need(parent, 'Engine camera shake class')
    existing = A.load_asset(path)
    if existing and A.get_metadata_tag(existing, TAG) != '1':
        need(isinstance(cdo(existing), unreal.LegacyCameraShake), 'Existing comet shake belongs to the engine camera system')
        A.set_metadata_tag(existing, TAG, '1')
        save(existing)
    bp, created = fresh_blueprint(path, parent)
    if created:
        data = cdo(bp)
        for key, value in (('oscillation_duration', .24), ('oscillation_blend_in_time', .015),
                           ('oscillation_blend_out_time', .2)):
            data.set_editor_property(key, value)
        offset = data.get_editor_property('loc_oscillation')
        for axis, strength, frequency in (('y', 13., 112.), ('z', 8., 150.)):
            curve = offset.get_editor_property(axis)
            curve.set_editor_property('amplitude', strength)
            curve.set_editor_property('frequency', frequency)
            offset.set_editor_property(axis, curve)
        data.set_editor_property('loc_oscillation', offset)
        A.set_metadata_tag(bp, TAG, '1')
        save(bp)
    return bp
