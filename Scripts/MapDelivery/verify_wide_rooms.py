"""Reload saved assets: all nine sizes, even-wall ports, skins and graph layout."""
from pathlib import Path
import json,sys
import unreal as u
P=Path(u.Paths.project_dir());O=P/'Saved/WideRooms_20261112'
sys.path[:0]=[str(P/'Scripts/Player'),str(Path(__file__).parent)]
from wide_room_layouts import world_size,facility_tile_spec,LAKE_EDGE_PROPS
from layout_map_blueprints import size
B=u.BlueprintEditorLibrary;G=u.BlueprintGraphEditor;E=u.EditorAssetLibrary
A=u.get_editor_subsystem(u.EditorActorSubsystem);R='/Game/Game/Maps';checks=[]
def ck(ok,label):assert ok,label;checks.append(label)
paths=[R+'/Rooms/BP_RoomBase_XY']+[R+'/Rooms/BP_Room_'+n for n in ['Shop','Evolution','Shrine']]+[R+'/Facilities/BP_LakeRoomFacility']
counts={'graphs':0,'nodes':0,'comments':0}
for path in paths:
    bp=u.load_asset(path);ck(B.compile_blueprint(bp),'saved BP compile '+path)
    for graph in B.list_graphs(bp):
        ed=G.get_graph_editor(graph);ck(not ed.list_nodes_with_errors(),'no graph error '+graph.get_path_name());rectangles=[]
        for n in ed.list_all_nodes():
            if n.get_class().get_name()=='EdGraphNode_Comment':continue
            x,y=n.get_node_pos().x,n.get_node_pos().y
            w,h=size(dict(type=n.get_class().get_name(),title=str(n.get_node_title()),pins=[dict(name=str(p.get_pin_name()),direction=str(p.get_pin_direction()),value=str(p.get_pin_value()),links=list(p.list_connected_pins())) for p in n.list_all_pins()]))
            ck(all(x+w<=a or a+c<=x or y+h<=b or b+d<=y for a,b,c,d in rectangles),'nodes spaced '+graph.get_name()+'/'+n.get_name())
            rectangles.append((x,y,w,h))
        counts['graphs']+=1;counts['nodes']+=len(rectangles);counts['comments']+=len(ed.list_comment_nodes())

for number in range(9):
    room={3:'Shop',7:'Evolution',8:'Shrine'}.get(number)
    bp=u.load_asset(R+'/Rooms/'+('BP_Room_'+room if room else 'BP_RoomBase_XY'))
    actor=A.spawn_actor_from_class(B.generated_class(bp),u.Vector());ck(actor is not None,'spawn verification host')
    kind=type(actor.get_editor_property('CurrentRoomType'));actor.call_method('GenerateRoomTiles',(u.IntPoint(),kind.cast(number)))
    comp=actor.get_component_by_class(u.PaperTileMapComponent);data=comp.get_editor_property('tile_map');w,h=world_size(number)
    ck((data.map_width,data.map_height)==(w,h),'actual generated dimensions '+str(number))
    ck(data.tile_width==32 and data.tile_height==32 and abs(data.get_editor_property('pixels_per_unreal_unit')-.32)<1e-5,'native pixel density '+str(number))
    directions=type(actor.get_editor_property('StageExitDirection'))
    for d,(x,y) in enumerate([(w//2,0),(w//2,h-1),(0,h//2),(w-1,h//2)]):
        expected=comp.get_tile_center_position(x,y,0,True)
        block=actor.get_editor_property('DoorBlocker_'+['Up','Down','Left','Right'][d]).get_world_location()
        ck(abs(expected.x-block.x)<.01 and abs(expected.y-block.y)<.01,'door tile centre '+str((number,d)))
        for enabled in [True,False]:
            actor.call_method('SetDoorEnabled',(directions.cast(d),enabled))
            if room:
                cell=u.ARMapRuntimeTestLibrary.read_template_tile(data,x,y,0)
                if not enabled:ck(cell.get_editor_property('tile_set')==u.load_asset(R+'/FacilityRooms/'+room+'/TS_'+room+'_Closed'),'unconnected facility wall '+room+str(d))
    if room:
        template=u.load_asset(R+'/Authoring/Tilemaps/TM_Facility'+room)
        ck((template.map_width,template.map_height)==(w,h),'saved template size '+room)
        default=u.get_default_object(B.generated_class(bp));indices=list(default.get_editor_property('WideSourceIndices'))
        flags=list(default.get_editor_property('WideClosedFlags'))
        for y in range(h):
            for x in range(w):
                ox,oy,flag,_=facility_tile_spec(room,x,y)
                ck(indices[y*w+x]==(14-ox)*15+oy and flags[y*w+x]==flag,'skin tile mapping '+room+str((x,y)))
        for d in range(4):actor.call_method('SetDoorEnabled',(directions.cast(d),False))
        # Safe resave only repairs PostLoad-generated IDs on already changed assets.
        if '-RepairWideComments' in u.SystemLibrary.get_command_line():ck(E.save_loaded_asset(bp,False),'repair comment IDs')
    A.destroy_actor(actor)
if '-RepairWideComments' in u.SystemLibrary.get_command_line():
    for path in [paths[0],paths[-1]]:ck(E.save_loaded_asset(u.load_asset(path),False),'repair changed BP IDs')
(O/'saved-verification.json').write_text(json.dumps(dict(success=True,checks=len(checks),**counts),indent=2),encoding='utf-8')
print('WIDE_SAVED_OK',len(checks),counts)
