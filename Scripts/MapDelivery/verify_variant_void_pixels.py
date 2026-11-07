"""Cliff effects stay visible; wall/exterior effects remain visually masked."""
from pathlib import Path
import json
import numpy as np
from PIL import Image

P=Path(__file__).resolve().parents[2];O=P/'Saved/RoomVariantMapFix_20261107'
reports=[]
reference=np.asarray(Image.open(O/'before_Void_Clean.png').convert('RGB')).astype(np.int16)
for tag in ['before','after']:
    clean,opened,masked=[np.asarray(Image.open(O/(tag+'_Void_'+name+'.png')).convert('RGB')).astype(np.int16) for name in ['Clean','Open','Masked']]
    assert clean.shape==opened.shape==masked.shape
    assert clean.shape==reference.shape
    # The physical region stays fixed when the black placeholder receives its
    # cliff artwork. Keep the original void ROI rather than testing art colour.
    black=np.max(reference,axis=2)<=3
    # Erode the ROI so anti-aliased boundary pixels cannot pollute the mask.
    for _ in range(3):
        black=black & np.roll(black,1,0)&np.roll(black,-1,0)&np.roll(black,1,1)&np.roll(black,-1,1)
    floor=(clean[:,:,0]>45)&(clean[:,:,0]<170)&(clean[:,:,1]>45)&(clean[:,:,1]<170)&(clean[:,:,2]<130)
    def red(im):
        delta=im-clean
        return (delta[:,:,0]>20)&(delta[:,:,0]-delta[:,:,1]>25)&(delta[:,:,0]-delta[:,:,2]>25)
    ro,rm=red(opened),red(masked)
    reports.append(dict(tag=tag,black_open=int((ro&black).sum()),black_masked=int((rm&black).sum()),
                        floor_open=int((ro&floor).sum()),floor_masked=int((rm&floor).sum())))
before,after=reports
assert before['black_masked']>20,('Baseline must reproduce visible telegraph inside black void',before)
assert after['black_open']>20 and after['black_masked']>=after['black_open']*.95,('Floor-height cliff must show telegraph',after)
assert after['floor_masked']>20,('Walkable floor must still show telegraph',after)
clean,opened,masked=[np.asarray(Image.open(O/('after_Wall_'+name+'.png')).convert('RGB')).astype(np.int16) for name in ['Clean','Open','Masked']]
black=np.max(clean,axis=2)<=3
for _ in range(3):
    black=black & np.roll(black,1,0)&np.roll(black,-1,0)&np.roll(black,1,1)&np.roll(black,-1,1)
def wall_red(im):
    delta=im-clean
    return (delta[:,:,0]>20)&(delta[:,:,0]-delta[:,:,1]>25)&(delta[:,:,0]-delta[:,:,2]>25)
outside_open=int((wall_red(opened)&black).sum());outside_masked=int((wall_red(masked)&black).sum())
assert outside_open>20 and outside_masked<=3,('Exterior must still hide effects',outside_open,outside_masked)
result=dict(success=True,results=reports,exterior=dict(open=outside_open,masked=outside_masked))
(O/'pixel-verification.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result))
