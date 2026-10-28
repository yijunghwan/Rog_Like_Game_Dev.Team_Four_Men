"""Read back burn timing and current skill graphs; never saves game assets."""
import hashlib,json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SBurnTiming_20261021'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
checks=[]
def check(ok,name):
 checks.append(dict(name=name,passed=bool(ok)))
 if not ok:raise RuntimeError(name)
try:
 receipt=json.loads((OUT/'patch.json').read_text(encoding='utf-8'))
 check(sha(P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Attack.uasset')==receipt['hash'],'Saved patch hash')
 bp=a.bp('Attack');a.compile_bp(bp);check(True,'Saved Attack reload/compile')
 for edit in receipt['edits']:
  node=next(n for n in a.G.get_graph_editor_by_name(bp,edit['graph']).list_all_nodes()if n.get_name()==edit['node'])
  check(str(node.find_input_pin('Burn').get_pin_value())==edit['new'],'Saved '+edit['graph']+' burn='+edit['new'])
 for folder in ['Normal','Cancelled']:
  r=json.loads((OUT/folder/'aaa_post.json').read_text(encoding='utf-8'))
  check(r['success']and not r['memoryPreview']and all(c['passed']for c in r['checks']),'Saved asset runtime test '+folder)
 graphs={}
 for role,names in [('Attack',['InitializeExecution','StartSecondHit','ResolveTargets','PerformHit']),('Runtime',['GetRangeScale','BeginSwordOrbit']),('GroundField',['TickField','PulseDamage']),('MagicSword',['SetHeldTransform','HitSwordTarget','ResolveSwordTargets'])]:
  graphs[role]={}
  for name in names:
   graphs[role][name]=[dict(name=n.get_name(),title=str(n.get_node_title()),pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()])for p in n.list_all_pins()])for n in a.G.get_graph_editor_by_name(a.bp(role),name).list_all_nodes()]
 (OUT/'skill_graphs.json').write_text(json.dumps(graphs,ensure_ascii=False,indent=2),encoding='utf-8')
 check(all(sha(P/k)==v for k,v in before.items()),'No validation game/Source/Config saves')
 result=dict(success=True,checks=checks,protectedFiles=len(before),assetsSaved=False)
except Exception:result=dict(success=False,checks=checks,error=traceback.format_exc());unreal.log_error(result['error'])
(OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.SystemLibrary.quit_editor()
