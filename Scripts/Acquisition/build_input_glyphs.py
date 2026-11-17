"""Native pixel UI key hints; no antialiasing or font fallback for mouse/Shift."""
from pathlib import Path
import json
from PIL import Image,ImageDraw
P=Path(__file__).resolve().parents[2];O=P/'ArtSource/UI/InputHints_20261117'
COLORS={'edge':'#172126','dim':'#879397','light':'#E9E5D6'}
def build():
    O.mkdir(parents=True,exist_ok=True);images={}
    for side in ('left','right'):
        im=Image.new('RGBA',(16,12));d=ImageDraw.Draw(im)
        d.polygon([(5,0),(10,0),(12,2),(12,9),(10,11),(5,11),(3,9),(3,2)],fill=COLORS['edge'])
        d.polygon([(5,1),(10,1),(11,2),(11,9),(10,10),(5,10),(4,9),(4,2)],fill=COLORS['dim'])
        d.line((8,1,8,5),fill=COLORS['edge']);d.line((4,5,11,5),fill=COLORS['edge'])
        d.rectangle((4 if side=='left' else 9,2,7 if side=='left' else 11,4),fill=COLORS['light'])
        images['mouse.'+side]=im
    # L/R are real UMG text using the same font as Q/E/R, not hand-drawn pixels.
    for side in ['left','right']:
        points=set()
        for y,row in enumerate(['0001000','0011100','0111110','1111111','0011100','0011100','0011100','0011100']):
            points|={(1+x,1+y) for x,c in enumerate(row) if c=='1'}
        im=Image.new('RGBA',(16,12))
        for x,y in points:
            for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]:
                if (x+dx,y+dy) not in points and 0<=x+dx<16 and 0<=y+dy<12:im.putpixel((x+dx,y+dy),tuple(bytes.fromhex(COLORS['edge'][1:]))+(255,))
        for x,y in points:im.putpixel((x,y),tuple(bytes.fromhex(COLORS['light'][1:]))+(255,))
        images['shift.'+side]=im
    for key,im in images.items():
        im.save(O/(key+'.png'));palette={tuple(bytes.fromhex(v[1:]))+(255,):k for k,v in COLORS.items()}
        rows=[[palette.get(im.getpixel((x,y)),'transparent') for x in range(16)] for y in range(12)]
        (O/(key+'.json')).write_text(json.dumps(dict(size=[16,12],palette=COLORS,rows=rows),indent=2),encoding='utf-8')
    review=Image.new('RGB',(4*144,128),'#222A2C')
    for idx,(key,im) in enumerate(images.items()):
        review.paste(im.resize((128,96),Image.Resampling.NEAREST),(idx*144+8,8),im.resize((128,96),Image.Resampling.NEAREST))
        ImageDraw.Draw(review).text((idx*144+10,110),key,fill='#E9E5D6')
    review.save(O/'Review.png')
    print('Created four native 16x12 input hints:',O)
if __name__=='__main__':build()
