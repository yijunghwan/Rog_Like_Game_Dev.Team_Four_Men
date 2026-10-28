"""AAA1S plant is physical only; apply its existing burn on detonation instead."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/AAA1SBurnTiming_20261021';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def signature(gr):
 return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()))for p in n.list_all_pins())),sort_keys=True)for n in a.G.get_graph_editor(gr).list_all_nodes())
try:
 a.need(not(OUT/'patch.json').exists(),'Completed patch receipt exists; do not repeat')
 bp=a.bp('Attack');path=P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Attack.uasset'
 before={gr.get_name():signature(gr)for gr in a.B.list_graphs(bp)}
 protected={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()and f!=path}
 for f in[P/'VERSION',P/'유물_작업검증.md']:protected[str(f.relative_to(P))]=sha(f)
 dest=OUT/'Before'/path.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists():a.need(sha(dest)==sha(path),'Existing backup differs')
 else:shutil.copy2(path,dest)
 edits=[]
 for graph,node_name,old,new in [('InitializeExecution','K2Node_VariableSet_201','true','false'),('StartSecondHit','K2Node_VariableSet_11','false','true')]:
  ed=a.G.get_graph_editor_by_name(bp,graph);node=next(n for n in ed.list_all_nodes()if n.get_name()==node_name)
  pin=node.find_input_pin('Burn');a.need(pin.is_valid()and str(pin.get_pin_value())==old and not pin.list_connected_pins(),'Expected AAA burn setting '+graph)
  a.need(pin.set_pin_value(new),'Set '+graph);edits.append(dict(graph=graph,node=node_name,pin='Burn',old=old,new=new))
 a.compile_bp(bp)
 # Expected signatures differ in exactly the two literal values; all nodes,
 # connections, other pin defaults, and other graphs must remain identical.
 for edit in edits:
  rows=[]
  for row in before[edit['graph']]:
   data=json.loads(row)
   if data['name']==edit['node']:
    for p in data['pins']:
     if p[0]=='Burn':p[1]=edit['new']
   rows.append(json.dumps(data,sort_keys=True))
  before[edit['graph']]=sorted(rows)
 for gr in a.B.list_graphs(bp):a.need(signature(gr)==before[gr.get_name()],'Unexpected change '+gr.get_name())
 a.save(bp)
 a.need(all(sha(P/k)==v for k,v in protected.items()),'Protected file changed')
 result=dict(success=True,edits=edits,hash=sha(path),protectedFiles=len(protected),unchangedGraphs=len(before)-2,scope='Attack only; same burn spec applied by successful burst instead of physical plant')
 (OUT/'patch.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:
 (OUT/'patch_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
