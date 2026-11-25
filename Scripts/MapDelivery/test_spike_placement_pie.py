"""Exercise saved six-group spike layouts through the actual LevelTestXY runtime. No saves."""
from pathlib import Path
import json,sys,time
import unreal as u
P=Path(u.Paths.project_dir()).resolve();O=P/'Saved/SpikePlacement_20261114'
sys.path[:0]=[str(P/'Scripts/Acquisition'),str(Path(__file__).parent)]
import test_facility_dungeon_pie as dungeon
from room_variant_layouts import layouts,spike_visual_height,SPIKE_CYCLE_SECONDS
h,f=dungeon.h,dungeon.f
INDEX=0 if '-SpikeVariant0' in u.SystemLibrary.get_command_line() else 1
NAME='Spikes_'+str(INDEX);SEED=[8,5][INDEX]
ROOT='/Game/Game/Maps/Variants';ART=ROOT+'/Art/Spikes3x3'
evidence=dict(variant=NAME,transient_test_seed=SEED,captures=[],positions=[])
def result(value):
    (O/('pie-'+str(INDEX)+'.json')).write_text(json.dumps({**value,**evidence},ensure_ascii=False,indent=2),encoding='utf-8')
h.write_result=result
# BeginPlay is queued until the next editor tick; this change is never saved.
editor=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
manager=u.GameplayStatics.get_all_actors_of_class(editor,u.load_class(None,ROOT.rsplit('/',1)[0]+'/System/BP_RoomManager.BP_RoomManager_C'))[0]
setting=manager.get_component_by_class(u.ARMapRuntimeComponent)
evidence['saved_seed']=setting.get_editor_property('initial_seed')
assert evidence['saved_seed']==1
setting.set_editor_property('initial_seed',SEED)

def phase(trap,value):
    deadline=time.monotonic()+SPIKE_CYCLE_SECONDS+1
    while trap.get_editor_property('SpikePhase')!=value:
        h.ck(time.monotonic()<deadline,'Phase timer deadline')
        yield .025

def shot(suffix):
    name=NAME+'_'+suffix+'.png';h.Q.capture_screen(str(O/name));evidence['captures'].append(name)
    yield .2

def suite():
    yield from f.settled()
    r,p,w=h.state['runtime'],h.state['player'],h.state['world']
    u.GameplayStatics.get_player_controller(w,0).set_ignore_move_input(True)
    floor=r.get_layout();h.ck(floor.success and len(floor.rooms)==15,'Actual main floor15 rooms')
    target=next(item.coord for item in floor.rooms if str(r.get_room_definition_at(item.coord).variant_id)==NAME)
    yield from dungeon.visit(target);yield from dungeon.clear();yield .3
    host=r.get_current_host().get_owner();tm=host.get_editor_property('TileMap');room=layouts()[NAME]
    h.ck((tm.get_editor_property('tile_map').map_width,tm.get_editor_property('tile_map').map_height)==(19,33),'33x19m unchanged')
    cls=u.load_class(None,ROOT+'/BP_FloorSpikes.BP_FloorSpikes_C')
    traps=u.GameplayStatics.get_all_actors_of_class(w,cls)
    h.ck(len(traps)==6,'Six live groups from saved layout')
    flipbook=u.load_asset(ART+'/FB_FloorSpikes_Cycle')
    expected_cells=set()
    for point in room['hazards']:
        at=tm.get_tile_center_position(*point,0,True)
        trap=min(traps,key=lambda a:(a.get_actor_location()-at).length())
        h.ck((trap.get_actor_location()-at).length()<.1,'Group anchor aligned '+str(point))
        h.ck(trap.get_editor_property('MapActive'),'Active on room entry '+str(point))
        visuals=trap.get_components_by_class(u.PaperFlipbookComponent)
        h.ck(len(visuals)==11,'Eleven visual tiles per group')
        h.ck(trap.get_editor_property('DamageArea').get_editor_property('box_extent')==u.Vector(550,50,180),'Original11x1m overlap box')
        h.ck(trap.get_editor_property('WarningPlate').get_editor_property('static_mesh') is None,'No plate or warning mesh')
        for i in range(11):
            visual=trap.get_editor_property('SpikeVisual'+str(i))
            offset=i-5;cell=(point[0]+offset,point[1]) if room['hazard_axis']==0 else (point[0],point[1]+offset)
            center=tm.get_tile_center_position(*cell,0,True)+u.Vector(0,0,spike_visual_height(i))
            h.ck((visual.get_world_location()-center).length()<.1,'Visual floor pivot aligned '+str(cell)+' actual='+str(visual.get_world_location())+' expected='+str(center))
            h.ck(visual.get_flipbook()==flipbook,'Newest runtime art '+str(cell))
            h.ck(visual.get_collision_enabled()==u.CollisionEnabled.NO_COLLISION,'Visual collision unchanged')
            h.ck(cell not in expected_cells and cell in room['floor'],'Nonoverlapping hazard floor cell')
            expected_cells.add(cell)
        evidence['positions'].append(str(trap.get_actor_location()))
    h.ck(len(expected_cells)==66 and room['reward'] not in expected_cells,'66m2 hazards and safe central reward')
    h.ck(not set(room['doors'].values())&expected_cells,'Doors remain safe')
    ui=p.get_component_by_class(u.ARRunUIComponent).get_mini_map()
    h.ck(any(n.current and dungeon.coord(n.coordinate)==dungeon.coord(target) for n in ui.nodes),'Actual minimap current room')
    def point(cell):
        at=tm.get_tile_center_position(*cell,0,True);return u.Vector(at.x,at.y,p.get_actor_location().z)
    screen_path=[(3,9),(3,2),(29,2),(29,9)] if INDEX==0 else [(16,2),(13,2),(13,6),(16,6),(16,11),(19,11),(19,16),(16,16)]
    movement=p.get_component_by_class(u.CharacterMovementComponent)
    for a,b in zip(screen_path,screen_path[1:]):
        start,end=point((18-a[1],a[0])),point((18-b[1],b[0]))
        movement.stop_movement_immediately();p.set_actor_location(start,False,True);p.set_actor_location(end,True,False)
        h.ck((p.get_actor_location()-end).length()<.1,'Actual capsule safe route '+str((a,b)))
    safe=point(room['reward']);p.set_actor_location(safe,False,True)
    f.setstat(u.ARStatType.MAX_HEALTH,100);health=p.get_health_component()
    for index,trap in enumerate(traps):
        health.restore_health(1000,u.ARSourceInfo())
        yield from phase(trap,2)
        at=trap.get_actor_location();p.set_actor_location(u.Vector(at.x,at.y,safe.z),False,True)
        yield from phase(trap,0)
        before=health.get_current_health()
        if index==0:
            u.GameplayStatics.set_game_paused(w,True);frozen=trap.get_editor_property('CycleTime')
            yield .2
            h.ck(abs(trap.get_editor_property('CycleTime')-frozen)<.001,'Game pause freezes spikes')
            u.GameplayStatics.set_game_paused(w,False)
        yield from phase(trap,1);yield .07
        h.ck(abs(before-health.get_current_health()-10)<.01,'Actual10percent damage group '+str(index))
        after=health.get_current_health();yield .1
        h.ck(health.get_current_health()==after,'Once per rise group '+str(index))
        p.set_actor_location(safe,False,True)
    # Pause the real game timer for screenshots; do not override BP-only variables.
    camera=p.get_top_down_camera();original=camera.get_editor_property('ortho_width')
    camera.set_editor_property('ortho_width',3800);p.set_actor_location(safe,False,True);yield .5
    yield from phase(traps[0],2)
    for suffix,value in [('Rest',0),('Raised',1)]:
        yield from phase(traps[0],value);yield .12
        u.GameplayStatics.set_game_paused(w,True)
        for trap in traps:
            t=trap.get_editor_property('CycleTime')
            h.ck(all(abs(v.get_playback_position()-t)<.001 for v in trap.get_components_by_class(u.PaperFlipbookComponent)),'Runtime flipbook time '+suffix)
        yield .2;yield from shot(suffix)
        u.GameplayStatics.set_game_paused(w,False)
    yield from phase(traps[0],2);yield from phase(traps[0],1);yield .12
    u.GameplayStatics.set_game_paused(w,True)
    camera.set_editor_property('ortho_width',1200)
    at=traps[0].get_actor_location();p.set_actor_location(u.Vector(at.x+200,at.y,safe.z),False,True);yield .2
    yield from shot('Detail')
    p.set_actor_location(safe,False,True);camera.set_editor_property('ortho_width',original)
    u.GameplayStatics.set_game_paused(w,False)
    old=list(traps);mask=next(item.entrance_mask for item in floor.rooms if dungeon.coord(item.coord)==dungeon.coord(target))
    direction=next(i for i in range(4) if mask&(1<<i))
    h.ck(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'Leave spike room through runtime')
    yield from f.settled();yield .2
    h.ck(not u.GameplayStatics.get_all_actors_of_class(w,cls),'All spike actors removed on exit')
    yield from dungeon.visit(target);yield .2
    traps=u.GameplayStatics.get_all_actors_of_class(w,cls)
    h.ck(len(traps)==6 and all(a.get_editor_property('MapActive') for a in traps),'Reentry exactly6 active groups')
    h.ck(all(not u.SystemLibrary.is_valid(a) for a in old),'Previous trap objects destroyed')
    h.ck(u.GameplayStatics.get_player_character(w,0)==p and not health.is_dead(),'Player preserved')

h.suite=suite
