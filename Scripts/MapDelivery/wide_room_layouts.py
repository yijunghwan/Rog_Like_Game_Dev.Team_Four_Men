"""Approved screen dimensions; camera screen right is +Y and down is -X."""
SCREEN_SIZES = [(33,19),(23,13),(23,13),(31,17),(43,25),(33,19),(31,17),(31,17),(31,17)]
LAKE_EDGE_PROPS={'ReedsNW':(136,-1),'RockNW':(134,-1),'RockNE':(137,1),
                 'RockSW':(433,-1),'ReedsSE':(427,1),'RockSE':(434,1)}
LAKE_EDGE_FOOTPRINTS={'RockNW':(69,123,97,134),'RockNE':(399,126,428,137),
                      'RockSW':(46,418,102,433),'RockSE':(382,424,429,434)}


def world_size(room_type):
    width, height = SCREEN_SIZES[room_type]
    return height, width


def facility_tile_spec(room,x,y):
    width,height=SCREEN_SIZES[3];sx,sy=y,height-1-x
    cx,cy=width//2,height//2;dx,dy=sx-cx,sy-cy
    # Keep complete facade blocks and central artwork at their native pixel size.
    if sy<4 or sy>=height-3:
        oy=sy if sy<4 else 15-(height-sy)
        if sx<6:ox=sx
        elif sx>=width-6:ox=15-(width-sx)
        elif abs(dx)<=1:ox=7+dx
        else:
            if room=='Evolution':
                if sy>=height-3:ox=5
                else:ox,oy=(5,0) if sy==0 else (10,13) if sy<3 else (4,3)
                return 14-oy,ox,0,True
            return 14-oy,7,1,True
        return 14-oy,ox,0,False
    if sx<2 or sx>=width-2:
        ox=sx if sx<2 else 15-(width-sx)
        oy=7+dy if abs(dy)<=2 else 11
        return 14-oy,ox,0,False
    if abs(dx)<=5 and abs(dy)<=3:
        return 14-(7+dy),7+dx,0,False
    if room=='Evolution':
        if abs(dy)<=1:return 14-(7+dy),3,0,True
        if abs(dx)<=1:return 14-(4 if dy<0 else 10),7+dx,0,True
        return 10,9,0,True
    ox,oy=(10,11) if room=='Shop' else (8,11)
    return 14-oy,ox,0,True


def facility_closure_direction(x,y):
    width,height=SCREEN_SIZES[3];sx,sy=y,height-1-x
    if abs(sy-height//2)<=2:
        if sx<2:return 0
        if sx>=width-2:return 1
    if abs(sx-width//2)<=1:
        if sy>=height-3:return 2
        if sy<4:return 3
    return -1


if __name__ == '__main__':
    assert all(w>h for w,h in SCREEN_SIZES)
    assert world_size(0)==(19,33) and world_size(4)==(25,43)
    assert all(w%2 and h%2 for w,h in SCREEN_SIZES)
    w,h=world_size(3)
    for room in ['Shop','Evolution','Shrine']:
        assert facility_tile_spec(room,w//2,h//2)[:2]==(7,7)
        assert all(0<=v<15 for x in range(w) for y in range(h) for v in facility_tile_spec(room,x,y)[:2])
    print('PASS approved room dimensions and facility tile mapping')
