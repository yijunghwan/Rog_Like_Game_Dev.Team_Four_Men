"""Verify reloaded Blueprint layouts and room-only assets without rewriting them."""
from pathlib import Path
import json
import sys
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
O = P / 'Saved/RoomVariants_20261107'
ROOT = '/Game/Game/Maps/Variants'
sys.path.insert(0, str(Path(__file__).parent))
from layout_map_blueprints import size
from room_variant_layouts import layouts, world_point, tiles, entrance_anchors, cliff_art_cells

B, G = u.BlueprintEditorLibrary, u.BlueprintGraphEditor
A = u.get_editor_subsystem(u.EditorActorSubsystem)
report = dict(success=False, blueprints=[], graphs=0, nodes=0, comments=0, markers=0, terrain_cells=0, corners=0)
paths = [ROOT + '/BP_RoomVariant', ROOT + '/BP_FloorSpikes']
paths.append(ROOT + '/BP_VariantRoomOcclusion')
paths += [ROOT + '/BP_' + prefix + '_' + name for name in layouts() for prefix in ['Room', 'Layout']]
for path in paths:
    bp = u.load_asset(path)
    assert B.compile_blueprint(bp), path
    assert bp.get_editor_property('status') == u.BlueprintStatus.BS_UP_TO_DATE, path
    for graph in B.list_graphs(bp):
        ed = G.get_graph_editor(graph)
        assert not ed.list_nodes_with_errors(), graph.get_path_name()
        rectangles = []
        for node in ed.list_all_nodes():
            if node.get_class().get_name() == 'EdGraphNode_Comment':
                continue
            spec = dict(type=node.get_class().get_name(), title=str(node.get_node_title()),
                        pins=[dict(name=str(p.get_pin_name()), direction=str(p.get_pin_direction()),
                                   value=str(p.get_pin_value()), links=[str(q) for q in p.list_connected_pins()])
                              for p in node.list_all_pins()])
            x, y = node.get_node_pos().x, node.get_node_pos().y
            w, h = size(spec)
            for a, b, c, d in rectangles:
                assert x + w <= a or a + c <= x or y + h <= b or b + d <= y, (path, graph.get_name(), node.get_name())
            rectangles.append((x, y, w, h))
        report['graphs'] += bool(rectangles)
        report['nodes'] += len(rectangles)
        report['comments'] += len(ed.list_comment_nodes())
    if '-RepairCommentGuids' in u.SystemLibrary.get_command_line():
        # UEdGraphNode::PostLoad creates missing IDs; save the repaired package.
        assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
    report['blueprints'].append(path)

for name, room in layouts().items():
    host_bp = u.load_asset(ROOT + '/BP_Room_' + name)
    default = u.get_default_object(B.generated_class(host_bp))
    expected = tiles(room)
    assert list(default.get_editor_property('VariantCells')) == expected, name
    anchors = entrance_anchors(room)
    assert list(default.get_editor_property('VariantDoorXs')) == [anchors[d][0] for d in range(4)], (name,'entry X')
    assert list(default.get_editor_property('VariantDoorYs')) == [anchors[d][1] for d in range(4)], (name,'entry Y')
    tilemap = u.load_asset('/Game/Game/Maps/Authoring/Tilemaps/TM_Variant_' + name)
    assert abs(tilemap.get_editor_property('pixels_per_unreal_unit') - .32) < .00001, name
    width, height = room['size']
    art=cliff_art_cells(room)
    for y in range(height):
        for x in range(width):
            if (x, y) in room['doors'].values():
                continue
            cell = u.ARMapRuntimeTestLibrary.read_template_tile(tilemap, x, y, 0)
            index = expected[y * width + x]
            if (x,y) in art:
                assert cell.get_editor_property('tile_set')==u.load_asset(ROOT+'/Art/TrapCliff/TS_Cliff32'),(name,x,y,'cliff atlas')
                assert cell.get_editor_property('packed_tile_index')==art[x,y],(name,x,y,'cliff index')
            elif index < 0:
                assert cell.get_editor_property('tile_set') == u.load_asset(ROOT + '/TS_VariantBlockedVoid'), (name, x, y)
            else:
                actual = cell.get_editor_property('packed_tile_index')
                assert actual == index, (name, x, y, index, actual)
                assert cell.get_editor_property('tile_set') == u.load_asset(ROOT + '/TS_VariantDungeon'), (name, x, y, 'atlas')
            report['terrain_cells'] += 1
            report['corners'] += index in range(20, 28)
    actor = A.spawn_actor_from_class(B.generated_class(u.load_asset(ROOT + '/BP_Layout_' + name)), u.Vector())
    assert actor
    assert actor.get_editor_property('root_component').get_world_location().length() < .01, name
    for i, point in enumerate(room['spawn'], 1):
        marker = next(c for c in actor.get_components_by_class(u.ARMapSpawnPointComponent)
                      if str(c.marker_id) == 'Goblin_' + str(i).zfill(2))
        assert (marker.get_world_location() - u.Vector(*world_point(room, point))).length() < .01, (name, i)
        report['markers'] += 1
    A.destroy_actor(actor)
assert report['comments'] > 10
report['success'] = True
(O / 'saved-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('ROOM_VARIANTS_SAVED_OK', report['graphs'], report['nodes'], report['comments'], report['markers'])
