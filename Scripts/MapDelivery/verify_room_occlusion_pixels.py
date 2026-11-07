"""Assert visual clipping using paired real-telegraph PIE screenshots."""
from pathlib import Path
import json,numpy as np
from PIL import Image
P=Path(__file__).resolve().parents[2];O=P/'Saved/MapOcclusion_20261105';cases=json.loads((O/'visual_cases.json').read_text(encoding='utf-8'));result=[]
for c in cases:
 if 'case' not in c:continue
 name=c['case'];imgs=[np.array(Image.open(O/f'{name}_{suffix}.png').convert('RGB')).astype('int16') for suffix in ['Clean','Before','After']];clean,before,after=imgs;hh,ww=clean.shape[:2]
 if before.shape!=clean.shape or after.shape!=clean.shape:
  result.append({'case':name,'ok':False,'error':'captured viewports differ'});continue
 viewport=c['viewport'];ox=(ww-viewport[0])/2;oy=hh-viewport[1]-ox
 pts=np.array(c['corners'])+np.array([ox,oy]);left,top=pts.min(axis=0);right,bottom=pts.max(axis=0);yy,xx=np.mgrid[:hh,:ww]
 outside=(xx<left-6)|(xx>right+6)|(yy<top-6)|(yy>bottom+6)
 # Animated HP text is screen HUD, not a world telegraph. Exclude its fixed area.
 outside &= ~((xx<460)&(yy<300))
 def red(img):
  delta=img-clean;return (delta[:,:,0]>20)&((delta[:,:,0]-delta[:,:,1])>25)&((delta[:,:,0]-delta[:,:,2])>25)
 rb,ra=red(before),red(after);sx=(right-left)/(c['width']*100);sy=(bottom-top)/(c['height']*100)
 north=350 if c['room'] in ['Shop','Evolution','Shrine'] else 150
 inside=(xx>left+150*sx)&(xx<right-150*sx)&(yy>top+north*sy)&(yy<bottom-150*sy)
 border=(xx>left+6)&(xx<right-6)&(yy>top+6)&(yy<bottom-6)&((xx<left+90*sx)|(xx>right-90*sx)|(yy<top+90*sy)|(yy>bottom-90*sy))
 # Door passage pixels remain visible; only solid wall sections are compared.
 border &= ~((((xx<left+110*sx)|(xx>right-110*sx))&(abs(yy-(top+bottom)/2)<160*sy))|(((yy<top+110*sy)|(yy>bottom-110*sy))&(abs(xx-(left+right)/2)<160*sx)))
 counts={'outside_before':int((rb&outside).sum()),'outside_after':int((ra&outside).sum()),'floor_before':int((rb&inside).sum()),'floor_after':int((ra&inside).sum()),'wall_before':int((rb&border).sum()),'wall_after':int((ra&border).sum())}
 ok=counts['outside_after']==0
 if c['shape']!='Water':ok &= counts['outside_before']>20
 ok &= counts['floor_before']>20 and counts['floor_after']>=counts['floor_before']*.95
 if c['room'] in ['Normal','Boss'] and c['shape']=='Circle':ok &= counts['wall_before']>20 and counts['wall_after']<=3
 result.append(dict(case=name,ok=bool(ok),**counts))
summary={'success':bool(result) and all(v['ok'] for v in result),'cases':len(result),'results':result};(O/'pixel_verify.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary));assert summary['success']
