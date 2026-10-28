"""Load the saved LevelTestXY, run real PIE checks, never save test state."""
import json
from collections import Counter
import time
import traceback
from pathlib import Path
import unreal

OUT=Path(unreal.Paths.project_dir())/'Saved/MapRooms_20261024'
OUT.mkdir(parents=True,exist_ok=True)
state={'started':time.monotonic(),'checks':[],'rooms':[],'phase':'waiting','deadline':0}
level=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

def check(ok,message):
    assert ok,message
    state['checks'].append(message)
def prop(obj,key):return obj.get_editor_property(key)
def close(a,b):return abs(a-b)<.05
def xy(p):return (p.x,p.y)
def room():return prop(state['manager'],'CurrentRoom')
def load(coord):state['manager'].call_method('LoadRoom',(coord,state['direction_type'].NONE))
def at_center():
    p=state['player'];p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
    p.set_actor_location(unreal.Vector(0,0,p.get_actor_location().z),False,True)
def finish(ok,error=None):
    state['phase']='finished'
    unreal.unregister_slate_post_tick_callback(callback)
    (OUT/'pie.json').write_text(json.dumps({'success':ok,'error':error,'checks':state['checks'],'rooms':state['rooms'],'layout_trials':state.get('layout_trials',[]),'elapsed_seconds':time.monotonic()-state['started']},ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('MAP_TILE100_PIE '+str({'success':ok,'checks':len(state['checks']),'error':error}))
    level.editor_request_end_play()
    unreal.SystemLibrary.quit_editor()

def suite():
    w=state['world'];m=state['manager'];p=state['player']
    check(isinstance(p,unreal.ARPlayerCharacter),'Existing team player spawned and possessed')
    cap=p.get_component_by_class(unreal.CapsuleComponent)
    check(close(prop(cap,'capsule_radius'),34) and close(prop(cap,'capsule_half_height'),96),'Player capsule remains 34/96cm')
    check(close(p.get_component_by_class(unreal.CameraComponent).get_editor_property('ortho_width'),1500),'Player camera unchanged at 1500cm')
    check(close(p.get_actor_location().z,82),'Player placement and movement plane height unchanged')
    coords=list(prop(m,'RoomCoords'));types=list(prop(m,'RoomTypes'))
    state['direction_type']=type(prop(room(),'StageExitDirection'))
    expected_counts={0:8,1:1,2:2,3:1,4:1,7:1,8:1}
    check(dict(Counter(t.value for t in types))==expected_counts,'Default stage has 15 rooms with one evolution and one shrine')
    enum_type=type(types[0])
    check({n:getattr(enum_type,n).value for n in ('NORMAL','START','TREASURE','SHOP','BOSS','SPIKE_TRAP','OBJECT','EVOLUTION','SHRINE')}=={'NORMAL':0,'START':1,'TREASURE':2,'SHOP':3,'BOSS':4,'SPIKE_TRAP':5,'OBJECT':6,'EVOLUTION':7,'SHRINE':8},'Existing enum values retained; new types appended')
    for kind,tiles in (('START',11),('NORMAL',17),('SHOP',15),('TREASURE',11),('BOSS',25),('EVOLUTION',15),('SHRINE',15),('SPIKE_TRAP',15),('OBJECT',15)):
        candidates=[c for c,t in zip(coords,types) if t.value==getattr(enum_type,kind).value]
        coord=candidates[0] if candidates else next(c for c,t in zip(coords,types) if t.value==0)
        load(coord)
        yield .15
        r=room();tm=r.get_component_by_class(unreal.PaperTileMapComponent);data=prop(tm,'tile_map')
        if not candidates:
            r.call_method('GenerateRoomTiles',(coord,getattr(enum_type,kind)))
            data=prop(tm,'tile_map')
        check(prop(data,'map_width')==tiles and prop(data,'map_height')==tiles,kind+' keeps its tile count')
        a=tm.get_tile_center_position(0,0,0,True);b=tm.get_tile_center_position(1,0,0,True);c=tm.get_tile_center_position(0,1,0,True)
        check(close((b-a).length(),100) and close((c-a).length(),100),kind+' actual tile pitch is 100cm in both axes')
        floor=prop(r,'NavFloor');scale=prop(floor,'relative_scale3d')
        check(close(scale.x,tiles) and close(scale.y,tiles),kind+' navigation floor width matches room')
        top=tm.get_tile_center_position(tiles//2,0,0,True);block=prop(prop(r,'DoorBlocker_Up'),'relative_location')
        check(close(top.x,block.x) and close(top.y,block.y),kind+' wall tile and door blocker aligned')
        state['rooms'].append({'type':kind,'tiles':tiles,'tile_cm':(b-a).length(),'floor_scale':str(scale),'top_wall':str(top),'player':str(p.get_actor_location())})
    for kind in ('EVOLUTION','SHRINE'):
        coord=next(c for c,t in zip(coords,types) if t.value==getattr(enum_type,kind).value)
        load(coord)
        yield .2
        r=room()
        name,dx,dy,opposite=next((name,dx,dy,opposite) for name,dx,dy,opposite in (('Up',0,1,'Down'),('Down',0,-1,'Up'),('Left',-1,0,'Right'),('Right',1,0,'Left')) if prop(r,'Connected'+name))
        loc=prop(prop(r,'Door_'+name),'child_actor').get_actor_location()
        p.set_actor_location(unreal.Vector(loc.x,loc.y,p.get_actor_location().z),False,True)
        yield .4
        check(xy(prop(m,'CurrentRoomCoord'))==(coord.x+dx,coord.y+dy),kind+' real door exits room')
        r=room()
        loc=prop(prop(r,'Door_'+opposite),'child_actor').get_actor_location()
        p.set_actor_location(unreal.Vector(loc.x,loc.y,p.get_actor_location().z),False,True)
        yield .4
        check(xy(prop(m,'CurrentRoomCoord'))==xy(coord),kind+' opposite door reenters room')
        check(unreal.GameplayStatics.get_player_character(w,0)==p,kind+' preserves player during return')
    normal=next(c for c,t in zip(coords,types) if t.value==0)
    load(normal)
    yield .2
    r=room();half=prop(r,'HalfWidth')
    for axis,sign in (('x',1),('x',-1),('y',1),('y',-1)):
        p.set_actor_location(unreal.Vector(0 if axis=='x' else 200,200 if axis=='x' else 0,82),False,True)
        target=unreal.Vector(sign*(half+200) if axis=='x' else 200,sign*(half+200) if axis=='y' else 200,82)
        p.set_actor_location(target,True,False)
        pos=p.get_actor_location();value=pos.x if axis=='x' else pos.y
        check(sign*value<half-50 and sign*value>half-100,'Capsule sweep stops at '+axis+str(sign)+' wall')
        at_center()
    r.call_method('SetCombatLocked',(True,))
    yield .7
    for name in ('Up','Down','Left','Right'):
        blocker=prop(r,'DoorBlocker_'+name)
        check(close(prop(blocker,'box_extent').x,50) and close(prop(blocker,'box_extent').y,50),name+' blocker covers one 100cm tile')
        if prop(r,'Connected'+name):
            check(blocker.get_collision_enabled()!=unreal.CollisionEnabled.NO_COLLISION,name+' connected passage blocked during combat')
    r.call_method('SetCombatLocked',(False,))
    yield .7
    check(room()==r and prop(r,'DoorAnimationFrame')==7,'Door unlock completes without changing rooms')
    # Teleport into real trigger volumes; deferred overlap drives RequestMove.
    for name,dx,dy in (('Up',0,1),('Down',0,-1),('Left',-1,0),('Right',1,0)):
        source=next(c for c in coords if any(c.x+dx==n.x and c.y+dy==n.y for n in coords))
        load(source)
        yield .2
        r=room();door=prop(prop(r,'Door_'+name),'child_actor');box=door.get_component_by_class(unreal.BoxComponent)
        check(close(prop(box,'box_extent').x,25) and close(prop(box,'box_extent').z,25),name+' real trigger resized')
        loc=door.get_actor_location()
        p.set_actor_location(unreal.Vector(loc.x,loc.y,p.get_actor_location().z),False,True)
        yield .35
        coord=prop(m,'CurrentRoomCoord')
        check(coord.x==source.x+dx and coord.y==source.y+dy,name+' real overlap changes logical room')
        check(unreal.GameplayStatics.get_player_character(w,0)==p,name+' keeps the same player')
        stable=xy(coord)
        yield .3
        check(xy(prop(m,'CurrentRoomCoord'))==stable,name+' arrival does not bounce back')
    boss=next(c for c,t in zip(coords,types) if t.value==4)
    load(boss)
    yield 1.2
    r=room();at_center()
    check(prop(r,'StageExitTrigger').get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION,'Boss exit trigger initially disabled')
    m.call_method('NotifyBossDefeated',(boss,))
    check(r.call_method('BeginEncounter'),'Boss encounter registration accepted')
    r.call_method('EndEnemySpawn')
    yield .8
    check(prop(r,'StageExitUnlocked') and prop(r,'StageExitAnimationFrame')==7,'Boss exit opens after boss and encounter clear')
    check(prop(r,'StageExitBlocker').get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION,'Boss exit blocker removed after animation')
    check(prop(r,'StageExitTrigger').get_collision_enabled()==unreal.CollisionEnabled.QUERY_ONLY,'Boss exit trigger enabled after animation')
    extent=prop(prop(r,'StageExitTrigger'),'box_extent')
    check(close(max(extent.x,extent.y),150),'Boss exit trigger spans three 100cm tiles')
    nav=unreal.NavigationSystemV1.project_point_to_navigation(w,unreal.Vector(900,900,-16),None,None,unreal.Vector(60,60,100))
    check(nav is not None and nav.x>800 and nav.y>800,'Navigation reaches boss room outside old 6m bounds')
    path=unreal.NavigationSystemV1.find_path_to_location_synchronously(w,unreal.Vector(0,0,-16),nav)
    check(path is not None and path.is_valid() and not path.is_partial(),'Complete navigation path to boss outer floor')
    check(unreal.GameplayStatics.get_player_character(w,0)==p,'All checks preserve player instance')
    for total,treasure in ((6,2),(15,-1)):
        previous_room=room();previous_coords=[xy(c) for c in prop(m,'RoomCoords')];previous_types=[t.value for t in prop(m,'RoomTypes')]
        check(not m.call_method('StartStage',(total,treasure)),'Invalid stage counts rejected '+str((total,treasure)))
        check(room()==previous_room and [xy(c) for c in prop(m,'RoomCoords')]==previous_coords and [t.value for t in prop(m,'RoomTypes')]==previous_types and prop(m,'RoomCount')==15 and prop(m,'TreasureRoomCount')==2,'Invalid stage request restores prior state '+str((total,treasure)))
    trials=[]
    for i in range(50):
        success=m.call_method('BuildStageLayout',(15,2))
        trial={'trial':i,'success':bool(success)}
        if success:
            layout=[xy(c) for c in prop(m,'RoomCoords')];kinds=[t.value for t in prop(m,'RoomTypes')]
            trial['counts']=dict(Counter(kinds))
            check(len(layout)==15 and len(set(layout))==15 and trial['counts']==expected_counts,'Random stage '+str(i)+' preserves exact room counts')
            neighbours=lambda c:[(c[0]+x,c[1]+y) for x,y in ((1,0),(-1,0),(0,1),(0,-1)) if (c[0]+x,c[1]+y) in layout]
            distances={(0,0):0};queue=[(0,0)]
            for c in queue:
                for n in neighbours(c):
                    if n not in distances:distances[n]=distances[c]+1;queue.append(n)
            check(len(distances)==15,'Random stage '+str(i)+' is fully connected')
            check(all(len(neighbours(c))==1 for c,k in zip(layout,kinds) if k in (2,3,4,7,8)),'Random stage '+str(i)+' reserves every special room')
            boss=next(c for c,k in zip(layout,kinds) if k==4)
            check(distances[boss]>=prop(m,'MinBossDistance'),'Random stage '+str(i)+' retains boss distance')
        trials.append(trial)
        state['layout_trials']=trials
        if i%5==4:yield .01
    check(all(t['success'] for t in trials),'50 default layouts generated successfully')
    check(m.call_method('StartStage',(15,2)),'Fresh stage loads after repeated layout generation')

def tick(delta):
    try:
        if time.monotonic()-state['started']>240:raise RuntimeError('Map PIE timeout')
        w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
        if not w:return
        if state['phase']=='waiting':
            p=unreal.GameplayStatics.get_player_character(w,0)
            cls=unreal.load_class(None,'/Game/Map/BP_RoomManager.BP_RoomManager_C')
            managers=unreal.GameplayStatics.get_all_actors_of_class(w,cls)
            if p is None or not managers or unreal.GameplayStatics.get_time_seconds(w)<1:return
            state.update(world=w,player=p,manager=managers[0],phase='testing',suite=suite())
        if time.monotonic()<state['deadline']:return
        state['deadline']=time.monotonic()+next(state['suite'])
    except StopIteration:finish(True)
    except Exception:finish(False,traceback.format_exc())

try:
    unreal.EditorLoadingAndSavingUtils.load_map('/Game/LevelTestXY')
    ds=unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
    if isinstance(ds,tuple):ds=next(x for x in ds if not isinstance(x,bool))
    unreal.WorldPartitionBlueprintLibrary.load_actors([d.guid for d in ds])
    callback=unreal.register_slate_post_tick_callback(tick)
    unreal.EditorPythonScripting.set_keep_python_script_alive(True)
    level.editor_request_begin_play()
except Exception:
    (OUT/'pie.json').write_text(json.dumps({'success':False,'error':traceback.format_exc()},ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.SystemLibrary.quit_editor()
