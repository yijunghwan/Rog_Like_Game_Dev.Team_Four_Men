"""Prepare independent generated32px panels, changing only one-pixel joining edges."""
from pathlib import Path
import json,shutil
from PIL import Image,ImageDraw
P=Path(__file__).resolve().parents[2];R=P/'ArtSource/Production/20261115/Shrine_Terrain_Redraw_v5'
D=R/'AuthoredTiles';D.mkdir(exist_ok=True);NN=Image.Resampling.NEAREST
gen=json.loads((R/'generation.json').read_text(encoding='utf-8'))
for name,entry in gen['terrain_assets'].items():
    raw=R/'RawTerrain'/(name+'.png')
    if not raw.exists():raw.parent.mkdir(exist_ok=True);shutil.copyfile(entry['generated_path'],raw)
    im=Image.open(raw).convert('RGBA')
    if name=='Moss':
        bb=im.getchannel('A').getbbox();assert bb;im=im.crop(bb);im.thumbnail((24,18),NN)
    else:im=im.resize((32,32),NN)
    (R/'NativeTerrain').mkdir(exist_ok=True);im.save(R/'NativeTerrain'/(name+'.png'))
def mean(colors):return tuple(round(sum(c[i] for c in colors)/len(colors)) for i in range(3))+(255,)
def native(name):return Image.open(R/'NativeTerrain'/(name+'.png')).convert('RGBA')
floors={};moss=native('Moss')
for row in range(8):
    for col in range(8):
        im=native(f'Floor_{row%2}_{col%2}')
        if (row//2+col//2)%2:im=im.transpose(Image.Transpose.ROTATE_180)
        if row//4%2:im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if col//4%2:im=im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        if (row,col) in [(0,4),(3,6),(6,1),(7,7)]:im.alpha_composite(moss,(4,8))
        floors[row,col]=im
before={k:v.copy() for k,v in floors.items()}
for row in range(8):
    for col in range(8):
        a=floors[row,col];right=floors[row,(col+1)%8];below=floors[(row+1)%8,col]
        for i in range(1,31):
            c=mean([before[row,col].getpixel((31,i)),before[row,(col+1)%8].getpixel((0,i))]);a.putpixel((31,i),c);right.putpixel((0,i),c)
            c=mean([before[row,col].getpixel((i,31)),before[(row+1)%8,col].getpixel((i,0))]);a.putpixel((i,31),c);below.putpixel((i,0),c)
        touching=[((row,col),(31,31)),((row,(col+1)%8),(0,31)),(((row+1)%8,col),(31,0)),(((row+1)%8,(col+1)%8),(0,0))]
        c=mean([before[k].getpixel(pt) for k,pt in touching])
        for k,pt in touching:floors[k].putpixel(pt,c)
proof=[];preservation=[]
for k,im in floors.items():
    assert all(im.getpixel((x,y))==before[k].getpixel((x,y)) for y in range(1,31) for x in range(1,31)),k
    changed=sum(im.getpixel((x,y))!=before[k].getpixel((x,y)) for y in range(32) for x in range(32));assert changed<=124
    preservation.append({'name':f'Floor_{k[0]}_{k[1]}','changed_pixels':changed,'interior_unchanged':True})
    im.save(D/f'Floor_{k[0]}_{k[1]}.png')
for row in range(8):
    for col in range(8):
        a=floors[row,col];b=floors[row,(col+1)%8];c=floors[(row+1)%8,col]
        assert all(a.getpixel((31,i))==b.getpixel((0,i)) and a.getpixel((i,31))==c.getpixel((i,0)) for i in range(32))
wall=native('WallA');profile=[mean([wall.getpixel((0,y)),wall.getpixel((31,y))]) for y in range(32)]
for name in ['WallA','WallB','CornerNW','DoorEndN']:
    source=native('WallA' if name=='WallB' else name)
    if name=='WallB':source=source.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    im=source.copy()
    for i in range(32):
        if name=='CornerNW':im.putpixel((31,i),profile[i]);im.putpixel((i,31),profile[i])
        else:im.putpixel((0,i),profile[i]);im.putpixel((31,i),profile[i])
    assert all(im.getpixel((x,y))==source.getpixel((x,y)) for y in range(1,31) for x in range(1,31)),name
    changed=sum(im.getpixel((x,y))!=source.getpixel((x,y)) for y in range(32) for x in range(32));assert changed<=64
    preservation.append({'name':name,'changed_pixels':changed,'interior_unchanged':True});im.save(D/(name+'.png'))
for name in ['Floor_0_0','Floor_0_1','Floor_1_0','Floor_1_1','WallA','CornerNW','DoorEndN']:
    a=native(name);b=Image.open(D/(name+'.png'));proof.append((name,a,b))
sheet=Image.new('RGBA',(640,len(proof)*180),'#332c26');d=ImageDraw.Draw(sheet)
for i,(name,a,b) in enumerate(proof):
    d.text((2,i*180+4),name,fill='white');sheet.alpha_composite(a.resize((160,160),NN),(150,i*180));sheet.alpha_composite(b.resize((160,160),NN),(370,i*180))
    d.text((150,i*180+162),'native',fill='white');d.text((370,i*180+162),'joined',fill='white')
sheet.save(R/'Previews/Native_vs_Joined_5x.png')
(R/'preservation.json').write_text(json.dumps({'success':True,'interior_30x30_preserved':True,'quantization':False,'smoothing_filter':False,'flat_body_overwrite':False,'whole_room_sliced':False,'floor_edge_pairs':128,'tiles':preservation},indent=2),encoding='utf-8')
print('NATIVE TERRAIN READY:64floor/4wall sources; interior900pixels preserved per tile')
