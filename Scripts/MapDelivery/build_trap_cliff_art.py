"""Normalize generated artwork; never draw replacement creative assets.

The trap uses one shared crop/scale for all eight frames. The cliff is a
fixed 9x3-metre panel, also delivered as twenty-seven 32px tiles.
"""
from pathlib import Path
import json
import sys
from PIL import Image

P = Path(__file__).resolve().parents[2]
R = P / 'ArtSource/Production/20261107/TrapCliff_32ppm_v1'
sys.path.insert(0, str(Path(__file__).parent))
from room_variant_layouts import layouts, tiles


def build():
    raw = Image.open(R / 'Generated/Spikes_Animation_Raw_v2.png').convert('RGBA')
    # The opaque slab row is y=231..493. A fixed 271px shared height preserves
    # the square plate registration; faint generated alpha specks are excluded.
    assert raw.size == (2170, 725), raw.size
    strip = raw.crop((0, 227, 2170, 498))
    strip.putalpha(strip.getchannel('A').point(lambda a: 255 if a >= 128 else 0))
    frames = []
    dest = R / 'Sprites/Spikes'
    dest.mkdir(parents=True, exist_ok=True)
    for i in range(8):
        frame = strip.crop((round(i * strip.width / 8), 0,
                            round((i+1) * strip.width / 8), strip.height))
        frame = frame.resize((32, 32), Image.Resampling.NEAREST)
        frame.save(dest / f'{i+1:02}.png')
        frames.append(frame)
    sheet = Image.new('RGBA', (256, 32))
    for i, frame in enumerate(frames):
        sheet.paste(frame, (i*32, 0))
    sheet.save(R / 'Sprites/Spikes_Strip_256x32.png')
    sheet.resize((1024, 128), Image.Resampling.NEAREST).save(R / 'Previews/Spikes_4x.png')

    cliff = Image.open(R / 'Generated/Cliff_Raw.png').convert('RGBA')
    cliff = cliff.resize((288, 96), Image.Resampling.NEAREST)
    cliff.save(R / 'Sprites/Cliff_288x96.png')
    cliff.resize((1152, 384), Image.Resampling.NEAREST).save(R / 'Previews/Cliff_4x.png')
    dest = R / 'Sprites/Cliff_Tiles'
    dest.mkdir(exist_ok=True)
    for y in range(3):
        for x in range(9):
            cliff.crop((x*32,y*32,(x+1)*32,(y+1)*32)).save(dest/f'{y:02}_{x:02}.png')

    # 0.8s warning, 0.4s rising/held/falling, 1.8s rest. GIF duplicates the
    # held peak only in its timeline; original source frames remain eight.
    order = [1,2]*4 + [3,4,5,6,7] + [0]
    durations = [100]*8 + [50,50,200,50,50] + [1800]
    assert sum(durations) == 3000
    background = (107, 101, 75, 255)
    cycle = []
    for i in order:
        canvas = Image.new('RGBA',(32,32),background)
        canvas.alpha_composite(frames[i])
        cycle.append(canvas.resize((256,256),Image.Resampling.NEAREST).convert('RGB'))
    cycle[0].save(R/'Previews/Spikes_Cycle.gif',save_all=True,
                  append_images=cycle[1:],duration=durations,loop=0,disposal=2)

    atlas = Image.open(P/'ArtSource/Production/20261107/RoomVariant_Corners_v3/DungeonVariants32.png').convert('RGBA')
    def room_image(room):
        width,height = room['size']
        im = Image.new('RGBA',(width*32,height*32),(0,0,0,255))
        for i,index in enumerate(tiles(room)):
            if index >= 0:
                x,y = index%8,index//8
                im.paste(atlas.crop((x*32,y*32,x*32+32,y*32+32)),(i%width*32,i//width*32))
        return im
    rooms = layouts()
    im = room_image(rooms['Cliff_0'])
    for y in [4,10]:
        im.paste(cliff,(5*32,y*32))
    im.save(R/'Previews/Cliff_Room_1x.png')
    im.resize((im.width*2,im.height*2),Image.Resampling.NEAREST).save(R/'Previews/Cliff_Room_2x.png')
    for orientation in range(2):
        room = rooms[f'Spikes_{orientation}']
        base = room_image(room)
        animation = []
        for i in order:
            im = base.copy()
            for cx,cy in room['hazards']:
                for offset in range(-5,6):
                    x,y = (cx+offset,cy) if room['hazard_axis']==0 else (cx,cy+offset)
                    im.alpha_composite(frames[i],(x*32,y*32))
            animation.append(im.resize((960,960),Image.Resampling.NEAREST).convert('RGB'))
        animation[0].save(R/f'Previews/Spikes_Room_{orientation}_2x.gif',save_all=True,
                          append_images=animation[1:],duration=durations,loop=0,disposal=2)
        animation[10].save(R/f'Previews/Spikes_Room_{orientation}_Active_2x.png')
    spec = dict(native_pixels_per_metre=32,unreal_pixels_per_unit=.32,
        tile_pixels=[32,32],trap=dict(frame_count=8,frame_pixels=[32,32],row_modules=11,
            phases=dict(warning=dict(seconds=.8,indices=[1,2],fps=10,loop=True),
                active=dict(seconds=.4,indices=[3,4,5,5,5,5,6,7],fps=20,loop=False),
                rest=dict(seconds=1.8,indices=[0],fps=1,loop=True)),
            source='Generated/Spikes_Animation_Raw_v2.png',shared_crop=[0,227,2170,498]),
        cliff=dict(native_pixels=[288,96],metres=[9,3],tile_grid=[9,3],animated=False,
            room_tile_origins=[[5,4],[5,10]],blocked=True),
        runtime_scope='Artwork assets only. Existing gameplay Blueprints and room rules preserved.',
        preview_scope='Offline tile-coordinate composites, not gameplay screenshots.')
    (R/'asset_spec.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
    print('TRAP_CLIFF_ART_BUILT',json.dumps(spec,ensure_ascii=False))


if __name__ == '__main__':
    build()
