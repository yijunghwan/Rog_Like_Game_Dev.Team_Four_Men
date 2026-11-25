"""Real saved seed-1 floor: destination themes, native clocks, blockers, facility art and reentry."""
from pathlib import Path
import os,sys,json
import unreal as u
P=Path(u.Paths.project_dir());O=P/'Saved/DoorsV4_20261117'
os.environ.update(AR_UI_RUN_NAME='ThemedDoors',AR_UI_TEST_MAP='/Game/Game/Maps/Main/LevelTestXY',AR_UI_TEST_WIDTH='1280',AR_UI_TEST_HEIGHT='720')
sys.path[:0]=[str(P/'Scripts/Acquisition'),str(P/'Scripts/MapDelivery')]
import test_facility_dungeon_pie as d
h,f=d.h,d.f;h.O=O;details={'cases':[],'captures':[]}
ROOT='/Game/PixelArt/Tiles/Doors/Themed';NAMES=['N','S','W','E'];SUFFIX=['Up','Down','Left','Right'];DELTAS=[(0,1),(0,-1),(-1,0),(1,0)]
INSIDE=[u.Vector(0,1,0),u.Vector(0,-1,0),u.Vector(1,0,0),u.Vector(-1,0,0)]
THEMES={8:1,3:2,7:3,4:4};LABEL={1:'Shrine',2:'Shop',3:'Lake',4:'Boss'}
def result(v):(O/'pie-result.json').write_text(json.dumps({**v,**details},ensure_ascii=False,indent=2),encoding='utf-8')
h.write_result=result
def value(enum):return int(enum.value)
def current():return h.state['runtime'].get_current_host().get_owner()
def presenter(host):return next(c for c in host.get_components_by_class(u.ChildActorComponent) if c.get_name().startswith('ThemedDoors')).get_editor_property('child_actor')
def cell(host,di):return presenter(host).call_method('DoorCell',args=(di,))
def center(host,di):
 x,y=cell(host,di);return host.get_component_by_class(u.PaperTileMapComponent).get_tile_center_position(x,y,0,True)
def sheet(c):return u.ARMapRuntimeTestLibrary.read_template_tile(c.get_editor_property('tile_map'),0,0,0)
def physical_side(host,di):
 pc=u.GameplayStatics.get_player_controller(h.state['world'],0);tm=host.get_component_by_class(u.PaperTileMapComponent);w,hei,_=tm.get_map_size()
 mid=tm.get_tile_center_position(w//2,hei//2,0,True)
 def screen(v):
  projected=u.GameplayStatics.project_world_to_screen(pc,v,False)
  return projected if isinstance(projected,u.Vector2D) else next(p for p in projected if isinstance(p,u.Vector2D))
 dxy=screen(center(host,di))-screen(mid)
 return ('E' if dxy.x>0 else 'W') if abs(dxy.x)>abs(dxy.y) else ('S' if dxy.y>0 else 'N')
def selected(host,di,theme,skin,frame,label):
 a=presenter(host);tile=a.get_editor_property('DoorTiles')[di];art=a.get_editor_property('RoomArt')[di]
 h.ck(a.get_editor_property('Host')==host,'Presenter belongs to live room '+label)
 h.ck(tile.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION and art.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION,'New door visuals cannot block '+label)
 if not theme:h.ck(not tile.is_visible() and not art.is_visible(),'Ordinary door unchanged '+label);return
 p=center(host,di);actual=art.get_world_location() if skin else tile.get_world_location()
 h.ck(abs(actual.z-p.z-1.5)<.01,'Themed door slightly above the room wall plane '+label)
 if skin:
  physical=physical_side(host,di);fb=art.get_flipbook()
  h.ck(art.is_visible() and not tile.is_visible(),'Facility three-cell display '+label)
  h.ck(fb.get_name()=='FB_Door_'+LABEL[theme]+'Room_'+physical,'Correct facility wall direction '+label)
  h.ck(art.get_playback_position_in_frames()==frame,'Facility follows native frame '+label)
  dx,dy=(150.,-50.) if di<2 else (50.,-150.)
  h.ck(abs(actual.x-p.x-dx)<.2 and abs(actual.y-p.y-dy)<.2,'Three-cell top-left alignment '+label)
 else:
  info=sheet(tile);h.ck(tile.is_visible() and not art.is_visible(),'Dungeon-wall display '+label)
  h.ck(info.get_editor_property('tile_set').get_name()=='TS_Door_'+LABEL[theme]+'_Dungeon','Destination chooses theme '+label)
  h.ck(info.get_editor_property('packed_tile_index')==[0,16,24,8][di]+frame,'Native atlas direction and frame '+label)
  h.ck(abs(actual.x-p.x)<.2 and abs(actual.y-p.y)<.2,'Door remains in original cell '+label)
def check_room(host,label):
 r=h.state['runtime'];coord=r.get_context().room_key.coord;kind=value(r.get_room_definition_at(coord).room_kind)
 for di in range(4):
  exists=host.get_editor_property('Connected'+SUFFIX[di]) or value(host.get_editor_property('StageExitDirection'))==di
  a=presenter(host)
  if not exists:
   h.ck(not a.get_editor_property('DoorTiles')[di].is_visible() and not a.get_editor_property('RoomArt')[di].is_visible(),'Unconnected wall has no themed entrance '+label+str(di));continue
  dest=r.get_room_definition_at(u.IntPoint(coord.x+DELTAS[di][0],coord.y+DELTAS[di][1]))
  theme=THEMES.get(kind,THEMES.get(value(dest.room_kind),0) if dest else 0)
  selected(host,di,theme,kind in [8,3,7],host.get_editor_property('StageExitAnimationFrame') if value(host.get_editor_property('StageExitDirection'))==di else host.get_editor_property('DoorAnimationFrame'),label+str(di))
def shot(name):
 yield .5;h.Q.capture_screen(str(O/(name+'.png')));details['captures'].append(name);yield .15
def focus(host,di):
 p=h.state['player'];p.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately();at=center(host,di)+INSIDE[di]*350;at.z=p.get_actor_location().z;p.set_actor_location(at,False,True)
 p.get_top_down_camera().set_editor_property('ortho_width',1700.)
def sweep(host,di,blocked,label):
 p=h.state['player'];host.call_method('SetDoorTravelEnabled',args=(False,));at=center(host,di);at.z=p.get_actor_location().z
 a=at+INSIDE[di]*240;b=at-INSIDE[di]*20
 p.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately();p.set_actor_location(a,False,True);p.set_actor_location(b,True,False)
 remain=(p.get_actor_location()-b).length();h.ck(remain>30 if blocked else remain<1,'Native closed/open passage '+label)
 details.setdefault('passages',[]).append({'label':label,'blocked':blocked,'remaining_cm':remain})
def animate(host,locked,label):
 host.call_method('SetCombatLocked',args=(locked,));frames=[]
 for _ in range(9):yield .08;frames.append(host.get_editor_property('DoorAnimationFrame'))
 h.ck(frames[-1]==(0 if locked else 7),'Native animation endpoint '+label)
 h.ck(all(a>=b if locked else a<=b for a,b in zip(frames,frames[1:])),'Native forward/reverse progression '+label)
 details.setdefault('animations',[]).append({'label':label,'frames':frames})
def suite():
 yield from f.settled();r,p,w=h.state['runtime'],h.state['player'],h.state['world'];pc=u.GameplayStatics.get_player_controller(w,0);pc.set_ignore_move_input(True)
 # The runtime can finish spawning during this Slate callback, before the first actor tick.
 yield .3
 for hud in u.WidgetLibrary.get_all_widgets_of_class(w,u.ARRunHUDWidget,False):hud.set_visibility(u.SlateVisibility.COLLAPSED)
 layout=r.get_layout();rooms={d.coord(v.coord):r.get_room_definition_at(v.coord) for v in layout.rooms};edges={c:[] for c in rooms}
 for e in layout.edges:edges[d.coord(e.a)].append(d.coord(e.b));edges[d.coord(e.b)].append(d.coord(e.a))
 h.ck(len(rooms)==15,'Saved floor still has fifteen rooms');cls=u.load_class(None,ROOT+'/BP_ThemedDoorPresenter.BP_ThemedDoorPresenter_C')
 a=presenter(current())
 details['startup']={'ticking':a.is_actor_tick_enabled(),'states':list(a.get_editor_property('LastStates')),'tiles':[{'name':c.get_name(),'visible':c.is_visible(),'tile':str(sheet(c))} for c in a.get_editor_property('DoorTiles')],'art':[{'name':c.get_name(),'visible':c.is_visible()} for c in a.get_editor_property('RoomArt')]}
 details['startup']['actual_connected']=[current().get_editor_property('Connected'+s) for s in SUFFIX]
 details['startup']['tick_fields']=[s for s in u.ARMapAuthoringLibrary.describe_properties(a) if s.startswith('PrimaryActorTick|')]
 check_room(current(),'Start')
 for kind,label in [(3,'Shop'),(7,'Lake'),(8,'Shrine'),(4,'Boss')]:
  target=next(c for c,a in rooms.items() if value(a.room_kind)==kind)
  neighbor=next(c for c in edges[target] if value(rooms[c].room_kind) not in [3,7,8,4])
  yield from d.visit(u.IntPoint(*neighbor));yield from d.clear();yield .3
  host=current();delta=(target[0]-neighbor[0],target[1]-neighbor[1]);di=DELTAS.index(delta);focus(host,di);yield .3
  h.ck(len(u.GameplayStatics.get_all_actors_of_class(w,cls))==1,'One inherited presenter '+label)
  check_room(host,'Outside_'+label)
  yield from animate(host,True,'Outside_'+label+'_Close');selected(host,di,THEMES[kind],False,0,'Outside_'+label+'_Closed');sweep(host,di,True,label+'_Outside_Closed');focus(host,di);yield .1;yield from shot(label+'_Outside_Closed')
  yield from animate(host,False,'Outside_'+label+'_Open');selected(host,di,THEMES[kind],False,7,'Outside_'+label+'_Open');sweep(host,di,False,label+'_Outside_Open');focus(host,di);yield .1;yield from shot(label+'_Outside_Open')
  yield from d.visit(u.IntPoint(*target));yield from d.clear();yield .3
  host=current();back=DELTAS.index((-delta[0],-delta[1]));focus(host,back);yield .2;check_room(host,'Inside_'+label)
  yield from animate(host,True,'Inside_'+label+'_Close');selected(host,back,THEMES[kind],kind!=4,0,'Inside_'+label+'_Closed');sweep(host,back,True,label+'_Inside_Closed');focus(host,back);yield .1;yield from shot(label+'_Inside_Closed')
  yield from animate(host,False,'Inside_'+label+'_Open');selected(host,back,THEMES[kind],kind!=4,7,'Inside_'+label+'_Open');sweep(host,back,False,label+'_Inside_Open');focus(host,back);yield .1;yield from shot(label+'_Inside_Open')
  # Exercise all wall directions on the real facility room without changing saved topology.
  original=[host.get_editor_property('Connected'+s) for s in SUFFIX]
  if kind!=4:
   enum=type(host.get_editor_property('StageExitDirection'))
   for side in range(4):host.call_method('SetDoorEnabled',args=(enum.cast(side),True))
   for tl in host.get_components_by_class(u.TimelineComponent):tl.stop()
   for frame in range(8):
    host.call_method('ApplyDoorAnimationFrame',args=(frame,));yield .04
    for side in range(4):selected(host,side,THEMES[kind],True,frame,label+'_All_'+str((side,frame)))
   for side in [0,1]:
    focus(host,side);physical=physical_side(host,side)
    details.setdefault('side_walls',[]).append({'facility':label,'game_direction':side,'screen_wall':physical})
    for frame,phase in [(0,'Closed'),(3,'Half'),(7,'Open')]:
     host.call_method('ApplyDoorAnimationFrame',args=(frame,));yield .1;selected(host,side,THEMES[kind],True,frame,label+'_'+physical+'_'+phase)
     yield from shot(label+'_Side_'+physical+'_'+phase)
   p.set_actor_location(u.Vector(0,0,p.get_actor_location().z),False,True);p.get_top_down_camera().set_editor_property('ortho_width',2500.);yield .3;yield from shot(label+'_AllDirections_Open')
   for side in range(4):host.call_method('SetDoorEnabled',args=(enum.cast(side),False))
   yield .15
   for side in range(4):
    a=presenter(host);h.ck(not a.get_editor_property('DoorTiles')[side].is_visible() and not a.get_editor_property('RoomArt')[side].is_visible(),'Wall closure removes art '+label+str(side))
   for side,enabled in enumerate(original):host.call_method('SetDoorEnabled',args=(enum.cast(side),enabled))
  details['cases'].append({'kind':label,'room':target,'neighbor':neighbor,'outside_direction':di,'inside_direction':back,'host':host.get_class().get_name()})
 start=next(c for c,a in rooms.items() if a.room_kind==u.ARMapRoomKind.START)
 yield from d.visit(u.IntPoint(*start));yield .2;check_room(current(),'StartReentry')
 h.ck(len(u.GameplayStatics.get_all_actors_of_class(w,cls))==1,'Room changes leave no duplicate presenters')
h.suite=suite
