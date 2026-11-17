"""Saved, room-local tiled pillars; collision remains in the room layout."""
from pathlib import Path
import json,sys
import unreal as u
P=Path(u.Paths.project_dir());O=P/'Saved/PillarPlacement_20261113'
TEXTURE_ONLY='-PillarTextureOnly' in u.SystemLibrary.get_command_line()
if TEXTURE_ONLY:O=P/'Saved/PillarGap_20261113'
R=P/'ArtSource/Production/20261113/SquarePillar_Runtime_v2'
DEST='/Game/Game/Maps/Variants/Art/Pillars';ROOT='/Game/Game/Maps/Variants'
B,E=u.BlueprintEditorLibrary,u.EditorAssetLibrary
T=u.AssetToolsHelpers.get_asset_tools();S=u.get_engine_subsystem(u.SubobjectDataSubsystem);L=u.SubobjectDataBlueprintFunctionLibrary
sys.path[:0]=[str(P/'Scripts/Player'),str(P/'Scripts/MapDelivery')]
from blueprint_tools import Graph,V,declare,compile_bp
from room_variant_layouts import layouts,world_point
from layout_map_blueprints import plan_graph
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

def tidy(bp):
    for graph in B.list_graphs(bp):
        ed=u.BlueprintGraphEditor.get_graph_editor(graph)
        for c in list(ed.list_comment_nodes()):ed.remove_comment_node(c)
        rows=[dict(id=n.get_name(),type=n.get_class().get_name(),title=str(n.get_node_title()),x=0,y=0,
                   pins=[dict(name=str(p.get_pin_name()),direction=str(p.get_pin_direction()),type=p.get_pin_type().export_text(),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()]) for n in ed.list_all_nodes()]
        if len(rows)<2:continue
        plan=plan_graph(dict(name=graph.get_name(),nodes=rows))
        for n in ed.list_all_nodes():
            if n.get_name() in plan['positions']:n.set_node_pos(u.IntPoint(*plan['positions'][n.get_name()]))
        for c in plan['comments']:
            comment=ed.add_comment_node(c['text'],u.Vector2D(c['x'],c['y']),u.Vector2D(c['width'],c['height']))

if TEXTURE_ONLY:
    import_texture()
elif '-PillarPlacement' not in u.SystemLibrary.get_command_line():
    spec=json.loads((R/'layout.json').read_text())
    texture=import_texture()
    tile_set=asset('TS_SquarePillar32',u.PaperTileSet,u.PaperTileSetFactory())
    tile_set.set_editor_property('tile_size',u.IntPoint(32,32));tile_set.set_editor_property('tile_sheet',texture)
    tile_set.set_editor_property('per_tile_data',[u.PaperTileMetadata() for _ in range(24)]);save(tile_set)
    factory=u.BlueprintFactory();factory.set_editor_property('parent_class',u.ARMapPersistentActor)
    bp=asset('BP_SquarePillar',u.Blueprint,factory);compile_bp(bp)
    visual=component(bp,'PillarTiles',u.PaperTileMapComponent)
    visual.create_new_tile_map(len(spec['grid'][0]),len(spec['grid']),32,32,.32,True)
    for y,row in enumerate(spec['grid']):
        for x,index in enumerate(row):visual.set_tile(x,y,0,cell(index,tile_set))
    transient=visual.get_editor_property('tile_map');tm=u.load_asset(DEST+'/TM_SquarePillar_3x3')
    if tm:
        for y,row in enumerate(spec['grid']):
            for x,index in enumerate(row):
                existing=u.ARMapRuntimeTestLibrary.read_template_tile(tm,x,y,0)
                assert existing.get_editor_property('tile_set')==tile_set and existing.get_editor_property('packed_tile_index')==index,'Saved pillar layout differs; author a new template first'
    else:tm=T.duplicate_asset('TM_SquarePillar_3x3',DEST,transient)
    save(tm);visual.set_tile_map(tm)
    # Native map tile coordinates are world+X/+Y; screen right is+Y, down is-X.
    visual.set_editor_property('relative_rotation',u.Rotator(roll=-90))
    visual.set_editor_property('relative_location',u.Vector(-200,-200,200))
    visual.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    visual.set_editor_property('cast_shadow',False);visual.set_editor_property('can_ever_affect_navigation',False)
    visual.set_material(0,u.load_asset('/Game/Game/Maps/FacilityRooms/M_FacilityOccluder'))
    for name in ['UpdatePillarDepth']:
        if not B.find_graph(bp,name):declare(bp,name)
    compile_bp(bp)
    g=Graph(bp,'UpdatePillarDepth');player=V(g.engine('GameplayStatics.GetPlayerPawn',PlayerIndex=0));missing=g.branch(g.valid(player))
    px=V(g.engine('KismetMathLibrary.BreakVector',InVec=V(g.engine('Actor.K2_GetActorLocation',self=player))),'X')
    ax=V(g.engine('KismetMathLibrary.BreakVector',InVec=V(g.engine('Actor.K2_GetActorLocation'))),'X')
    front=g.branch(g.ge(px,g.sub(ax,150.)))
    for cursor,material,priority in [(g.cursor,'/Game/Game/Maps/FacilityRooms/M_FacilityOccluder',900),(front,'/Paper2D/TranslucentUnlitSpriteMaterial',-2100)]:
        g.at(cursor);g.engine('PrimitiveComponent.SetMaterial',self=g.get('PillarTiles'),ElementIndex=0,Material=u.load_asset(material))
        g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=g.get('PillarTiles'),NewTranslucentSortPriority=priority);g.result()
    g.at(missing);g.result()
    g=Graph(bp,'SetMapActorActive',event=True);active=g.input('bActive')
    g.engine('Actor.SetActorHiddenInGame',bNewHidden=g.no(active));g.engine('Actor.SetActorEnableCollision',bNewActorEnableCollision=active)
    disabled=g.branch(active);g.own('UpdatePillarDepth');g.engine('KismetSystemLibrary.K2_SetTimer',FunctionName='UpdatePillarDepth',Time=.05,bLooping=True)
    g.at(disabled);g.engine('KismetSystemLibrary.K2_ClearTimer',FunctionName='UpdatePillarDepth')
    compile_bp(bp);tidy(bp);compile_bp(bp);save(bp)
else:
    bp=u.load_asset(ROOT+'/BP_Layout_Cliff_0');room=layouts()['Cliff_0']
    actor_class=u.load_class(None,DEST+'/BP_SquarePillar.BP_SquarePillar_C')
    for i,(x,y,w,h) in enumerate(room['pillars']):
        placement=component(bp,'SquarePillar'+str(i).zfill(2),u.ARMapPlacementComponent)
        for key,value in [('placement_id','SquarePillar_'+str(i).zfill(2)),('actor_class',actor_class),('role',u.ARMapActorRole.ENVIRONMENT),('relative_location',u.Vector(*world_point(room,(x+(w-1)/2,y+(h-1)/2),0)))]:placement.set_editor_property(key,value)
    compile_bp(bp);save(bp)
(O/('placement.json' if '-PillarPlacement' in u.SystemLibrary.get_command_line() else 'art.json')).write_text(json.dumps(dict(success=True,saved=saved),indent=2),encoding='utf-8')
print('SQUARE_PILLARS_SAVED',len(saved))
