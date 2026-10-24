"""Package current dust originals and summarize verified local0.3.3.2 results."""
from pathlib import Path
import json,hashlib,shutil
P=Path(__file__).resolve().parents[2];O=P/'Saved/LocalPatch_0_3_3_2';load=lambda f:json.loads(f.read_text(encoding='utf-8-sig'));sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
audit=load(O/'validation.json');native=load(P/'Saved/Automation/Local0332/index.json');gpu=load(O/'pie_gpu.json');saved=load(O/'saved-assets.json');regfile=P/'Saved/PlayerActionIntegration_20261018/actions_pie.json';reg=load(regfile)
assert audit['success'] and gpu['success'] and saved['success'] and reg['success']
assert native['succeeded']==100 and native['failed']==0 and native['notRun']==0
assert regfile.stat().st_mtime>(O/'dust-material.json').stat().st_mtime,'Regression result must be from this patch'
for name in ['BuildEditor0332Final.log','BuildGame0332.log']:
    assert 'Result: Succeeded' in (P/'Saved/Logs'/name).read_text(encoding='utf-8-sig',errors='replace'),name
before=load(O/'before.json');auditedAt=(O/'validation.json').stat().st_mtime;rechecked=[]
for rel,h in before.items():
    f=P/rel
    if rel not in audit['changed'] and f.stat().st_mtime>auditedAt:
        assert sha(f)==h,'Protected file changed since audit '+rel
        rechecked.append(rel)
html=P.parent/'HTML';htmlbefore=load(O/'html-before.json');changed=[rel for rel,h in htmlbefore.items() if sha(html/rel)!=h];assert changed==['index.html']
pack=P/'ArtSource/Characters/Player/GroundDust_v01_20261025';manifest=load(pack/'manifest.json');manifest.update(status='applied-local-0.3.3.2',runtimePivot='SourceUV + per-sequence logical pivot; disable grid snap before assigning',runtimeMaterial='TranslucentUnlitSpriteMaterial on flipbooks and component');(pack/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
approved=P.parent/'플레이어/현재확정시안/04_GroundDust'
if approved.exists():assert (approved/'manifest.json').exists() and load(approved/'manifest.json').get('status')=='applied-local-0.3.3.2'
for folder in ['Frames','Strips','Atlases']:shutil.copytree(pack/folder,approved/folder,dirs_exist_ok=True)
shutil.copy2(pack/'manifest.json',approved/'manifest.json')
shutil.copy2(regfile,O/'weapon-regression.json')
result=dict(success=True,version='0.3.3.2',htmlAnimationVersion='0.3.3.0',nativeTests=100,gpuChecks=len(gpu['checks']),gpuScreenshots=len(gpu['captures']),weaponRegressionChecks=len(reg['checks']),savedAssetChecks=len(saved['checks']),protectedFiles=audit['protectedFiles'],protectedChangedSinceAudit=rechecked,changedContentAndSource=audit['changed'],newContentAndSource=len(audit['added']),nativeDustFrames=128,approvedDust=str(approved),htmlChanged=changed,htmlAnimationFilesUnchanged=len(htmlbefore)-1,versionFile=(P/'VERSION').read_text().strip(),shippingTested=False,committedOrPushed=False)
(O/'FINAL_STATUS.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
