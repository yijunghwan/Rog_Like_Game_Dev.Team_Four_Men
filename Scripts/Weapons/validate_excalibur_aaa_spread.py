"""Reload/compile restored spread assets, verify original sprites and recorded tests."""
import hashlib,json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SSpreadFix_20261021'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
checks=[]
def check(ok,name):
 checks.append(dict(name=name,passed=bool(ok)))
 if not ok:raise RuntimeError(name)
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
try:
 receipt=json.loads((OUT/'patch.json').read_text(encoding='utf-8'))
 for rel,value in receipt['hashes'].items():check(sha(P/rel)==value,'Saved patch hash '+rel)
 for role in ['Attack','OwnerEffects','Visual']:a.compile_bp(a.bp(role));check(True,'Reload compile '+role)
 clip=unreal.load_asset(receipt['newClip']);original=unreal.load_asset(a.ART+'/Flipbooks/FB_knight_impact_v01')
 check(clip.get_num_frames()==8 and abs(clip.get_total_duration()-.45)<.00001,'Eight frames in 0.45 seconds')
 key=lambda fb:[(r.get_editor_property('sprite').get_path_name(),r.get_editor_property('frame_run'))for r in fb.get_editor_property('key_frames')]
 check(key(clip)==key(original),'Original approved sprite references unchanged')
 report=json.loads((P/'Saved/AAA1SSpreadAudit_20261021/After/report.json').read_text(encoding='utf-8'))
 check(report['success']and report['filesUnchanged'],'Full composition capture successful without saves')
 for row in report['captures']:
  wave=[r for r in row['effects']if r['kind']==15]
  check(len(wave)==int(1.5<row['time']<1.95),'Wave time window '+str(row['time']))
  if wave:check(wave[0]['visible']and wave[0]['flipbook']=='FB_AAA1SBurst'and wave[0]['sort']>row['fields'][0]['sort'],'Wave above field '+str(row['time']))
  check(len(row['fields'])==int(row['time']>1.5),'Original field presence '+str(row['time']))
 regression=json.loads((OUT/'HitRegression/aaa_post.json').read_text(encoding='utf-8'))
 check(regression['success']and all(r['passed']for r in regression['checks']),'Native damage/hit regression successful')
 check(all(sha(P/k)==v for k,v in before.items()),'Validation saved no game/Source/Config files')
 result=dict(success=True,checks=checks,assetsSaved=False,protectedFiles=len(before),nativeChecks=len(regression['checks']),wholeSceneCaptures=len(report['captures']))
except Exception:result=dict(success=False,checks=checks,error=traceback.format_exc());unreal.log_error(result['error'])
(OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.SystemLibrary.quit_editor()
