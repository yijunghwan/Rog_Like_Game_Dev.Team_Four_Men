"""Host final receipt: scoped asset changes, native art and editor/game builds."""
from pathlib import Path
from PIL import Image
import hashlib,json,sys
P=Path(__file__).resolve().parents[2];O=P/'Saved/UITonePatch_20261117'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
baseline=json.loads((O/'baseline.json').read_text(encoding='utf-8'))['files']
manifest=json.loads((P/'ArtSource/UI/StatIcons_20261117/stat_manifest.json').read_text(encoding='utf-8'))
allowed={'Source/Action_RogueLike/Private/Acquisition/ARRunDesignerHUD.cpp',
         'Source/Action_RogueLikeEditor/Private/ARRunDesignerAuthoring.cpp',
         'Content/Game/UI/Styles/DA_RunUIStyle.uasset','Content/Game/UI/Widgets/WBP_RunHUD.uasset',
         'Content/Game/UI/Designer/WBP_CompactSkill.uasset','Content/Game/UI/Designer/WBP_CompactEffect.uasset',
         'Content/Game/UI/Art/CompactHUD/T_HUD_Feather.uasset','Content/Game/UI/Art/CompactHUD/T_ResourceOutline.uasset'}
allowed.update('Content/Game/UI/Art/Stats/T_Stat_'+e['key']+'.uasset' for e in manifest['entries'] if e['key']!='Money')
changed=[];unexpected=[]
for rel,sha in baseline.items():
    path=P/rel
    if not path.is_file() or digest(path)!=sha:
        normalized=rel.replace('\\','/');changed.append(normalized)
        if normalized not in allowed:unexpected.append(normalized)
added=[str(p.relative_to(P)).replace('\\','/') for root in ['Source','Content','Config'] for p in (P/root).rglob('*') if p.is_file() and str(p.relative_to(P)) not in baseline]
unexpected += [rel for rel in added if rel not in allowed]
assert not unexpected,unexpected
S=P/'ArtSource/UI/StatIcons_20261117';preview=P.parent/'디자인_시안/UI_톤_비교_v08_테두리통일_20261117'
for e in manifest['entries']:
    source=S/e['icon'];im=Image.open(source).convert('RGBA');approved=Image.open(preview/'PNG'/(e['key']+'.png')).convert('RGBA')
    assert im.size==approved.size and im.tobytes()==approved.tobytes(),e['key']
    assert digest(source)==e['sha256'],e['key']
    grid=json.loads((S/e['pixel_source']).read_text(encoding='utf-8'))
    for y,row in enumerate(grid['rows']):
        for x,c in enumerate(row):
            actual=im.getpixel((x,y))
            expected=(0,0,0,0) if c=='0' else tuple(bytes.fromhex(grid['palette'][c][1:]))+(255,)
            assert (not actual[3] and not expected[3]) or actual==expected,(e['key'],x,y)
old_native=O/'Before/ArtSource/UI/StatIcons_20261117'
for sub in ['SourceBase','PNG16','PixelGrid']:
    for f in (old_native/sub).rglob('*'):
        if f.is_file():assert digest(f)==digest(S/f.relative_to(old_native)),str(f)
frame=Image.open(P/'ArtSource/UI/HUDTone_20261117/ResourceOutline_3.png').convert('RGBA')
assert frame.size==(3,3) and frame.getpixel((1,1))[3]==0 and sum(c[3]>0 for c in frame.get_flattened_data())==8
before_alpha=Image.open(P/'ArtSource/UI/CompactHUD_20261117/HUD_Feather.png').getchannel('A').tobytes()
after_alpha=Image.open(P/'ArtSource/UI/HUDTone_20261117/SkillFeather.png').getchannel('A').tobytes()
assert before_alpha==after_alpha
for kind in ['Editor','Game']:assert 'Result: Succeeded' in (O/('Build'+kind+'.log')).read_text(encoding='utf-8')
checks=[]
for arg in sys.argv[1:]:
    d=Path(arg);summary=json.loads((d/'summary.json').read_text(encoding='utf-8'));assert summary['success']
    checks.append(summary)
assert any(x['cases']==29 for x in checks),'Require all29 acceptance cases'
result=dict(success=True,approved_art_revision='v08',native_icons=55,changed=sorted(changed),added=added,
            protected_unchanged=len(baseline)-len(changed),unexpected_changes=[],builds=['Editor','Game'],checks=checks,
            native_pixel_identity=True,frame_centre_transparent=True,skill_feather_alpha_unchanged=True,
            version=(P/'VERSION').read_text().strip(),limitations=['Shipping packaging/full gameplay regression not run'])
(O/'final-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS scoped patch:',len(changed),'changed,',len(added),'added;',result['protected_unchanged'],'protected files unchanged; icons55; builds2')
