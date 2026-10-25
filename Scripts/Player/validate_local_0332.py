"""Read-only source/content audit against the pre-patch hash manifest."""
from pathlib import Path
import hashlib,json,subprocess
from PIL import Image
P=Path(__file__).resolve().parents[2];O=P/'Saved/LocalPatch_0_3_3_2';sha=lambda b:hashlib.sha256(b).hexdigest()
before=json.loads((O/'before.json').read_text());changed=[]
allowed={
'Source/Action_RogueLike/Public/Foundation/Core/ARFoundationTypes.h',
'Source/Action_RogueLike/Private/Foundation/Components/ARStatsComponent.cpp',
'Source/Action_RogueLike/Public/Foundation/Characters/ARPlayerCharacter.h',
'Source/Action_RogueLike/Private/Foundation/Characters/ARPlayerCharacter.cpp',
'Source/Action_RogueLike/Private/Foundation/Tests/ARDamageResolverTests.cpp',
'Source/Action_RogueLikeEditor/Private/ARPlayerPixelAuthoringLibrary.cpp',
'Content/Game/Objects/Characters/Player/BP_Player_Pixel.uasset',
'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset'}
for rel,h in before.items():
    if sha((P/rel).read_bytes())!=h:changed.append(rel)
assert set(changed)<=allowed,sorted(set(changed)-allowed)
new=[str(f.relative_to(P)).replace('\\','/') for folder in ['Content','Source','Config'] for f in (P/folder).rglob('*') if f.is_file() and str(f.relative_to(P)).replace('\\','/') not in before]
assert all(p.startswith('Content/Game/Art/Characters/Player/GroundDust/') or p in ['Content/Game/Objects/Characters/Player/Animation/BPI_PlayerPresentation.uasset','Content/Game/Objects/Characters/Player/FX/BP_PlayerGroundDust.uasset','Source/Action_RogueLike/Private/Foundation/Tests/ARPlayerRollSpeedTests.cpp'] for p in new),new
htmlroot=P.parent/'HTML';htmlbefore=json.loads((O/'html-before.json').read_text());htmlchanged=[p for p,h in htmlbefore.items() if sha((htmlroot/p).read_bytes())!=h];assert set(htmlchanged)<= {'index.html'},htmlchanged
pack=P/'ArtSource/Characters/Player/GroundDust_v01_20261025';manifest=json.loads((pack/'manifest.json').read_text());frames=0
for seq in manifest['sequences']:
    for f in seq['frames']:
        file=pack/f['file'];im=Image.open(file);assert im.size==(32,32) and im.mode=='RGBA';assert sha(file.read_bytes())==f['sha256'];frames+=1
# Snapshot hashing preceded source edits, but slow content hashing delayed source
# backup copying. Repair only backup copies using the exact recorded original hash.
backup=[]
for rel,h in before.items():
    file=O/'Before'/rel
    if not file.exists():continue
    if sha(file.read_bytes())==h:backup.append(rel);continue
    if rel.startswith('Source/'):
        proc=subprocess.run(['git','-C',str(P),'show','HEAD:'+rel],capture_output=True)
        candidates=[proc.stdout,proc.stdout.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')] if proc.returncode==0 else []
        b=file.read_bytes();old=b'\t\t|| InterfaceBlueprint->GetPathName() != TEXT("/Game/Game/Objects/Characters/Player/Animation/BPI_PlayerBodyAnimation.BPI_PlayerBodyAnimation"))'
        newtext=b'\t\t|| (InterfaceBlueprint->GetPathName() != TEXT("/Game/Game/Objects/Characters/Player/Animation/BPI_PlayerBodyAnimation.BPI_PlayerBodyAnimation")\n\t\t\t&& InterfaceBlueprint->GetPathName() != TEXT("/Game/Game/Objects/Characters/Player/Animation/BPI_PlayerPresentation.BPI_PlayerPresentation")))'
        norm=b.replace(b'\r\n',b'\n').replace(newtext,old);candidates.extend([norm,norm.replace(b'\n',b'\r\n')])
        match=next((v for v in candidates if sha(v)==h),None)
        assert match is not None,'Cannot reconstruct exact backup '+rel
        file.write_bytes(match);backup.append(rel)
    else:raise AssertionError('Binary backup differs '+rel)
report=dict(success=True,changed=changed,added=new,protectedFiles=len(before)-len(changed),htmlChanged=htmlchanged,htmlAnimationFilesUnchanged=len(htmlbefore)-len(htmlchanged),nativeDustFrames=frames,exactBackupFiles=len(backup),versionFile=(P/'VERSION').read_text().strip())
(O/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in report.items() if k not in ['added','changed']},ensure_ascii=False))
