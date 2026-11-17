"""Actual room transitions, minimap, collision and spike timing on transient PIE state."""
from pathlib import Path
import json
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.project_dir()).resolve()
OUT = PROJECT / 'Saved/RoomVariants_20261107'
ROOT = '/Game/Game/Maps/Variants'
sys.path.insert(0, str(PROJECT / 'Scripts/Acquisition'))
sys.path.insert(0, str(Path(__file__).parent))
import test_facility_dungeon_pie as dungeon
from room_variant_layouts import layouts, world_point, blocked_rectangles, tiles, door_half_widths, cliff_art_cells

h, f = dungeon.h, dungeon.f
room_data = layouts()
evidence = dict(rooms=[], collisions=[], captures=[], minimaps=[])


def record_result(result):
    if not result.get('success') and 'runtime' in h.state and u.SystemLibrary.is_valid(h.state['runtime']):
        runtime = h.state['runtime']
        host = runtime.get_current_host().get_owner()
        evidence['failure_location'] = dict(context=str(runtime.get_context()),
            player=str(h.state['player'].get_actor_location()), host=str(host),
            half_width=str(host.get_editor_property('HalfWidth')), half_height=str(host.get_editor_property('HalfHeight')),
            spawns={n:str(host.get_editor_property('Spawn_'+n).get_world_location()) for n in ['Up','Down','Left','Right']})
    (OUT / 'pie-result.json').write_text(json.dumps({**result, **evidence}, ensure_ascii=False, indent=2), encoding='utf-8')


h.write_result = record_result


def location(tilemap, point, z):
    center = tilemap.get_tile_center_position(*point, 0, True)
    return u.Vector(center.x, center.y, z)


def wait_for_phase(actor, phase):
    deadline = time.monotonic() + 5
    while actor.get_editor_property('SpikePhase') != phase:
        h.ck(time.monotonic() < deadline, '가시 단계 전환 제한 시간')
        yield .025


def check_door_neighbors(tilemap, room, label):
    expected = tiles(room)
    width, height = room['size']
    for direction, (x, y) in room['doors'].items():
        offsets = [(-1,0),(1,0)] if direction < 2 else [(0,-1),(0,1)]
        for dx, dy in offsets:
            nx, ny = x+dx, y+dy
            if 0 <= nx < width and 0 <= ny < height and (nx,ny) not in room['floor']:
                cell = u.ARMapRuntimeTestLibrary.read_template_tile(tilemap.get_editor_property('tile_map'), nx, ny, 0)
                h.ck(cell.get_editor_property('packed_tile_index') == expected[ny*width+nx], '실제 문 옆 벽 ' + label + str((nx,ny)))


def suite():
    yield 2.5
    yield from f.settled()
    runtime, player, world = h.state['runtime'], h.state['player'], h.state['world']
    controller = u.GameplayStatics.get_player_controller(world, 0)
    controller.set_ignore_move_input(True)
    ui = player.get_component_by_class(u.ARRunUIComponent)
    layout = runtime.get_layout()
    h.ck(layout.success and len(layout.rooms) == 15, '실제 시험 층 15개 방 생성')
    rooms = [(item.coord, runtime.get_room_definition_at(item.coord)) for item in layout.rooms]
    for family in ['Straight', 'Corner', 'Cliff', 'Spikes']:
        h.ck(any(str(definition.variant_id).startswith(family + '_') for _, definition in rooms), '시험 층에서 방 종류 배정 ' + family)

    for family in ['Straight', 'Corner', 'Cliff', 'Spikes']:
        target, definition = next((coord, da) for coord, da in rooms if str(da.variant_id).startswith(family + '_'))
        yield from dungeon.visit(target)
        yield .5
        name = str(definition.variant_id)
        host = runtime.get_current_host().get_owner()
        tilemap = host.get_component_by_class(u.PaperTileMapComponent)
        data = tilemap.get_editor_property('tile_map')
        width, height = room_data[name]['size']
        h.ck((data.map_width, data.map_height) == (width, height), '실제 방 크기 ' + name)
        if family == 'Corner':
            for direction in room_data[name]['doors']:
                h.ck(door_half_widths(room_data[name], direction) == (3,3), '문 양옆 세 칸 대칭 ' + name + str(direction))
        check_door_neighbors(tilemap, room_data[name], name)
        expected = tiles(room_data[name])
        art=cliff_art_cells(room_data[name])
        corners = [(i % width, i // width, value) for i, value in enumerate(expected) if value in range(20, 28) and (i%width,i//width) not in art]
        h.ck(bool(corners), '실제 방에 모서리 타일 존재 ' + name)
        for x, y, index in corners:
            cell = u.ARMapRuntimeTestLibrary.read_template_tile(data, x, y, 0)
            h.ck(cell.get_editor_property('packed_tile_index') == index, '실제 게임 모서리 타일 ' + name + str((x, y)))
        occlusion = host.get_editor_property('RoomOcclusion').get_editor_property('child_actor')
        h.ck(occlusion.get_class() == u.load_class(None, ROOT + '/BP_VariantRoomOcclusion.BP_VariantRoomOcclusion_C'), '새 타일의 벽 가림 자식 사용 ' + name)
        occlusion_map = occlusion.get_editor_property('Tiles').get_editor_property('tile_map')
        for (x,y),index in art.items():
            cell=u.ARMapRuntimeTestLibrary.read_template_tile(data,x,y,0)
            h.ck(cell.get_editor_property('tile_set')==u.load_asset(ROOT+'/Art/TrapCliff/TS_Cliff32') and cell.get_editor_property('packed_tile_index')==index,'절벽 도트는 바닥에 유지 '+str((x,y)))
            raised=u.ARMapRuntimeTestLibrary.read_template_tile(occlusion_map,x+16,y+16,0)
            h.ck(raised.get_editor_property('tile_set') is None,'절벽 위 높은 이펙트 가림 제거 '+str((x,y)))
        for x, y, index in corners:
            cell = u.ARMapRuntimeTestLibrary.read_template_tile(occlusion_map, x+16, y+16, 0)
            h.ck(cell.get_editor_property('packed_tile_index') == index and cell.get_editor_property('tile_set') == u.load_asset(ROOT + '/TS_VariantDungeonOcclusion'), '모서리 벽 가림 유지 ' + name + str((x, y)))
        h.ck(player.get_component_by_class(u.CharacterMovementComponent).is_moving_on_ground(), '입장 후 바닥에 서 있음 ' + name)
        view = ui.get_mini_map()
        node = next(node for node in view.nodes if node.current)
        h.ck(dungeon.coord(node.coordinate) == dungeon.coord(target), '미니맵 현재 방 좌표 ' + name)
        h.ck(node.visited and node.definition == definition, '방문 후 미니맵 방 종류 ' + name)
        connections = {dungeon.coord(edge.b if dungeon.coord(edge.a) == dungeon.coord(target) else edge.a)
                       for edge in layout.edges if dungeon.coord(edge.a) == dungeon.coord(target) or dungeon.coord(edge.b) == dungeon.coord(target)}
        shown = {dungeon.coord(edge.b if dungeon.coord(edge.a) == dungeon.coord(target) else edge.a)
                 for edge in view.edges if dungeon.coord(edge.a) == dungeon.coord(target) or dungeon.coord(edge.b) == dungeon.coord(target)}
        h.ck(connections == shown, '미니맵 연결과 실제 문 일치 ' + name)
        evidence['minimaps'].append(dict(room=name, connected=sorted(connections), shown=sorted(shown)))
        yield from dungeon.clear()
        previous_position = player.get_actor_location()
        camera = player.get_top_down_camera()
        previous_width = camera.get_editor_property('ortho_width')
        capture_point = (width // 2, height // 2) if family in ['Cliff', 'Spikes'] else room_data[name]['reward']
        player.set_actor_location(location(tilemap, capture_point, previous_position.z), False, True)
        camera.set_editor_property('ortho_width', max(height*100+300,(width*100+300)*16/9))
        yield .35
        h.shot('RoomVariant_' + family)
        yield .2
        camera.set_editor_property('ortho_width', previous_width)
        player.set_actor_location(previous_position, False, True)
        evidence['captures'].append(str(PROJECT / 'Saved/AcquisitionUI_20261102' / ('RoomVariant_' + family + '.png')))
        if family == 'Corner':
            inner = next((x, y) for x, y, index in corners if index >= 24)
            near = next((inner[0]+dx, inner[1]+dy) for dx, dy in [(1,0),(-1,0),(0,1),(0,-1)]
                        if (inner[0]+dx, inner[1]+dy) in room_data[name]['floor'])
            player.set_actor_location(location(tilemap, near, previous_position.z), False, True)
            camera.set_editor_property('ortho_width', 900)
            yield .3
            h.shot('RoomVariant_Corner_InnerDetail')
            yield .2
            direction = next(i for i in [1,0,2,3] if i in room_data[name]['doors'])
            camera.set_editor_property('ortho_width', 1400)
            door_x, door_y = room_data[name]['doors'][direction]
            dx, dy = [(0,1),(0,-1),(1,0),(-1,0)][direction]
            player.set_actor_location(location(tilemap, (door_x+dx*3, door_y+dy*3), previous_position.z), False, True)
            yield .3
            h.shot('RoomVariant_Corner_DoorDetail')
            yield .2
            camera.set_editor_property('ortho_width', previous_width)
            player.set_actor_location(previous_position, False, True)

        if family == 'Cliff':
            px,py,_,_=room_data[name]['pillars'][0]
            start = location(tilemap, (px-2,py+1), player.get_actor_location().z)
            end = location(tilemap, (px+4,py+1), player.get_actor_location().z)
            path = u.NavigationSystemV1.find_path_to_location_synchronously(world, start, end, player)
            h.ck(path is not None and path.is_valid() and not path.is_partial(), '기둥 양쪽을 잇는 실제 적 길찾기')
            h.ck(len(path.path_points) > 2, '기둥을 가로지르지 않고 우회')
            for x,y,_,_ in room_data[name]['pillars']:
                raised=u.ARMapRuntimeTestLibrary.read_template_tile(occlusion_map,x+16,y+16,0)
                h.ck(raised.get_editor_property('tile_set')==u.load_asset(ROOT+'/TS_VariantDungeonOcclusion') and raised.get_editor_property('packed_tile_index') in range(4),'기둥 아래는 투명 바닥 가림 타일 · 기둥은 별도 표시')
            pillar_class=u.load_class(None,ROOT+'/Art/Pillars/BP_SquarePillar.BP_SquarePillar_C')
            h.ck(len([a for a in u.GameplayStatics.get_all_actors_of_class(world,pillar_class) if not a.get_editor_property('hidden')])==8,'전용 타일 기둥8개 배치')

        if family == 'Spikes':
            trap_class = u.load_class(None, ROOT + '/BP_FloorSpikes.BP_FloorSpikes_C')
            traps = u.GameplayStatics.get_all_actors_of_class(world, trap_class)
            h.ck(len(traps) == len(room_data[name]['hazards']) == 6, '방 배치에서 가시 6묶음 생성')
            trap = traps[0]
            h.ck(trap.get_editor_property('WarningPlate').get_editor_property('static_mesh') is None, '철판·전조판 표시 없음')
            h.ck(trap.get_editor_property('MapActive'), '방 진입 후 가시 활성')
            previous = trap.get_editor_property('CycleTime')
            before_time = u.GameplayStatics.get_time_seconds(world)
            deadline = time.monotonic() + 3
            while abs(trap.get_editor_property('CycleTime') - previous) < .001 and time.monotonic() < deadline:
                yield .05
            evidence['spike_timer'] = dict(before=previous, after=trap.get_editor_property('CycleTime'),
                elapsed=u.GameplayStatics.get_time_seconds(world)-before_time,
                paused=u.GameplayStatics.is_game_paused(world))
            h.ck(trap.get_editor_property('CycleTime') != previous, '가시 BP 주기 타이머 실제 실행')
            f.setstat(u.ARStatType.MAX_HEALTH, 100)
            health = player.get_health_component()
            health.restore_health(1000, u.ARSourceInfo())
            yield from wait_for_phase(trap, 2)
            point = trap.get_actor_location()
            player.set_actor_location(u.Vector(point.x, point.y, player.get_actor_location().z), False, True)
            yield from wait_for_phase(trap, 0)
            before = health.get_current_health()
            u.GameplayStatics.set_game_paused(world, True)
            frozen = trap.get_editor_property('CycleTime')
            yield .2
            h.ck(abs(trap.get_editor_property('CycleTime') - frozen) < .001, '일시정지 중 가시 시간 정지')
            u.GameplayStatics.set_game_paused(world, False)
            yield from wait_for_phase(trap, 1)
            yield .07
            h.ck(abs(before - health.get_current_health() - 10) < .01, '가시 최대체력 10% 실제 피해')
            after = health.get_current_health()
            yield .12
            h.ck(health.get_current_health() == after, '한 번 솟는 동안 중복 피해 차단')
            player.set_actor_location(location(tilemap, room_data[name]['reward'], player.get_actor_location().z), False, True)

        old_coord = dungeon.coord(target)
        mask = next(item.entrance_mask for item in layout.rooms if dungeon.coord(item.coord) == old_coord)
        direction = next(i for i in range(4) if mask & (1 << i))
        door = host.get_editor_property('Door_' + ['Up', 'Down', 'Left', 'Right'][direction]).get_editor_property('child_actor')
        old_id = runtime.get_context().room_instance_id
        point = door.get_actor_location()
        player.set_actor_location(u.Vector(point.x, point.y, player.get_actor_location().z), False, True)
        yield .6
        yield from f.settled()
        h.ck(runtime.get_context().room_instance_id != old_id, '실제 문 트리거로 방 이동 ' + name)
        yield from dungeon.clear()
        opposite = [1, 0, 3, 2][direction]
        other_host = runtime.get_current_host().get_owner()
        door = other_host.get_editor_property('Door_' + ['Up', 'Down', 'Left', 'Right'][opposite]).get_editor_property('child_actor')
        point = door.get_actor_location()
        player.set_actor_location(u.Vector(point.x, point.y, player.get_actor_location().z), False, True)
        yield .6
        yield from f.settled()
        h.ck(dungeon.coord(runtime.get_context().room_key.coord) == old_coord, '반대 문으로 원래 방 재입장 ' + name)
        returned_map = runtime.get_current_host().get_owner().get_editor_property('TileMap')
        check_door_neighbors(returned_map, room_data[name], name+' 재입장')
        evidence['rooms'].append(name)

    yield from dungeon.clear()
    saved_location = player.get_actor_location()
    for name, room in room_data.items():
        host_class = u.load_class(None, ROOT + '/BP_Room_' + name + '.BP_Room_' + name + '_C')
        host = h.K.spawn_probe_actor(world, host_class, u.Transform(location=u.Vector(4000, 0, 0)))
        kind = type(host.get_editor_property('CurrentRoomType'))
        host.call_method('GenerateRoomTiles', (u.IntPoint(), kind.NORMAL))
        layout_class = u.load_class(None, ROOT + '/BP_Layout_' + name + '.BP_Layout_' + name + '_C')
        props = h.K.spawn_probe_actor(world, layout_class, u.Transform(location=u.Vector(4000, 0, 0)))
        tilemap = host.get_component_by_class(u.PaperTileMapComponent)
        if room['family'] == 'Corner':
            for direction, (x,y) in room['doors'].items():
                dx,dy = [(0,1),(0,-1),(1,0),(-1,0)][direction]
                cx,cy = x+dx*2,y+dy*2
                tx,ty = (1,0) if direction < 2 else (0,1)
                for offset in range(-3,4):
                    start = location(tilemap, (cx,cy), saved_location.z)
                    end = location(tilemap, (cx+tx*offset,cy+ty*offset), saved_location.z)
                    player.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately()
                    player.set_actor_location(start,False,True)
                    player.set_actor_location(end,True,False)
                    h.ck((player.get_actor_location()-end).length() < .1, '통로 일곱 칸 실제 이동 ' + name+str((direction,offset)))
        for index, point in enumerate(room['spawn'], 1):
            marker = next(marker for marker in props.get_components_by_class(u.ARMapSpawnPointComponent)
                          if str(marker.marker_id) == 'Goblin_' + str(index).zfill(2))
            expected = location(tilemap, point, 110)
            h.ck((marker.get_world_location() - expected).length() < .1, '소환점의 실제 바닥 정렬 ' + name + str(index))
        for box in props.get_components_by_class(u.BoxComponent):
            h.ck(box.get_editor_property('area_class_override') == u.NavArea_Null.static_class(), '막힌 공간의 NavMesh 제외 ' + name)
        candidates = [(a, b) for a in room['floor'] for b in [(a[0]-1,a[1]), (a[0]+1,a[1]), (a[0],a[1]-1), (a[0],a[1]+1)]
                      if b not in room['floor'] and b not in room['doors'].values()
                      and 0 <= b[0] < room['size'][0] and 0 <= b[1] < room['size'][1]]
        for start_cell, end_cell in sorted(candidates)[:4]:
            start = location(tilemap, start_cell, saved_location.z)
            end = location(tilemap, end_cell, saved_location.z)
            player.get_component_by_class(u.CharacterMovementComponent).stop_movement_immediately()
            player.set_actor_location(start, False, True)
            player.set_actor_location(end, True, False)
            h.ck((player.get_actor_location() - end).length() > 35, '실제 캡슐로 벽·빈 공간 통과 차단 ' + name)
        if name == 'Cliff_0':
            for x,y,_,_ in room['pillars']:
                start_cell,end_cell=(x-2,y+1),(x+1,y+1)
                start = location(tilemap, start_cell, saved_location.z)
                end = location(tilemap, end_cell, saved_location.z)
                player.set_actor_location(start, False, True)
                player.set_actor_location(end, True, False)
                h.ck((player.get_actor_location() - end).length() > 60, '기둥 내부 진입 차단')
        evidence['collisions'].append(name)
        props.destroy_actor()
        host.destroy_actor()
    player.set_actor_location(saved_location, False, True)


h.suite = suite
