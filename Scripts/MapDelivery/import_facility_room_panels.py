"""Import the approved 15m room panels without changing common gameplay code.

Input ArtSource stays ignored. Outputs are content assets under Game/Maps only.
Existing services and eight-frame idle flipbooks are inherited unchanged.
"""
from pathlib import Path
import json,sys,os,unreal
P=Path(unreal.Paths.project_dir());R=P/'ArtSource/Production/20261105/FacilityRooms_ReviewFix_v2'
O=P/'Saved/FacilityPanels_20261105';O.mkdir(parents=True,exist_ok=True)
M=json.loads((R/'Layout/manifest.json').read_text(encoding='utf-8'))
ROOM=os.environ.get('AR_PANEL_ROOM')
assert ROOM in M['rooms'],'Set AR_PANEL_ROOM=Fox, Lake or Stag; import each room in a fresh editor process.'
sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import Graph,V,pin,put
ROOT='/Game/Game/Maps';DEST=ROOT+'/FacilityRooms'
E=unreal.EditorAssetLibrary;B=unreal.BlueprintEditorLibrary;A=unreal.ARMapAuthoringLibrary;T=unreal.AssetToolsHelpers.get_asset_tools()
report={'saved':[],'created':[],'rooms':[]}
def trace(stage):(O/'import_stage.txt').write_text(stage,encoding='utf-8')
def save(a):
    assert a.get_path_name().startswith(ROOT+'/')
    assert E.save_loaded_asset(a,False),a.get_path_name()
    report['saved'].append(a.get_path_name())
def create(path,cls,factory):
    if E.does_asset_exist(path):return unreal.load_asset(path)
    parent,name=path.rsplit('/',1);a=T.create_asset(name,parent,cls,factory);assert a,path
    report['created'].append(path);return a
def texture(path,f):
    if not E.does_asset_exist(path):report['created'].append(path)
    task=unreal.AssetImportTask();task.filename=str(f);task.destination_path=path.rsplit('/',1)[0];task.destination_name=path.rsplit('/',1)[1];task.automated=True;task.save=False;task.replace_existing=True
    T.import_asset_tasks([task])
    a=unreal.load_asset(path);assert isinstance(a,unreal.Texture2D),path
    for k,v in [('filter',unreal.TextureFilter.TF_NEAREST),('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',unreal.TextureGroup.TEXTUREGROUP_PIXELS2D),('compression_settings',unreal.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:a.set_editor_property(k,v)
    save(a);return a
def sprite(path,f):
    # Frame dimensions are PNG header integers, no external Python package in UE.
    import struct
    w,h=struct.unpack('>II',f.read_bytes()[16:24])
    a=create(path,unreal.PaperSprite,unreal.PaperSpriteFactory())
    a.set_editor_property('source_dimension',unreal.Vector2D(w,h))
    t=texture(path.replace('/SPR_','/T_'),f)
    for k,v in [('source_texture',t),('source_uv',unreal.Vector2D()),('source_dimension',unreal.Vector2D(w,h)),('pixels_per_unreal_unit',.32),('sprite_collision_domain',unreal.SpriteCollisionMode.NONE),('default_material',unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')),('pivot_mode',unreal.SpritePivotMode.CUSTOM),('custom_pivot_point',unreal.Vector2D())]:a.set_editor_property(k,v)
    save(a);return a
def child(path,parent):
    f=unreal.BlueprintFactory();f.set_editor_property('parent_class',unreal.load_class(None,parent+'.'+parent.rsplit('/',1)[1]+'_C'))
    return create(path,unreal.Blueprint,f)
def compile_save(bp):
    assert B.compile_blueprint(bp);assert bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE
    save(bp)
def subobject(bp,name):
    s=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);l=unreal.SubobjectDataBlueprintFunctionLibrary
    return next(l.get_object_for_blueprint(l.get_data(h),bp) for h in s.k2_gather_subobject_data_for_blueprint(bp) if str(l.get_variable_name(l.get_data(h)))==name)

def tile_metadata(records):
    result=[]
    for i in range(256):
        m=unreal.PaperTileMetadata();g=unreal.SpriteGeometryCollection();g.set_editor_property('geometry_type',unreal.SpritePolygonMode.FULLY_CUSTOM);shapes=[]
        for x0,y0,x1,y1 in (records[i]['collision_rects'] if i<len(records) else []):
            x0,y0,x1,y1=32-y1,x0,32-y0,x1;shape=unreal.SpriteGeometryShape()
            assert shape.import_text(f'(ShapeType=Box,BoxSize=(X={x1-x0},Y={y1-y0}),BoxPosition=(X={(x0+x1)/2-16},Y={(y0+y1)/2-16}))')
            shapes.append(shape)
        g.set_editor_property('shapes',shapes);m.set_editor_property('collision_data',g);result.append(m)
    return result

class ParentOverride(Graph):
    """Keep the inherited door behavior, then update this room's artwork."""
    def __init__(self,bp,name):
        self.bp,self.name,self.used_result=bp,name,False
        source=B.add_function_override(bp,name);assert source
        self.ed=unreal.BlueprintGraphEditor.get_graph_editor(source);nodes=self.ed.list_all_nodes()
        self.entry=next(n for n in nodes if n.get_class().get_name()=='K2Node_FunctionEntry')
        parent=next(n for n in nodes if n.get_class().get_name()=='K2Node_CallParentFunction')
        returns=[n for n in nodes if n.get_class().get_name()=='K2Node_FunctionResult'][:1];keep=[self.entry,parent]+returns
        self.ed.remove_nodes([n for n in nodes if n not in keep])
        for n in keep:
            for p in n.list_all_pins():p.break_pin_links()
        for p in self.entry.list_all_pins():
            name=str(p.get_pin_name());target='execute' if name=='then' else name
            dest=parent.find_input_pin(target)
            if dest.is_valid():assert p.try_create_connection(dest)
        self.cursor=V(parent,'then')

class FunctionGraph(Graph):
    def __init__(self,bp,name):
        self.bp,self.name,self.used_result=bp,name,False
        source=B.find_graph(bp,name);assert source
        self.ed=unreal.BlueprintGraphEditor.get_graph_editor(source)
        nodes=self.ed.list_all_nodes();entries=[n for n in nodes if n.get_class().get_name()=='K2Node_FunctionEntry'];assert len(entries)==1
        returns=[n for n in nodes if n.get_class().get_name()=='K2Node_FunctionResult'][:1];keep=entries+returns
        self.ed.remove_nodes([n for n in nodes if n not in keep]);self.entry=entries[0]
        for n in keep:
            for p in n.list_all_pins():p.break_pin_links()
        self.cursor=V(self.entry,'then')

def entrance_panels(host,d,normal,closed):
    g=ParentOverride(host,'SetDoorEnabled');target=g.get('TileMap');other=g.branch(g.input('bEnabled'));enabled=g.cursor
    make_path='/Script/Paper2D.TileMapBlueprintLibrary.MakeTile'
    direction_index=g.math('Conv_ByteToInt',InByte=g.input('Direction'))
    for active,cursor,tileset in [(True,enabled,normal),(False,other,closed)]:
        g.at(cursor)
        for direction,box in d['closure_rects'].items():
            rest=g.branch(g.math('EqualEqual_IntInt',A=direction_index,B=int(direction)))
            x0,y0,x1,y1=box
            for y in range(y0,y1):
              for x in range(x0,x1):
                gx,gy=14-y,x
                if active and (gx,gy) in [(7,0),(14,7),(7,14),(0,7)]:continue
                info=V(g.call(make_path,TileIndex=y*15+x,TileSet=tileset))
                g.engine('PaperTileMapComponent.SetTile',self=target,X=gx,Y=gy,Layer=0,NewValue=info)
            g.engine('PaperTileMapComponent.RebuildCollision',self=target)
            base=unreal.load_asset(ROOT+'/Rooms/BP_RoomBase_XY')
            if B.find_graph(base,'UpdateRoomOcclusion'):g.call(B.generated_class(base).get_path_name()+'.UpdateRoomOcclusion')
            g.result();g.at(rest)
        g.result()

def foreground_material():
    path=DEST+'/M_FacilityOccluder'
    if E.does_asset_exist(path):return unreal.load_asset(path)
    mat=create(path,unreal.Material,unreal.MaterialFactoryNew());edit=unreal.MaterialEditingLibrary
    for key,value in [('blend_mode',unreal.BlendMode.BLEND_TRANSLUCENT),('shading_model',unreal.MaterialShadingModel.MSM_UNLIT),('two_sided',True),('disable_depth_test',True)]:mat.set_editor_property(key,value)
    sample=edit.create_material_expression(mat,unreal.MaterialExpressionSpriteTextureSampler);sample.set_editor_property('texture',unreal.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
    vertex=edit.create_material_expression(mat,unreal.MaterialExpressionVertexColor)
    for output,prop in [('RGB',unreal.MaterialProperty.MP_EMISSIVE_COLOR),('A',unreal.MaterialProperty.MP_OPACITY)]:
        multiply=edit.create_material_expression(mat,unreal.MaterialExpressionMultiply)
        for expression,dest in [(sample,'A'),(vertex,'B')]:
            outputs=list(map(str,edit.get_material_expression_output_names(expression)))
            source=output if output in outputs else 'Alpha' if output=='A' else outputs[0]
            assert edit.connect_material_expressions(expression,source,multiply,dest)
        assert edit.connect_material_property(multiply,'',prop)
    edit.layout_material_expressions(mat);edit.recompile_material(mat);save(mat);return mat

def facility_depth(npc,d):
    name='UpdateFacilityDepth'
    trace('facility_depth.create')
    if not B.find_graph(npc,name):
        assert B.add_function_graph(npc,name)
        compile_save(npc)
    trace('facility_depth.graph')
    g=FunctionGraph(npc,name)
    trace('facility_depth.player')
    player=V(g.engine('GameplayStatics.GetPlayerPawn',PlayerIndex=0))
    player_xyz=g.engine('KismetMathLibrary.BreakVector',InVec=V(g.engine('Actor.K2_GetActorLocation',self=player)))
    pivot_xyz=g.engine('KismetMathLibrary.BreakVector',InVec=V(g.engine('SceneComponent.K2_GetComponentLocation',self=g.get('FacilityDepthPivot'))))
    trace('facility_depth.branch')
    in_front=g.math('InRange_FloatFloat',Value=V(player_xyz,'X'),Min=-100000,Max=V(pivot_xyz,'X'),InclusiveMin=True,InclusiveMax=False)
    other=g.branch(in_front);front=g.cursor
    normal=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial');occluder=foreground_material()
    for cursor,priority,material in [(front,-100,normal),(other,100,occluder)]:
        g.at(cursor)
        for i,field in enumerate(['BackSprite','NPCSprite','FrontSprite']):
            g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=g.get(field),NewTranslucentSortPriority=priority+i)
            # The player's masked material writes depth independently of
            # translucency priority. Occlude only while the player is behind.
            g.engine('PrimitiveComponent.SetMaterial',self=g.get(field),ElementIndex=0,Material=material)
        g.result()
    trace('facility_depth.compile');compile_save(npc)
    trace('facility_depth.tick')
    g=Graph(npc,'ReceiveTick',event=True);g.own(name)

for name,d in M['rooms'].items():
    if ROOM!=name:continue
    room=d['room'];base=DEST+'/'+room;ts=create(base+'/TS_'+room,unreal.PaperTileSet,unreal.PaperTileSetFactory())
    tex=texture(base+'/T_'+room+'_Terrain',R/d['engine_atlas'])
    ts.set_editor_property('tile_size',unreal.IntPoint(32,32));ts.set_editor_property('tile_sheet',tex)
    ts.set_editor_property('border_margin',unreal.IntMargin(2,2,2,2));ts.set_editor_property('per_tile_spacing',unreal.IntPoint(4,4))
    metadata=[]
    for i in range(256):
        m=unreal.PaperTileMetadata();m.set_editor_property('user_data_name',f'{room}_{i%15:02}_{i//15:02}' if i<225 else '')
        g=unreal.SpriteGeometryCollection();g.set_editor_property('geometry_type',unreal.SpritePolygonMode.FULLY_CUSTOM)
        shapes=[]
        for x0,y0,x1,y1 in (d['tiles'][i]['collision_rects'] if i<225 else []):
            x0,y0,x1,y1=32-y1,x0,32-y0,x1
            shape=unreal.SpriteGeometryShape()
            assert shape.import_text(f'(ShapeType=Box,BoxSize=(X={x1-x0},Y={y1-y0}),BoxPosition=(X={(x0+x1)/2-16},Y={(y0+y1)/2-16}))')
            assert abs(shape.get_editor_property('box_size').x-(x1-x0))<.001
            shapes.append(shape)
        g.set_editor_property('shapes',shapes);m.set_editor_property('collision_data',g);metadata.append(m)
    ts.set_editor_property('per_tile_data',metadata);save(ts)
    closed=create(base+'/TS_'+room+'_Closed',unreal.PaperTileSet,unreal.PaperTileSetFactory())
    for k,v in [('tile_size',unreal.IntPoint(32,32)),('tile_sheet',texture(base+'/T_'+room+'_Closed',R/d['closed_atlas'])),('border_margin',unreal.IntMargin(2,2,2,2)),('per_tile_spacing',unreal.IntPoint(4,4)),('per_tile_data',tile_metadata(d['closed_tiles']))]:closed.set_editor_property(k,v)
    save(closed)
    path=ROOT+'/Authoring/Tilemaps/TM_Facility'+room
    tilemap=unreal.load_asset(path) if E.does_asset_exist(path) else E.duplicate_asset(ROOT+'/Rooms/NewPaperTileMap',path)
    assert tilemap,path
    layers=list(tilemap.get_editor_property('tile_layers'))
    if len(layers)==1:layers.append(unreal.new_object(unreal.PaperTileLayer,outer=tilemap,name='FacilityOverlay'))
    assert len(layers)==2
    tilemap.set_editor_property('tile_layers',layers)
    tilemap.set_editor_property('map_width',15)
    # The project's existing editor helper writes asset cells and rebuilds body.
    writer=unreal.ARMapRuntimeTestLibrary
    for y in range(15):
      for x in range(15):
        cell=unreal.PaperTileInfo();cell.set_editor_property('tile_set',ts);cell.set_editor_property('packed_tile_index',y*15+x)
        assert writer.write_template_tile(tilemap,14-y,x,0,cell)
        assert writer.write_template_tile(tilemap,14-y,x,1,unreal.PaperTileInfo())
    assert tilemap.get_editor_property('map_width')==15 and tilemap.get_editor_property('tile_width')==32
    tilemap.set_editor_property('collision_thickness',50.0)
    save(tilemap)
    # Room-only skins use the existing door indices/collision. The shared host
    # and door graphs remain untouched; only the initial artwork lookup differs.
    palette=create(base+'/TS_'+room+'_Runtime',unreal.PaperTileSet,unreal.PaperTileSetFactory())
    doors=create(base+'/TS_'+room+'_Doors',unreal.PaperTileSet,unreal.PaperTileSetFactory())
    original=unreal.load_asset('/Game/PixelArt/Tiles/dungeon_tileset_32px_TileSet')
    original_doors=unreal.load_asset('/Game/PixelArt/Tiles/Doors/dungeon_door_closedref_wallblend_v20_split_open_8frames_all_directions_32px_TileSet')
    wall_data=list(original.get_editor_property('per_tile_data'))[:32]
    wall_data += [unreal.PaperTileMetadata() for _ in range(32-len(wall_data))]
    for a,suffix,data in [(palette,'Runtime',wall_data+metadata[:225]),(doors,'Doors',list(original_doors.get_editor_property('per_tile_data'))[:32])]:
        a.set_editor_property('tile_size',unreal.IntPoint(32,32));a.set_editor_property('tile_sheet',texture(base+'/T_'+room+'_'+suffix,R/'Atlases'/f'{name}_{suffix}_GameXY.png'))
        a.set_editor_property('border_margin',unreal.IntMargin(2,2,2,2));a.set_editor_property('per_tile_spacing',unreal.IntPoint(4,4));a.set_editor_property('per_tile_data',data);save(a)
    host=child(ROOT+'/Rooms/BP_Room_'+room,ROOT+'/Rooms/BP_RoomBase_XY');compile_save(host)
    print('FACILITY_HOST_STEP',room,'defaults')
    hc=unreal.get_default_object(B.generated_class(host));hc.set_editor_property('TileSet',palette);hc.set_editor_property('DoorTileSet',doors)
    print('FACILITY_HOST_STEP',room,'source')
    source_component=subobject(host,'TileMap');assert source_component
    source_component.set_editor_property('tile_map',tilemap)
    print('FACILITY_HOST_STEP',room,'override')
    assert B.add_function_override(host,'GetTileIndexByPosition')
    print('FACILITY_HOST_STEP',room,'graph')
    graph=Graph(host,'GetTileIndexByPosition')
    # Closed, unconnected entrances must retain the parent's blocking tile.
    for x,y,closed_index in [(7,0,4),(14,7,5),(7,14,6),(0,7,7)]:
        match=graph.yes(graph.math('EqualEqual_IntInt',A=graph.input('X'),B=x),graph.math('EqualEqual_IntInt',A=graph.input('Y'),B=y))
        other=graph.branch(match);graph.result(TileIndex=closed_index);graph.at(other)
    row=graph.math('Subtract_IntInt',A=14,B=graph.input('X'))
    index=graph.math('Add_IntInt',A=graph.math('Multiply_IntInt',A=row,B=15),B=graph.input('Y'))
    graph.result(TileIndex=graph.math('Add_IntInt',A=32,B=index));entrance_panels(host,d,ts,closed);compile_save(host)
    # Keep services, dialogue, prompt and idle on the existing NPC class. Only
    # facility art and physical base footprints differ in this room variant.
    npc=child(ROOT+'/Facilities/BP_'+name+'RoomFacility',ROOT+'/Facilities/BP_'+name+'Facility');compile_save(npc)
    n=unreal.get_default_object(B.generated_class(npc))
    art_name=name+'_Stall' if name=='Fox' else name
    n.set_editor_property('PropsBack',sprite(base+'/SPR_'+art_name+'_Back',R/d['back']))
    n.set_editor_property('PropsFront',sprite(base+'/SPR_'+art_name+'_Front',R/d['front']))
    n.set_editor_property('PropsTopLeftPixels',unreal.Vector2D(d['back_position_px'][0]-240,d['back_position_px'][1]-240))
    trace('footprints')
    for i,(x0,y0,x1,y1) in enumerate(d['facility_collision_px']):
        s=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
        handles=s.k2_gather_subobject_data_for_blueprint(npc)
        matches=[h for h in handles if str(lib.get_variable_name(lib.get_data(h)))=='FacilityFootprint_'+str(i)]
        root_handle=next(h for h in handles if isinstance(lib.get_object_for_blueprint(lib.get_data(h),npc),unreal.SphereComponent))
        if matches:handle=matches[0];box=lib.get_object_for_blueprint(lib.get_data(handle),npc)
        else:
            params=unreal.AddNewSubobjectParams(parent_handle=root_handle,new_class=unreal.BoxComponent,blueprint_context=npc)
            handle,reason=s.add_new_subobject(params);assert handle is not None,str(reason)
            assert s.rename_subobject(handle,unreal.Text('FacilityFootprint_'+str(i)))
            box=lib.get_object_for_blueprint(lib.get_data(handle),npc)
        # IsAttachedTo includes ancestors; always select the direct parent so
        # boxes cannot retain the editor's auto-created attachment chain.
        assert s.attach_subobject(root_handle,handle)
        # Existing camera: screen right=+Y, screen down=-X.
        box.set_editor_property('relative_location',unreal.Vector((240-(y0+y1)/2)*3.125,((x0+x1)/2-240)*3.125,45))
        box.set_editor_property('box_extent',unreal.Vector((y1-y0)*3.125/2,(x1-x0)*3.125/2,95))
        # The engine profile blocks Pawn and ignores traces/projectiles, using
        # the saved collision response struct to avoid ambiguous enum aliases.
        body=box.get_editor_property('body_instance')
        assert body.import_text('(ObjectType=ECC_WorldStatic,CollisionEnabled=QueryAndPhysics,CollisionProfileName="Custom",CollisionResponses=(ResponseArray=((Channel="WorldStatic",Response=ECR_Ignore),(Channel="WorldDynamic",Response=ECR_Ignore),(Channel="Pawn",Response=ECR_Block),(Channel="Visibility",Response=ECR_Ignore),(Channel="Camera",Response=ECR_Ignore),(Channel="PhysicsBody",Response=ECR_Ignore),(Channel="Vehicle",Response=ECR_Ignore),(Channel="Destructible",Response=ECR_Ignore))))')
        box.set_editor_property('body_instance',body)
        box.set_editor_property('generate_overlap_events',False);box.set_editor_property('hidden_in_game',True)
    handles=s.k2_gather_subobject_data_for_blueprint(npc)
    pivots=[h for h in handles if str(lib.get_variable_name(lib.get_data(h)))=='FacilityDepthPivot']
    if pivots:pivot_handle=pivots[0]
    else:
        pivot_handle,reason=s.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root_handle,new_class=unreal.SceneComponent,blueprint_context=npc));assert pivot_handle is not None,str(reason)
        assert s.rename_subobject(pivot_handle,unreal.Text('FacilityDepthPivot'))
    assert s.attach_subobject(root_handle,pivot_handle)
    lib.get_object_for_blueprint(lib.get_data(pivot_handle),npc).set_editor_property('relative_location',unreal.Vector((240-d['depth_anchor_native_y'])*3.125,0,0))
    trace('footprints.compile');compile_save(npc)
    facility_depth(npc,d);compile_save(npc)
    layout=unreal.load_asset(ROOT+'/Layouts/BP_Layout_'+room);subobject(layout,'FacilityNPC').set_editor_property('ActorClass',B.generated_class(npc));compile_save(layout)
    da=unreal.load_asset(ROOT+'/Data/Rooms/DA_Room_'+room+'_01');da.set_editor_property('RoomHostClass',B.generated_class(host));da.set_editor_property('TemplateTileMap',tilemap);save(da)
    report['rooms'].append({'kind':room,'tilemap':tilemap.get_path_name(),'tileset':ts.get_path_name(),'host':host.get_path_name(),'npc':npc.get_path_name(),'tile_count':225,'collision_shapes':sum(len(t['collision_rects']) for t in d['tiles'])})
report['success']=True;(O/('import_'+ROOM+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('FACILITY_ROOM_PANELS_IMPORTED',len(report['saved']))
