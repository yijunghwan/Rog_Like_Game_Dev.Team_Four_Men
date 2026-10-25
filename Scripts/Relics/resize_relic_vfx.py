"""Resample approved high-resolution masters, never enlarge the small game strips.

Original art stays private and unchanged. Output is a separate ArtSource folder.
"""
import hashlib,json,math
from pathlib import Path
from PIL import Image,ImageChops,ImageDraw

ROOT=Path(__file__).resolve().parents[2]
ART=ROOT/'ArtSource/Items/Relics/VFX'
PLAN=ROOT/'Scripts/Relics/relic_vfx_density.json'
DIAMETERS={
    'N002':300,'N015':400,'N019':440,'N037':440,'N061':240,'N078':300,
    'N083':300,'N084':360,'N088':500,'N098':360,'N106':400,'N112':460,
    'N115':360,'N118':440,'N119':500,'N127':600,'N128':520,'N129':480,
    'N132':520,'S01_2':360,'S05_3':440,'S09_4':400,'S11_2':360}
# Largest existing segment/ray lengths; runtime material also handles shorter lengths.
LINES={'N008':(250,32),'N009':(650,60),'N086':(250,32),
       'N102':(600,32),'N113':(300,32),'N120':(700,20),'S04_2':(250,32)}

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def raster(raw,asset,width,height,endpoint_fit=False):
    """Preserve legacy rasters exactly; opt-in lines fit the actual endpoints."""
    count=asset['frames'];columns=asset.get('source_columns',count)
    rows=math.ceil(count/columns)
    slots=[raw.crop((round(i%columns*raw.width/columns),round(i//columns*raw.height/rows),
                    round((i%columns+1)*raw.width/columns),round((i//columns+1)*raw.height/rows))) for i in range(count)]
    if columns<count and asset.get('source_guides',True):
        for slot in slots:
            red,green,blue,alpha=slot.split()
            high=ImageChops.lighter(ImageChops.lighter(red,green),blue)
            low=ImageChops.darker(ImageChops.darker(red,green),blue)
            neutral=ImageChops.subtract(high,low).point(lambda x:255 if x<=6 else 0)
            shade=red.point(lambda x:255 if 40<=x<=220 else 0)
            geometry=Image.new('L',slot.size);draw=ImageDraw.Draw(geometry)
            for ratio in (10/320,64/320,255/320,309/320):
                x,y=round(slot.width*ratio),round(slot.height*ratio)
                draw.line((x,0,x,slot.height-1),fill=255,width=3)
                draw.line((0,y,slot.width-1,y),fill=255,width=3)
            x,y=slot.width//2,slot.height//2
            draw.line((x-7,y,x+7,y),fill=255,width=3);draw.line((x,y-7,x,y+7),fill=255,width=3)
            guide=ImageChops.multiply(ImageChops.multiply(neutral,shade),geometry)
            slot.putalpha(ImageChops.multiply(alpha,ImageChops.invert(guide)))
    clear=asset['playback']=='1회' and asset['kind'] not in ('보호막 생성','발동 예고 표식')
    bounds=[s.getchannel('A').point(lambda a:255 if a>=128 else 0).getbbox() for s in slots[:count-int(clear)]]
    occupied=[(s,b) for s,b in zip(slots,bounds) if b]
    assert occupied,asset['name']
    top,bottom=min(b[1] for _,b in occupied),max(b[3] for _,b in occupied)
    extent=max(max(s.width/2-b[0],b[2]-s.width/2) for s,b in occupied)
    old_scale=min((asset['width']-4)/max(1,2*extent),(asset['height']-4)/max(1,bottom-top))
    sx,sy=old_scale*width/asset['width'],old_scale*height/asset['height']
    if endpoint_fit:sy=(height-2)/max(1,bottom-top)
    palette=raw.convert('RGB').quantize(colors=16,method=Image.Quantize.MEDIANCUT)
    frames=[]
    for i,slot in enumerate(slots):
        if clear and i==count-1:frame=Image.new('RGBA',(width,height))
        else:
            centre=slot.width/2
            if endpoint_fit:
                box=slot.getchannel('A').point(lambda a:255 if a>=128 else 0).getbbox()
                sx=(width-4)/max(1,box[2]-box[0]);centre=(box[0]+box[2])/2
            affine=(1/sx,0,centre-width/(2*sx),0,1/sy,(top+bottom)/2-height/(2*sy))
            frame=slot.transform((width,height),Image.Transform.AFFINE,affine,resample=Image.Resampling.NEAREST)
            alpha=frame.getchannel('A').point(lambda a:255 if a>=128 else 0)
            if asset['name']=='FX_S11_2_area' and 2<=i<=4:
                ImageDraw.Draw(alpha).rectangle((round(width*29/64),round(height*29/64),round(width*35/64),round(height*35/64)),fill=0)
            frame=frame.convert('RGB').quantize(palette=palette,dither=Image.Dither.NONE).convert('RGBA')
            frame.putalpha(alpha);frame.paste((0,0,0,0),mask=alpha.point(lambda a:255-a))
        if asset.get('mirror_x'):frame=frame.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if endpoint_fit and frame.getbbox():
            box=frame.getbbox()
            span=frame.crop((box[0],0,box[2],height)).resize((width-4,height),Image.Resampling.NEAREST)
            frame=Image.new('RGBA',(width,height));frame.paste(span,(2,0))
        frames.append(frame)
    sheet=Image.new('RGBA',(width*count,height))
    for i,frame in enumerate(frames):sheet.paste(frame,(i*width,0))
    assert set(sheet.getchannel('A').get_flattened_data())<={0,255}
    assert all(f.getchannel('A').getbbox() for f in frames[:count-int(clear)])
    if clear:assert frames[-1].getchannel('A').getbbox() is None
    return sheet,frames

def main():
    source=json.loads((ART/'manifest.json').read_text(encoding='utf8'))
    prior=json.loads(PLAN.read_text(encoding='utf8')) if PLAN.exists() else None
    # The approved master layout is also stored in the private pack manifest.
    records=[];previews=[]
    for asset in source['assets']:
        kind=asset['kind'];key=asset['name'][3:].rsplit('_',1)[0]
        if kind in ('광역 파동','지속 장판 루프','발동 예고 표식'):
            cm=[DIAMETERS[key]]*2
        elif kind in ('직선 광선','연쇄 연결광'):cm=list(LINES[key])
        else:continue
        width,height=[max(1,math.floor(x*.32+.5)) for x in cm]
        raw_path=ART/asset['selected_raw_path'];before=digest(raw_path)
        raw=Image.open(raw_path).convert('RGBA')
        assert before==asset['selected_raw_sha256'],'Master changed '+asset['name']
        original,_=raster(raw,asset,asset['width'],asset['height'])
        assert original.tobytes()==Image.open(ART/asset['sheet_path']).convert('RGBA').tobytes(),'Approved crop/palette changed '+asset['name']
        line=kind in ('직선 광선','연쇄 연결광')
        # Fit the actual endpoints independently; tall sparks must not shorten the link.
        sheet,frames=raster(raw,asset,width,height,endpoint_fit=line)
        dest=ART/'Density32'/(asset['name']+'.png');dest.parent.mkdir(parents=True,exist_ok=True);sheet.save(dest)
        assert digest(raw_path)==before
        records.append(dict(name=asset['name'],width=width,height=height,world_cm=cm,
                            variable_length=line,
                            sheet_path=dest.relative_to(ART).as_posix(),sheet_sha256=digest(dest),
                            master_sha256=before,**({'raster_revision':'endpoint-fit-v3'} if line else {})))
        if kind=='지속 장판 루프':previews.append((asset,frames))
    assert len(records)==31
    PLAN.write_text(json.dumps(dict(pixels_per_metre=32,assets=records),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    out=ROOT/'Saved/Relics/density32_20261016';out.mkdir(parents=True,exist_ok=True)
    board=Image.new('RGB',(1050,260*len(previews)),'#262c35');draw=ImageDraw.Draw(board)
    for row,(asset,frames) in enumerate(previews):
        draw.text((8,row*260+4),asset['name']+' '+str(frames[0].size),fill='white')
        for col in range(5):board.paste(frames[col],(8+col*205,row*260+25),frames[col])
    board.save(out/'fields_native.png')
    print('Prepared 31 strips from untouched AI masters; frames',sum(a['frames'] for a in source['assets'] if a['name'] in {r['name'] for r in records}))
    if prior:
        old={r['name']:r for r in prior['assets']}
        for row in records:
            previous=old[row['name']]
            if all(previous.get(k)==row.get(k) for k in ['width','height','world_cm','master_sha256','raster_revision']):assert previous==row,'Non-deterministic re-extraction'

if __name__=='__main__':main()
