"""Host-side: install the approved v08 coordinate sources without regenerating art."""
from pathlib import Path
from PIL import Image
import json,shutil,hashlib
P=Path(__file__).resolve().parents[2];O=P/'Saved/UITonePatch_20261117'
S=P/'ArtSource/UI/StatIcons_20261117'
V=P.parent/'디자인_시안/UI_톤_비교_v08_테두리통일_20261117'
assert (O/'baseline.json').is_file()
review=json.loads((V/'outline_audit.json').read_text(encoding='utf-8'))
assert review['checked_count']==55 and review['final_over_one_pixel']==review['final_missing_outline']==0
A=S/'Approved_v08';A.mkdir(exist_ok=True)
for sub in ['PNG','PixelGrid']:
    (A/sub).mkdir(exist_ok=True)
    for f in (V/sub).glob('*'):shutil.copy2(f,A/sub/f.name)
for name in ['outline_audit.json','전체55종_테두리점검.png','검_테두리_수정전후.png']:
    shutil.copy2(V/name,A/name)
manifest=json.loads((S/'stat_manifest.json').read_text(encoding='utf-8'))
manifest.update(status='approved_v08_flat_inventory_palette_single_pixel_outline',approved_revision='v08',date='2026-11-17')
manifest['naming']['secondary']='세부 능력치'
manifest['display_note']='주요12·세부50. 그로기5종 UI 제외, 게임 스탯 ID와 그림은 보존. 골드는 기존 보상32px 원본을 공유.'
for e in manifest['entries']:
    key=e['key'];im=Image.open(A/'PNG'/(key+'.png')).convert('RGBA')
    grid=json.loads((A/'PixelGrid'/(key+'.json')).read_text(encoding='utf-8'))
    assert im.size==((32,32) if key=='Money' else (16,16))
    assert 2<=len({c for c in im.get_flattened_data() if c[3]})<=4
    assert set(im.getchannel('A').get_flattened_data())<={0,255}
    e.update(icon=f'Approved_v08/PNG/{key}.png',pixel_source=f'Approved_v08/PixelGrid/{key}.json',
             width=im.width,height=im.height,color_count=len(grid['palette']),palette=list(grid['palette'].values()),
             symbol_style='approved native pixel art; flat material colours; black single-pixel outline',
             sha256=hashlib.sha256((A/'PNG'/(key+'.png')).read_bytes()).hexdigest())
(S/'stat_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
builder='''"""Re-export approved native coordinates; never restroke or recolour them."""
from pathlib import Path
from PIL import Image
import json,hashlib,io
S=Path(__file__).resolve().parent
manifest=json.loads((S/'stat_manifest.json').read_text(encoding='utf-8'))
for e in manifest['entries']:
    g=json.loads((S/e['pixel_source']).read_text(encoding='utf-8'))
    im=Image.new('RGBA',(g['width'],g['height']))
    for y,row in enumerate(g['rows']):
        for x,c in enumerate(row):
            if c!='0':im.putpixel((x,y),tuple(bytes.fromhex(g['palette'][c][1:]))+(255,))
    if e['key']=='Money':
        im=Image.open(S.parent/'UI_Asset_Pack_20261102/08_ServiceIcons/Service_Money_32.png').convert('RGBA')
    encoded=io.BytesIO();im.save(encoded,format='PNG');data=encoded.getvalue()
    assert hashlib.sha256(data).hexdigest()==e['sha256'],e['key']
    (S/e['icon']).write_bytes(data)
print('Approved v08:55 native coordinate sources exported without shape/outline changes')
'''
(S/'build_approved.py').write_text(builder,encoding='utf-8')
legacy=S/'build_centered.py';code=legacy.read_text(encoding='utf-8')
marker='# Approved native coordinates take precedence over the historical centering recipe.\n'
if marker not in code:
    code="from pathlib import Path\nimport runpy\n"+marker+"if (Path(__file__).resolve().parent/'Approved_v08').is_dir():\n runpy.run_path(str(Path(__file__).resolve().parent/'build_approved.py'),run_name='__main__')\n raise SystemExit(0)\n"+code
    legacy.write_text(code,encoding='utf-8')
(S/'README.md').write_text('# 현재 적용 원본: Approved_v08\n\n최종 승인된 균일 재질색/검정1px 윤곽·직검 시안이다. 54종16×16, 골드1종은 기존 보상32×32. stat_manifest.json의 icon/pixel_source 경로가 현재본이며 인벤토리·설명 아이콘이 이 원본을 사용한다. 이전 PNG16/PixelGrid/SourceBase와 중심 정렬 판은 과거 원본으로 보존한다.\n\nbuild_approved.py는 승인된 좌표를 그대로 PNG로 내보낸다. build_centered.py도 현재 승인 좌표 내보내기로 연결되어 과거 도형/명암으로 되돌리지 않는다. Approved_v08의 전체판·전후판·outline_audit.json은 승인/테두리 점검 근거다. ArtSource는 Git 추가·외부 업로드 대상이 아니다.\n',encoding='utf-8')
H=P/'ArtSource/UI/HUDTone_20261117';H.mkdir(exist_ok=True)
frame=Image.new('RGBA',(3,3),(255,255,255,255));frame.putpixel((1,1),(255,255,255,0));frame.save(H/'ResourceOutline_3.png')
old_feather=Image.open(P/'ArtSource/UI/CompactHUD_20261117/HUD_Feather.png').convert('RGBA')
feather=Image.new('RGBA',old_feather.size,(17,26,34,0));feather.putalpha(old_feather.getchannel('A'));feather.save(H/'SkillFeather.png')
palette=dict(frame_srgb=[172,149,106,1],text_srgb=[222,212,174,1],navy_srgb=[17,26,34],empty_track_opacity=.35,label_opacity=.60,skill_track_opacity=.85)
(H/'palette.json').write_text(json.dumps(palette,indent=2),encoding='utf-8')
(H/'README.md').write_text('승인된 HUD 톤. ResourceOutline_3.png는 중앙만 투명한3×3 네이티브 테두리다. 9분할 여백1/3으로 표시해 바 길이가 바뀌어도 테두리가1픽셀이고 중앙을 가리지 않는다. 자원 글자칸은 무테 남색 바탕, 빈 트랙35%·스킬 트랙85%다. 버프/디버프의 의미색과 스킬 feather 범위는 기존대로 유지한다.\n',encoding='utf-8')
(O/'approved-art.json').write_text(json.dumps(dict(success=True,revision='v08',entries=[dict(key=e['key'],sha256=e['sha256'],source=e['icon']) for e in manifest['entries']]),indent=2),encoding='utf-8')
print('Installed approved coordinates and manifest:54 native icons + existing32px gold; HUD3x3 outline ready')
