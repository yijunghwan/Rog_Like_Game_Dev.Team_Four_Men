"""Build room-only Blueprint prototypes with the existing map and combat contracts.

Run -RoomVariantsBase, then -RoomVariantsTrap, then -RoomVariantsRooms in fresh editors.
Original room classes, characters, and shared gameplay source are protected by a hash baseline.
"""
from pathlib import Path
import json
import sys

import unreal as u

PROJECT = Path(u.Paths.project_dir()).resolve()
OUT = PROJECT / 'Saved/RoomVariants_20261107'
ROOT = '/Game/Game/Maps/Variants'
BASE = ROOT + '/BP_RoomVariant'
sys.path.insert(0, str(PROJECT / 'Scripts/Player'))
sys.path.insert(0, str(Path(__file__).parent))
from blueprint_tools import Graph, V, variable, declare, compile_bp
from room_variant_layouts import layouts, tiles, world_point, validate, blocked_rectangles, entrance_anchors, spike_visual_height
from room_variant_layouts import SPIKE_ACTIVE_START, SPIKE_ACTIVE_END, SPIKE_CYCLE_SECONDS

B, E = u.BlueprintEditorLibrary, u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
SUB = u.get_engine_subsystem(u.SubobjectDataSubsystem)
SUBLIB = u.SubobjectDataBlueprintFunctionLibrary
COMMAND = u.SystemLibrary.get_command_line()
MODE = next(mode for mode in ['Base', 'Trap', 'Rooms'] if '-RoomVariants' + mode in COMMAND)
SAVED = []


def save(asset):
    assert asset.get_path_name().startswith(ROOT + '/'), asset.get_path_name()
    assert E.save_loaded_asset(asset, False), asset.get_path_name()
    SAVED.append(asset.get_path_name())


def child(path, parent):
    if E.does_asset_exist(path):
        return u.load_asset(path)
    factory = u.BlueprintFactory()
    factory.set_editor_property('parent_class', parent)
    result = TOOLS.create_asset(path.rsplit('/', 1)[1], path.rsplit('/', 1)[0], u.Blueprint, factory)
    assert result, path
    compile_bp(result)
    return result


def component(bp, name, cls=None):
    handles = SUB.k2_gather_subobject_data_for_blueprint(bp)
    # Native roots have no Blueprint template; use their native object for lookup.
    root = next(handle for handle in handles
                if SUBLIB.is_root_component(SUBLIB.get_data(handle)))
    for handle in handles:
        data = SUBLIB.get_data(handle)
        if str(SUBLIB.get_variable_name(data)) == name:
            obj = SUBLIB.get_object_for_blueprint(data, bp)
            if isinstance(obj, u.SceneComponent):
                assert SUB.attach_subobject(root, handle), name
            return obj
    assert cls, name
    handle, reason = SUB.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root, new_class=cls, blueprint_context=bp))
    assert handle, str(reason)
    assert SUB.rename_subobject(handle, u.Text(name))
    return SUBLIB.get_object_for_blueprint(SUBLIB.get_data(handle), bp)


def override(bp, name, call_parent=False):
    if not B.find_graph(bp, name):
        assert B.add_function_override(bp, name), name
    if not call_parent:
        return Graph(bp, name)
    graph = u.BlueprintGraphEditor.get_graph_editor(B.find_graph(bp, name))
    entry = next(node for node in graph.list_all_nodes() if node.get_class().get_name() == 'K2Node_FunctionEntry')
    parent = next(node for node in graph.list_all_nodes() if node.get_class().get_name() == 'K2Node_CallParentFunction')
    graph.remove_nodes([node for node in graph.list_all_nodes() if node not in [entry, parent]])
    for node in [entry, parent]:
        for pin in node.list_all_pins():
            pin.break_pin_links()
    for pin in entry.list_all_pins():
        target = parent.find_input_pin('execute' if str(pin.get_pin_name()) == 'then' else str(pin.get_pin_name()))
        if target.is_valid():
            assert pin.try_create_connection(target)
    helper = object.__new__(Graph)
    helper.bp, helper.name, helper.ed = bp, name, graph
    helper.entry, helper.cursor, helper.used_result = entry, V(parent, 'then'), False
    return helper


def loop(graph, count):
    node = graph.node(graph.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop'),
                      FirstIndex=0, LastIndex=graph.math('Subtract_IntInt', A=count, B=1))
    graph.at(V(node, 'LoopBody'))
    return V(node, 'Index'), V(node, 'Completed')


def vector(graph, x=0., y=0., z=0.):
    return V(graph.engine('KismetMathLibrary.MakeVector', X=x, Y=y, Z=z))


def set_location(graph, target, location):
    graph.engine('SceneComponent.K2_SetRelativeLocation', self=target, NewLocation=location, bSweep=False, bTeleport=True)


def tidy(bp):
    from layout_map_blueprints import plan_graph, TITLES
    TITLES.update(ConfigureRoomSize='방 치수와 바닥 원점', ConfigureRoomEntrances='문·차단·재입장 위치',
                  PaintVariantTerrain='방 바닥·벽·빈 공간 그리기', DrawVariantDoor='연결 방향의 문 타일',
                  AdvanceSpikes='게임 시간에 따른 3초 주기', UpdateSpikes='예고 → 활성 피해 → 휴식',
                  PresentSpikePhase='같은 게임 시간으로 가시 11칸 표시', PresentSpikeTile='한 칸의 방향·프레임 고정',
                  PaintCliffArt='이전 절벽 아트 호환 함수 · 기둥은 벽 타일 사용')
    for graph in B.list_graphs(bp):
        editor = u.BlueprintGraphEditor.get_graph_editor(graph)
        for comment in list(editor.list_comment_nodes()):
            editor.remove_comment_node(comment)
        rows = []
        for node in editor.list_all_nodes():
            if node.get_class().get_name() == 'EdGraphNode_Comment':
                continue
            rows.append(dict(id=node.get_name(), type=node.get_class().get_name(), title=str(node.get_node_title()),
                             x=0, y=0, pins=[dict(name=str(pin.get_pin_name()), direction=str(pin.get_pin_direction()),
                                                 type=pin.get_pin_type().export_text(), value=str(pin.get_pin_value()),
                                                 links=[p.get_owning_node().get_name()+'.'+str(p.get_pin_name())
                                                        for p in pin.list_connected_pins()]) for pin in node.list_all_pins()]))
        if len(rows) < 2:
            continue
        plan = plan_graph(dict(name=graph.get_name(), nodes=rows))
        for node in editor.list_all_nodes():
            if node.get_name() in plan['positions']:
                node.set_node_pos(u.IntPoint(*plan['positions'][node.get_name()]))
        for spec in plan['comments']:
            comment = editor.add_comment_node(spec['text'], u.Vector2D(spec['x'], spec['y']),
                                              u.Vector2D(spec['width'], spec['height']))
            comment.set_editor_property('comment_color', u.LinearColor(.07, .13, .17, 1))
            comment.set_editor_property('font_size', 20)


def finish(bp):
    compile_bp(bp)
    tidy(bp)
    compile_bp(bp)
    save(bp)


if MODE == 'Base':
    parent = B.generated_class(u.load_asset('/Game/Game/Maps/Rooms/BP_RoomBase_XY'))
    bp = child(BASE, parent)
    existing = {v.split('|', 1)[0] for v in u.ARMapAuthoringLibrary.describe_properties(u.get_default_object(B.generated_class(bp)))}
    for name, kind, default in [('VariantWidth', 'int', '17'), ('VariantHeight', 'int', '9'),
                                 ('VariantCells', 'array:int', ''), ('VariantDoorXs', 'array:int', ''),
                                 ('VariantDoorYs', 'array:int', ''), ('VariantClosedCells', 'array:int', '')]:
        if name not in existing:
            variable(bp, name, kind, default)
            B.set_blueprint_variable_category(bp, name, '방 템플릿')
    if not B.find_graph(bp, 'PaintVariantTerrain'):
        declare(bp, 'PaintVariantTerrain')
    if not B.find_graph(bp, 'DrawVariantDoor'):
        declare(bp, 'DrawVariantDoor', {'DirectionIndex': 'int', 'Connected': 'bool', 'Frame': 'int'})
    compile_bp(bp)

    # Dedicated atlas preserves every original tile and adds only inner turns.
    variant_set = u.load_asset(ROOT + '/TS_VariantDungeon')
    assert variant_set, 'Import the dedicated corner tiles first'
    u.get_default_object(B.generated_class(bp)).set_editor_property('TileSet', variant_set)
    handles = SUB.k2_gather_subobject_data_for_blueprint(bp)
    occlusion_data = next(SUBLIB.get_data(handle) for handle in handles
                          if str(SUBLIB.get_variable_name(SUBLIB.get_data(handle))) == 'RoomOcclusion')
    occlusion = SUBLIB.get_object_for_blueprint(occlusion_data, bp)
    assert occlusion
    occlusion.set_editor_property('child_actor_class', B.generated_class(u.load_asset(ROOT + '/BP_VariantRoomOcclusion')))

    black_path = ROOT + '/TS_VariantBlockedVoid'
    black = u.load_asset(black_path) if E.does_asset_exist(black_path) else E.duplicate_asset('/Game/Game/Maps/Rendering/TS_ExteriorBlack', black_path)
    shape = u.SpriteGeometryShape()
    assert shape.import_text('(ShapeType=Box,BoxSize=(X=32,Y=32),BoxPosition=(X=0,Y=0))')
    collision = u.SpriteGeometryCollection()
    collision.set_editor_property('geometry_type', u.SpritePolygonMode.FULLY_CUSTOM)
    collision.set_editor_property('shapes', [shape])
    metadata = u.PaperTileMetadata()
    metadata.set_editor_property('collision_data', collision)
    black.set_editor_property('per_tile_data', [metadata])
    save(black)

    graph = override(bp, 'ConfigureRoomSize')
    graph.set('Map Width', graph.get('VariantWidth'))
    graph.set('Map Height', graph.get('VariantHeight'))
    target = graph.get('TileMap')
    graph.engine('PaperTileMapComponent.CreateNewTileMap', self=target,
                 MapWidth=graph.get('VariantWidth'), MapHeight=graph.get('VariantHeight'),
                 TileWidth=32, TileHeight=32, PixelsPerUnrealUnit=.32, bCreateLayer=True)
    half_x = graph.mul(graph.math('Subtract_IntInt', A=graph.get('VariantWidth'), B=1), -50.)
    half_y = graph.mul(graph.math('Subtract_IntInt', A=graph.get('VariantHeight'), B=1), -50.)
    set_location(graph, target, vector(graph, half_x, half_y))
    graph.engine('SceneComponent.SetRelativeScale3D', self=graph.get('NavFloor'),
                 NewScale3D=vector(graph, graph.get('VariantWidth'), graph.get('VariantHeight'), .1))
    graph.result()

    graph = override(bp, 'GetTileIndexByPosition')
    index = graph.math('Add_IntInt', A=graph.math('Multiply_IntInt', A=graph.input('Y'), B=graph.get('VariantWidth')), B=graph.input('X'))
    graph.result(TileIndex=graph.math('Max', A=0, B=graph.arrayget(graph.get('VariantCells'), index)))

    graph = Graph(bp, 'PaintVariantTerrain')
    target = graph.get('TileMap')
    index, completed = loop(graph, graph.math('Multiply_IntInt', A=graph.get('VariantWidth'), B=graph.get('VariantHeight')))
    value = graph.arrayget(graph.get('VariantCells'), index)
    normal = graph.branch(graph.math('Less_IntInt', A=value, B=0))
    x = graph.math('Percent_IntInt', A=index, B=graph.get('VariantWidth'))
    y = graph.math('Divide_IntInt', A=index, B=graph.get('VariantWidth'))
    void_tile = V(graph.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile', TileIndex=0, TileSet=black))
    graph.engine('PaperTileMapComponent.SetTile', self=target, X=x, Y=y, Layer=0, NewValue=void_tile)
    graph.at(normal)
    normal_tile = V(graph.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile', TileIndex=value, TileSet=graph.get('TileSet')))
    graph.engine('PaperTileMapComponent.SetTile', self=target, X=x, Y=y, Layer=0, NewValue=normal_tile)
    graph.at(completed)
    graph.engine('PaperTileMapComponent.RebuildCollision', self=target)
    graph.call('/Game/Game/Maps/Rooms/BP_RoomBase_XY.BP_RoomBase_XY_C.UpdateRoomOcclusion')
    graph.result()

    graph = override(bp, 'GenerateRoomTiles', True)
    graph.own('PaintVariantTerrain')
    graph.result()

    graph = override(bp, 'ConfigureRoomEntrances', True)
    inward = [(0, 1), (0, -1), (1, 0), (-1, 0)]
    for direction, name in enumerate(['Up', 'Down', 'Left', 'Right']):
        x = graph.sub(graph.mul(graph.arrayget(graph.get('VariantDoorXs'), direction), 100.), graph.get('HalfWidth'))
        y = graph.sub(graph.mul(graph.arrayget(graph.get('VariantDoorYs'), direction), 100.), graph.get('HalfHeight'))
        dx, dy = inward[direction]
        set_location(graph, graph.get('Door_' + name), vector(graph, graph.add(x, dx * 75.), graph.add(y, dy * 75.)))
        set_location(graph, graph.get('DoorBlocker_' + name), vector(graph, x, y))
        set_location(graph, graph.get('Spawn_' + name), vector(graph, graph.add(x, dx * 175.), graph.add(y, dy * 175.), 110.))
    graph.result()

    graph = Graph(bp, 'DrawVariantDoor')
    direction = graph.input('DirectionIndex')
    x = graph.arrayget(graph.get('VariantDoorXs'), direction)
    y = graph.arrayget(graph.get('VariantDoorYs'), direction)
    closed = graph.branch(graph.input('Connected'))
    # Original door atlas order is up, right, down, left, eight frames each.
    for number, offset in enumerate([0, 16, 24, 8]):
        other = graph.branch(graph.math('EqualEqual_IntInt', A=direction, B=number))
        tile = V(graph.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',
                            TileIndex=graph.math('Add_IntInt', A=graph.input('Frame'), B=offset), TileSet=graph.get('DoorTileSet')))
        graph.engine('PaperTileMapComponent.SetTile', self=graph.get('TileMap'), X=x, Y=y, Layer=0, NewValue=tile)
        graph.result()
        graph.at(other)
    graph.result()
    graph.at(closed)
    for number, tile_index in enumerate([4, 6, 7, 5]):
        other = graph.branch(graph.math('EqualEqual_IntInt', A=direction, B=number))
        cell = graph.arrayget(graph.get('VariantClosedCells'), number)
        visible = graph.branch(graph.math('Less_IntInt', A=cell, B=0))
        tile = V(graph.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile', TileIndex=0, TileSet=black))
        graph.engine('PaperTileMapComponent.SetTile', self=graph.get('TileMap'), X=x, Y=y, Layer=0, NewValue=tile)
        graph.result()
        graph.at(visible)
        tile = V(graph.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile', TileIndex=cell, TileSet=graph.get('TileSet')))
        graph.engine('PaperTileMapComponent.SetTile', self=graph.get('TileMap'), X=x, Y=y, Layer=0, NewValue=tile)
        graph.result()
        graph.at(other)
    graph.result()

    for name in ['CloseDoorTile', 'ApplyDoorOpening', 'ApplyDoorAnimationFrame']:
        graph = override(bp, name)
        if name == 'ApplyDoorAnimationFrame':
            graph.set('DoorAnimationFrame', graph.math('Clamp', Value=graph.input('Frame'), Min=0, Max=7))
            for direction, suffix in enumerate(['Up', 'Down', 'Left', 'Right']):
                graph.own('DrawVariantDoor', DirectionIndex=direction, Connected=graph.get('Connected' + suffix), Frame=graph.get('DoorAnimationFrame'))
        elif name == 'CloseDoorTile':
            graph.own('DrawVariantDoor', DirectionIndex=graph.math('Conv_ByteToInt', InByte=graph.input('Direction')), Connected=False, Frame=0)
        else:
            direction = graph.math('Conv_ByteToInt', InByte=graph.input('Direction'))
            for number, suffix in enumerate(['Up', 'Down', 'Left', 'Right']):
                other = graph.branch(graph.math('EqualEqual_IntInt', A=direction, B=number))
                disabled = graph.branch(graph.input('Enabled'))
                graph.own('DrawVariantDoor', DirectionIndex=number, Connected=graph.get('Connected' + suffix), Frame=7)
                graph.engine('PaperTileMapComponent.RebuildCollision', self=graph.get('TileMap'))
                graph.call('/Game/Game/Maps/Rooms/BP_RoomBase_XY.BP_RoomBase_XY_C.UpdateRoomOcclusion')
                graph.result()
                graph.at(disabled)
                graph.own('DrawVariantDoor', DirectionIndex=number, Connected=graph.get('Connected' + suffix), Frame=0)
                graph.engine('PaperTileMapComponent.RebuildCollision', self=graph.get('TileMap'))
                graph.call('/Game/Game/Maps/Rooms/BP_RoomBase_XY.BP_RoomBase_XY_C.UpdateRoomOcclusion')
                graph.result()
                graph.at(other)
        graph.engine('PaperTileMapComponent.RebuildCollision', self=graph.get('TileMap'))
        graph.call('/Game/Game/Maps/Rooms/BP_RoomBase_XY.BP_RoomBase_XY_C.UpdateRoomOcclusion')
        graph.result()
    finish(bp)


if MODE == 'Trap':
    bp = child(ROOT + '/BP_FloorSpikes', u.ARMapPersistentActor)
    existing = {v.split('|', 1)[0] for v in u.ARMapAuthoringLibrary.describe_properties(u.get_default_object(B.generated_class(bp)))}
    for name, kind, default in [('CycleTime', 'real', '0.0'), ('CycleStart', 'real', '0.0'), ('MapActive', 'bool', 'false'),
                                 ('HasDamaged', 'bool', 'false'), ('SpikePhase', 'int', '0')]:
        if name not in existing:
            variable(bp, name, kind, default)
            B.set_blueprint_variable_category(bp, name, '바닥 가시')
    if not B.find_graph(bp, 'UpdateSpikes'):
        declare(bp, 'UpdateSpikes')
    if not B.find_graph(bp, 'AdvanceSpikes'):
        declare(bp, 'AdvanceSpikes')
    if not B.find_graph(bp, 'PresentSpikePhase'):
        declare(bp, 'PresentSpikePhase', {'Phase': 'int', 'Material': B.get_object_reference_type(u.MaterialInterface), 'Raised': 'bool'})
    if not B.find_graph(bp, 'PresentSpikeTile'):
        declare(bp, 'PresentSpikeTile', {'Visual': B.get_object_reference_type(u.PaperFlipbookComponent), 'Rotation':'rotator'})
    compile_bp(bp)
    default = u.get_default_object(B.generated_class(bp))
    tick = default.get_editor_property('primary_actor_tick')
    tick.set_editor_property('start_with_tick_enabled', False)
    default.set_editor_property('primary_actor_tick', tick)
    component(bp, 'EnvironmentSource', u.ARCombatSourceComponent)
    box = component(bp, 'DamageArea', u.BoxComponent)
    box.set_editor_property('box_extent', u.Vector(550, 50, 180))
    body = box.get_editor_property('body_instance')
    assert body.import_text('(CollisionEnabled=QueryOnly,CollisionProfileName="OverlapAllDynamic")')
    box.set_editor_property('body_instance', body)
    box.set_editor_property('generate_overlap_events', True)
    box.set_editor_property('can_ever_affect_navigation', False)

    materials = []
    for name, color in [('Warning', (.65, .4, .025, 1)), ('Active', (.7, .08, .025, 1)), ('Rest', (.15, .16, .17, 1))]:
        path = ROOT + '/M_Spikes' + name
        if E.does_asset_exist(path):
            material = u.load_asset(path)
        else:
            material = TOOLS.create_asset(path.rsplit('/', 1)[1], ROOT, u.Material, u.MaterialFactoryNew())
            material.set_editor_property('shading_model', u.MaterialShadingModel.MSM_UNLIT)
            expression = u.MaterialEditingLibrary.create_material_expression(material, u.MaterialExpressionConstant3Vector)
            expression.set_editor_property('constant', u.LinearColor(*color))
            assert u.MaterialEditingLibrary.connect_material_property(expression, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
            u.MaterialEditingLibrary.recompile_material(material)
            save(material)
        materials.append(material)
    plate = component(bp, 'WarningPlate', u.StaticMeshComponent)
    plate.set_editor_property('static_mesh', u.load_asset('/Engine/BasicShapes/Plane'))
    plate.set_editor_property('relative_location', u.Vector(0, 0, 2))
    plate.set_editor_property('relative_scale3d', u.Vector(11, 1, 1))
    plate.set_editor_property('can_ever_affect_navigation', False)
    plate.set_editor_property('cast_shadow', False)
    plate.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    plate.set_material(0, materials[0])
    plate.set_editor_property('static_mesh', None)
    plate.set_visibility(False)
    for index in range(11):
        cone = component(bp, 'Spike' + str(index), u.StaticMeshComponent)
        cone.set_editor_property('static_mesh', u.load_asset('/Engine/BasicShapes/Cone'))
        cone.set_editor_property('relative_location', u.Vector(index * 100 - 500, 0, 20))
        cone.set_editor_property('relative_scale3d', u.Vector(.35, .35, .7))
        cone.set_editor_property('can_ever_affect_navigation', False)
        cone.set_editor_property('cast_shadow', False)
        cone.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        cone.set_material(0, materials[1])
        cone.set_editor_property('static_mesh', None)
        cone.set_visibility(False)
        visual = component(bp, 'SpikeVisual'+str(index), u.PaperFlipbookComponent)
        visual.set_editor_property('relative_location', u.Vector(index*100-500,0,spike_visual_height(index)))
        visual.set_flipbook(u.load_asset(ROOT+'/Art/Spikes3x3/FB_FloorSpikes_Cycle'))
        visual.set_looping(False)
        visual.stop()
        visual.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        visual.set_editor_property('can_ever_affect_navigation',False)
        visual.set_editor_property('cast_shadow',False)

    graph = Graph(bp, 'SetMapActorActive', event=True)
    active = graph.input('bActive')
    graph.set('MapActive', active)
    graph.set('CycleTime', 0.)
    graph.set('HasDamaged', False)
    graph.engine('Actor.SetActorHiddenInGame', bNewHidden=graph.no(active))
    graph.engine('Actor.SetActorEnableCollision', bNewActorEnableCollision=active)
    disabled = graph.branch(active)
    graph.set('CycleStart', V(graph.engine('GameplayStatics.GetTimeSeconds')))
    graph.own('UpdateSpikes')
    graph.engine('KismetSystemLibrary.K2_SetTimer', FunctionName='AdvanceSpikes', Time=.025, bLooping=True)
    graph.at(disabled)
    graph.engine('KismetSystemLibrary.K2_ClearTimer', FunctionName='AdvanceSpikes')

    # Native persistent map actors do not enable Actor Tick. A world timer also
    # pauses with gameplay and is cleared when this room is deactivated.
    graph = Graph(bp, 'ReceiveTick', event=True)
    graph = Graph(bp, 'AdvanceSpikes')
    inactive = graph.branch(graph.get('MapActive'))
    elapsed = graph.sub(V(graph.engine('GameplayStatics.GetTimeSeconds')), graph.get('CycleStart'))
    graph.set('CycleTime', graph.math('Percent_FloatFloat', A=elapsed, B=SPIKE_CYCLE_SECONDS))
    graph.own('UpdateSpikes')
    graph.result()
    graph.at(inactive)
    graph.result()

    graph = Graph(bp, 'PresentSpikePhase')
    graph.set('SpikePhase', graph.input('Phase'))
    camera = V(graph.engine('GameplayStatics.GetPlayerCameraManager',PlayerIndex=0))
    rotation = V(graph.engine('PlayerCameraManager.GetCameraRotation',self=camera))
    facing = V(graph.engine('KismetMathLibrary.MakeRotFromXZ',
        X=V(graph.engine('KismetMathLibrary.GetRightVector',InRot=rotation)),
        Z=V(graph.engine('KismetMathLibrary.GetUpVector',InRot=rotation))))
    for index in range(11):
        graph.own('PresentSpikeTile',Visual=graph.get('SpikeVisual'+str(index)),Rotation=facing)
    graph.result()

    graph = Graph(bp, 'PresentSpikeTile')
    visual = graph.input('Visual')
    graph.call('/Script/Paper2D.PaperFlipbookComponent.Stop',self=visual)
    graph.call('/Script/Paper2D.PaperFlipbookComponent.SetPlaybackPosition',self=visual,NewPosition=graph.get('CycleTime'),bFireEvents=False)
    graph.engine('SceneComponent.K2_SetWorldRotation',self=visual,NewRotation=graph.input('Rotation'),bSweep=False,bTeleport=True)
    graph.result()

    def show_phase(graph, phase):
        graph.own('PresentSpikePhase', Phase=phase, Material=materials[phase], Raised=phase == 1)

    graph = Graph(bp, 'UpdateSpikes')
    after_warning = graph.branch(graph.lt(graph.get('CycleTime'), SPIKE_ACTIVE_START))
    graph.set('HasDamaged', False)
    show_phase(graph, 0)
    graph.result()
    graph.at(after_warning)
    resting = graph.branch(graph.lt(graph.get('CycleTime'), SPIKE_ACTIVE_END))
    show_phase(graph, 1)
    already_damaged = graph.branch(graph.no(graph.get('HasDamaged')))
    player = V(graph.engine('GameplayStatics.GetPlayerCharacter', PlayerIndex=0))
    no_player = graph.branch(graph.valid(player))
    outside = graph.branch(V(graph.engine('PrimitiveComponent.IsOverlappingActor', self=graph.get('DamageArea'), Other=player)))
    health = V(graph.engine('Actor.GetComponentByClass', self=player, ComponentClass=u.ARHealthComponent.static_class()))
    max_health = V(graph.api('ARHealthComponent.GetMaxHealth', self=health))
    request = graph.action('Utilities|Struct|MakeARCombatDamageRequest',
                           Target=player, BaseDamage=graph.mul(max_health, .1),
                           bGuaranteedHit=True, bApplyEvasion=False, bIgnoreDefense=True,
                           bCanCrit=False, bApplyAmplification=False, bApplyGroggyDamage=False,
                           bApplyOnHitEffects=False, bApplyAbsorption=False,
                           bIgnoreDamageNameInterval=True, DamageName='Map.FloorSpikes')
    self_node = None
    for node_name in graph.ed.list_available_nodes([]):
        if node_name.split('|')[0] not in ['Variables', '변수']:
            continue
        candidate = graph.ed.create_node_from_name(node_name, u.Vector2D(), [])
        if candidate and candidate.get_class().get_name() == 'K2Node_Self':
            self_node = candidate
            break
        if candidate:
            graph.ed.remove_nodes([candidate])
    assert self_node, 'Self reference action is required for the environment damage source'
    self_pin = next(pin for pin in self_node.list_all_pins() if 'OUTPUT' in str(pin.get_pin_direction()))
    from blueprint_tools import put
    put(request, 'Attacker', V(self_node, str(self_pin.get_pin_name())))
    graph.set('HasDamaged', True)
    graph.api('ARCombatBlueprintLibrary.ApplyCombatDamage', Request=V(request, 'ARCombatDamageRequest'))
    graph.result()
    for branch in [outside, no_player, already_damaged]:
        graph.at(branch)
        graph.result()
    graph.at(resting)
    graph.set('HasDamaged', False)
    show_phase(graph, 2)
    graph.result()
    finish(bp)


if MODE == 'Rooms':
    validate()
    for name, room in layouts().items():
        if ('-CliffArtOnly' in COMMAND or '-PillarsOnly' in COMMAND) and room['family']!='Cliff':
            continue
        bp = child(ROOT + '/BP_Room_' + name, B.generated_class(u.load_asset(BASE)))
        default = u.get_default_object(B.generated_class(bp))
        default.set_editor_property('TileSet', u.load_asset(ROOT + '/TS_VariantDungeon'))
        width, height = room['size']
        doors = entrance_anchors(room)
        cells = tiles(room)
        closed = [[4, 6, 7, 5][i] if i in room['doors'] else cells[doors[i][1] * width + doors[i][0]] for i in range(4)]
        for key, value in [('VariantWidth', width), ('VariantHeight', height), ('VariantCells', tiles(room)),
                           ('VariantDoorXs', [doors[i][0] for i in range(4)]), ('VariantDoorYs', [doors[i][1] for i in range(4)]),
                           ('VariantClosedCells', closed)]:
            default.set_editor_property(key, value)
        finish(bp)
        if room['family']=='Cliff':
            # Remove the old pit painter; the inherited terrain pass draws pillars.
            for obsolete in ['GenerateRoomTiles','PaintCliffArt']:
                old=B.find_graph(bp,obsolete)
                if old:B.remove_graph(bp,old)
            finish(bp)
        if '-CliffArtOnly' in COMMAND:
            continue
        layout = child(ROOT + '/BP_Layout_' + name, u.ARMapLayoutActor)
        # A smaller rectangle list must not leave old blocking components active.
        for handle in SUB.k2_gather_subobject_data_for_blueprint(layout):
            data=SUBLIB.get_data(handle)
            if str(SUBLIB.get_variable_name(data)).startswith('BlockedArea'):
                old=SUBLIB.get_object_for_blueprint(data,layout)
                old.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
                old.set_editor_property('can_ever_affect_navigation',False)
        for index, (x0, y0, x1, y1) in enumerate(blocked_rectangles(room)):
            blocker = component(layout, 'BlockedArea' + str(index).zfill(2), u.BoxComponent)
            origin = u.Vector(*world_point(room, ((x0 + x1 - 1) / 2, (y0 + y1 - 1) / 2), 200))
            blocker.set_editor_property('relative_location', origin)
            blocker.set_editor_property('box_extent', u.Vector((x1 - x0) * 50, (y1 - y0) * 50, 250))
            blocker.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            blocker.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
            blocker.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN, u.CollisionResponseType.ECR_BLOCK)
            blocker.set_editor_property('can_ever_affect_navigation', True)
            blocker.set_editor_property('dynamic_obstacle', True)
            blocker.set_editor_property('use_system_default_obstacle_area_class', False)
            blocker.set_editor_property('area_class_override', u.NavArea_Null.static_class())
            if any(x0 >= px and x1 <= px + pw and y0 >= py and y1 <= py + ph for px, py, pw, ph in room.get('pillars', [])):
                # 2026-11-26: pillars stop projectiles like walls. Enemy projectile spheres (WorldDynamic) block
                # ARWorldObstacle; player/relic sweeps query WorldStatic/WorldDynamic/ARWorldObstacle objects.
                blocker.set_collision_object_type(u.CollisionChannel.cast(20))  # ECC_GameTraceChannel7 = ARWorldObstacle
                blocker.set_collision_response_to_channel(u.CollisionChannel.ECC_WORLD_DYNAMIC, u.CollisionResponseType.ECR_BLOCK)
        for index, point in enumerate(room['spawn'], 1):
            marker = component(layout, 'Enemy' + str(index), u.ARMapSpawnPointComponent)
            marker.set_editor_property('marker_id', 'Goblin_' + str(index).zfill(2))
            marker.set_editor_property('relative_location', u.Vector(*world_point(room, point)))
        reward = component(layout, 'ClearReward', u.ARMapSpawnPointComponent)
        reward.set_editor_property('marker_id', '보상')
        reward.set_editor_property('relative_location', u.Vector(*world_point(room, room['reward'], 40)))
        if room['family'] == 'Spikes':
            hazard_class = B.generated_class(u.load_asset(ROOT + '/BP_FloorSpikes'))
            for index, point in enumerate(room['hazards']):
                placement = component(layout, 'FloorSpikes' + str(index), u.ARMapPlacementComponent)
                placement.set_editor_property('placement_id', 'FloorSpikes_' + str(index))
                placement.set_editor_property('actor_class', hazard_class)
                placement.set_editor_property('role', u.ARMapActorRole.ENVIRONMENT)
                placement.set_editor_property('relative_location', u.Vector(*world_point(room, point, 0)))
                placement.set_editor_property('relative_rotation', u.Rotator(pitch=0, yaw=90 * room['hazard_axis'], roll=0))
        finish(layout)
        path = ROOT + '/DA_Room_' + name
        source = '/Game/Game/Maps/Data/Rooms/DA_Room_' + ('Trap' if room['family'] == 'Spikes' else 'Normal') + '_01'
        definition = u.load_asset(path) if E.does_asset_exist(path) else E.duplicate_asset(source, path)
        for key, value in [('variant_id', name), ('display_name', room['label']), ('allowed_entrances', sum(1 << d for d in room['doors'])),
                           ('room_host_class', B.generated_class(bp)), ('layout_class', B.generated_class(layout))]:
            definition.set_editor_property(key, value)
        save(definition)


(OUT / ('created_' + MODE.lower() + '.json')).write_text(json.dumps({'success': True, 'saved': SAVED}, ensure_ascii=False, indent=2), encoding='utf-8')
print('ROOM_VARIANTS_' + MODE.upper() + '_OK', len(SAVED))
