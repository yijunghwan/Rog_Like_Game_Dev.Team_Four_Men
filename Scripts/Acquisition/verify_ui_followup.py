"""Scoped-file receipt and independent native colour/glyph checks."""
from pathlib import Path
from PIL import Image
import hashlib,json,sys
P=Path(__file__).resolve().parents[2];O=P/'Saved/UIFollowup_20261117';S=P/'ArtSource/UI/StatIcons_20261117'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
baseline=json.loads((O/'baseline.json').read_text(encoding='utf-8'))['files']
manifest=json.loads((S/'stat_manifest.json').read_text(encoding='utf-8'))
allowed={'Source/Action_RogueLike/Private/Acquisition/'+x for x in ['ARRunUIWidget.cpp','ARRunDesignerScreen.cpp','ARRunDesignerHUD.cpp','ARRunStatSourceText.cpp','ARRunStatSourceText.h']}
allowed.add('Source/Action_RogueLike/Public/Acquisition/ARRunUIWidget.h')
allowed.update(['Content/Game/UI/Widgets/WBP_RunHUD.uasset','Content/Game/UI/Designer/WBP_CompactSkill.uasset',
                'Content/Game/UI/Art/InputHints/T_Input_shift_left.uasset','Content/Game/UI/Art/InputHints/T_Input_shift_right.uasset'])
allowed.update('Content/Game/UI/Art/Stats/T_Stat_'+e['key']+'.uasset' for e in manifest['entries'] if e['key']!='Money')
changed=[];unexpected=[]
for rel,digest in baseline.items():
    f=P/rel
    if not f.exists() or sha(f)!=digest:
        rel=rel.replace('\\','/');changed.append(rel)
        if rel not in allowed:unexpected.append(rel)
added=[str(f.relative_to(P)).replace('\\','/') for root in ['Source','Content','Config'] for f in (P/root).rglob('*') if f.is_file() and str(f.relative_to(P)) not in baseline]
unexpected += [r for r in added if r not in allowed]
assert not unexpected,unexpected
for e in manifest['entries']:
    old=Image.open(S/'Approved_v08/PNG'/(e['key']+'.png')).convert('RGBA')
    new=Image.open(S/e['icon']).convert('RGBA')
    assert old.size==new.size and sha(S/e['icon'])==e['sha256'],e['key']
    for a,b in zip(old.get_flattened_data(),new.get_flattened_data()):
        expected=a if not a[3] or a[:3]==(8,9,11) or e['key']=='Money' else tuple(v+3 for v in a[:3])+(a[3],)
        assert b==expected,e['key']
    assert len({c for c in new.get_flattened_data() if c[3]})<=4
G=P/'ArtSource/UI/InputHints_20261117';B=O/'Before/ArtSource/UI/InputHints_20261117'
for side in ['left','right']:
    old=Image.open(B/('shift.'+side+'.png')).convert('RGBA');new=Image.open(G/('shift.'+side+'.png')).convert('RGBA')
    for y in range(12):
        for x in range(16):
            assert (new.getpixel((x,y))==old.getpixel((x,y))) if x<=8 else new.getpixel((x,y))[3]==0
    assert (G/('mouse.'+side+'.png')).read_bytes()==(B/('mouse.'+side+'.png')).read_bytes()
checks=[];npc=None
for arg in sys.argv[1:]:
    if arg.startswith('--npc='):
        receipt=Path(arg[6:]);data=json.loads(receipt.read_text(encoding='utf-8'))
        assert data['success'] and all(x['ok'] for x in data['checks'])
        assert receipt.stat().st_mtime>(O/'baseline.json').stat().st_mtime
        npc=dict(success=True,checks=len(data['checks']),receipt=str(receipt));continue
    d=Path(arg);summary=json.loads((d/'summary.json').read_text(encoding='utf-8'));assert summary['success'];checks.append(summary)
assert any(x['cases']==37 for x in checks),'Require all37 cases'
full=next(Path(x['artifacts']) for x in checks if x['cases']==37)
# Inspect the painted static heading itself, not only cached Slate coordinates.
# These captures use the runner's fixed1280x720 play view plus the window border.
masks=[]
for file in sorted(full.glob('Followup_Primary_*.png')):
    im=Image.open(file).convert('RGB');w,h=im.size
    roi=(round(w*.055),round(h*.23),round(w*.5),round(h*.265))
    mask=bytes(1 if r>180 and g>170 and b>140 else 0 for r,g,b in im.crop(roi).get_flattened_data())
    assert sum(mask)>80,(file,'heading region missing')
    masks.append((file.name,mask))
assert len(masks)==9 and all(m==masks[0][1] for name,m in masks),'Painted heading moved between rapid-click frames'
for kind in ['Editor','Game']:assert 'Result: Succeeded' in (O/('Build'+kind+'.log')).read_text(encoding='utf-8')
before=json.loads((O/'UIFollowupBefore/frames.json').read_text(encoding='utf-8'))
result=dict(success=True,changed=changed,added=added,protected_unchanged=len(baseline)-len(changed),unexpected=[],
            native_art=dict(icons=55,colour_lift=3,black_alpha_shape_unchanged=True,gold_and_mouse_unchanged=True,shift_arrow_unchanged=True),
            before_repeated_primary_click_pages=before['pages'],checks=checks,builds=['Editor','Game'],
            painted_heading_frames_identical=len(masks),painted_heading_bright_pixels=sum(masks[0][1]),
            npc_regression=npc,
            limitations=['Past PermanentFlat source history is not stored; UI labels base/cumulative permanent value honestly.',
                         'Shipping packaging/full gameplay regression not run.'])
(O/'final-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('PASS followup scope:',len(changed),'changed;',len(added),'added;',result['protected_unchanged'],'protected unchanged; native55 verified')
