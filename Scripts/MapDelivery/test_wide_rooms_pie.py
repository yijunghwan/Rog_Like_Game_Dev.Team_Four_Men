"""Visit saved main-map rooms, verify dimensions/doors and capture real rendering."""
from pathlib import Path
import json,sys,os,time
import unreal as u
P=Path(u.Paths.project_dir());O=P/os.environ.get('AR_WIDE_REPORT_DIR','Saved/WideRooms_20261112');O.mkdir(parents=True,exist_ok=True)
sys.path[:0]=[str(P/'Scripts/Acquisition'),str(Path(__file__).parent)]
import test_facility_dungeon_pie as dungeon
from wide_room_layouts import world_size
from room_variant_layouts import layouts
h,f=dungeon.h,dungeon.f
rooms_seen=[]
def result(value):
    (O/'main-visits.json').write_text(json.dumps({**value,'rooms':rooms_seen},ensure_ascii=False,indent=2),encoding='utf-8')
h.write_result=result


def suite():
    yield from f.settled()
    r,p,w=h.state['runtime'],h.state['player'],h.state['world']
    controller=u.GameplayStatics.get_player_controller(w,0);controller.set_ignore_move_input(True)
    floor=r.get_layout();h.ck(floor.success and len(floor.rooms)==15,'기본 층 15방 유지')
    camera=p.get_top_down_camera();old_width=camera.get_editor_property('ortho_width')
    yield 1.5
    h.Q.capture_screen(str(O/'After_DefaultCamera.png'));yield .2
    kinds={'Normal':0,'Start':1,'Treasure':2,'Shop':3,'Boss':4,'Trap':5,'Object':6,'Evolution':7,'Shrine':8,'Checkpoint':1}
    definitions=[(item.coord,r.get_room_definition_at(item.coord)) for item in floor.rooms]
    captured=set()
    for target,definition in definitions:
        yield from dungeon.visit(target)
        yield from dungeon.clear()
        host=r.get_current_host().get_owner();component=host.get_component_by_class(u.PaperTileMapComponent)
        tilemap=component.get_editor_property('tile_map')
        kind=str(definition.room_kind).split('.')[1].split(':')[0].title()
        name=str(definition.variant_id)
        width,height=layouts()[name]['size'] if name in layouts() else world_size(kinds[kind])
        h.ck((tilemap.map_width,tilemap.map_height)==(width,height),'저장된 방 치수 '+name)
        current=next(item for item in floor.rooms if dungeon.coord(item.coord)==dungeon.coord(target))
        if name not in layouts() and kind not in ['Shop','Evolution','Shrine']:
            for x,y,want in [(0,0,20),(width-1,0,21),(0,height-1,22),(width-1,height-1,23)]:
                cell=u.ARMapRuntimeTestLibrary.read_template_tile(tilemap,x,y,0)
                h.ck(cell.get_editor_property('packed_tile_index')==want,'실제 직사각형 바깥 모서리 '+name+str((x,y)))
            ports={0:(width//2,0),1:(width//2,height-1),2:(0,height//2),3:(width-1,height//2)}
            active={ports[d] for d in range(4) if current.entrance_mask&(1<<d)}
            for y in range(height):
                for x in range(width):
                    if (x,y) in active or (x in [0,width-1] and y in [0,height-1]):continue
                    expected=({4,8,9,10} if y==0 else {6,14,15,16} if y==height-1 else
                              {7,17,18,19} if x==0 else {5,11,12,13} if x==width-1 else {0,1,2,3})
                    cell=u.ARMapRuntimeTestLibrary.read_template_tile(tilemap,x,y,0)
                    h.ck(cell.get_editor_property('packed_tile_index') in expected,'실제 벽·바닥 방향 '+name+str((x,y)))
        h.ck(height>width,'화면 가로가 더 긴 좌표축 '+name)
        if name not in layouts() and kind not in ['Shop','Evolution','Shrine']:
            a=component.get_tile_center_position(width//2,2,0,True)
            b=component.get_tile_center_position(width//2,height-3,0,True)
            deadline=time.monotonic()+3
            while True:
                path=u.NavigationSystemV1.find_path_to_location_synchronously(w,a,b,p)
                if path and path.is_valid() and not path.is_partial():break
                h.ck(time.monotonic()<deadline,'확대된 방 양끝까지 내비메시 연결 '+name)
                yield .1
            h.ck(len(path.path_points)>=2,'확대된 방 양끝 실제 길찾기 '+name)
        origin=component.get_tile_center_position(0,0,0,True)
        dx=component.get_tile_center_position(1,0,0,True)-origin
        dy=component.get_tile_center_position(0,1,0,True)-origin
        h.ck(abs(dx.length()-100)<.01 and abs(dy.length()-100)<.01,'실제 타일 한 칸 1m '+name)
        h.ck(tilemap.tile_width==32 and abs(tilemap.get_editor_property('pixels_per_unreal_unit')-.32)<1e-5,'32px/m 원본 밀도 '+name)
        # Orthogonal entrances are used by the minimap even for closed directions.
        anchors=[host.get_editor_property('Spawn_'+s).get_world_location() for s in ['Up','Down','Left','Right']]
        h.ck(abs(anchors[0].x-anchors[1].x)<.01 and abs(anchors[2].y-anchors[3].y)<.01,'미니맵 축 정렬 '+name)
        view=p.get_component_by_class(u.ARRunUIComponent).get_mini_map()
        h.ck(any(n.current and dungeon.coord(n.coordinate)==dungeon.coord(target) for n in view.nodes),'미니맵 현재 방 일치 '+name)
        npc=u.GameplayStatics.get_all_actors_of_class(w,u.MapFacilityNPC)
        if kind in ['Shop','Evolution','Shrine']:
            h.ck(len(npc)==1 and npc[0].get_parent_actor() is None,'독립 시설 NPC 한 명 '+name)
            h.ck(npc[0].get_actor_location().length()<1,'시설 중앙 배치 유지 '+name)
            for sprite in npc[0].get_components_by_class(u.PaperFlipbookComponent):
                flip=sprite.get_editor_property('source_flipbook')
                if flip and flip.get_num_frames()>1:h.ck(abs(sprite.get_editor_property('relative_scale3d').x-1)<1e-5,'NPC 애니메이션 배율 유지 '+name)
            original=p.get_actor_location();movement=p.get_component_by_class(u.CharacterMovementComponent)
            movement.stop_movement_immediately()
            if kind=='Shop':start,end=u.Vector(-350,0,original.z),u.Vector(0,0,original.z)
            elif kind=='Evolution':start,end=u.Vector(0,600,original.z),u.Vector(250,600,original.z)
            else:start,end=u.Vector(-400,0,original.z),u.Vector(-120,0,original.z)
            p.set_actor_location(start,False,True);p.set_actor_location(end,True,False)
            h.ck((p.get_actor_location()-end).length()>30,'시설/수면 실제 캡슐 통과 차단 '+name)
            p.set_actor_location(original,False,True)
        label=kind if not name.startswith('Cliff_') else 'Pillar'
        if label not in captured:
            saved=p.get_actor_location();p.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately()
            p.set_actor_location(u.Vector(0,0,saved.z),False,True)
            camera.set_editor_property('ortho_width',max(height*100+300,(width*100+300)*16/9))
            yield .65
            h.Q.capture_screen(str(O/(label+'.png')));yield .15
            if label=='Start' and os.environ.get('AR_WALL_VISUAL_AUDIT')=='1':
                camera.set_editor_property('ortho_width',650)
                for x,y in [(1,1),(width-2,1),(1,height-2),(width-2,height-2)]:
                    at=component.get_tile_center_position(x,y,0,True)
                    p.set_actor_location(u.Vector(at.x,at.y,saved.z),False,True);yield .3
                    h.Q.capture_screen(str(O/f'Start_Corner_{x}_{y}.png'));yield .1
            p.set_actor_location(saved,False,True);camera.set_editor_property('ortho_width',old_width)
            captured.add(label)
        rooms_seen.append(dict(variant=name,kind=kind,world_tiles=[width,height],screen_metres=[height,width]))
        # Use actual door overlap and return, not only direct load requests.
        entry=next(item for item in floor.rooms if dungeon.coord(item.coord)==dungeon.coord(target))
        if entry.entrance_mask:
            direction=next(d for d in range(4) if entry.entrance_mask&(1<<d))
            door=host.get_editor_property('Door_'+['Up','Down','Left','Right'][direction]).get_editor_property('child_actor')
            at=door.get_actor_location();old=r.get_context().room_instance_id
            p.set_actor_location(u.Vector(at.x,at.y,p.get_actor_location().z),False,True)
            yield .65;yield from f.settled()
            h.ck(r.get_context().room_instance_id!=old,'가로형 방 실제 문으로 이동 '+name)
    camera.set_editor_property('ortho_width',old_width)
h.suite=suite
