"""Derive render-only wall masks from current room rasters; no new room design."""
from pathlib import Path
import json,shutil
import numpy as np
from PIL import Image
P=Path(__file__).resolve().parents[2];O=P/'Saved/MapOcclusion_20261105';R=P/'ArtSource/Production/20261105/MapOcclusion'
R.mkdir(parents=True,exist_ok=True);(R/'Sources').mkdir(exist_ok=True);(R/'Atlases').mkdir(exist_ok=True)
M=json.loads((P/'ArtSource/Production/20261105/FacilityRooms_ReviewFix_v2/Layout/manifest.json').read_text(encoding='utf-8'))
spec=O/'sources.json'
sources=json.loads(spec.read_text()) if spec.exists() else json.loads((R/'manifest.json').read_text(encoding='utf-8'))['sources'];output=[]
for s in sources:
 src=Path(s['texture']);dest=R/'Sources'/src.name
 if not dest.exists():shutil.copy2(src,dest)
 a=np.array(Image.open(dest).convert('RGBA'));result=np.zeros_like(a)
 left,top,right,bottom=s['margin'];sx,sy=s['spacing'];columns=(a.shape[1]-left-right+sx)//(32+sx)
 name=s['name'];room=name.split('_')[0];kind=name.split('_')[-1]
 if room in ['Shop','Evolution','Shrine']:
  d=next(v for v in M['rooms'].values() if v['room']==room);north={'Shop':110,'Evolution':94,'Shrine':66}[room]
  records=d['closed_tiles'] if kind=='Closed' else d['tiles']
 for i in range(min(s['count'],columns*((a.shape[0]-top-bottom+sy)//(32+sy)))):
  px=left+(i%columns)*(32+sx);py=top+(i//columns)*(32+sy);tile=a[py:py+32,px:px+32].copy();mask=np.zeros((32,32),dtype=bool)
  if name=='General':mask[:]=i>=4
  elif name=='Door':mask[:]=i%8<7
  elif kind=='Runtime' and i<32:mask[:]=True
  else:
   index=i-32 if kind=='Runtime' else i
   if index<225:
    t=records[index];x,y=t['x']*32,t['y']*32
    for x0,y0,x1,y1 in t['collision_rects']:mask[y0:y1,x0:x1]=True
    yy,xx=np.mgrid[y:y+32,x:x+32];mask &= (xx<32)|(xx>=448)|(yy<north)|(yy>=448)
    # Source cells are rotated clockwise for the XY camera.
    mask=np.rot90(mask,-1)
  if name in ['General','Door']:mask &= tile[:,:,3]>=128
  tile[tile[:,:,3]<128,:3]=0;tile[:,:,3]=mask.astype('uint8')*255;tile[~mask]=0
  # Match the existing 2px extrusion where the source atlas has gutters.
  if left==2 and sx==4:
   pad=np.pad(tile,((2,2),(2,2),(0,0)),mode='edge');result[py-2:py+34,px-2:px+34]=pad
  else:result[py:py+32,px:px+32]=tile
 file=R/'Atlases'/f'{name}.png';Image.fromarray(result).save(file)
 output.append(dict(s,file=file.relative_to(R).as_posix(),destination='/Game/Game/Maps/Rendering/TS_Occlusion_'+name))
Image.new('RGBA',(32,32),(0,0,0,255)).save(R/'Atlases/Black32.png')
(R/'manifest.json').write_text(json.dumps({'tile_px':32,'tile_cm':100,'height_cm':200,'padding_tiles':16,'sources':output},indent=2),encoding='utf-8')
print('OCCLUSION_MASKS',len(output),'black32',True)
