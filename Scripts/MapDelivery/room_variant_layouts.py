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
    straight = dict(
        family='Straight', label='일자 회랑', size=(17, 9),
        floor=rectangle(1, 3, 15, 3) | rectangle(4, 1, 3, 6) | rectangle(10, 2, 3, 6),
        doors={2: (0, 5), 3: (16, 5)},
        spawn=[(5, 2), (8, 4), (11, 6), (14, 4)], reward=(8, 4),
    )
    # The north and east ports deliberately differ from the old wall centres.
    corner = dict(
        family='Corner', label='ㄴ자 폐허', size=(15, 15),
        floor=rectangle(2, 1, 5, 11) | rectangle(2, 9, 12, 5),
        doors={0: (4, 0), 3: (14, 11)},
        spawn=[(4, 5), (5, 10), (9, 11), (12, 10)], reward=(5, 10),
    )
    cliff = dict(
        family='Cliff', label='절벽 다리방', size=(19, 17),
        floor=rectangle(1, 1, 17, 15) - rectangle(5, 4, 9, 3) - rectangle(5, 10, 9, 3),
        doors={0: (9, 0), 1: (9, 16), 2: (0, 8), 3: (18, 8)},
        spawn=[(3, 4), (3, 12), (15, 4), (15, 12)], reward=(3, 8),
    )
    spikes = dict(
        family='Spikes', label='바닥 가시방', size=(15, 15),
        floor=rectangle(1, 1, 13, 13), doors={0: (7, 0), 1: (7, 14)},
        spawn=[], reward=(7, 7), hazards=[(7, 4), (7, 10)], hazard_axis=0,
    )
    result = {}
    for family, source, rotations in [('Straight', straight, 2), ('Corner', corner, 4),
                                      ('Cliff', cliff, 1), ('Spikes', spikes, 2)]:
        room = source
        for rotation in range(rotations):
            result[f'{family}_{rotation}'] = {**room, 'rotation': rotation}
            room = rotate(room)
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
            if (x, y) in floor:
                result.append((x * 3 + y) % 4)
            else:
                result.append(border_tile(room['floor'], x, y))
    return result


def world_point(room, point, z=110):
    width, height = room['size']
    return ((point[0] - (width - 1) / 2) * 100,
            (point[1] - (height - 1) / 2) * 100, z)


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
    if room['family']!='Cliff':
        return {}
    return {(5+x,top+y):y*9+x for top in (4,10) for y in range(3) for x in range(9)}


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
        anchors = entrance_anchors(room)
        assert anchors[0][0] == anchors[1][0] and anchors[2][1] == anchors[3][1], (name,'skewed minimap axes')
        assert all(anchors[d] == point for d,point in room['doors'].items()), (name,'real doorway moved')
        for y in range(height):
            for x in range(width):
                index = cells[y * width + x]
                if (x, y) in walkable:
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
                assert door_half_widths(room, direction) == (2,2), (name, direction, 'off-centre door')
    assert all((9, y) not in rooms['Cliff_0']['floor'] for y in [4, 5, 6, 10, 11, 12])
    print('PASS 9 room orientations, connected floors, door borders, safe spawn/reward positions')


if __name__ == '__main__':
    validate()
