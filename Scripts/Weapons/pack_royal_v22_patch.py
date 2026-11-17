"""Pack approved rendered royal layers into bounded pixel atlases."""
from pathlib import Path
from PIL import Image
import json,math
P=Path(__file__).resolve().parents[2];D=P/'Saved/XPresentationPatch_20261116';src=json.loads((D/'Frames/manifest.json').read_text(encoding='utf-8'));out=D/'Sheets';out.mkdir(exist_ok=True);groups={**{'Knight'+str(i):r for i,r in enumerate(src['knights'])},'King':src['king'],'RecastCrown':src['crown']};result={'fps':30,'stageStarts':src['stageStarts'],'groups':{}}
for name,rows in groups.items():
 visible=[(i,r)for i,r in enumerate(rows)if r];cw=max(r['width']for _,r in visible)+2;ch=max(r['height']for _,r in visible)+2;cols=min(8,len(visible));capacity=cols*max(1,8192//ch);entries=[None]*len(rows);sheets=[]
 for start in range(0,len(visible),capacity):
  chunk=visible[start:start+capacity];sheet=Image.new('RGBA',(cols*cw,math.ceil(len(chunk)/cols)*ch));si=len(sheets)
  for j,(i,r)in enumerate(chunk):
   x=j%cols*cw+1;y=j//cols*ch+1;sheet.paste(Image.open(r['file']).convert('RGBA'),(x,y));entries[i]=dict(sheet=si,uv=[x,y],size=[r['width'],r['height']],pivot=[x+r['pivot'][0],y+r['pivot'][1]])
  f=out/(name+'_'+str(si)+'.png');sheet.save(f);sheets.append(str(f))
 result['groups'][name]=dict(sheets=sheets,frames=entries)
(out/'manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print('PACKED',sum(sum(r is not None for r in g['frames'])for g in result['groups'].values()))
