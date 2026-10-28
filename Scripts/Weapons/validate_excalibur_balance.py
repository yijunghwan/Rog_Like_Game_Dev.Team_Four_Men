"""Saved reload/scope inspection; no writes to game assets."""
import json,sys,hashlib,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_BalanceVFX_20261023'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;checks=[];sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def check(ok,name,detail=None):
 checks.append(dict(name=name,passed=bool(ok),detail=detail))
 if not ok:raise RuntimeError(name+' '+str(detail))
def sig(nodes):
 return sorted(json.dumps(dict(name=n['name'],type=n['type'],pins=sorted((p['name'],p['value'],sorted(p['links']))for p in n['pins'])),sort_keys=True)for n in nodes)
try:
 baseline=json.loads((OUT/'before.json').read_text(encoding='utf-8'));allowed={str(P/'Content'/Path(a.PATHS[r].removeprefix('/Game/')).with_suffix('.uasset'))for r in ['Runtime','Attack','Visual','GroundField']}
 changed=[];protected=0
 for rel,value in baseline['hashes'].items():
  f=P/rel
  if str(f)in allowed:
   if sha(f)!=value:changed.append(rel)
  else:check(f.exists()and sha(f)==value,'Protected file '+rel);protected+=1
 check(len(changed)==4,'Exactly four preexisting assets changed',changed)
 check(json.loads((OUT/'gameplay.json').read_text(encoding='utf-8'))['success'],'Native gameplay pass')
 for folder in ['GPU','GPUGold']:
  r=json.loads((OUT/folder/'report.json').read_text(encoding='utf-8'));check(r['success']and r['filesUnchanged'],'D3D12 capture '+folder,len(r['captures']))
 check(json.loads((OUT/'HTML/report.json').read_text(encoding='utf-8'))['success'],'HTML browser pass')
 beforeGraphs=json.loads((OUT/'graphs-before.json').read_text(encoding='utf-8'))
 allowedGraphs={'Runtime':['StartBasicThird','StartTorchLight','TickWeapon'],'Attack':['InitializeExecution','UpdateVisual','SyncOwnerBodyPose','CommitTorchFullAttack','FireTorchNormal','FireTorchFullAttack','CancelExecution','TickMelee'],'Visual':['UpdateApprovedHTML','UpdateRunes','UpdateActionGripHand','UpdateBladeMaterial','InitializeEffect','TickVisual'],'GroundField':['UpdateFieldVisuals'],'OwnerEffects':[]};graphCount=0
 for role in allowedGraphs:
  bp=a.bp(role);a.compile_bp(bp);check(True,'Saved reload compile '+role)
  old=beforeGraphs[a.PATHS[role]]
  for gr in a.B.list_graphs(bp):
   name=gr.get_name()
   if name not in old or name in allowedGraphs[role]:continue
   new=[dict(name=n.get_name(),type=n.get_class().get_name(),pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()])for p in n.list_all_pins()])for n in a.G.get_graph_editor(gr).list_all_nodes()]
   check(sig(old[name])==sig(new),'Protected graph '+role+'.'+name);graphCount+=1
 cdo=unreal.get_default_object(a.cls('Visual'))
 for k,n in [(3,37),(11,37),(14,46)]:check(len(cdo.get_editor_property('Curve'+str(k)))==n,'Saved weapon curve '+str(k),len(cdo.get_editor_property('Curve'+str(k))))
 check(abs(cdo.get_editor_property('EffectPlaybackScale')-1)<1e-6,'Existing effects keep playbackScale1')
 a.need(all((P/k).exists()and sha(P/k)==v for k,v in baseline['hashes'].items()if str(P/k)not in allowed),'Inspection did not save assets')
 (OUT/'validation.json').write_text(json.dumps(dict(success=True,checks=checks,protectedFiles=protected,protectedGraphs=graphCount,changed=changed,newArtDirectory='Content/Game/Art/Items/Weapons/Excalibur/BalanceVFX20261023',fieldQuarterSecondChangeDeferred=True),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'validation.json').write_text(json.dumps(dict(success=False,error=traceback.format_exc(),checks=checks),ensure_ascii=False,indent=2),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
