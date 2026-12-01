"""Saved, room-local tiled pillars; collision remains in the room layout."""
from pathlib import Path
import json,shutil,sys
import unreal as u
P=Path(u.Paths.project_dir());O=P/'Saved/PillarPlacement_20261113'
TEXTURE_ONLY='-PillarTextureOnly' in u.SystemLibrary.get_command_line()
SORT_ONLY='-PillarSortOnly' in u.SystemLibrary.get_command_line()
if TEXTURE_ONLY:O=P/'Saved/PillarGap_20261113'
if SORT_ONLY:O=P/'Saved/PillarSortAndCheckpoint_20261125'
R=P/'ArtSource/Production/20261113/SquarePillar_Runtime_v3'  # 2x2 footprint; v2 = old 3x3
DEST='/Game/Game/Maps/Variants/Art/Pillars';ROOT='/Game/Game/Maps/Variants'
B,E=u.BlueprintEditorLibrary,u.EditorAssetLibrary
T=u.AssetToolsHelpers.get_asset_tools();S=u.get_engine_subsystem(u.SubobjectDataSubsystem);L=u.SubobjectDataBlueprintFunctionLibrary
sys.path[:0]=[str(P/'Scripts/Player'),str(P/'Scripts/MapDelivery')]
from blueprint_tools import compile_bp
from room_variant_layouts import layouts,world_point
saved=[]

def save(a):
    assert a.get_path_name().startswith((DEST+'/',ROOT+'/BP_Layout_Cliff_0'))
    assert E.save_loaded_asset(a,False);saved.append(a.get_path_name())

def asset(name,cls,factory):
    return u.load_asset(DEST+'/'+name) if E.does_asset_exist(DEST+'/'+name) else T.create_asset(name,DEST,cls,factory)

def import_texture():
    task=u.AssetImportTask();task.filename=str(R/'Pillar_Tiles_WorldXY.png');task.destination_path=DEST;task.destination_name='T_SquarePillar32';task.automated=True;task.replace_existing=True;task.save=False
    T.import_asset_tasks([task]);texture=u.load_asset(DEST+'/T_SquarePillar32')
    for k,v in [('filter',u.TextureFilter.TF_NEAREST),('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',u.TextureGroup.TEXTUREGROUP_PIXELS2D),('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:texture.set_editor_property(k,v)
    save(texture)
    return texture

def cell(index,tile_set):
    result=u.PaperTileInfo()
    assert result.import_text(f'(TileSet=PaperTileSet\'{tile_set.get_path_name()}\',PackedTileIndex={index})')
    return result

def components(bp):
    return {str(L.get_variable_name(L.get_data(h))):(h,L.get_object_for_blueprint(L.get_data(h),bp)) for h in S.k2_gather_subobject_data_for_blueprint(bp)}

def component(bp,name,cls):
    cs=components(bp);root=next(h for h,o in cs.values() if L.is_root_component(L.get_data(h)))
    if name not in cs:
        handle,why=S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,new_class=cls,blueprint_context=bp))
        assert handle,str(why);assert S.rename_subobject(handle,u.Text(name))
    else:handle=cs[name][0]
    assert S.attach_subobject(root,handle)
    return L.get_object_for_blueprint(L.get_data(handle),bp)

def configure_pillar_sort(bp):
    legacy=B.find_graph(bp,'UpdatePillarDepth')
    if legacy and legacy.get_outer()==bp:
        editor=u.BlueprintGraphEditor.get_graph_editor(B.find_event_graph(bp))
        nodes=editor.list_all_nodes()
        active=editor.find_event_node('SetMapActorActive')
        assert active and [n for n in nodes if n.get_class().get_name()=='K2Node_Event']==[active]
        editor.remove_nodes([n for n in nodes if n.get_class().get_name()!='EdGraphNode_Comment'])
        B.remove_graph(bp,legacy)
    B.reparent_blueprint(bp,u.ARMapSquarePillar.static_class())
    compile_bp(bp)
    visual=components(bp)['PillarTiles'][1]
    visual.set_material(0,u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial'))
    compile_bp(bp);save(bp)

if TEXTURE_ONLY:
    import_texture()
elif SORT_ONLY:
    relative=Path('Content/Game/Maps/Variants/Art/Pillars/BP_SquarePillar.uasset')
    backup=O/'Backup'/relative
    if not backup.exists():
        backup.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(P/relative,backup)
    configure_pillar_sort(u.load_asset(DEST+'/BP_SquarePillar'))
elif '-PillarPlacement' not in u.SystemLibrary.get_command_line():
    spec=json.loads((R/'layout.json').read_text())
    # The v3 atlas is pixel-identical to v2 (same approved tiles, same order): keep the saved texture/tile set.
    # Use -PillarTextureOnly to reimport when the atlas really changes.
    tile_set=u.load_asset(DEST+'/TS_SquarePillar32') if E.does_asset_exist(DEST+'/TS_SquarePillar32') else None
    if not tile_set:
        texture=import_texture()
        tile_set=asset('TS_SquarePillar32',u.PaperTileSet,u.PaperTileSetFactory())
        tile_set.set_editor_property('tile_size',u.IntPoint(32,32));tile_set.set_editor_property('tile_sheet',texture)
        tile_set.set_editor_property('per_tile_data',[u.PaperTileMetadata() for _ in range(24)]);save(tile_set)
    fw,fd=spec.get('footprint',[3,3]);template='TM_SquarePillar_%dx%d'%(fw,fd)
    factory=u.BlueprintFactory();factory.set_editor_property('parent_class',u.ARMapSquarePillar)
    bp=asset('BP_SquarePillar',u.Blueprint,factory);compile_bp(bp)
    visual=component(bp,'PillarTiles',u.PaperTileMapComponent)
    visual.create_new_tile_map(len(spec['grid'][0]),len(spec['grid']),32,32,.32,True)
    for y,row in enumerate(spec['grid']):
        for x,index in enumerate(row):visual.set_tile(x,y,0,cell(index,tile_set))
    transient=visual.get_editor_property('tile_map');tm=u.load_asset(DEST+'/'+template) if E.does_asset_exist(DEST+'/'+template) else None
    if tm:
        for y,row in enumerate(spec['grid']):
            for x,index in enumerate(row):
                existing=u.ARMapRuntimeTestLibrary.read_template_tile(tm,x,y,0)
                assert existing.get_editor_property('tile_set')==tile_set and existing.get_editor_property('packed_tile_index')==index,'Saved pillar layout differs; author a new template first'
    else:tm=T.duplicate_asset(template,DEST,transient)
    save(tm);visual.set_tile_map(tm)
    # Native map tile coordinates are world+X/+Y; screen right is+Y, down is-X.
    visual.set_editor_property('relative_rotation',u.Rotator(roll=-90))
    # Actor origin = footprint centre. World tile x runs up the screen from the bottom padding row, y = screen column;
    # the footprint occupies world tiles 1..fd (x) and 1..fw (y): 3x3 -> (-200,-200), 2x2 -> (-150,-150).
    visual.set_editor_property('relative_location',u.Vector(-(1+fd)/2*100,-(1+fw)/2*100,200))
    visual.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    visual.set_editor_property('cast_shadow',False);visual.set_editor_property('can_ever_affect_navigation',False)
    configure_pillar_sort(bp)
else:
    bp=u.load_asset(ROOT+'/BP_Layout_Cliff_0');room=layouts()['Cliff_0']
    actor_class=u.load_class(None,DEST+'/BP_SquarePillar.BP_SquarePillar_C')
    for i,(x,y,w,h) in enumerate(room['pillars']):
        placement=component(bp,'SquarePillar'+str(i).zfill(2),u.ARMapPlacementComponent)
        for key,value in [('placement_id','SquarePillar_'+str(i).zfill(2)),('actor_class',actor_class),('role',u.ARMapActorRole.ENVIRONMENT),('relative_location',u.Vector(*world_point(room,(x+(w-1)/2,y+(h-1)/2),0)))]:placement.set_editor_property(key,value)
    compile_bp(bp);save(bp)
result='pillar-sort.json' if SORT_ONLY else ('placement.json' if '-PillarPlacement' in u.SystemLibrary.get_command_line() else 'art.json')
(O/result).write_text(json.dumps(dict(success=True,saved=saved),indent=2),encoding='utf-8')
print('SQUARE_PILLARS_SAVED',len(saved))
