"""Lossless alpha cropping/sheet packing of approved source renders. Requires Pillow."""
import json,math,hashlib
from pathlib import Path
from PIL import Image
P=Path(__file__).resolve().parents[2]
ROOT=P/'Saved/WeaponRework063_20261115/WindFrames'
OUT=ROOT.parent/'WindSheets';OUT.mkdir(exist_ok=True)
manifest=json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'));rows=[]
mapping={'A':1,'AA':2,'AAA':3,'1S':11,'A1S':12,'AA1S':13}
for meta in manifest['rows']:
    name=meta['clip']['id'];events=meta['events'];starts=[e['start'] for e in events if isinstance(e.get('start'),(int,float))];ends=[e['end'] for e in events if isinstance(e.get('end'),(int,float))]
    images=[Image.open(ROOT/name/(str(i).zfill(3)+'.png')).convert('RGBA') for i in range(meta['frames'])]
    first=max(0,math.floor(meta['primaryStart']*30)) if math.isfinite(meta.get('primaryStart',float('inf'))) else next(i for i,a in enumerate(images) if a.getbbox())
    last=max(i for i,a in enumerate(images) if a.getbbox());images=images[first:last+1]
    boxes=[a.getchannel('A').getbbox() for a in images];boxes=[b for b in boxes if b]
    box=(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes));w,h=box[2]-box[0],box[3]-box[1]
    sheet=Image.new('RGBA',(w*8,h*math.ceil(len(images)/8)))
    for i,a in enumerate(images):sheet.paste(a.crop(box),((i%8)*w,(i//8)*h))
    sheet.save(OUT/(name+'.png'))
    anchor=meta.get('anchor',[160,160]);anchor=anchor if anchor and all(isinstance(x,(int,float)) for x in anchor) else [160,160]
    rows.append(dict(id=name,pattern=mapping[name],sheet=name+'.png',frames=len(images),cell=[w,h],pivot=[anchor[0]-box[0],anchor[1]-box[1]],sourceFirst=first/30,generationSeconds=max(.01,max(ends)-first/30) if ends else .2,fps=30,sourceBounds=box,sha256=hashlib.sha256((OUT/(name+'.png')).read_bytes()).hexdigest()))
    print(name,len(images),box,rows[-1]['generationSeconds'])
(OUT/'manifest.json').write_text(json.dumps(dict(source=manifest['source'],rows=rows),ensure_ascii=False,indent=2),encoding='utf-8')
