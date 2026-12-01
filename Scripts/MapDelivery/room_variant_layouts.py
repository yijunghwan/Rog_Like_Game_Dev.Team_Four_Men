"""Tile coordinates for the four approved room families, at 100 cm per tile."""
from collections import deque


def rectangle(x, y, width, height):
    return {(column, row) for row in range(y, y + height) for column in range(x, x + width)}


def rotate(room):
    width, height = room['size']
    transform = lambda point: (height - 1 - point[1], point[0])
    directions = {0: 3, 3: 1, 1: 2, 2: 0}
    return {
        **room,
        'size': (height, width),
        'floor': {transform(point) for point in room['floor']},
        'doors': {directions[direction]: transform(point) for direction, point in room['doors'].items()},
        'spawn': [transform(point) for point in room['spawn']],
        'reward': transform(room['reward']),
        'hazards': [transform(point) for point in room.get('hazards', [])],
        'hazard_axis': 1 - room.get('hazard_axis', 0),
    }


def layouts():
    # World X/Y; screen dimensions are 33m by 19m, including one-cell walls.
    straight = dict(
        family='Straight', label='일자 회랑', size=(19,33),
        floor=rectangle(1,13,17,7) | rectangle(4,5,6,23) | rectangle(11,8,4,18),
        doors={2:(0,16),3:(18,16)},
        spawn=[(6,8),(6,24),(13,11),(13,23)], reward=(9,16),
    )
    corner = dict(
        family='Corner', label='ㄴ자 폐허', size=(19,33),
        floor=rectangle(3,1,7,29) | rectangle(3,25,15,7),
        doors={0:(6,0),3:(18,28)},
        spawn=[(6,7),(6,17),(7,28),(15,28)], reward=(7,27),
    )
    cliff = dict(
        # 2026-11-26: 2x2 footprints (was 3x3), outer edges kept. Screen-space columns4/11/20/27 and rows4/13:
        # 3m to the walls, 5m between pillars, 7m central cross.
        family='Cliff', label='석조 기둥방', size=(19,33),
        floor=rectangle(1,1,17,31) - set().union(*(rectangle(x,y,2,2) for x in [4,13] for y in [4,11,20,27])),
        pillars=[(x,y,2,2) for x in [4,13] for y in [4,11,20,27]],
        doors={0:(9,0),1:(9,32),2:(0,16),3:(18,16)},
        spawn=[(4,8),(4,24),(14,8),(14,24)], reward=(9,16),
    )
    spikes = dict(
        family='Spikes', label='바닥 가시방', size=(19,33),
        floor=rectangle(1,1,17,31), doors={0:(9,0),1:(9,32)},
        spawn=[], reward=(9,16), hazards=[(9,y) for y in [6,10,14,18,22,26]], hazard_axis=0,
    )
    result = {}
    for family, source, rotations in [('Straight', straight, 2), ('Corner', corner, 4),
                                      ('Cliff', cliff, 1), ('Spikes', spikes, 2)]:
        room = source
        for rotation in range(rotations):
            result[f'{family}_{rotation}'] = {**room, 'rotation': rotation}
            if family=='Corner':
                # Reflect the interior instead of rotating the whole wide room.
                transform = (lambda p:(18-p[0],p[1])) if rotation%2==0 else (lambda p:(p[0],32-p[1]))
                directions = {0:0,1:1,2:3,3:2} if rotation%2==0 else {0:1,1:0,2:2,3:3}
                room={**room,'floor':{transform(p) for p in room['floor']},
                      'doors':{directions[d]:transform(p) for d,p in room['doors'].items()},
                      'spawn':[transform(p) for p in room['spawn']],'reward':transform(room['reward'])}
            elif family=='Straight':
                room={**room,'floor':rectangle(6,1,7,31)|rectangle(3,7,13,6)|rectangle(3,21,13,6),
                      'doors':{0:(9,0),1:(9,32)},'spawn':[(4,8),(14,8),(4,24),(14,24)],'reward':(9,16)}
            elif family=='Spikes':
                room={**room,'doors':{2:(0,16),3:(18,16)},
                      'hazards':[(14,6),(14,20),(9,9),(9,23),(4,12),(4,26)],'hazard_axis':1}
    return result


def border_tile(floor, x, y):
    # Two touching floor edges need a turn; straight-edge priority loses it.
    corners = [(1, 1, 20), (-1, 1, 21), (1, -1, 22), (-1, -1, 23)]
    for dx, dy, index in corners:
        if (x + dx, y) in floor and (x, y + dy) in floor:
            return index + 4
    for dx, dy, index in [(0, 1, 4), (0, -1, 6), (1, 0, 7), (-1, 0, 5)]:
        if (x + dx, y + dy) in floor:
            return index
    # Convex turns touch the floor diagonally and were previously left empty.
    for dx, dy, index in corners:
        if (x + dx, y + dy) in floor:
            return index
    return -1


def tiles(room):
    width, height = room['size']
    floor = room['floor'] | set(room['doors'].values())
    result = []
    for y in range(height):
        for x in range(width):
            pillar = next((p for p in room.get('pillars',[]) if p[0]<=x<p[0]+p[2] and p[1]<=y<p[1]+p[3]),None)
            if (x, y) in floor or pillar:
                # Pillar art and pawn/navigation blockers are separate placements.
                result.append((x * 3 + y) % 4)
            else:
                result.append(border_tile(room['floor'], x, y))
    return result


def world_point(room, point, z=110):
    width, height = room['size']
    return ((point[0] - (width - 1) / 2) * 100,
            (point[1] - (height - 1) / 2) * 100, z)


SPIKE_FPS = 20
# Rest, two rising frames, fully raised, two retracting frames, rest.
SPIKE_FRAME_RUNS = (16, 1, 1, 40, 1, 1, 36)
SPIKE_ACTIVE_START = SPIKE_FRAME_RUNS[0] / SPIKE_FPS
SPIKE_ACTIVE_END = sum(SPIKE_FRAME_RUNS[:-1]) / SPIKE_FPS
SPIKE_CYCLE_SECONDS = sum(SPIKE_FRAME_RUNS) / SPIKE_FPS


def spike_visual_height(index):
    # The raised tip of a screen-lower module covers part of the next module.
    return 4 + (10 - index) * 0.5


def entrance_anchors(room):
    width, height = room['size']
    anchors = {0: (width//2, 0), 1: (width//2, height-1),
               2: (0, height//2), 3: (width-1, height//2)}
    anchors.update(room['doors'])
    # The minimap derives its axes from opposite entry points, including closed
    # directions. Align only unused anchors with the real off-centre doorway.
    for direction, opposite in [(0,1),(1,0),(2,3),(3,2)]:
        if direction in room['doors'] and opposite not in room['doors']:
            x,y = anchors[opposite]
            anchors[opposite] = (anchors[direction][0],y) if direction < 2 else (x,anchors[direction][1])
    return anchors


def cliff_art_cells(room):
    # Legacy helper retained for verification callers; pillars use wall tiles.
    return {}


def door_half_widths(room, direction):
    x, y = room['doors'][direction]
    dx, dy = [(0,1),(0,-1),(1,0),(-1,0)][direction]
    x, y = x+dx, y+dy
    axes = [(-1,0),(1,0)] if direction < 2 else [(0,-1),(0,1)]
    counts = []
    for dx, dy in axes:
        count = 0
        while (x+dx*(count+1), y+dy*(count+1)) in room['floor']:
            count += 1
        counts.append(count)
    return tuple(counts)


def blocked_rectangles(room):
    width, height = room['size']
    walkable = room['floor'] | set(room['doors'].values())
    rectangles = []
    previous = {}
    for y in range(height):
        current = {}
        x = 0
        while x < width:
            if (x, y) in walkable:
                x += 1
                continue
            start = x
            while x < width and (x, y) not in walkable:
                x += 1
            key = (start, x)
            if key in previous:
                index = previous[key]
                rectangles[index][3] = y + 1
            else:
                index = len(rectangles)
                rectangles.append([start, y, x, y + 1])
            current[key] = index
        previous = current
    return rectangles


def validate():
    single = {(1, 1)}
    assert [border_tile(single, x, y) for y in range(3) for x in range(3) if (x, y) not in single] == [20, 4, 21, 7, 5, 22, 6, 23]
    for dx, dy, index in [(1, 1, 20), (-1, 1, 21), (1, -1, 22), (-1, -1, 23)]:
        assert border_tile({(dx, 0), (0, dy)}, 0, 0) == index + 4
    rooms = layouts()
    assert len(rooms) == 9
    for name, room in rooms.items():
        width, height = room['size']
        walkable = room['floor'] | set(room['doors'].values())
        pending = deque([next(iter(walkable))])
        visited = set(pending)
        while pending:
            x, y = pending.popleft()
            for next_point in [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]:
                if next_point in walkable and next_point not in visited:
                    visited.add(next_point)
                    pending.append(next_point)
        assert visited == walkable, name
        assert all(0 <= x < width and 0 <= y < height for x, y in walkable), name
        assert all(point in room['floor'] for point in room['spawn'] + [room['reward']]), name
        assert len(tiles(room)) == width * height, name
        cells = tiles(room)
        rendered_floor=room['floor'] | set().union(*(rectangle(*p) for p in room.get('pillars',[])))
        anchors = entrance_anchors(room)
        assert anchors[0][0] == anchors[1][0] and anchors[2][1] == anchors[3][1], (name,'skewed minimap axes')
        assert all(anchors[d] == point for d,point in room['doors'].items()), (name,'real doorway moved')
        for y in range(height):
            for x in range(width):
                index = cells[y * width + x]
                if (x, y) in walkable or (x,y) in rendered_floor:
                    assert 0 <= index <= 3, (name, x, y, 'floor overwritten')
                elif any((x + dx, y + dy) in room['floor'] for dx in [-1, 0, 1] for dy in [-1, 0, 1]):
                    assert index in [4, 5, 6, 7, 20, 21, 22, 23, 24, 25, 26, 27], (name, x, y, 'border gap')
        # A doorway must not make its adjacent straight wall into a corner.
        for direction, (x, y) in room['doors'].items():
            offsets = [(-1, 0), (1, 0)] if direction < 2 else [(0, -1), (0, 1)]
            for dx, dy in offsets:
                nx, ny = x+dx, y+dy
                if (nx, ny) not in room['floor']:
                    assert cells[ny*width+nx] == border_tile(room['floor'], nx, ny), (name, 'door jamb')
        blocked = set()
        for x0, y0, x1, y1 in blocked_rectangles(room):
            area = rectangle(x0, y0, x1 - x0, y1 - y0)
            assert not area & walkable and not area & blocked, name
            blocked |= area
        assert blocked | walkable == rectangle(0, 0, width, height), name
        for direction, (x, y) in room['doors'].items():
            assert [y == 0, y == height - 1, x == 0, x == width - 1][direction], name
            if room['family'] == 'Corner':
                assert door_half_widths(room, direction) == (3,3), (name, direction, 'off-centre door')
    assert all(room['size']==(19,33) for room in rooms.values())
    for name in ['Spikes_0','Spikes_1']:
        room=rooms[name]
        hazard_cells=[]
        for x,y in room['hazards']:
            hazard_cells.extend((x+i,y) if room['hazard_axis']==0 else (x,y+i) for i in range(-5,6))
        assert len(room['hazards'])==6 and len(set(hazard_cells))==66, name
        assert set(hazard_cells)<=room['floor'] and room['reward'] not in hazard_cells, name
        safe=(room['floor']|set(room['doors'].values()))-set(hazard_cells)
        visited={next(iter(room['doors'].values()))};pending=deque(visited)
        while pending:
            x,y=pending.popleft()
            for point in [(x-1,y),(x+1,y),(x,y-1),(x,y+1)]:
                if point in safe and point not in visited:
                    visited.add(point);pending.append(point)
        assert set(room['doors'].values())|{room['reward']}<=visited, name
    pillar_room=rooms['Cliff_0']
    assert len(pillar_room['pillars'])==8
    assert all((x,y) in pillar_room['floor'] for x in range(7,12) for y in range(1,32))
    assert all((x,y) in pillar_room['floor'] for x in range(1,18) for y in range(14,19))
    print('PASS 9 room orientations, connected floors, door borders, safe spawn/reward positions')


if __name__ == '__main__':
    validate()
