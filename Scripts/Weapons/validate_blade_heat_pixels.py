"""Compare native-aligned GPU renders; run with the bundled Python/Pillow runtime."""
import json
from pathlib import Path
from PIL import Image
P=Path(__file__).resolve().parents[2];OUT=P/'Saved/BladeHeat_20261030';ART=P/'ArtSource/Items/Weapons/Excalibur/Excalibur_Art_Pack_20261017'
FILES=[('Excalibur',ART/'01_OriginalSprites/Excalibur/excalibur_v18_wide_fuller_32x64.png'),('Caliburn',ART/'04_RelatedWeapons/caliburn_v19_white_center_32x64.png'),('SealedCaliburn',ART/'04_RelatedWeapons/sealed_caliburn_v03_caliburn_palette_32x64.png')]
def sample(im,p):x,y=p;return im.getpixel((x*10+5,(63-y)*10+5))[:3]
def delta(a,b):return max(abs(x-y) for x,y in zip(a,b))
R={'success':True,'weapons':[]}
for key,path in FILES:
    source=Image.open(path).convert('RGBA');occupied=[(x,y) for y in range(64) for x in range(32) if source.getpixel((x,y))[3]>0]
    guard=[p for p in occupied if 13<=p[1]<=20 and not(p[1]>=20 and 11<=p[0]<=20)];handle=[p for p in occupied if p[1]<13];blade=[p for p in occupied if p[1]>=20 and 11<=p[0]<=20]
    imgs={(version,heat):Image.open(OUT/version/(key+'_'+heat+'.png')).convert('RGB') for version in ['Before','After'] for heat in ['cold','hot']}
    changes=lambda version,points:[p for p in points if delta(sample(imgs[version,'cold'],p),sample(imgs[version,'hot'],p))>2]
    before_guard=changes('Before',guard);after_guard=changes('After',guard);after_handle=changes('After',handle);before_blade=changes('Before',blade);after_blade=changes('After',blade)
    cold_diff=[p for p in occupied if delta(sample(imgs['Before','cold'],p),sample(imgs['After','cold'],p))>2]
    blade_diff=[p for p in blade if delta(sample(imgs['Before','hot'],p),sample(imgs['After','hot'],p))>2]
    row=dict(weapon=key,guard_pixels_before=before_guard,guard_pixels_after=after_guard,handle_pixels_after=after_handle,heated_blade_pixels_before=len(before_blade),heated_blade_pixels_after=len(after_blade),cold_differences=cold_diff,blade_heat_differences=blade_diff)
    # Excalibur's gold guard was already excluded by the original color test.
    expected_guard_before=0 if key=='Excalibur' else 8
    row['passed']=len(before_guard)==expected_guard_before and not after_guard and not after_handle and len(after_blade)>0 and len(after_blade)==len(before_blade) and not cold_diff and not blade_diff
    R['weapons'].append(row);R['success']=R['success'] and row['passed']
(OUT/'pixel_validation.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps({'success':R['success'],'weapons':[{k:(len(v) if isinstance(v,list) else v) for k,v in row.items()} for row in R['weapons']]},ensure_ascii=False,indent=2))
assert R['success']
