"""Tiny approved colour lift, immutable black outlines; shift side text leaves art."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,hashlib,sys
P=Path(__file__).resolve().parents[2];O=P/'Saved/UIFollowup_20261117'
assert (O/'baseline.json').exists()
S=P/'ArtSource/UI/StatIcons_20261117';A=S/'Approved_v09'
for sub in ['PNG','PixelGrid']:(A/sub).mkdir(parents=True,exist_ok=True)
manifest=json.loads((S/'stat_manifest.json').read_text(encoding='utf-8'));audit=[]
for e in manifest['entries']:
    key=e['key'];old=Image.open(S/'Approved_v08/PNG'/(key+'.png')).convert('RGBA');new=old.copy()
    if key!='Money':
        for y in range(16):
            for x in range(16):
                c=old.getpixel((x,y))
                if c[3] and c[:3]!=(8,9,11):new.putpixel((x,y),tuple(v+3 for v in c[:3])+(c[3],))
        assert max(max(c[:3]) for c in new.get_flattened_data() if c[3])<=215
    assert old.getchannel('A').tobytes()==new.getchannel('A').tobytes()
    assert all((a==(8,9,11,255))==(b==(8,9,11,255)) for a,b in zip(old.get_flattened_data(),new.get_flattened_data()))
    palette=list(dict.fromkeys(c for c in new.get_flattened_data() if c[3]));codes={c:str(i+1) for i,c in enumerate(palette)}
    assert 2<=len(palette)<=4
    grid=dict(key=key,width=new.width,height=new.height,transparent='0',palette={codes[c]:'#'+bytes(c[:3]).hex().upper() for c in palette},
              rows=[''.join(codes[new.getpixel((x,y))] if new.getpixel((x,y))[3] else '0' for x in range(new.width)) for y in range(new.height)])
    new.save(A/'PNG'/(key+'.png'));(A/'PixelGrid'/(key+'.json')).write_text(json.dumps(grid,indent=2),encoding='utf-8')
    e.update(icon=f'Approved_v09/PNG/{key}.png',pixel_source=f'Approved_v09/PixelGrid/{key}.json',
             color_count=len(palette),palette=list(grid['palette'].values()),sha256=hashlib.sha256((A/'PNG'/(key+'.png')).read_bytes()).hexdigest())
    audit.append(dict(key=key,lift=0 if key=='Money' else 3,alpha_unchanged=True,black_outline_unchanged=True))
manifest.update(approved_revision='v09',status='approved_v08_shapes_plus_3_srgb_colour_lift')
(S/'stat_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
(A/'brightness_audit.json').write_text(json.dumps(dict(srgb_channel_lift=3,entries=audit),indent=2),encoding='utf-8')
(S/'README.md').write_text('# 현재 적용 원본: Approved_v09\n\nv08 승인 도형/검정1px 테두리/알파는 그대로이며 색면의 sRGB 채널만+3/255 밝게 했다. 최대 색채널215 이하·54종16px·각2~4색. 과거 밝은 원색으로 되돌리지 않으며 골드는 기존32px 보상 원본 그대로다. 이전 승인본v08과 PNG16/PixelGrid/SourceBase는 보존한다. stat_manifest.json의 경로가 현재본이고 build_approved.py/build_centered.py는 현재 좌표를 그대로 내보낸다.\n',encoding='utf-8')
F=P/'ArtSource/UI/UI_Asset_Pack_20261102/07_Fonts/Galmuri/Galmuri11.ttf'
review=Image.new('RGB',(900,260),'#111A22');d=ImageDraw.Draw(review)
d.text((14,10),'밝기 미세 조정 · 위: 기존 / 아래: 색면 +3',font=ImageFont.truetype(str(F),19),fill='#DED4AE')
for i,key in enumerate(['MaxHealth','MaxMana','MaxStamina','AttackPower','FireDefense','CriticalDamage','PhysicalDamageAmplification','PhysicalDamageReduction','PhysicalDamageTakenIncrease']):
    for j,folder in enumerate(['Approved_v08','Approved_v09']):
        im=Image.open(S/folder/'PNG'/(key+'.png')).convert('RGBA').resize((64,64),Image.Resampling.NEAREST)
        review.paste(im,(16+i*98,52+j*94),im)
review.save(A/'밝기_미세비교.png')
sys.path.insert(0,str(P/'Scripts/Acquisition'))
import build_input_glyphs
build_input_glyphs.build()
print('Art ready:54 icons RGB+3, black/alpha unchanged; original gold; arrow-only Shift glyphs')
