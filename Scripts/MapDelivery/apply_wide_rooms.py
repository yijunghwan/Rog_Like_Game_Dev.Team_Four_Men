"""Resize owned map BPs and reuse complete facility tiles at 32px/m.

Run before regenerating variants and authoring tilemaps. No gameplay or camera
source, NPC sprites, floor weights, seed, spike timing or art originals change.
"""
from pathlib import Path
import json,sys
import unreal as u

P=Path(u.Paths.project_dir());O=P/'Saved/WideRooms_20261112';O.mkdir(parents=True,exist_ok=True)
sys.path[:0]=[str(P/'Scripts/Player'),str(Path(__file__).parent)]
from blueprint_tools import Graph,V,variable,declare,compile_bp,put,pin
from wide_room_layouts import world_size,facility_tile_spec,facility_closure_direction,LAKE_EDGE_PROPS,LAKE_EDGE_FOOTPRINTS
from layout_map_blueprints import plan_graph,TITLES
B=u.BlueprintEditorLibrary;E=u.EditorAssetLibrary;ROOT='/Game/Game/Maps'
S=u.get_engine_subsystem(u.SubobjectDataSubsystem);L=u.SubobjectDataBlueprintFunctionLibrary
saved=[]


def component(bp,name):
    return next(L.get_object_for_blueprint(L.get_data(h),bp) for h in S.k2_gather_subobject_data_for_blueprint(bp)
                if str(L.get_variable_name(L.get_data(h)))==name)


def tidy(bp):
    TITLES.update(ApplyWideRoomSize='가로형 방 · 타일 크기와 원점',ConfigureRoomSize='방 종류별 승인 치수',
                  ConfigureRoomEntrances='벽 중앙 문·진입점 정렬')
    for source in B.list_graphs(bp):
        ed=u.BlueprintGraphEditor.get_graph_editor(source)
        for c in list(ed.list_comment_nodes()):ed.remove_comment_node(c)
        rows=[]
        for n in ed.list_all_nodes():
            if n.get_class().get_name()=='EdGraphNode_Comment':continue
            rows.append(dict(id=n.get_name(),type=n.get_class().get_name(),title=str(n.get_node_title()),x=0,y=0,
                pins=[dict(name=str(p.get_pin_name()),direction=str(p.get_pin_direction()),type=p.get_pin_type().export_text(),value=str(p.get_pin_value()),
                           links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()]))
        if len(rows)<2:continue
        plan=plan_graph(dict(name=source.get_name(),nodes=rows))
        for n in ed.list_all_nodes():
            if n.get_name() in plan['positions']:n.set_node_pos(u.IntPoint(*plan['positions'][n.get_name()]))
        for c in plan['comments']:
            a=ed.add_comment_node(c['text'],u.Vector2D(c['x'],c['y']),u.Vector2D(c['width'],c['height']))
            a.set_editor_property('comment_color',u.LinearColor(.07,.13,.17,1));a.set_editor_property('font_size',20)


def save(a):
    if isinstance(a,u.Blueprint):compile_bp(a);tidy(a);compile_bp(a)
    assert a.get_path_name().startswith(ROOT+'/')
    assert E.save_loaded_asset(a,False),a.get_path_name()
    saved.append(a.get_path_name())


def vector(g,x=0,y=0,z=0):return V(g.engine('KismetMathLibrary.MakeVector',X=x,Y=y,Z=z))


def parent_graph(bp,name):
    if not B.find_graph(bp,name):assert B.add_function_override(bp,name)
    ed=u.BlueprintGraphEditor.get_graph_editor(B.find_graph(bp,name))
    parent=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_CallParentFunction')
    entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
    ed.remove_nodes([n for n in ed.list_all_nodes() if n not in [entry,parent]])
    for n in [entry,parent]:
        for p in n.list_all_pins():p.break_pin_links()
    for p in entry.list_all_pins():
        dest=parent.find_input_pin('execute' if str(p.get_pin_name())=='then' else str(p.get_pin_name()))
        if dest.is_valid():assert p.try_create_connection(dest)
    g=object.__new__(Graph);g.bp=bp;g.name=name;g.ed=ed;g.entry=entry;g.cursor=V(parent,'then');g.used_result=False
    return g


base=u.load_asset(ROOT+'/Rooms/BP_RoomBase_XY')
if '-WideBase' in u.SystemLibrary.get_command_line():
    if not B.find_graph(base,'ApplyWideRoomSize'):
        declare(base,'ApplyWideRoomSize',{'Width':'int','Height':'int'});compile_bp(base)
    g=Graph(base,'ApplyWideRoomSize')
    g.set('Map Width',g.input('Width'));g.set('Map Height',g.input('Height'))
    target=g.get('TileMap')
    g.engine('PaperTileMapComponent.MakeTileMapEditable',self=target)
    g.engine('PaperTileMapComponent.ResizeMap',self=target,NewWidthInTiles=g.input('Width'),NewHeightInTiles=g.input('Height'))
    hx=g.mul(g.math('Subtract_IntInt',A=g.input('Width'),B=1),-50)
    hy=g.mul(g.math('Subtract_IntInt',A=g.input('Height'),B=1),-50)
    g.engine('SceneComponent.K2_SetRelativeLocation',self=target,NewLocation=vector(g,hx,hy))
    g.engine('SceneComponent.SetRelativeScale3D',self=g.get('NavFloor'),NewScale3D=vector(g,g.input('Width'),g.input('Height'),.1));g.result()
    g=Graph(base,'ConfigureRoomSize')
    kind=g.math('Conv_ByteToInt',InByte=g.input('RoomType'))
    for i in range(1,9):
        other=g.branch(g.math('EqualEqual_IntInt',A=kind,B=i));w,h=world_size(i)
        g.own('ApplyWideRoomSize',Width=w,Height=h);g.result();g.at(other)
    w,h=world_size(0);g.own('ApplyWideRoomSize',Width=w,Height=h);g.result()

    # Preserve inherited entrance behavior, adding the half-tile offset required
    # when an even-length wall has its one-cell doorway on the upper middle tile.
    ed=u.BlueprintGraphEditor.get_graph_editor(B.find_graph(base,'ConfigureRoomEntrances'))
    helper=object.__new__(Graph);helper.bp=base;helper.name='ConfigureRoomEntrances';helper.ed=ed;helper.cursor=None
    def mid(name):
        return helper.mul(helper.math('Percent_IntInt',A=helper.math('Add_IntInt',A=helper.get(name),B=1),B=2),50)
    offsetx,offsety=mid('Map Width'),mid('Map Height')
    for n in list(ed.list_all_nodes()):
        if not str(n.get_node_title()).startswith('MakeVector'):continue
        links=list(pin(n,'ReturnValue',True).list_connected_pins())
        if not links:continue
        call=links[0].get_owning_node();owner=call.find_input_pin('self')
        if not owner.is_valid() or not owner.list_connected_pins():continue
        field=str(owner.list_connected_pins()[0].get_pin_name())
        axis='X' if field.endswith(('_Up','_Down')) else 'Y' if field.endswith(('_Left','_Right')) else None
        if axis:
            pin(n,axis).break_pin_links();put(n,axis,offsetx if axis=='X' else offsety)
    # Remove pure calculations orphaned by previous entrance offset updates.
    while True:
        unused=[n for n in ed.list_all_nodes() if n.get_class().get_name() not in ['K2Node_FunctionEntry','K2Node_FunctionResult','EdGraphNode_Comment']
                and not any(p.get_pin_type().export_text().startswith('(PinCategory="exec"') for p in n.list_all_pins())
                and not any(p.list_connected_pins() for p in n.list_all_pins() if 'OUTPUT' in str(p.get_pin_direction()))]
        if not unused:break
        ed.remove_nodes(unused)
    save(base)

    print('WIDE_BASE_OK');raise SystemExit(0)

sources={r:[(14-x)*15+y for y in range(15) for x in range(15)] for r in ['Shop','Evolution','Shrine']}

selected=next((r for r in ['Shop','Evolution','Shrine'] if '-Wide'+r in u.SystemLibrary.get_command_line()),None)
assert selected,'Select -WideBase, -WideShop, -WideEvolution or -WideShrine'
for room in [selected]:
    (O/'stage.txt').write_text(room+' start',encoding='utf-8')
    w,h=world_size(3);cx,cy=w//2,h//2
    bp=u.load_asset(ROOT+'/Rooms/BP_Room_'+room)
    fields={v.split('|',1)[0] for v in u.ARMapAuthoringLibrary.describe_properties(u.get_default_object(B.generated_class(bp)))}
    for name in ['WideSourceIndices','WideClosureDirections','WideClosedFlags']:
        if name not in fields:variable(bp,name,'array:int');B.set_blueprint_variable_category(bp,name,'방 템플릿')
    if not B.find_graph(bp,'PaintWideTerrain'):declare(bp,'PaintWideTerrain')
    compile_bp(bp)
    indices=[];directions=[];flags=[]
    for y in range(h):
        for x in range(w):
            ox,oy,flag,_=facility_tile_spec(room,x,y)
            indices.append(sources[room][oy*15+ox])
            directions.append(facility_closure_direction(x,y))
            flags.append(flag)
    default=u.get_default_object(B.generated_class(bp))
    default.set_editor_property('WideSourceIndices',indices);default.set_editor_property('WideClosureDirections',directions)
    default.set_editor_property('WideClosedFlags',flags)
    (O/'stage.txt').write_text(room+' GetTileIndexByPosition',encoding='utf-8')
    old=B.find_graph(bp,'GetTileIndexByPosition')
    if old:B.remove_graph(bp,old)
    assert B.add_function_override(bp,'GetTileIndexByPosition')
    g=Graph(bp,'GetTileIndexByPosition')
    for x,y,index in [(cx,0,4),(cx,h-1,6),(0,cy,7),(w-1,cy,5)]:
        other=g.branch(g.yes(g.math('EqualEqual_IntInt',A=g.input('X'),B=x),g.math('EqualEqual_IntInt',A=g.input('Y'),B=y)))
        g.result(TileIndex=index);g.at(other)
    index=g.math('Add_IntInt',A=g.math('Multiply_IntInt',A=g.input('Y'),B=w),B=g.input('X'))
    g.result(TileIndex=g.math('Add_IntInt',A=32,B=g.arrayget(g.get('WideSourceIndices'),index)))
    # Keep the parent's door actor/state handling. Only replace its painted skin.
    (O/'stage.txt').write_text(room+' SetDoorEnabled',encoding='utf-8')
    g=parent_graph(bp,'SetDoorEnabled')
    loop=g.node(g.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop'),FirstIndex=0,LastIndex=w*h-1)
    g.at(V(loop,'LoopBody'));i=V(loop,'Index')
    match=g.math('EqualEqual_IntInt',A=g.arrayget(g.get('WideClosureDirections'),i),B=g.math('Conv_ByteToInt',InByte=g.input('Direction')))
    g.branch(match)
    x=g.math('Percent_IntInt',A=i,B=w);y=g.math('Divide_IntInt',A=i,B=w)
    port=g.either(g.yes(g.math('EqualEqual_IntInt',A=x,B=cx),g.either(g.math('EqualEqual_IntInt',A=y,B=0),g.math('EqualEqual_IntInt',A=y,B=h-1))),
                  g.yes(g.math('EqualEqual_IntInt',A=y,B=cy),g.either(g.math('EqualEqual_IntInt',A=x,B=0),g.math('EqualEqual_IntInt',A=x,B=w-1))))
    paint=g.branch(g.yes(g.input('bEnabled'),port));g.at(paint)
    other=g.branch(g.input('bEnabled'));enabled=g.cursor
    for cursor,suffix in [(enabled,''),(other,'_Closed')]:
        g.at(cursor)
        cell=V(g.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',TileIndex=g.arrayget(g.get('WideSourceIndices'),i),TileSet=u.load_asset(ROOT+'/FacilityRooms/'+room+'/TS_'+room+suffix)))
        g.engine('PaperTileMapComponent.SetTile',self=g.get('TileMap'),X=x,Y=y,Layer=0,NewValue=cell)
    g.at(V(loop,'Completed'))
    g.engine('PaperTileMapComponent.RebuildCollision',self=g.get('TileMap'))
    g.call(B.generated_class(base).get_path_name()+'.UpdateRoomOcclusion');g.result()
    g=Graph(bp,'PaintWideTerrain')
    loop=g.node(g.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop'),FirstIndex=0,LastIndex=w*h-1)
    g.at(V(loop,'LoopBody'));i=V(loop,'Index')
    other=g.branch(g.math('EqualEqual_IntInt',A=g.arrayget(g.get('WideClosedFlags'),i),B=1));closed=g.cursor
    for cursor,suffix in [(closed,'_Closed'),(other,'')]:
        g.at(cursor)
        cell=V(g.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',TileIndex=g.arrayget(g.get('WideSourceIndices'),i),TileSet=u.load_asset(ROOT+'/FacilityRooms/'+room+'/TS_'+room+suffix)))
        g.engine('PaperTileMapComponent.SetTile',self=g.get('TileMap'),X=g.math('Percent_IntInt',A=i,B=w),Y=g.math('Divide_IntInt',A=i,B=w),Layer=0,NewValue=cell)
    g.at(V(loop,'Completed'));g.engine('PaperTileMapComponent.RebuildCollision',self=g.get('TileMap'))
    g.call(B.generated_class(base).get_path_name()+'.UpdateRoomOcclusion');g.result()
    g=parent_graph(bp,'GenerateRoomTiles');g.own('PaintWideTerrain');g.result();save(bp)

    # Rebuild the existing editable asset from the actual generated room,
    # keeping its asset path and two-layer contract used by native map loading.
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    (O/'stage.txt').write_text(room+' generate',encoding='utf-8')
    actor=actors.spawn_actor_from_class(B.generated_class(bp),u.Vector())
    kind=type(actor.get_editor_property('CurrentRoomType'))
    actor.call_method('GenerateRoomTiles',(u.IntPoint(),kind.cast({'Shop':3,'Evolution':7,'Shrine':8}[room])))
    door=type(actor.get_editor_property('StageExitDirection'))
    for d in range(4):actor.call_method('SetDoorEnabled',(door.cast(d),True))
    generated=actor.get_component_by_class(u.PaperTileMapComponent).get_editor_property('tile_map')
    template=u.load_asset(ROOT+'/Authoring/Tilemaps/TM_Facility'+room)
    # The reflected dimensions trigger PaperTileMap's editor resize callback.
    template.set_editor_property('map_width',w);template.set_editor_property('map_height',h)
    for layer in range(len(template.get_editor_property('tile_layers'))):
        for y in range(h):
            for x in range(w):
                cell=u.ARMapRuntimeTestLibrary.read_template_tile(generated,x,y,layer)
                assert u.ARMapRuntimeTestLibrary.write_template_tile(template,x,y,layer,cell)
    save(template);actors.destroy_actor(actor)
    if room=='Evolution':
        # Move shoreline props with their corners; the central NPC stays at zero.
        npc=u.load_asset(ROOT+'/Facilities/BP_LakeRoomFacility')
        for name,(ground,side) in LAKE_EDGE_PROPS.items():
            vertical=(w-15)*50*(-1 if ground>400 else 1)
            horizontal=(h-15)*50*side
            component(npc,'Prop_'+name).set_editor_property('relative_location',u.Vector(-625+horizontal,0,512.5+vertical))
            if name in LAKE_EDGE_FOOTPRINTS:
                x0,y0,x1,y1=LAKE_EDGE_FOOTPRINTS[name]
                component(npc,'PropFootprint_'+name).set_editor_property('relative_location',u.Vector((240-(y0+y1)/2)*3.125+vertical,((x0+x1)/2-240)*3.125+horizontal,45))
        ed=u.BlueprintGraphEditor.get_graph_editor(B.find_graph(npc,'UpdateFacilityDepth'))
        for n in ed.list_all_nodes():
            p=n.find_input_pin('Target')
            if not p.is_valid() or not p.list_connected_pins():continue
            name=str(p.list_connected_pins()[0].get_pin_name()).removeprefix('Prop_')
            if name in LAKE_EDGE_PROPS:
                ground,_=LAKE_EDGE_PROPS[name]
                vertical=(w-15)*50*(-1 if ground>400 else 1)
                put(n,'GroundY',ground-vertical/3.125)
                # Complete source geometry fills the cropped boundary row too.
                put(n,'TerrainOverlay',False)
        save(npc)

(O/('applied_'+room+'.json')).write_text(json.dumps({'success':True,'saved':saved},indent=2),encoding='utf-8')
print('WIDE_BASE_FACILITIES_OK',len(saved))
