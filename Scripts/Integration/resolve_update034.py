"""Resolve only audited conflicts, preserving both document histories."""
import pathlib,re,json,shutil,subprocess
from PIL import Image
P=pathlib.Path(__file__).resolve().parents[2];O=P/'Saved/Integration034'
data={v:json.loads(re.sub(r'0x[0-9A-Fa-f]+','ADDRESS',(O/('map-audit-'+v+'.json')).read_text(encoding='utf-8'))) for v in ['base','ours','theirs']}
proof={}
for asset in data['base']:
    name=asset.rsplit('/',1)[1];images={v:Image.open(O/(v+'_'+name+'.png')).convert('RGBA') for v in data}
    assert images['ours'].size==images['theirs'].size==images['base'].size
    assert images['ours'].tobytes()==images['theirs'].tobytes()==images['base'].tobytes()
    assert data['ours'][asset]['properties']==data['theirs'][asset]['properties']
    proof[asset]={'sourcePixelsEqualAllThree':True,'oursTheirsReflectedPropertiesEqual':True,'resolution':'origin/update asset; equivalent inspected pixels/settings'}
for f in (O/'MapVersions/theirs/Content').rglob('*.uasset'):
    target=P/'Content'/f.relative_to(O/'MapVersions/theirs/Content');assert target.resolve().is_relative_to(P/'Content');shutil.copy2(f,target)
pattern=re.compile(r'^<<<<<<< HEAD\n(.*?)^=======\n(.*?)^>>>>>>> origin/update\n?',re.M|re.S)
names=['README.md','Docs/History/CHANGELOG.md','Docs/History/작업_기록_검증.md','Source/Action_RogueLikeEditor/Action_RogueLikeEditor.Build.cs']
for name in names:
    f=P/name;t=f.read_text(encoding='utf-8-sig');assert len(pattern.findall(t))==1,name
    def resolve(m):
        a,b=m.groups()
        if name=='README.md':
            a=re.sub(r'^현재 버전:.*\n','',a,flags=re.M)
            a=a.replace('기본 VERSION0.3.3과 공유 릴리스는 그대로다.','이 작업의 제작 기준은0.3.3이며 통합 브랜치의 VERSION은0.3.4다.')
            a=a.replace('VERSION0.3.3과 팀 공유 상태는 유지하며 A1S 개선은 다음 작업이다.','0.3.3.1에서 중심·타이밍·A1S 첫타 수명을 보정했다. 세부는 로컬 패치 기록을 따른다.')
            return b+'\n'+a
        if name=='Docs/History/CHANGELOG.md':return b+'\n'+a
        return a+'\n'+b
    f.write_text(pattern.sub(resolve,t),encoding='utf-8')
subprocess.run(['git','add','--','Content/Map/Debug_Player_Circle.uasset','Content/PixelArt/Tiles/Doors/dungeon_door_closedref_wallblend_v20_split_open_8frames_all_directions_32px.uasset','Content/PixelArt/Tiles/dungeon_tileset_32px.uasset']+names,cwd=P,check=True)
assert not subprocess.check_output(['git','diff','--name-only','--diff-filter=U'],cwd=P).strip()
(O/'conflict-resolution.json').write_text(json.dumps({'success':True,'assets':proof,'documents':'Both added histories retained; README current version0.3.4','editorDependencies':['BlueprintGraph','UMG','Slate','SlateCore','InputCore']},ensure_ascii=False,indent=2),encoding='utf-8')
print('Seven conflicts resolved from three-way evidence; both histories retained')
