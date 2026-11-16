"""Lossless conversion of approved phase renders; no invented image content."""
import json,math,hashlib
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parents[2]/'Saved/WeaponRework063_20261115/PhaseFrames'
out=root.parent/'PhaseSheets';out.mkdir(exist_ok=True)
data=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
for r in data['rows']:
 images=[Image.open(root/r['id']/(str(i).zfill(3)+'.png')).convert('RGBA') for i in range(r['frames'])]
 boxes=[a.getchannel('A').getbbox() for a in images];boxes=[b for b in boxes if b];assert boxes,r['id']
 box=(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes));w,h=box[2]-box[0],box[3]-box[1]
 sheet=Image.new('RGBA',(w*8,h*math.ceil(len(images)/8)))
 for i,a in enumerate(images):sheet.paste(a.crop(box),((i%8)*w,(i//8)*h))
 file=out/(r['id']+'.png');sheet.save(file);r.update(cell=[w,h],pivot=[320-box[0],320-box[1]],sheet=file.name,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
 print(r['id'],r['frames'],[w,h])
(out/'manifest.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
