"""Describe render geometry over unchanged source pixels; write no bitmap assets."""
from pathlib import Path
from collections import deque
import json, hashlib
import numpy as np
from PIL import Image, ImageDraw

P = Path(__file__).resolve().parents[2]
R = P / 'ArtSource/Production/20261105/FacilityRooms_ReviewFix_v2'
O = P / 'Saved/FacilityPropDepth_20261105'

def rectangles(mask):
    active, result = {}, []
    for y, row in enumerate(mask):
        edges = np.flatnonzero(np.diff(np.r_[False, row, False]))
        runs = {tuple(map(int, pair)) for pair in edges.reshape(-1, 2)}
        for run in set(active) - runs:
            x0, x1 = run
            result.append([x0, active.pop(run), x1, y])
        for run in runs:
            active.setdefault(run, y)
    for (x0, x1), y0 in active.items():
        result.append([x0, y0, x1, len(mask)])
    rebuilt = np.zeros_like(mask)
    for x0, y0, x1, y1 in result:
        assert not rebuilt[y0:y1, x0:x1].any()
        rebuilt[y0:y1, x0:x1] = True
    assert np.array_equal(mask, rebuilt)
    return result

def solid_interiors(mask):
    """A surface color matching the floor must not cut holes inside a solid prop."""
    h,w=mask.shape;outside=np.zeros_like(mask);queue=deque()
    for x in range(w):
        for y in [0,h-1]:
            if not mask[y,x]:outside[y,x]=True;queue.append((x,y))
    for y in range(h):
        for x in [0,w-1]:
            if not mask[y,x] and not outside[y,x]:outside[y,x]=True;queue.append((x,y))
    while queue:
        x,y=queue.popleft()
        for xx,yy in [(x-1,y),(x+1,y),(x,y-1),(x,y+1)]:
            if 0<=xx<w and 0<=yy<h and not mask[yy,xx] and not outside[yy,xx]:
                outside[yy,xx]=True;queue.append((xx,yy))
    return ~outside

def main():
    O.mkdir(parents=True, exist_ok=True)
    rooms = {}
    for kind in ['Fox', 'Lake', 'Stag']:
        rooms[kind] = {'parts': [], 'extra_collision': []}

    def add(kind, name, source, anchor, region, style='alpha', collision=None, exclude=None):
        file = R / (f'Native/{kind}_Terrain480.png' if source == 'Terrain' else f'Props/{kind}_{source}.png')
        a = np.array(Image.open(file).convert('RGBA'))
        h, w = a.shape[:2]
        clip = Image.new('1', (w, h))
        if len(region) == 4 and isinstance(region[0], int):
            x0, y0, x1, y1 = region
            ImageDraw.Draw(clip).rectangle((x0, y0, x1 - 1, y1 - 1), fill=1)
        else:
            ImageDraw.Draw(clip).polygon(region, fill=1)
        mask = np.array(clip, dtype=bool) & (a[:, :, 3] != 0)
        rgb = a[:, :, :3].astype(int)
        red, green, blue = rgb.transpose(2, 0, 1)
        if style == 'fox':
            mask &= ((red-green >= 35) | (rgb.max(2) < 75) |
                     ((rgb.max(2) < 100) & (red-green > 8) & (blue < green*.8)))
        elif style == 'stag':
            for color in [(124,111,79), (90,79,52), (109,103,64)]:
                mask &= ~np.all(rgb == color, axis=2)
        elif style == 'reed':
            mask &= ((green > blue*1.15) | (red > green*1.1) | (rgb.max(2) < 60))
        if style in ['fox','stag']:
            mask=solid_interiors(mask) & np.array(clip,dtype=bool)
        if exclude:
            x0,y0,x1,y1=exclude
            mask[y0:y1,x0:x1]=False
        assert mask.any(), name
        source_offset = [0, 0] if source == 'Terrain' else ([160,137] if kind=='Fox' else [200,164] if kind=='Lake' else [168,190])
        rooms[kind]['parts'].append(dict(name=name, source=source, source_file=str(file.relative_to(P)),
            source_sha256=hashlib.sha256(file.read_bytes()).hexdigest(), size=[w,h], offset=source_offset,
            ground_y=anchor, overlay=source=='Terrain', geometry=rectangles(mask), pixels=int(mask.sum())))
        if collision:
            rooms[kind]['extra_collision'].append(dict(name=name, rect=collision))

    add('Fox','Crates','Terrain',230,[(138,170),(172,170),(172,218),(161,218),(161,231),(117,231),(117,185),(138,185)],'fox')
    add('Fox','Basket','Terrain',253,[(132,218),(146,217),(163,229),(164,245),(156,255),(126,255),(121,245),(121,233)],'fox')
    add('Fox','Bedroll','Terrain',275,[113,249,161,277],'fox')
    add('Fox','Jars','Terrain',261,[(322,206),(342,205),(353,218),(365,221),(370,247),(367,262),(318,258),(316,222)],'fox')
    add('Fox','Scrolls','Terrain',273,[334,250,368,275],'fox')
    add('Fox','RearStall','Back',213,[0,0,128,138])
    add('Fox','BarrelTop','Back',250,[128,0,160,138])
    # The brown rear rail is behind the fox; the tabletop still covers the legs.
    add('Fox','Counter','Front',275,[0,76,128,138],exclude=[58,76,114,84])
    add('Fox','BarrelFront','Front',250,[128,76,160,106])
    add('Fox','SideChest','Front',275,[128,106,160,138])
    add('Fox','CounterRail','Front',213,[58,76,114,84])

    add('Lake','Sword','Back',254,[0,0,32,96])
    add('Lake','ReedsNW','Terrain',136,[(45,72),(81,72),(82,127),(69,138),(46,132)],'reed')
    add('Lake','RockNW','Terrain',134,[(71,104),(86,103),(97,111),(100,124),(94,131),(77,134),(67,127),(66,116)],collision=[69,123,97,134])
    add('Lake','RockNE','Terrain',137,[(399,107),(419,107),(431,115),(431,134),(422,138),(398,135),(394,123)],collision=[399,126,428,137])
    add('Lake','RockSW','Terrain',433,[(44,390),(62,387),(82,394),(96,412),(102,416),(105,429),(97,434),(49,431),(42,420)],collision=[46,418,102,433])
    add('Lake','ReedsSE','Terrain',427,[(396,354),(433,355),(443,399),(439,428),(407,427),(395,406)],'reed')
    add('Lake','RockSE','Terrain',434,[(394,407),(408,402),(425,409),(431,425),(426,435),(382,435),(378,428),(382,416)],collision=[382,424,429,434])

    add('Stag','Fern','Terrain',238,[(107,213),(119,201),(135,182),(156,181),(158,202),(152,219),(148,238),(123,241),(107,231)],'stag')
    add('Stag','OuterRock','Terrain',307,[(294,279),(303,264),(323,260),(344,272),(351,291),(350,307),(317,314),(286,303),(286,290)],'stag',collision=[298,296,345,308])
    add('Stag','LeftPillar','Back',261,[0,0,43,101])
    add('Stag','PoolRear','Back',277,[43,0,105,101])
    add('Stag','RightPillar','Back',267,[105,0,144,101])
    add('Stag','PoolFront','Front',280,[0,0,144,101])

    # Alpha sources must be partitioned exactly, with no omitted/duplicated pixels.
    for kind, data in rooms.items():
        for source in ['Back','Front']:
            a = np.array(Image.open(R/f'Props/{kind}_{source}.png'))[:,:,3] != 0
            cover = np.zeros_like(a, dtype=int)
            for part in data['parts']:
                if part['source'] != source: continue
                for x0,y0,x1,y1 in part['geometry']: cover[y0:y1,x0:x1] += 1
            assert np.array_equal(cover, a.astype(int)), (kind,source,'partition')
    output = {'pixels_per_meter':32, 'rooms':rooms}
    (O/'parts.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PROP_GEOMETRY', {k:len(v['parts']) for k,v in rooms.items()})

if __name__ == '__main__': main()
