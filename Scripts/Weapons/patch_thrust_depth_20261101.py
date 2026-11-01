"""Give the approved core layers stable priorities after the existing depth pass."""
import sys,json,traceback,hashlib,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/BalanceThrust_20261101';sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=O;r={'success':False,'layers':[]}
try:
 bp=a.bp('Visual');src=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset';backup=P.parent/'_Backups/SealedStaggerThrust_20261101/Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual.uasset';assert hashlib.sha256(src.read_bytes()).digest()==hashlib.sha256(backup.read_bytes()).digest()
 ed=a.G.get_graph_editor_by_name(bp,'UpdatePlayerDepthLayers')
 for name,priority in [('ApprovedCoreBack',-7),('ApprovedCoreFront',7)]:
  calls=[]
  for n in ed.list_all_nodes():
   pin=n.find_input_pin('Component')
   if pin.is_valid() and any(str(q.get_pin_name())==name for q in pin.list_connected_pins()) and 'ApplyPlayerDepthLayer' in str(n.get_node_title()).replace(' ',''):calls.append(n)
  assert len(calls)==1,(name,len(calls))
  original=calls[0].find_output_pin('then');targets=list(original.list_connected_pins());assert len(targets)==1;original.break_pin_links()
  g=object.__new__(a.Graph);g.asset=bp;g.name='UpdatePlayerDepthLayers';g.ed=ed;g.entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry');g.cursor=None;g.used_result=False
  comp=g.get(name);g.cursor=a.V(calls[0],'then');setter=g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=comp,NewTranslucentSortPriority=priority)
  assert setter.find_output_pin('then').try_create_connection(targets[0]);r['layers'].append(dict(component=name,priority=priority))
 a.compile_bp(bp);a.save(bp);r['success']=True
except Exception:r['error']=traceback.format_exc();unreal.log_error(r['error'])
(O/'thrust_patch.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
