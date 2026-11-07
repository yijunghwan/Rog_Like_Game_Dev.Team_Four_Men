"""Import the dedicated atlas and a child occlusion adapter; old assets stay untouched."""
from pathlib import Path
import json
import sys
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
R = P / 'ArtSource/Production/20261107/RoomVariant_Corners_v3'
ROOT = '/Game/Game/Maps/Variants'
B, E = u.BlueprintEditorLibrary, u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
sys.path.insert(0, str(P / 'Scripts/Player'))
sys.path.insert(0, str(Path(__file__).parent))
from blueprint_tools import Graph, V, compile_bp
from layout_map_blueprints import plan_graph


def save(asset):
    assert asset.get_path_name().startswith(ROOT + '/')
    assert E.save_loaded_asset(asset, False)


sets = []
for suffix, filename in [('', 'DungeonVariants32.png'), ('Occlusion', 'DungeonVariants32_Occlusion.png')]:
    if '-VariantOcclusionOnly' in u.SystemLibrary.get_command_line():
        sets.append(u.load_asset(ROOT+'/TS_VariantDungeon'+suffix))
        assert sets[-1]
        continue
    path = ROOT + '/T_VariantDungeon' + suffix
    task = u.AssetImportTask()
    for key, value in [('filename', str(R / filename)), ('destination_path', ROOT),
                       ('destination_name', path.rsplit('/', 1)[1]), ('automated', True),
                       ('replace_existing', True), ('save', False)]:
        task.set_editor_property(key, value)
    T.import_asset_tasks([task])
    texture = u.load_asset(path)
    for key, value in [('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                       ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D), ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON)]:
        texture.set_editor_property(key, value)
    save(texture)
    path = ROOT + '/TS_VariantDungeon' + suffix
    tile_set = u.load_asset(path) if E.does_asset_exist(path) else E.duplicate_asset('/Game/PixelArt/Tiles/dungeon_tileset_32px_TileSet', path)
    tile_set.set_editor_property('tile_sheet', texture)
    original_set = u.load_asset('/Game/PixelArt/Tiles/dungeon_tileset_32px_TileSet')
    metadata = list(original_set.get_editor_property('per_tile_data'))[:24]
    while len(metadata) < 24:
        metadata.append(u.PaperTileMetadata())
    while len(metadata) < 32:
        item = u.PaperTileMetadata()
        geometry = u.SpriteGeometryCollection()
        geometry.set_editor_property('geometry_type', u.SpritePolygonMode.FULLY_CUSTOM)
        shape = u.SpriteGeometryShape()
        assert shape.import_text('(ShapeType=Box,BoxSize=(X=32,Y=32),BoxPosition=(X=0,Y=0))')
        geometry.set_editor_property('shapes', [shape])
        if len(metadata) < 28:
            item.set_editor_property('collision_data', geometry)
        metadata.append(item)
    tile_set.set_editor_property('per_tile_data', metadata)
    save(tile_set)
    sets.append(tile_set)

path = ROOT + '/BP_VariantRoomOcclusion'
if E.does_asset_exist(path):
    bp = u.load_asset(path)
else:
    factory = u.BlueprintFactory()
    factory.set_editor_property('parent_class', B.generated_class(u.load_asset('/Game/Game/Maps/Rendering/BP_RoomVisualOcclusion')))
    bp = T.create_asset(path.rsplit('/', 1)[1], ROOT, u.Blueprint, factory)
if not B.find_graph(bp, 'RemapTile'):
    assert B.add_function_override(bp, 'RemapTile')
ed = u.BlueprintGraphEditor.get_graph_editor(B.find_graph(bp, 'RemapTile'))
entry = next(n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_FunctionEntry')
parent = next(n for n in ed.list_all_nodes() if n.get_class().get_name() == 'K2Node_CallParentFunction')
ed.remove_nodes([n for n in ed.list_all_nodes() if n not in [entry, parent]])
for n in [entry, parent]:
    for pin in n.list_all_pins():
        pin.break_pin_links()
graph = object.__new__(Graph)
graph.bp, graph.name, graph.ed = bp, 'RemapTile', ed
graph.entry, graph.cursor, graph.used_result = entry, V(entry, 'then'), False
parts = graph.call('/Script/Paper2D.TileMapBlueprintLibrary.BreakTile', Tile=graph.input('Source'))
other = graph.branch(graph.math('EqualEqual_ObjectObject', A=V(parts, 'TileSet'), B=sets[0]))
made = graph.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile', TileIndex=V(parts, 'TileIndex'), TileSet=sets[1],
                 bFlipH=V(parts, 'bFlipH'), bFlipV=V(parts, 'bFlipV'), bFlipD=V(parts, 'bFlipD'))
graph.result(Result=V(made))
graph.at(other)
black_path = ROOT+'/TS_VariantBlockedVoid'
if not E.does_asset_exist(black_path):
    save(E.duplicate_asset('/Game/Game/Maps/Rendering/TS_ExteriorBlack',black_path))
other_void = graph.branch(graph.math('EqualEqual_ObjectObject', A=V(parts,'TileSet'), B=u.load_asset(black_path)))
made_void = graph.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',TileIndex=0,
                      TileSet=u.load_asset('/Game/Game/Maps/Rendering/TS_ExteriorBlack'))
graph.result(Result=V(made_void))
graph.at(other_void)
cliff_set=u.load_asset(ROOT+'/Art/TrapCliff/TS_Cliff32')
if cliff_set:
    other_cliff=graph.branch(graph.math('EqualEqual_ObjectObject',A=V(parts,'TileSet'),B=cliff_set))
    # Cliffs stay at floor height; only walls and exterior belong in this layer.
    graph.result(Result=V(graph.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',TileIndex=0)))
    graph.at(other_cliff)
graph.node(parent, Source=graph.input('Source'))
graph.result(Result=V(parent, 'Result'))
compile_bp(bp)
for current in B.list_graphs(bp):
    editor = u.BlueprintGraphEditor.get_graph_editor(current)
    for comment in list(editor.list_comment_nodes()):
        editor.remove_comment_node(comment)
    nodes = []
    for n in editor.list_all_nodes():
        if n.get_class().get_name() == 'EdGraphNode_Comment':
            continue
        nodes.append(dict(id=n.get_name(), type=n.get_class().get_name(), title=str(n.get_node_title()), x=0, y=0,
            pins=[dict(name=str(p.get_pin_name()), direction=str(p.get_pin_direction()), type=p.get_pin_type().export_text(),
                       value=str(p.get_pin_value()), links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()])
                  for p in n.list_all_pins()]))
    plan = plan_graph(dict(name=current.get_name(), nodes=nodes))
    for n in editor.list_all_nodes():
        if n.get_name() in plan['positions']:
            n.set_node_pos(u.IntPoint(*plan['positions'][n.get_name()]))
    for spec in plan['comments']:
        comment=editor.add_comment_node(spec['text'],u.Vector2D(spec['x'],spec['y']),u.Vector2D(spec['width'],spec['height']))
        comment.set_editor_property('comment_color',u.LinearColor(.07,.13,.17,1))
        comment.set_editor_property('font_size',20)

save(bp)
print('VARIANT_INNER_CORNERS_IMPORTED', len(sets))
