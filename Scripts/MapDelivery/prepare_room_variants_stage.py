"""Save editable tilemaps and a representative test floor before live integration."""
from pathlib import Path
import json
import sys

import unreal as u

PROJECT = Path(u.Paths.project_dir()).resolve()
OUT = PROJECT / 'Saved/RoomVariants_20261107'
ROOT = '/Game/Game/Maps/Variants'
SOURCE = '/Game/Game/Maps/Data/Floors/DA_Floor_Example_01'
E, B = u.EditorAssetLibrary, u.BlueprintEditorLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
sys.path.insert(0, str(Path(__file__).parent))
from room_variant_layouts import layouts, tiles

report = dict(success=False, rooms=[], floors=[])


def save(asset):
    assert asset.get_path_name().startswith((ROOT + '/', '/Game/Game/Maps/Authoring/Tilemaps/TM_Variant_'))
    assert E.save_loaded_asset(asset, False)


def clone(path, source):
    return u.load_asset(path) if E.does_asset_exist(path) else E.duplicate_asset(source, path)


def group(name, room_names, connection=u.ARMapConnectionRule.ANY):
    value = u.ARMapGroupDefinition()
    value.set_editor_property('group_id', name)
    value.set_editor_property('display_name', name)
    value.set_editor_property('weight', 1.6)
    value.set_editor_property('connection_rule', connection)
    candidates = []
    for room_name in room_names:
        candidate = u.ARMapRoomCandidate()
        candidate.set_editor_property('room', u.load_asset(ROOT + '/DA_Room_' + room_name))
        candidate.set_editor_property('weight', 1.)
        candidates.append(candidate)
    value.set_editor_property('candidates', candidates)
    return value


if '-CommitRoomVariants' in u.SystemLibrary.get_command_line():
    source = u.load_asset(SOURCE)
    target = u.load_asset(ROOT + '/DA_Floor_RoomVariants')
    assert target and (OUT / 'pie-result.json').exists(), 'Actual PIE evidence is required'
    result = json.loads((OUT / 'pie-result.json').read_text(encoding='utf-8'))
    assert result['success'], result.get('error')
    expected = json.loads((OUT / 'inspect.json').read_text(encoding='utf-8'))[SOURCE]['fields']
    actual = list(u.ARMapAuthoringLibrary.describe_properties(source))
    assert actual == expected, 'The original floor changed after the baseline'
    source.set_editor_property('groups', target.get_editor_property('groups'))
    assert E.save_loaded_asset(source, False)
    report.update(success=True, integrated=SOURCE)
else:
    source = u.load_asset(SOURCE)
    for name, room in layouts().items():
        if '-CliffArtOnly' in u.SystemLibrary.get_command_line() and room['family']!='Cliff':
            continue
        bp = u.load_asset(ROOT + '/BP_Room_' + name)
        assert B.compile_blueprint(bp)
        host = ACTORS.spawn_actor_from_class(B.generated_class(bp), u.Vector())
        assert host, name
        kind = type(host.get_editor_property('CurrentRoomType'))
        host.call_method('GenerateRoomTiles', (u.IntPoint(), kind.NORMAL))
        component = host.get_component_by_class(u.PaperTileMapComponent)
        tilemap = component.get_editor_property('tile_map')
        width, height = room['size']
        assert tilemap.get_editor_property('map_width') == width, name
        assert tilemap.get_editor_property('map_height') == height, name
        p0 = component.get_tile_center_position(0, 0, 0, True)
        px = component.get_tile_center_position(1, 0, 0, True)
        py = component.get_tile_center_position(0, 1, 0, True)
        assert abs((px - p0).length() - 100) < .01 and abs((py - p0).length() - 100) < .01, name
        occlusion = host.get_editor_property('RoomOcclusion').get_editor_property('child_actor')
        assert occlusion.get_class() == B.generated_class(u.load_asset(ROOT + '/BP_VariantRoomOcclusion')), name
        door_enum = type(host.get_editor_property('StageExitDirection'))
        door_checks = []
        for direction in range(4):
            enabled = direction in room['doors']
            host.call_method('SetDoorEnabled', (door_enum.cast(direction), enabled))
            if enabled:
                x, y = room['doors'][direction]
                point = component.get_tile_center_position(x, y, 0, True)
                suffix = ['Up', 'Down', 'Left', 'Right'][direction]
                blocker = host.get_editor_property('DoorBlocker_' + suffix).get_world_location()
                assert abs(point.x - blocker.x) < .01 and abs(point.y - blocker.y) < .01, (name, direction, str(point), str(blocker))
                door_checks.append(dict(direction=direction, tile=[x, y], world=str(point)))
        path = '/Game/Game/Maps/Authoring/Tilemaps/TM_Variant_' + name
        if E.does_asset_exist(path):
            template = u.load_asset(path)
        else:
            template = TOOLS.duplicate_asset(path.rsplit('/', 1)[1], path.rsplit('/', 1)[0], tilemap)
        assert template, name
        template.set_editor_property('map_width',width)
        template.set_editor_property('map_height',height)
        assert (template.map_width, template.map_height) == (width, height), name
        template.set_editor_property('pixels_per_unreal_unit', tilemap.get_editor_property('pixels_per_unreal_unit'))
        template.set_editor_property('tile_width', tilemap.get_editor_property('tile_width'))
        template.set_editor_property('tile_height', tilemap.get_editor_property('tile_height'))
        source_layers = tilemap.get_editor_property('tile_layers')
        target_layers = list(template.get_editor_property('tile_layers'))
        assert len(source_layers) <= len(target_layers), name
        if len(target_layers) != len(source_layers):
            template.set_editor_property('tile_layers', target_layers[:len(source_layers)])
        for layer in range(len(tilemap.get_editor_property('tile_layers'))):
            for y in range(height):
                for x in range(width):
                    cell = u.ARMapRuntimeTestLibrary.read_template_tile(tilemap, x, y, layer)
                    assert u.ARMapRuntimeTestLibrary.write_template_tile(template, x, y, layer, cell), (name, x, y)
        save(template)
        definition = u.load_asset(ROOT + '/DA_Room_' + name)
        if definition.get_editor_property('template_tile_map')!=template:
            definition.set_editor_property('template_tile_map', template)
            save(definition)
        report['rooms'].append(dict(name=name, dimensions=[width, height], door_checks=door_checks, template=path))
        ACTORS.destroy_actor(host)

    if '-RoomVariantsTilesOnly' not in u.SystemLibrary.get_command_line():
        groups = [item for item in source.get_editor_property('groups')
                  if str(item.get_editor_property('group_id')) not in ['Straight', 'Corner', 'Cliff', 'Trap']]
        normal = next(item for item in groups if str(item.get_editor_property('group_id')) == 'Normal')
        normal.set_editor_property('weight', 1.6)
        groups += [group('Straight', ['Straight_0', 'Straight_1'], u.ARMapConnectionRule.NON_LEAF),
                   group('Corner', ['Corner_' + str(i) for i in range(4)], u.ARMapConnectionRule.NON_LEAF),
                   group('Cliff', ['Cliff_0']),
                   group('Trap', ['Spikes_0', 'Spikes_1'], u.ARMapConnectionRule.NON_LEAF)]
        for testing in [False, True]:
            name = 'DA_Floor_RoomVariants' + ('_Test' if testing else '')
            floor = clone(ROOT + '/' + name, SOURCE)
            floor.set_editor_property('floor_id', 'RoomVariants_Test' if testing else 'RoomVariants')
            floor.set_editor_property('display_name', '새 방 템플릿 검증층' if testing else '일반방 5종 무작위 층')
            floor.set_editor_property('groups', groups)
            if testing:
                requirements = [item for item in source.get_editor_property('requirements')
                                if str(item.get_editor_property('group_id')) == 'Boss']
                for family in ['Normal', 'Straight', 'Corner', 'Cliff', 'Trap']:
                    required = u.ARMapRequiredPlacement()
                    required.set_editor_property('requirement_id', 'Preview_' + family)
                    required.set_editor_property('group_id', family)
                    required.set_editor_property('count', 1)
                    requirements.append(required)
                floor.set_editor_property('requirements', requirements)
            floor.set_editor_property('next_floor', floor)
            save(floor)
            report['floors'].append(floor.get_path_name())

        level = u.get_editor_subsystem(u.LevelEditorSubsystem)
        assert level.load_level('/Game/Game/Maps/Main/LevelTestXY')
        world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        manager_class = u.load_class(None, '/Game/Game/Maps/System/BP_RoomManager.BP_RoomManager_C')
        managers = u.GameplayStatics.get_all_actors_of_class(world, manager_class)
        assert len(managers) == 1
        runtime = managers[0].get_component_by_class(u.ARMapRuntimeComponent)
        runtime.set_editor_property('initial_floor', u.load_asset(ROOT + '/DA_Floor_RoomVariants_Test'))
        assert u.EditorLoadingAndSavingUtils.save_map(world, ROOT + '/L_RoomVariants')
        report['success'] = True
    report['success'] = True

(OUT / ('integrated.json' if '-CommitRoomVariants' in u.SystemLibrary.get_command_line() else 'prepared.json')).write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('ROOM_VARIANTS_STAGE_OK', len(report['rooms']))
