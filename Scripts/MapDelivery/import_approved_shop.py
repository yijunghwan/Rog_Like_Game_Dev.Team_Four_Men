"""Apply approved modular shop assets; leave shared runtime, other rooms and services intact."""
from pathlib import Path
import json,os,struct,sys,traceback
import unreal as u
P=Path(u.Paths.project_dir());spec=Path(os.environ.get('AR_FACILITY_SPEC',str(P/'ArtSource/Production/20261115/Shop_CenteredGroup_v12/Engine/integration.json')))
data=json.loads(spec.read_text(encoding='utf-8'));R=Path(data['root_source']);facility=data.get('facility','Shop');npc_kind=data.get('npc_kind','Fox');room_kind=data.get('room_kind',3)
assert facility in ['Shop','Shrine']
O=P/('Saved/'+data.get('run_name',facility+'Integration_20261115'));O.mkdir(parents=True,exist_ok=True);paint='Paint'+facility+'Terrain';label='상점' if facility=='Shop' else '성소'
sys.path[:0]=[str(P/'Scripts/Player'),str(P/'Scripts/MapDelivery')]
from blueprint_tools import Graph,V,put,variable,declare,compile_bp
from layout_map_blueprints import plan_graph,TITLES
B=u.BlueprintEditorLibrary;E=u.EditorAssetLibrary;T=u.AssetToolsHelpers.get_asset_tools();G=u.BlueprintGraphEditor
S=u.get_engine_subsystem(u.SubobjectDataSubsystem);L=u.SubobjectDataBlueprintFunctionLibrary
ROOT='/Game/Game/Maps';DEST=ROOT+'/FacilityRooms/'+facility+'/Modular';phase=os.environ.get('AR_SHOP_PHASE','assets');saved=[]
def stage(s):(O/'apply_stage.txt').write_text(phase+': '+s,encoding='utf-8');print('SHOP_APPLY',phase,s)
def create(path,cls,factory):
    a=u.load_asset(path) if E.does_asset_exist(path) else T.create_asset(path.rsplit('/',1)[1],path.rsplit('/',1)[0],cls,factory)
    assert a,path;return a
def tidy(bp,names):
    for name in names:
        graph=B.find_graph(bp,name)
        if not graph:continue
        ed=G.get_graph_editor(graph);rows=[]
        for n in ed.list_all_nodes():
            if n.get_class().get_name()=='EdGraphNode_Comment':continue
            rows.append({'id':n.get_name(),'type':n.get_class().get_name(),'title':str(n.get_node_title()),'x':0,'y':0,'pins':[{'name':str(p.get_pin_name()),'direction':str(p.get_pin_direction()),'type':p.get_pin_type().export_text(),'value':str(p.get_pin_value()),'links':[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]} for p in n.list_all_pins()]})
        plan=plan_graph({'name':name,'nodes':rows})
        for c in list(ed.list_comment_nodes()):ed.remove_comment_node(c)
        for n in ed.list_all_nodes():
            if n.get_name() in plan['positions']:n.set_node_pos(u.IntPoint(*plan['positions'][n.get_name()]))
        for c in plan['comments']:ed.add_comment_node(c['text'],u.Vector2D(c['x'],c['y']),u.Vector2D(c['width'],c['height']))
def save(a,names=()):
    if isinstance(a,u.Blueprint):compile_bp(a);tidy(a,names);compile_bp(a)
    assert a.get_path_name().startswith(ROOT+'/');assert E.save_loaded_asset(a,False),a.get_path_name();saved.append(a.get_path_name())
def components(bp):return {str(L.get_variable_name(L.get_data(h))):(h,L.get_object_for_blueprint(L.get_data(h),bp)) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
def component(bp,name,cls,parent):
    cs=components(bp)
    if name in cs:h=cs[name][0]
    else:
        h,why=S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=cs[parent][0],new_class=cls,blueprint_context=bp));assert h,str(why);assert S.rename_subobject(h,u.Text(name))
    assert S.attach_subobject(components(bp)[parent][0],h)
    return L.get_object_for_blueprint(L.get_data(h),bp)
def texture(path,file):
    task=u.AssetImportTask();task.filename=str(file);task.destination_path=path.rsplit('/',1)[0];task.destination_name=path.rsplit('/',1)[1];task.automated=True;task.save=False;task.replace_existing=True
    T.import_asset_tasks([task]);a=u.load_asset(path);assert isinstance(a,u.Texture2D),path
    for k,v in [('filter',u.TextureFilter.TF_NEAREST),('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',u.TextureGroup.TEXTUREGROUP_PIXELS2D),('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:a.set_editor_property(k,v)
    save(a);return a
def sprite(part):
    f=R/part['file'];w,h=struct.unpack('>II',f.read_bytes()[16:24]);path=DEST+'/SPR_'+part['name']
    a=create(path,u.PaperSprite,u.PaperSpriteFactory());a.set_editor_property('source_dimension',u.Vector2D(w,h));tex=texture(DEST+'/T_'+part['name'],f)
    for k,v in [('source_texture',tex),('source_uv',u.Vector2D()),('source_dimension',u.Vector2D(w,h)),('pixels_per_unreal_unit',.32),('sprite_collision_domain',u.SpriteCollisionMode.NONE),('default_material',u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')),('pivot_mode',u.SpritePivotMode.CUSTOM),('custom_pivot_point',u.Vector2D())]:a.set_editor_property(k,v)
    if data.get('render_full_source'):full_sprite_geometry(a,w,h)
    save(a);return a
def full_sprite_geometry(a,w,h):
    # Replaced textures can retain their old baked mesh/UVs despite a new SourceDimension.
    geo=u.SpriteGeometryCollection();geo.set_editor_property('geometry_type',u.SpritePolygonMode.FULLY_CUSTOM)
    shape=u.SpriteGeometryShape();assert shape.import_text(f'(ShapeType=Polygon,BoxPosition=(X=0,Y=0),Vertices=((X=0,Y=0),(X={w},Y=0),(X={w},Y={h}),(X=0,Y={h})))')
    geo.set_editor_property('shapes',[shape]);a.set_editor_property('render_geometry',geo)
def override(bp,name):
    if not B.find_graph(bp,name):assert B.add_function_override(bp,name)
    return Graph(bp,name)
def parent_override(bp,name):
    old=B.find_graph(bp,name)
    if old:B.remove_graph(bp,old)
    assert B.add_function_override(bp,name);ed=G.get_graph_editor(B.find_graph(bp,name));nodes=ed.list_all_nodes()
    entry=next(n for n in nodes if n.get_class().get_name()=='K2Node_FunctionEntry');parent=next(n for n in nodes if n.get_class().get_name()=='K2Node_CallParentFunction')
    ed.remove_nodes([n for n in nodes if n not in [entry,parent]])
    for n in [entry,parent]:
        for p in n.list_all_pins():p.break_pin_links()
    for p in entry.list_all_pins():
        dest=parent.find_input_pin('execute' if str(p.get_pin_name())=='then' else str(p.get_pin_name()))
        if dest.is_valid():assert p.try_create_connection(dest)
    g=object.__new__(Graph);g.bp=bp;g.name=name;g.ed=ed;g.entry=entry;g.cursor=V(parent,'then');g.used_result=False
    return g
def vector(g,x=0,y=0,z=0):return V(g.engine('KismetMathLibrary.MakeVector',X=x,Y=y,Z=z))
def props(obj):return {s.split('|',2)[0]:s.split('|',2)[1:] for s in u.ARMapAuthoringLibrary.describe_properties(obj) if s.split('|',2)[0] not in ['CreationMethod','UCSModifiedProperties']}
def make_tile(g,index,tileset):return V(g.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',TileIndex=index,TileSet=tileset))
def box_meta(full):
    m=u.PaperTileMetadata();geo=u.SpriteGeometryCollection();geo.set_editor_property('geometry_type',u.SpritePolygonMode.FULLY_CUSTOM)
    if full:
        shape=u.SpriteGeometryShape();assert shape.import_text('(ShapeType=Box,BoxSize=(X=32,Y=32),BoxPosition=(X=0,Y=0))');geo.set_editor_property('shapes',[shape])
    m.set_editor_property('collision_data',geo);return m
try:
    if phase=='wall_props':
        stage('remove wall roots/ivy and root footprint only')
        assert facility=='Shrine' and data.get('removed_wall_props')==['Prop_RootsNW','Prop_IvyNE']
        bp=u.load_asset(ROOT+'/Facilities/BP_'+npc_kind+'RoomFacility');all_components=components(bp)
        for name in data['removed_wall_props']:
            c=all_components[name][1];c.set_sprite(None);c.set_visibility(False,False)
        for name in data['removed_footprints']:
            c=all_components[name][1];c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);c.set_editor_property('generate_overlap_events',False)
        save(bp)
    elif phase in ['wall_textures','terrain_textures']:
        stage('refresh terrain pixels; preserve tile geometry, metadata, blueprints and all props')
        assert facility=='Shrine' and data['tile_count']==116 and data['engine_tiles']==[13,23]
        files=[('Main',data['atlas']),('Occlusion',data['occlusion_atlas'])]
        if phase=='terrain_textures':files.append(('Doors',data['door_atlas']))
        for suffix,file in files:texture(DEST+'/T_'+suffix,file)
    elif phase=='props':
        stage('refresh independent prop textures and source geometry')
        for part in data['parts']:sprite(part)
    elif phase=='sprites':
        stage('refresh changed native sprite sizes, geometry and texture coordinates')
        for part in data['parts']:
            w,h=struct.unpack('>II',(R/part['file']).read_bytes()[16:24]);a=u.load_asset(DEST+'/SPR_'+part['name'])
            a.set_editor_property('source_texture',u.load_asset(DEST+'/T_'+part['name']));a.set_editor_property('source_dimension',u.Vector2D(w,h));full_sprite_geometry(a,w,h);save(a)
    elif phase=='tiles':
        stage('wall-local ivy and final open-door floor skin')
        for suffix,file in [('Main',data['atlas']),('Occlusion',data['occlusion_atlas']),('Doors',data['door_atlas'])]:texture(DEST+'/T_'+suffix,file)
        main=u.load_asset(DEST+'/TS_Main');metadata=list(main.get_editor_property('per_tile_data'))
        for n,i in data['tile_indices'].items():
            metadata[i]=box_meta(not n.startswith(('Floor','Ivy')));metadata[i].set_editor_property('user_data_name',n)
        main.set_editor_property('per_tile_data',metadata);save(main)
    elif phase=='assets':
        stage('textures and native source modules')
        legacy=u.load_asset('/Game/PixelArt/Tiles/dungeon_tileset_32px_TileSet')
        legacy_door=u.load_asset('/Game/PixelArt/Tiles/Doors/dungeon_door_closedref_wallblend_v20_split_open_8frames_all_directions_32px_TileSet')
        md=list(legacy.get_editor_property('per_tile_data'))[:32]
        md += [u.PaperTileMetadata() for _ in range(32-len(md))]
        for n,i in data['tile_indices'].items():
            while len(md)<=i:md.append(u.PaperTileMetadata())
            md[i]=box_meta(not n.startswith(('Floor','Ivy')))
            md[i].set_editor_property('user_data_name',n)
        for suffix,file,metadata in [('Main',data['atlas'],md),('Occlusion',data['occlusion_atlas'],[u.PaperTileMetadata() for _ in md]),('Doors',data['door_atlas'],list(legacy_door.get_editor_property('per_tile_data'))[:32])]:
            a=create(DEST+'/TS_'+suffix,u.PaperTileSet,u.PaperTileSetFactory())
            for k,v in [('tile_size',u.IntPoint(32,32)),('tile_sheet',texture(DEST+'/T_'+suffix,file)),('border_margin',u.IntMargin(2,2,2,2)),('per_tile_spacing',u.IntPoint(4,4)),('per_tile_data',metadata)]:a.set_editor_property(k,v)
            save(a)
        for part in data['parts']:sprite(part)
        stage('shop-only occlusion remap')
        f=u.BlueprintFactory();f.set_editor_property('parent_class',u.load_class(None,ROOT+'/Rendering/BP_RoomVisualOcclusion.BP_RoomVisualOcclusion_C'))
        bp=create(DEST+'/BP_'+facility+'VisualOcclusion',u.Blueprint,f);compile_bp(bp)
        if B.find_graph(bp,'RemapTile'):B.remove_graph(bp,B.find_graph(bp,'RemapTile'))
        assert B.add_function_override(bp,'RemapTile')
        ed=G.get_graph_editor(B.find_graph(bp,'RemapTile'));parent=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_CallParentFunction')
        entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
        for n in list(ed.list_all_nodes()):
            if n not in [entry,parent]:ed.remove_nodes([n])
        for n in [entry,parent]:
            for p in n.list_all_pins():p.break_pin_links()
        g=object.__new__(Graph);g.bp=bp;g.name='RemapTile';g.ed=ed;g.entry=entry;g.cursor=V(entry,'then');g.used_result=False
        parts=g.call('/Script/Paper2D.TileMapBlueprintLibrary.BreakTile',Tile=g.input('Source'))
        other=g.branch(g.math('EqualEqual_ObjectObject',A=V(parts,'TileSet'),B=u.load_asset(DEST+'/TS_Main')))
        g.result(Result=make_tile(g,V(parts,'TileIndex'),u.load_asset(DEST+'/TS_Occlusion')))
        g.at(other);assert g.cursor.handle().try_create_connection(parent.find_input_pin('execute'));put(parent,'Source',g.input('Source'));g.at(V(parent,'then'));g.result(Result=V(parent,'Result'))
        TITLES['RemapTile']=label+' 전용 벽 가림 · 그 외 기존 처리 유지';save(bp,['RemapTile'])
    elif phase=='room':
        stage('shop host and tile painting')
        bp=u.load_asset(ROOT+'/Rooms/BP_Room_'+facility);main=u.load_asset(DEST+'/TS_Main');door=u.load_asset(DEST+'/TS_Doors');assert main and door
        names=[facility+'TerrainIndices',facility+'DoorCells',facility+'DoorOpenTiles',facility+'DoorClosedTiles']
        fields={s.split('|',1)[0] for s in u.ARMapAuthoringLibrary.describe_properties(u.get_default_object(B.generated_class(bp)))}
        for n in names:
            if n not in fields:variable(bp,n,'array:int');B.set_blueprint_variable_category(bp,n,label+'|타일 배치')
        if not B.find_graph(bp,paint):declare(bp,paint)
        compile_bp(bp);cdo=u.get_default_object(B.generated_class(bp))
        for n,v in zip(names,[data['cells_closed'],[p['cell'] for p in data['door_patches']],[p['open'] for p in data['door_patches']],[p['closed'] for p in data['door_patches']]]):cdo.set_editor_property(n,v)
        cdo.set_editor_property('TileSet',main);cdo.set_editor_property('DoorTileSet',door)
        cdo.set_editor_property('Map Width',13);cdo.set_editor_property('Map Height',23)
        occlusion=components(bp)['RoomOcclusion'][1];occlusion.set_editor_property('child_actor_class',u.load_class(None,DEST+'/BP_'+facility+'VisualOcclusion.BP_'+facility+'VisualOcclusion_C'))
        g=override(bp,'ConfigureRoomSize');g.call(ROOT+'/Rooms/BP_RoomBase_XY.BP_RoomBase_XY_C.ApplyWideRoomSize',Width=13,Height=23);g.result()
        g=override(bp,'GetTileIndexByPosition');i=g.math('Add_IntInt',A=g.math('Multiply_IntInt',A=g.input('Y'),B=13),B=g.input('X'));g.result(TileIndex=g.arrayget(g.get(facility+'TerrainIndices'),i))
        g=Graph(bp,paint);target=g.get('TileMap')
        g.engine('PaperTileMapComponent.CreateNewTileMap',self=target,MapWidth=13,MapHeight=23,TileWidth=32,TileHeight=32,PixelsPerUnrealUnit=.32,bCreateLayer=True)
        g.engine('PaperTileMapComponent.AddNewLayer',self=target)
        loop=g.node(g.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop'),FirstIndex=0,LastIndex=298);g.at(V(loop,'LoopBody'));i=V(loop,'Index')
        g.engine('PaperTileMapComponent.SetTile',self=target,X=g.math('Percent_IntInt',A=i,B=13),Y=g.math('Divide_IntInt',A=i,B=13),Layer=0,NewValue=make_tile(g,g.arrayget(g.get(facility+'TerrainIndices'),i),main))
        g.at(V(loop,'Completed'))
        for d in data['ivy_cells']:g.engine('PaperTileMapComponent.SetTile',self=target,X=d['x'],Y=d['y'],Layer=1,NewValue=make_tile(g,d['tile'],main))
        g.engine('PaperTileMapComponent.SetLayerCollision',self=target,Layer=0,bHasCollision=True,bOverrideThickness=True,CustomThickness=50.,bOverrideOffset=False,CustomOffset=0.,bRebuildCollision=False)
        g.engine('PaperTileMapComponent.SetLayerCollision',self=target,Layer=1,bHasCollision=False,bOverrideThickness=False,CustomThickness=50.,bOverrideOffset=False,CustomOffset=0.,bRebuildCollision=True)
        g.engine('PaperTileMapComponent.RebuildCollision',self=target);g.call(ROOT+'/Rooms/BP_RoomBase_XY.BP_RoomBase_XY_C.UpdateRoomOcclusion');g.result()
        g=parent_override(bp,'GenerateRoomTiles');g.own(paint);g.result()
        g=parent_override(bp,'SetDoorEnabled');offset=g.math('Multiply_IntInt',A=g.math('Conv_ByteToInt',InByte=g.input('Direction')),B=3)
        other=g.branch(g.input('bEnabled'));on=g.cursor
        for cursor,field in [(on,facility+'DoorOpenTiles'),(other,facility+'DoorClosedTiles')]:
            g.at(cursor)
            for q in range(3):
                i=g.math('Add_IntInt',A=offset,B=q);cell=g.arrayget(g.get(facility+'DoorCells'),i)
                g.engine('PaperTileMapComponent.SetTile',self=g.get('TileMap'),X=g.math('Percent_IntInt',A=cell,B=13),Y=g.math('Divide_IntInt',A=cell,B=13),Layer=0,NewValue=make_tile(g,g.arrayget(g.get(field),i),main))
            g.engine('PaperTileMapComponent.RebuildCollision',self=g.get('TileMap'));g.call(ROOT+'/Rooms/BP_RoomBase_XY.BP_RoomBase_XY_C.UpdateRoomOcclusion');g.result()
        TITLES.update(ConfigureRoomSize=label+'23×13m · 한 칸 벽',GenerateRoomTiles='기존 방 초기화 후 '+label+' 그림 배치',SetDoorEnabled='기존 문 기능 유지 · 연결된 방향만 입구',GetTileIndexByPosition=label+' 지형 배치 조회');TITLES[paint]='개별 '+label+' 타일 조립'
        changed=['ConfigureRoomSize','GetTileIndexByPosition',paint,'GenerateRoomTiles','SetDoorEnabled'];save(bp,changed)
        stage('authoring tilemap')
        actors=u.get_editor_subsystem(u.EditorActorSubsystem);actor=actors.spawn_actor_from_class(B.generated_class(bp),u.Vector());kind=type(actor.get_editor_property('CurrentRoomType'))
        actor.call_method('GenerateRoomTiles',(u.IntPoint(),kind.cast(room_kind)));dtyp=type(actor.get_editor_property('StageExitDirection'))
        for di in range(4):actor.call_method('SetDoorEnabled',(dtyp.cast(di),True))
        generated=actor.get_component_by_class(u.PaperTileMapComponent).get_editor_property('tile_map')
        template=u.load_asset(ROOT+'/Authoring/Tilemaps/TM_Facility'+facility)
        for k,v in [('map_width',13),('map_height',23),('tile_width',32),('tile_height',32),('pixels_per_unreal_unit',.32),('collision_thickness',50.)]:template.set_editor_property(k,v)
        assert len(template.get_editor_property('tile_layers'))==len(generated.get_editor_property('tile_layers'))==2
        for layer in range(2):
            for y in range(23):
                for x in range(13):assert u.ARMapRuntimeTestLibrary.write_template_tile(template,x,y,layer,u.ARMapRuntimeTestLibrary.read_template_tile(generated,x,y,layer))
        save(template);actors.destroy_actor(actor)
        comp=components(bp)['TileMap'][1];comp.set_editor_property('tile_map',template);comp.set_editor_property('relative_location',u.Vector(-600,-1100,0));save(bp,changed)
    elif phase=='npc':
        stage('existing fox presentation and footprints')
        bp=u.load_asset(ROOT+'/Facilities/BP_'+npc_kind+'RoomFacility');cdo=u.get_default_object(B.generated_class(bp))
        before={'services':props(cdo.get_editor_property('Services')),'dialogue':props(cdo.get_editor_property('Dialogue')),'preserved':{n:str(cdo.get_editor_property(n)) for n in ['Idle','PromptFrames','PromptHeightPixels','ScreenClass','UIImages']}}
        (O/'npc_before.json').write_text(json.dumps(before,ensure_ascii=False,indent=2),encoding='utf-8')
        cdo.set_editor_property('PropsBack',None);cdo.set_editor_property('PropsFront',None);cdo.set_editor_property('PropsTopLeftPixels',u.Vector2D())
        used={p['component'] for p in data['parts']}
        for n,(h,c) in components(bp).items():
            if (n.startswith('Prop_') and n not in used) or n in ['BackSprite','FrontSprite']:
                if isinstance(c,u.PaperSpriteComponent):c.set_sprite(None)
                c.set_visibility(False,False)
        for part in data['parts']:
            c=component(bp,part['component'],u.PaperSpriteComponent,'BackSprite');c.set_sprite(u.load_asset(DEST+'/SPR_'+part['name']));c.set_visibility(True,False)
            x,y=part['frame_origin'];nx,ny=data['npc_pixel'];c.set_editor_property('relative_location',u.Vector((x-nx)*3.125,0,(ny-y)*3.125));c.set_editor_property('cast_shadow',False);c.set_editor_property('can_ever_affect_navigation',False)
            c.set_collision_profile_name('NoCollision');c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            if part.get('order',0)<0:c.set_translucent_sort_priority(-4000);c.set_material(0,u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'))
        cs=components(bp);root=next(n for n,(h,c) in cs.items() if isinstance(c,u.SphereComponent))
        for name,(handle,old) in components(bp).items():
            if name.startswith('PropFootprint_') or (name.startswith('FacilityFootprint_') and int(name.rsplit('_',1)[1])>=len(data['footprints'])):
                old.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);old.set_editor_property('can_ever_affect_navigation',False)
        for i,(x0,y0,x1,y1) in enumerate(data['footprints']):
            c=component(bp,'FacilityFootprint_'+str(i),u.BoxComponent,root);nx,ny=data['npc_pixel']
            c.set_editor_property('relative_location',u.Vector((ny-(y0+y1)/2)*3.125,((x0+x1)/2-nx)*3.125,45));c.set_editor_property('box_extent',u.Vector((y1-y0)*3.125/2,(x1-x0)*3.125/2,95))
            body=c.get_editor_property('body_instance');assert body.import_text('(ObjectType=ECC_WorldStatic,CollisionEnabled=QueryAndPhysics,CollisionProfileName="Custom",CollisionResponses=(ResponseArray=((Channel="WorldStatic",Response=ECR_Ignore),(Channel="WorldDynamic",Response=ECR_Ignore),(Channel="Pawn",Response=ECR_Block),(Channel="Visibility",Response=ECR_Ignore),(Channel="Camera",Response=ECR_Ignore),(Channel="PhysicsBody",Response=ECR_Ignore),(Channel="Vehicle",Response=ECR_Ignore),(Channel="Destructible",Response=ECR_Ignore))))')
            c.set_editor_property('body_instance',body);c.set_editor_property('generate_overlap_events',False);c.set_editor_property('hidden_in_game',True)
        compile_bp(bp)
        g=Graph(bp,'ApplyPropDepth');player=V(g.engine('GameplayStatics.GetPlayerPawn',PlayerIndex=0));missing=g.branch(g.valid(player))
        px=V(g.engine('KismetMathLibrary.BreakVector',InVec=V(g.engine('Actor.K2_GetActorLocation',self=player))),'X');ax=V(g.engine('KismetMathLibrary.BreakVector',InVec=V(g.engine('Actor.K2_GetActorLocation'))),'X')
        anchor=g.add(ax,g.mul(g.sub(data['npc_pixel'][1],g.input('GroundY')),3.125));behind=g.ge(px,anchor);front=g.branch(behind)
        for cursor,mat,order in [(g.cursor,ROOT+'/FacilityRooms/M_FacilityOccluder',g.input('Order')),(front,'/Paper2D/TranslucentUnlitSpriteMaterial',g.input('Order'))]:
            g.at(cursor);g.engine('PrimitiveComponent.SetMaterial',self=g.input('Target'),ElementIndex=0,Material=u.load_asset(mat));g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=g.input('Target'),NewTranslucentSortPriority=order);g.result()
        g.at(missing);g.result()
        g=Graph(bp,'UpdateFacilityDepth');g.own('ApplyPropDepth',Target=g.get('NPCSprite'),GroundY=data['npc_pixel'][1],Order=940,TerrainOverlay=False)
        for p in sorted(data['parts'],key=lambda p:p['order']):
            if p.get('order',0)>=0:g.own('ApplyPropDepth',Target=g.get(p['component']),GroundY=p['ground_y'],Order=p['order'],TerrainOverlay=False)
        g.result();TITLES.update(UpdateFacilityDepth=label+' NPC·소품 바닥 접점별 앞뒤 정렬',ApplyPropDepth='플레이어 위치에 맞춘 개별 소품 가림')
        save(bp,['ApplyPropDepth','UpdateFacilityDepth'])
        cdo=u.get_default_object(B.generated_class(bp));assert props(cdo.get_editor_property('Services'))==before['services'];assert props(cdo.get_editor_property('Dialogue'))==before['dialogue']
        assert {n:str(cdo.get_editor_property(n)) for n in before['preserved']}==before['preserved']
        layout=u.load_asset(ROOT+'/Layouts/BP_Layout_'+facility);p=components(layout)['FacilityNPC'][1];assert str(p.get_editor_property('PlacementId'))=='Facility_'+facility
        p.set_editor_property('relative_location',u.Vector(*data['npc_world_offset_cm']));save(layout)
    else:raise AssertionError('Unknown phase '+phase)
    report={'success':True,'phase':phase,'saved':saved}
except Exception:
    report={'success':False,'phase':phase,'saved':saved,'error':traceback.format_exc()};print(report['error'])
(O/('apply_'+phase+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print('SHOP_APPLY_RESULT',json.dumps(report,ensure_ascii=False))
# Release graph/pin wrappers while their editor objects are still alive.
for _key in ['g','ed','entry','parent','parts','other','loop','i','offset','on','cursor','cell','target','front','missing','player','px','ax','anchor','behind']:
    globals().pop(_key,None)
import gc
gc.collect()
u.SystemLibrary.quit_editor()
