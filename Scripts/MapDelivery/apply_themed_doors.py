"""Install approved Doors_v4 art as a child of the existing room; never changes collision or clocks."""
from pathlib import Path
import json,sys
import unreal as u
P=Path(u.Paths.project_dir());O=P/'Saved/DoorsV4_20261117';O.mkdir(exist_ok=True)
sys.path[:0]=[str(P/'Scripts/Player'),str(P/'Scripts/MapDelivery')]
import blueprint_tools as bt
from blueprint_tools import Graph,V,variable,declare,compile_bp
from layout_map_blueprints import plan_graph
bt.OUT=O
B,E=u.BlueprintEditorLibrary,u.EditorAssetLibrary;T=u.AssetToolsHelpers.get_asset_tools()
S=u.get_engine_subsystem(u.SubobjectDataSubsystem);L=u.SubobjectDataBlueprintFunctionLibrary
ROOT='/Game/PixelArt/Tiles/Doors/Themed';PATH=ROOT+'/BP_ThemedDoorPresenter'
HOST='/Game/Game/Maps/Rooms/BP_RoomBase_XY';VARIANT='/Game/Game/Maps/Variants/BP_RoomVariant'
LEGACY='/Game/PixelArt/Tiles/Doors/dungeon_door_closedref_wallblend_v20_split_open_8frames_all_directions_32px'
SRC=Path('C:/rog_ai/Doors_v4/Sheets');LABELS=['Shrine','Shop','Lake','Boss'];DIRECTIONS=['N','S','W','E']
MASK=u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial')
stage=u.SystemLibrary.get_command_line().split('-ThemedDoorStage=')[-1].split()[0]
saved=[]
def save(a):
 assert a.get_path_name().startswith(ROOT+'/') or a.get_path_name().startswith(HOST+'.')
 assert E.save_loaded_asset(a,False);saved.append(a.get_path_name())
def create(name,cls,factory):
 return u.load_asset(ROOT+'/'+name) if E.does_asset_exist(ROOT+'/'+name) else T.create_asset(name,ROOT,cls,factory)
def comps(bp):return {str(L.get_variable_name(L.get_data(h))):(h,L.get_object_for_blueprint(L.get_data(h),bp)) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
def component(bp,name,cls):
 cs=comps(bp)
 if name in cs:return cs[name][1]
 root=next(h for h,c in cs.values() if L.is_root_component(L.get_data(h)))
 h,why=S.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,new_class=cls,blueprint_context=bp));assert h,str(why)
 assert S.rename_subobject(h,u.Text(name));assert S.attach_subobject(root,h)
 return L.get_object_for_blueprint(L.get_data(h),bp)
def tidy(bp):
 for graph in B.list_graphs(bp):
  ed=u.BlueprintGraphEditor.get_graph_editor(graph)
  for c in list(ed.list_comment_nodes()):ed.remove_comment_node(c)
  nodes=list(ed.list_all_nodes())
  if len(nodes)<2:continue
  rows=[dict(id=n.get_name(),type=n.get_class().get_name(),title=str(n.get_node_title()),x=0,y=0,pins=[dict(name=str(p.get_pin_name()),direction=str(p.get_pin_direction()),type=p.get_pin_type().export_text(),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()]) for n in nodes]
  plan=plan_graph(dict(name=graph.get_name(),nodes=rows))
  for n in nodes:
   if n.get_name() in plan['positions']:n.set_node_pos(u.IntPoint(*plan['positions'][n.get_name()]))
  for c in plan['comments']:ed.add_comment_node(c['text'],u.Vector2D(c['x'],c['y']),u.Vector2D(c['width'],c['height']))
def finish(bp):compile_bp(bp);tidy(bp);compile_bp(bp);save(bp)
def ext(g,name,target,cls):
 c=cls if isinstance(cls,u.Class) else cls.static_class()
 return V(g.node(g.ed.add_get_member_variable_node(name,c.get_path_name()),self=target),name)
def cast(g,target,cls):
 # The action database omits some loaded BP classes; retarget the native cast through the editor API.
 node=g.ed.create_node_from_name('Utilities|Casting|CastToActor',u.Vector2D(),[])
 assert node and node.get_class().get_name()=='K2Node_DynamicCast','Native actor cast'
 assert g.ed.retarget_node_class(node,u.Actor.static_class(),cls)
 g.node(node,Object=target)
 pin=next(p for p in node.list_all_pins() if str(p.get_pin_name()).startswith('As'))
 return V(node,str(pin.get_pin_name())),V(node,'CastFailed')
def eq(g,a,b):return g.math('EqualEqual_IntInt',A=a,B=b)
def vec(g,x,y,z):return V(g.engine('KismetMathLibrary.MakeVector',X=x,Y=y,Z=z))
def obj_eq(g,a,b):return g.math('EqualEqual_ObjectObject',A=a,B=b)
def texture(name,file):
 if E.does_asset_exist(ROOT+'/'+name):a=u.load_asset(ROOT+'/'+name)
 else:
  task=u.AssetImportTask();task.set_editor_property('filename',str(file));task.set_editor_property('destination_path',ROOT);task.set_editor_property('destination_name',name);task.set_editor_property('automated',True);task.set_editor_property('save',False)
  T.import_asset_tasks([task]);a=u.load_asset(ROOT+'/'+name)
 assert a,str(file)
 ref=u.load_asset(LEGACY)
 for k in ['filter','compression_settings','mip_gen_settings','srgb','lod_group','never_stream','virtual_texture_streaming']:a.set_editor_property(k,ref.get_editor_property(k))
 save(a);return a
def main():
 host_class=u.load_class(None,HOST+'.BP_RoomBase_XY_C')
 if stage=='assets':
  for label in LABELS:
   tex=texture('T_Door_'+label+'_Dungeon',SRC/('Door_'+label+'_DungeonWall_8frames_all_directions_32px.png'))
   path=ROOT+'/TS_Door_'+label+'_Dungeon'
   ts=u.load_asset(path) if E.does_asset_exist(path) else E.duplicate_asset(LEGACY+'_TileSet',path)
   ts.set_editor_property('tile_sheet',tex);save(ts)
  for label in LABELS[:3]:
   sheets={axis:texture('T_Door_'+label+'Room_'+axis,SRC/('Door_'+label+'_'+label+'Wall_'+axis+'_8frames_'+('96x32' if axis=='NS' else '32x96')+'.png')) for axis in ['NS','EW']}
   for direction in DIRECTIONS:
    axis='NS' if direction in ['N','S'] else 'EW';w,h=(96,32) if axis=='NS' else (32,96);row=0 if direction in ['N','E'] else 1
    keys=[]
    for frame in range(8):
     sp=create('S_Door_'+label+'Room_'+direction+'_'+str(frame),u.PaperSprite,u.PaperSpriteFactory())
     for k,v in [('source_texture',sheets[axis]),('source_uv',u.Vector2D(frame*w,row*h)),('source_dimension',u.Vector2D(w,h)),('pixels_per_unreal_unit',.32),('sprite_collision_domain',u.SpriteCollisionMode.NONE),('default_material',MASK),('pivot_mode',u.SpritePivotMode.CUSTOM),('custom_pivot_point',u.Vector2D(frame*w,row*h))]:sp.set_editor_property(k,v)
     geometry=sp.get_editor_property('render_geometry');geometry.set_editor_property('geometry_type',u.SpritePolygonMode.SOURCE_BOUNDING_BOX);sp.set_editor_property('render_geometry',geometry);save(sp)
     key=u.PaperFlipbookKeyFrame();key.set_editor_property('sprite',sp);key.set_editor_property('frame_run',1);keys.append(key)
    fb=create('FB_Door_'+label+'Room_'+direction,u.PaperFlipbook,u.PaperFlipbookFactory())
    for k,v in [('key_frames',keys),('frames_per_second',12.5),('default_material',MASK)]:fb.set_editor_property(k,v)
    save(fb)
 elif stage=='declare':
  factory=u.BlueprintFactory();factory.set_editor_property('parent_class',u.Actor)
  bp=create('BP_ThemedDoorPresenter',u.Blueprint,factory);compile_bp(bp)
  fields={'Host':B.get_object_reference_type(host_class),'DoorTiles':B.get_array_type(B.get_object_reference_type(u.PaperTileMapComponent)),'RoomArt':B.get_array_type(B.get_object_reference_type(u.PaperFlipbookComponent)),'DungeonSets':B.get_array_type(B.get_object_reference_type(u.PaperTileSet)),'RoomFlipbooks':B.get_array_type(B.get_object_reference_type(u.PaperFlipbook)),'LastStates':'array:int','Depth':'real'}
  known=B.list_member_variable_names(bp,False)
  for name,typ in fields.items():
   if name not in known:variable(bp,name,typ,'1.5' if name=='Depth' else '')
   B.set_blueprint_variable_category(bp,name,'문 표시|기존 개폐 상태 읽기')
  for name,inputs,outputs in [('DoorCell',{'Direction':'int'},{'X':'int','Y':'int'}),('ResolveTheme',{'Direction':'int'},{'Theme':'int','RoomSkin':'bool'}),('PresentDoor',{'Direction':'int'},{}),('Refresh',{}, {})]:
   if not B.find_graph(bp,name):declare(bp,name,inputs,outputs)
  for d in DIRECTIONS:
   for prefix,cls in [('Dungeon',u.PaperTileMapComponent),('Room',u.PaperFlipbookComponent)]:
    c=component(bp,prefix+d,cls);c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION);c.set_editor_property('can_ever_affect_navigation',False);c.set_editor_property('cast_shadow',False);c.set_visibility(False)
    c.set_material(0,MASK)
    body=c.get_editor_property('body_instance');body.import_text('(CollisionEnabled=NoCollision,CollisionProfileName="NoCollision")');c.set_editor_property('body_instance',body)
    if isinstance(c,u.PaperFlipbookComponent):c.set_sprite_color(u.LinearColor(1,1,1,1));c.set_looping(False);c.stop()
  compile_bp(bp);cdo=u.get_default_object(bp.generated_class())
  cdo.set_editor_property('Depth',1.5)
  cdo.set_editor_property('DungeonSets',[u.load_asset(ROOT+'/TS_Door_'+s+'_Dungeon') for s in LABELS])
  # Game enum Up/Down/Left/Right maps to screen W/E/S/N in the existing XY rooms.
  cdo.set_editor_property('RoomFlipbooks',[u.load_asset(ROOT+'/FB_Door_'+s+'Room_'+d) for s in LABELS[:3] for d in ['W','E','S','N']])
  cdo.set_editor_property('LastStates',[-999]*4)
  finish(bp)
 elif stage=='cell':
  bp=u.load_asset(PATH);g=Graph(bp,'DoorCell');host=g.get('Host')
  source=ext(g,'TileMap',host,host_class)
  transform=V(g.engine('SceneComponent.K2_GetComponentToWorld',self=source))
  for d,suffix in enumerate(['Up','Down','Left','Right']):
   other=g.branch(eq(g,g.input('Direction'),d))
   ordinary=V(g.engine('SceneComponent.K2_GetComponentLocation',self=ext(g,'DoorBlocker_'+suffix,host,host_class)))
   exit_pos=V(g.engine('SceneComponent.K2_GetComponentLocation',self=ext(g,'StageExitBlocker',host,host_class)))
   is_exit=eq(g,g.math('Conv_ByteToInt',InByte=ext(g,'StageExitDirection',host,host_class)),d)
   world=g.math('SelectVector',A=exit_pos,B=ordinary,bPickA=is_exit)
   local=g.math('InverseTransformLocation',T=transform,Location=world)
   xyz=g.engine('KismetMathLibrary.BreakVector',InVec=local)
   # Use the real blocker center, including L-room wall segments, without moving it.
   g.result(X=g.math('Round',A=g.div(V(xyz,'X'),100.)),Y=g.math('Round',A=g.div(V(xyz,'Z'),-100.)));g.at(other)
  g.result(X=0,Y=0);finish(bp)
 elif stage=='theme':
  bp=u.load_asset(PATH);g=Graph(bp,'ResolveTheme');host=g.get('Host');kind=g.math('Conv_ByteToInt',InByte=ext(g,'CurrentRoomType',host,host_class))
  for room,theme in [(8,1),(3,2),(7,3),(4,4)]:
   other=g.branch(eq(g,kind,room));g.result(Theme=theme,RoomSkin=room!=4);g.at(other)
  manager=ext(g,'StageExitManager',host,host_class);missing=g.branch(g.valid(manager))
  runtime=V(g.engine('Actor.GetComponentByClass',self=manager,ComponentClass=u.ARMapRuntimeComponent.static_class()))
  absent=g.branch(g.valid(runtime));coord=ext(g,'RoomCoord',host,host_class)
  for direction,delta in enumerate(['(X=0,Y=1)','(X=0,Y=-1)','(X=-1,Y=0)','(X=1,Y=0)']):
   other=g.branch(eq(g,g.input('Direction'),direction))
   target=g.math('Add_IntPointIntPoint',A=coord,B=delta)
   definition=V(g.api('ARMapRuntimeComponent.GetRoomDefinitionAt',self=runtime,Coordinate=target))
   invalid=g.branch(g.valid(definition));dest=g.math('Conv_ByteToInt',InByte=ext(g,'RoomKind',definition,u.ARMapRoomDefinition))
   for room,theme in [(8,1),(3,2),(7,3),(4,4)]:
    next_kind=g.branch(eq(g,dest,room));g.result(Theme=theme,RoomSkin=False);g.at(next_kind)
   g.result(Theme=0,RoomSkin=False);g.at(invalid);g.result(Theme=0,RoomSkin=False);g.at(other)
  g.result(Theme=0,RoomSkin=False);g.at(absent);g.result(Theme=0,RoomSkin=False);g.at(missing);g.result(Theme=0,RoomSkin=False);finish(bp)
 elif stage=='present':
  bp=u.load_asset(PATH);g=Graph(bp,'PresentDoor');host=g.get('Host');direction=g.input('Direction')
  tile=g.arrayget(g.get('DoorTiles'),direction);art=g.arrayget(g.get('RoomArt'),direction)
  for di,suffix in enumerate(['Up','Down','Left','Right']):
   other=g.branch(eq(g,direction,di));connected=ext(g,'Connected'+suffix,host,host_class)
   stageexit=eq(g,g.math('Conv_ByteToInt',InByte=ext(g,'StageExitDirection',host,host_class)),di)
   exists=g.either(connected,stageexit)
   resolved=g.own('ResolveTheme',Direction=direction);theme,roomskin=V(resolved,'Theme'),V(resolved,'RoomSkin')
   frame=g.math('SelectInt',A=ext(g,'StageExitAnimationFrame',host,host_class),B=ext(g,'DoorAnimationFrame',host,host_class),bPickA=stageexit)
   frame=g.math('Clamp',Value=frame,Min=0,Max=7)
   state=g.math('Add_IntInt',A=frame,B=g.math('Multiply_IntInt',A=theme,B=16))
   state=g.math('Add_IntInt',A=state,B=g.math('SelectInt',A=1000,B=0,bPickA=roomskin))
   state=g.math('SelectInt',A=state,B=-1,bPickA=exists)
   changed=g.branch(eq(g,state,g.arrayget(g.get('LastStates'),direction)));g.result();g.at(changed)
   # Rebuilding a tile and toggling visibility every tick prevents a stable render proxy.
   g.engine('KismetArrayLibrary.Array_Set',TargetArray=g.get('LastStates'),Index=direction,Item=state,bSizeToFit=False)
   for c in [tile,art]:g.engine('SceneComponent.SetVisibility',self=c,bNewVisibility=False,bPropagateToChildren=False)
   hidden=g.branch(exists)
   normal=g.branch(g.gt(theme,0))
   cell=g.own('DoorCell',Direction=direction);source=ext(g,'TileMap',host,host_class)
   center=V(g.engine('PaperTileMapComponent.GetTileCenterPosition',self=source,TileX=V(cell,'X'),TileY=V(cell,'Y'),LayerIndex=0,bWorldSpace=True))
   xyz=g.engine('KismetMathLibrary.BreakVector',InVec=center)
   position=vec(g,V(xyz,'X'),V(xyz,'Y'),g.get('Depth'))
   dungeon=g.branch(roomskin)
   fb=g.arrayget(g.get('RoomFlipbooks'),g.math('Add_IntInt',A=g.math('Multiply_IntInt',A=g.math('Subtract_IntInt',A=theme,B=1),B=4),B=direction))
   g.engine('PaperFlipbookComponent.SetFlipbook',self=art,NewFlipbook=fb);g.engine('PaperFlipbookComponent.Stop',self=art)
   g.engine('PaperFlipbookComponent.SetPlaybackPositionInFrames',self=art,NewFramePosition=frame,bFireEvents=False)
   offset_x,offset_y=(150.,-50.) if di in [0,1] else (50.,-150.)
   top_left=vec(g,g.add(V(xyz,'X'),offset_x),g.add(V(xyz,'Y'),offset_y),g.get('Depth'))
   g.engine('SceneComponent.K2_SetWorldLocation',self=art,NewLocation=top_left,bSweep=False,bTeleport=True)
   rotation=g.math('MakeRotFromXZ',X=vec(g,0.,1.,0.),Z=vec(g,1.,0.,0.))
   g.engine('SceneComponent.K2_SetWorldRotation',self=art,NewRotation=rotation,bSweep=False,bTeleport=True)
   g.engine('SceneComponent.SetVisibility',self=art,bNewVisibility=True,bPropagateToChildren=False);g.result()
   g.at(dungeon)
   ts=g.arrayget(g.get('DungeonSets'),g.math('Subtract_IntInt',A=theme,B=1));index=g.math('Add_IntInt',A=frame,B=[0,16,24,8][di])
   info=V(g.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',TileIndex=index,TileSet=ts))
   g.engine('PaperTileMapComponent.SetTile',self=tile,X=0,Y=0,Layer=0,NewValue=info)
   g.engine('SceneComponent.K2_SetWorldLocation',self=tile,NewLocation=position,bSweep=False,bTeleport=True)
   rotation=V(g.engine('SceneComponent.K2_GetComponentRotation',self=source))
   g.engine('SceneComponent.K2_SetWorldRotation',self=tile,NewRotation=rotation,bSweep=False,bTeleport=True)
   g.engine('SceneComponent.SetVisibility',self=tile,bNewVisibility=True,bPropagateToChildren=False);g.result()
   for stop in [normal,hidden]:g.at(stop);g.result()
   g.at(other)
  g.result();finish(bp)
 elif stage=='events':
  bp=u.load_asset(PATH)
  g=Graph(bp,'ReceiveBeginPlay',event=True);parent=V(g.engine('Actor.GetParentActor'))
  host,fail=cast(g,parent,host_class);g.set('Host',host);g.engine('Actor.AddTickPrerequisiteActor',PrerequisiteActor=host)
  for name in ['DoorTiles','RoomArt']:g.engine('KismetArrayLibrary.Array_Clear',TargetArray=g.get(name))
  for d in DIRECTIONS:
   tile=g.get('Dungeon'+d);art=g.get('Room'+d)
   g.engine('PaperTileMapComponent.CreateNewTileMap',self=tile,MapWidth=1,MapHeight=1,TileWidth=32,TileHeight=32,PixelsPerUnrealUnit=.32,bCreateLayer=True)
   g.engine('KismetArrayLibrary.Array_Add',TargetArray=g.get('DoorTiles'),NewItem=tile)
   g.engine('KismetArrayLibrary.Array_Add',TargetArray=g.get('RoomArt'),NewItem=art)
  g.own('Refresh')
  g=Graph(bp,'Refresh');missing=g.branch(g.valid(g.get('Host')))
  for di in range(4):g.own('PresentDoor',Direction=di)
  g.result();g.at(missing);g.result()
  g=Graph(bp,'ReceiveTick',event=True);g.own('Refresh')
  compile_bp(bp);cdo=u.get_default_object(bp.generated_class());tick=cdo.get_editor_property('primary_actor_tick');tick.set_editor_property('tick_group',u.TickingGroup.TG_POST_UPDATE_WORK);cdo.set_editor_property('primary_actor_tick',tick);finish(bp)
 elif stage=='attach':
  bp=u.load_asset(HOST);child=component(bp,'ThemedDoors',u.ChildActorComponent)
  child.set_editor_property('child_actor_class',None)
  child.set_editor_property('child_actor_class',u.load_class(None,PATH+'.BP_ThemedDoorPresenter_C'));compile_bp(bp);save(bp)
 elif stage=='finalize':
  for path in [PATH,HOST]:bp=u.load_asset(path);compile_bp(bp);save(bp)
 else:raise ValueError(stage)
 (O/('apply-'+stage+'.json')).write_text(json.dumps({'success':True,'saved':saved},ensure_ascii=False,indent=2),encoding='utf-8');print('THEMED_DOORS_STAGE_OK',stage,len(saved))
main()
import gc;gc.collect()
