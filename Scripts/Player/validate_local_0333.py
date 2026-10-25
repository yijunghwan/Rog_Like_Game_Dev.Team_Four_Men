from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parents[2];O=P/'Saved/LocalPatch_0_3_3_3';load=lambda f:json.loads(f.read_text(encoding='utf-8-sig'))
before=load(O/'before.json');original=load(O/'inspect.json');after=load(O/'inspect-after.json');roles=['Visual','MagicSword','GroundField','Attack']
allowed={'Content/Game/Objects/Characters/Player/BP_Player_Pixel.uasset',*[f'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_{r}.uasset' for r in roles]}
changed=[]
for rel,stat in before['metadata'].items():
    f=P/rel;assert f.is_file(),'Missing '+rel
    if [f.stat().st_size,f.stat().st_mtime_ns]!=stat:changed.append(rel)
assert set(changed)==allowed,changed
created=[str(f.relative_to(P)).replace('\\','/') for root in ['Source','Content','Config'] for f in (P/root).rglob('*') if f.is_file() and str(f.relative_to(P)).replace('\\','/') not in before['metadata']];assert not created,created
allowGraphs={'Player':{'UpdateGroundTravel','UpdateGroundDust','ResolveBodyPresentation'},'Visual':{'RefreshBodyIdleFacing','ApplyPlayerDepthLayer','UpdatePlayerDepthLayers'},'MagicSword':{'EventGraph'},'GroundField':{'EventGraph'},'Attack':{'EventGraph'},'OwnerEffects':set()}
def signature(nodes):
    return sorted((n['id'],n['type'],n['title'],tuple(sorted((p['name'],p['value'],tuple(sorted(p['links']))) for p in n['pins']))) for n in nodes)
protectedGraphs=0;modified={}
for role,data in original.items():
    modified[role]=[]
    for name,nodes in data['graphs'].items():
        assert name in after[role]['graphs'],role+'.'+name
        if signature(nodes)!=signature(after[role]['graphs'][name]):
            modified[role].append(name);assert name in allowGraphs[role],role+'.'+name
        else:protectedGraphs+=1
assert after['Player']['defaults']['RunStrideDistance']==original['Player']['defaults']['RunStrideDistance']
assert after['Player']['defaults']['bUseRollSpeedStat']==original['Player']['defaults']['bUseRollSpeedStat']
assert after['Player']['defaults']['RunAnimationSpeedScale']==.2 and after['Player']['defaults']['RunAnimationMaxFPS']==20
for rel,h in before['hashes'].items():
    if rel not in allowed:assert hashlib.sha256((P/rel).read_bytes()).hexdigest()==h,rel
assert (P/'VERSION').read_text().strip()=='0.3.3'
report=dict(success=True,changed=changed,newContentOrSource=created,protectedFileMetadata=len(before['metadata'])-len(changed),protectedExistingGraphs=protectedGraphs,modifiedGraphs=modified,sourceConfigAndArtworkChanged=False,versionFile='0.3.3')
(O/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False))
