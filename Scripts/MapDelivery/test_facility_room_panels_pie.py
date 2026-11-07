"""Saved dungeon visits: native panels, physical sweeps, reachable F and revisits.

All player positions, service preparation and camera changes are PIE-only.
No asset is saved, no transaction is requested.
"""
from pathlib import Path
import sys,json,os,unreal
P=Path(unreal.Paths.project_dir());sys.path.insert(0,str(P/'Scripts/Acquisition'))
os.environ['AR_UI_RUN_NAME']='FacilityPanels';os.environ['AR_UI_TEST_WIDTH']='1500';os.environ['AR_UI_TEST_HEIGHT']='1500'
import test_facility_dungeon_pie as d
f,h=d.f,d.h
O=P/'Saved/FacilityPanels_20261104'
records=[]
def note(label,**values):
    records.append(dict(label=label,**values));(O/'pie_details.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
def point(x,y):
    x,y=480-y,x
    t=h.state['tilemap'];a=t.get_tile_center_position(0,0,0,True);sx=t.get_tile_center_position(1,0,0,True)-a;sy=t.get_tile_center_position(0,1,0,True)-a
    v=a+sx*(x/32-.5)+sy*(y/32-.5);v.z=h.state['player'].get_actor_location().z;return v
def sweep(start,end,blocked,label):
    p=h.state['player'];p.get_component_by_class(unreal.CharacterMovementComponent).stop_movement_immediately()
    a,b=point(*start),point(*end);p.set_actor_location(a,False,True);p.set_actor_location(b,True,False)
    at=p.get_actor_location();distance=(at-b).length();note(label,start=list(start),target=list(end),actual=[at.x,at.y,at.z],remaining_cm=distance)
    h.ck(distance>20 if blocked else distance<1,label)
    return at
def open_reachable(npc,label):
    p,w=h.state['player'],h.state['world'];s=npc.get_editor_property('Services');s.prepare_assets()
    for _ in range(350):
        p.get_interaction_component().refresh_interaction_candidate()
        if s.is_ready() and p.get_interaction_component().get_current_candidate()==npc:break
        yield .05
    note(label+'_F',at=str(p.get_actor_location()),npc_at=str(npc.get_actor_location()),candidate=str(p.get_interaction_component().get_current_candidate()),ready=s.is_ready())
    h.ck(p.get_interaction_component().get_current_candidate()==npc,label+' 시설 충돌 밖에서 F 후보 도달')
    yield .15;h.ck(npc.is_prompt_visible(),label+' 머리 위 F 표시')
    h.Q.focus_viewport();h.K.input_player_key(w,'F',True);yield .08;h.K.input_player_key(w,'F',False);yield .3
    h.ck(p.get_ui_manager_component().is_screen_open() and unreal.GameplayStatics.is_game_paused(w),label+' 실제 F 입력으로 화면/정지')
    yield from f.close()
def visit(target):
    r=h.state['runtime'];start=d.coord(r.get_context().room_key.coord);target=d.coord(target)
    graph={d.coord(v.coord):[] for v in r.get_layout().rooms}
    for e in r.get_layout().edges:graph[d.coord(e.a)].append(d.coord(e.b));graph[d.coord(e.b)].append(d.coord(e.a))
    queue=[start];previous={start:None}
    for c in queue:
        for n in graph[c]:
            if n not in previous:previous[n]=c;queue.append(n)
    path=[];c=target
    while c!=start:path.append(c);c=previous[c]
    note('planned_route',start=start,target=target,path=list(reversed(path)))
    for c in reversed(path):
        yield from d.clear();at=d.coord(r.get_context().room_key.coord)
        direction=[(0,1),(0,-1),(-1,0),(1,0)].index((c[0]-at[0],c[1]-at[1]))
        note('explicit_move',source=at,target=c,direction=direction)
        h.ck(r.request_adjacent_room(r.get_context().room_instance_id,direction).accepted,'실제 연결 방 이동 요청')
        yield from f.settled();yield .3
        h.ck(d.coord(r.get_context().room_key.coord)==c,'요청한 방에서 입장 위치 안정 유지')
def suite():
    r,w,p=h.state['runtime'],h.state['world'],h.state['player']
    # Main level bootstrap can start its configured run after the player appears.
    # Do not begin a traversal while that delayed startup is still pending.
    yield 2.5
    yield from f.settled()
    unreal.GameplayStatics.get_player_controller(w,0).set_ignore_move_input(True)
    rooms=[(v.coord,r.get_room_definition_at(v.coord)) for v in r.get_layout().rooms]
    for name,kind in [('Shop',unreal.ARMapRoomKind.SHOP),('Evolution',unreal.ARMapRoomKind.EVOLUTION),('Shrine',unreal.ARMapRoomKind.SHRINE)]:
        target=next(c for c,da in rooms if da.room_kind==kind);yield from visit(target);yield .6
        host=r.get_current_host().get_owner();t=host.get_component_by_class(unreal.PaperTileMapComponent);h.state['tilemap']=t
        npcs=unreal.GameplayStatics.get_all_actors_of_class(w,unreal.MapFacilityNPC)
        note(name+'_loaded',host=host.get_path_name(),npcs=[a.get_path_name() for a in npcs],context=str(r.get_context()),expected=str(target),map=str(t.get_editor_property('tile_map')))
        h.ck(len(npcs)==1,name+' NPC 한 명만 독립 배치')
        h.ck(host.get_class()==unreal.load_class(None,f'/Game/Game/Maps/Rooms/BP_Room_{name}.BP_Room_{name}_C'),name+' 전용 방 그림 호스트')
        n=npcs[0];h.ck(n.get_parent_actor() is None,name+' 템플릿 NPC 중복 없음')
        note(name+'_footprints',npc_rotation=str(n.get_actor_rotation()),npc_location=str(n.get_actor_location()),camera_rotation=str(p.get_component_by_class(unreal.CameraComponent).get_world_rotation()),boxes=[{'name':b.get_name(),'world':str(b.get_world_location()),'relative':str(b.get_editor_property('relative_location')),'extent':str(b.get_editor_property('box_extent')),'collision':str(b.get_collision_enabled()),'pawn':str(b.get_collision_response_to_channel(unreal.CollisionChannel.cast(2)))} for b in n.get_components_by_class(unreal.BoxComponent)])
        h.ck(all(b.get_attach_parent()==n.root_component for b in n.get_components_by_class(unreal.BoxComponent)),name+' 시설 충돌 루트 직접 부착')
        model=t.get_editor_property('tile_map');h.ck(model.get_editor_property('map_width')==15 and model.get_editor_property('tile_width')==32,name+' 15m/32px 패널 규격')
        a=t.get_tile_center_position(0,0,0,True);b=t.get_tile_center_position(1,0,0,True)
        h.ck(abs((b-a).length()-100)<.001,name+' 실제 타일 간격100cm')
        center=point(240,240);center.z=0;foot=n.get_actor_location();foot.z=0
        note(name+'_anchors',tile_center=str(center),npc=str(foot),tile_rotation=str(t.get_editor_property('relative_rotation')))
        h.ck((center-foot).length()<1,name+' NPC 발과 방 중앙 일치')
        ts=unreal.load_asset('/Game/Game/Maps/FacilityRooms/'+name+'/TS_'+name)
        closed=unreal.load_asset('/Game/Game/Maps/FacilityRooms/'+name+'/TS_'+name+'_Closed')
        manifest=json.loads((P/'ArtSource/Production/20261105/FacilityRooms_ReviewFix_v2/Layout/manifest.json').read_text(encoding='utf-8'))
        spec=next(v for v in manifest['rooms'].values() if v['room']==name)
        shut=set()
        for direction,box in spec['closure_rects'].items():
            if not host.get_editor_property(['ConnectedUp','ConnectedDown','ConnectedLeft','ConnectedRight'][int(direction)]):
                x0,y0,x1,y1=box;shut.update((x,y) for y in range(y0,y1) for x in range(x0,x1))
        h.Q.capture_screen(str(O/(name+'_Entry.png')))
        note(name+'_door_cells',cells=[{'x':x,'y':y,'index':t.get_tile(x,y,0).get_editor_property('packed_tile_index'),'set':str(t.get_tile(x,y,0).get_editor_property('tile_set'))} for x in range(15) for y in range(15) if ((x in (0,14)) and abs(y-7)<=1) or ((y in (0,14)) and abs(x-7)<=1)])
        for y in range(15):
          for x in range(15):
            nx,ny=y,14-x
            if (nx,ny) in shut:
                cell=t.get_tile(x,y,0);valid=cell.get_editor_property('tile_set')==closed and cell.get_editor_property('packed_tile_index')==ny*15+nx
                if not valid:note(name+'_closure_mismatch',grid=[x,y],native=[nx,ny],actual=cell.export_text(),expected_set=str(closed),connections=[host.get_editor_property(k) for k in ['ConnectedUp','ConnectedDown','ConnectedLeft','ConnectedRight']])
                h.ck(valid,name+f' 문기둥·문턱 없는 벽 {x},{y}');continue
            if ((x in (0,14)) and abs(y-7)<=1) or ((y in (0,14)) and abs(x-7)<=1):continue
            cell=t.get_tile(x,y,0)
            h.ck(cell.get_editor_property('tile_set')==ts and cell.get_editor_property('packed_tile_index')==(14-x)*15+y,name+f' panel {x},{y}')
        palette=unreal.load_asset('/Game/Game/Maps/FacilityRooms/'+name+'/TS_'+name+'_Runtime')
        door_skin=unreal.load_asset('/Game/Game/Maps/FacilityRooms/'+name+'/TS_'+name+'_Doors')
        centers={(7,0):(4,7),(14,7):(5,15),(7,14):(6,23),(0,7):(7,31)}
        for y in range(15):
          for x in range(15):
            if not (((x in (0,14)) and abs(y-7)<=1) or ((y in (0,14)) and abs(x-7)<=1)):continue
            c=t.get_tile(x,y,0);index=c.get_editor_property('packed_tile_index');tile_set=c.get_editor_property('tile_set')
            if (y,14-x) in shut:valid=tile_set==closed and index==(14-x)*15+y
            elif (x,y) in centers:
                closed_index,opened=centers[x,y];valid=(tile_set==palette and index==closed_index) or (tile_set==door_skin and index==opened)
            else:valid=tile_set==ts and index==(14-x)*15+y
            h.ck(valid,name+f' 출입구 전용 그림 {x},{y}')
        for grid,start,end in [((7,0),(55,240),(0,240)),((14,7),(240,55),(240,0)),((7,14),(425,240),(480,240)),((0,7),(240,425),(240,480))]:
            if t.get_tile(*grid,0).get_editor_property('tile_set')==closed:sweep(start,end,True,name+' 연결 없는 출입구 차단 '+str(grid))
        if name=='Shop':
            sweep((90,240),(140,240),True,'상점 좌측 상자 통과 방지')
            sweep((400,245),(340,245),True,'상점 우측 항아리 통과 방지')
            sweep((240,325),(240,240),True,'상점 좌판 앞 통과 방지')
        elif name=='Shrine':
            sweep((150,250),(240,250),True,'성소 좌측 돌샘 통과 방지')
            sweep((330,250),(250,250),True,'성소 우측 돌샘 통과 방지')
            sweep((240,325),(240,240),True,'성소 돌샘 앞 통과 방지')
        else:
            for start,end in [((120,240),(120,150)),((360,240),(360,150)),((120,240),(120,350)),((360,240),(360,350))]:sweep(start,end,True,'호수 물 진입 차단 '+str(end))
            for start,end in [((240,120),(240,195)),((240,360),(240,290)),((120,240),(180,240)),((360,240),(290,240))]:sweep(start,end,False,'호수 돌다리 통행 '+str(start))
            sweep((216,290),(216,240),True,'호수 중앙 검 받침 통과 방지')
            sweep((240,290),(240,230),True,'호수 요정 발치 통과 방지')
        yield from open_reachable(n,name)
        # Exercise all connection combinations in this transient room, including
        # closing a previously open gate and restoring the original connections.
        original=[host.get_editor_property(k) for k in ['ConnectedUp','ConnectedDown','ConnectedLeft','ConnectedRight']]
        enum_type=type(host.get_editor_property('StageExitDirection'))
        for mask in range(16):
            for direction in range(4):host.call_method('SetDoorEnabled',(enum_type.cast(direction),bool(mask & (1<<direction))))
            yield .03
            for direction,box in spec['closure_rects'].items():
                opened=bool(mask & (1<<int(direction)));x0,y0,x1,y1=box
                for ny in range(y0,y1):
                  for nx in range(x0,x1):
                    gx,gy=14-ny,nx
                    if opened and (gx,gy) in centers:continue
                    c=t.get_tile(gx,gy,0)
                    h.ck(c.get_editor_property('tile_set')==(ts if opened else closed) and c.get_editor_property('packed_tile_index')==ny*15+nx,name+f' 연결 조합 {mask} 방향 {direction} 판넬 {nx},{ny}')
            if mask==0:
                old_width=p.get_component_by_class(unreal.CameraComponent).get_editor_property('ortho_width')
                p.get_component_by_class(unreal.CameraComponent).set_editor_property('ortho_width',1700)
                yield .1;h.Q.capture_screen(str(O/(name+'_AllClosed.png')))
                yield .2
                p.get_component_by_class(unreal.CameraComponent).set_editor_property('ortho_width',old_width)
        for direction,enabled in enumerate(original):host.call_method('SetDoorEnabled',(enum_type.cast(direction),enabled))
        yield .05
        # Wider capture only in this transient PIE world, never saved to player.
        camera=p.get_component_by_class(unreal.CameraComponent);old_width=camera.get_editor_property('ortho_width');camera.set_editor_property('ortho_width',1700)
        p.set_actor_enable_collision(False);p.set_actor_hidden_in_game(True);p.set_actor_location(point(240,240),False,True)
        yield .45;h.Q.capture_screen(str(O/(name+'_PIE.png')));yield .15
        p.set_actor_hidden_in_game(False);p.set_actor_enable_collision(True);camera.set_editor_property('ortho_width',old_width)
        p.set_actor_location(point(240,330),False,True)
        h.ck(n.get_editor_property('NPCSprite').is_playing(),name+' 원래 대기 애니메이션 재생')
        h.ck(len(n.get_components_by_class(unreal.BoxComponent))>=2,name+' 시설 충돌 컴포넌트 저장/생성')
    # Revisit after real travel; no duplicate NPC or stale collision instances.
    target=next(c for c,da in rooms if da.room_kind==unreal.ARMapRoomKind.SHOP);yield from visit(target);yield .3
    h.state['tilemap']=r.get_current_host().get_owner().get_component_by_class(unreal.PaperTileMapComponent)
    h.ck(len(unreal.GameplayStatics.get_all_actors_of_class(w,unreal.MapFacilityNPC))==1,'상점 재방문 NPC 한 명')
    sweep((240,325),(240,240),True,'재방문 좌판 충돌 유지')
    h.ck(unreal.GameplayStatics.get_player_character(w,0)==p,'전체 검사에서 플레이어 인스턴스 유지')
h.suite=suite
