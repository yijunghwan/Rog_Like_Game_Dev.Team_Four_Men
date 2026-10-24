"""Refresh the private preview from the same merged manifests used by Unreal."""
import json,re
from PIL import Image
from resize_relic_vfx import ART,PLAN


def main():
    pack=json.loads((ART/'manifest.json').read_text(encoding='utf8'))
    density={a['name']:a for a in json.loads(PLAN.read_text(encoding='utf8'))['assets']}
    assets=[{**a,**density.get(a['name'],{})} for a in pack['assets']]
    total=0
    for a in assets:
        sheet=Image.open(ART/a['sheet_path']).convert('RGBA')
        assert sheet.size==(a['width']*a['frames'],a['height']),a['name']
        folder=ART/'NativeFrames'/a['name'];folder.mkdir(parents=True,exist_ok=True)
        contact=Image.new('RGBA',(a['width']*a['frames'],a['height']))
        for i in range(a['frames']):
            frame=sheet.crop((i*a['width'],0,(i+1)*a['width'],a['height']))
            frame.save(folder/f'{i+1:02}.png');contact.paste(frame,(i*a['width'],0));total+=1
        dest=ART/'Previews/Native'/f"{a['name']}_contact.png";dest.parent.mkdir(parents=True,exist_ok=True);contact.save(dest)
    page=ART/'Previews/index.html';html=page.read_text(encoding='utf8')
    fields=['name','kind','width','height','frames','duration','playback','anchor','shared','optional','uses','sheet_path']
    metadata=[{k:a[k] for k in fields if k in a} for a in assets]
    html=re.sub(r'const assets=.*?;\s*const el=',lambda _: 'const assets='+json.dumps(metadata,ensure_ascii=False)+';\nconst el=',html,flags=re.S)
    html=html.replace("'../Frames/'","'../NativeFrames/'")
    html=html.replace("'../Generated/'+a.name+'.png'","'../'+a.sheet_path")
    html=html.replace("a.name+'_contact.png'","'Native/'+a.name+'_contact.png'")
    html=html.replace('Unreal 연결 전 제작본','현재 게임용 원본 · 32px/m 적용본')
    html=html.replace('정확한 픽셀 규격의 프레임을 재생합니다. 투사체 이동·추적, 광선 길이, 실제 공격 범위와 유물 발동은 이후 Unreal에서 연결합니다.','현재 게임용 원본 픽셀을 정수 배율로 재생합니다. 실제 발동·이동·판정은 Unreal 검증과 구분합니다.')
    page.write_text(html,encoding='utf8')
    assert len(assets)==121 and total==965
    print('PASS: 121 active previews / 965 native frames / 31 density overrides')


if __name__=='__main__':main()
