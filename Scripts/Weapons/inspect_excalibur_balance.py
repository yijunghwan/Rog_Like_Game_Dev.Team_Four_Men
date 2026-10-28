"""Read-only saved graph audit plus recoverable pre-patch copies; no asset saves."""
import json,hashlib,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_BalanceVFX_20261023';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
try:
 paths=[a.PATHS[r]for r in ['Runtime','Attack','Visual','GroundField','OwnerEffects']]+[a.ROOT+'/DA/DA_Excalibur']
 data={};targets=[]
 for path in paths:
  asset=unreal.load_asset(path);file=P/'Content'/Path(path.removeprefix('/Game/')).with_suffix('.uasset');targets.append(str(file.relative_to(P)))
  dest=OUT/'Before'/file.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
  if not dest.exists():shutil.copy2(file,dest)
  if not isinstance(asset,unreal.Blueprint):continue
  row={}
  for graph in a.B.list_graphs(asset):
   row[graph.get_name()]=[dict(name=n.get_name(),title=str(n.get_node_title()),type=n.get_class().get_name(),pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()])for p in n.list_all_pins()])for n in a.G.get_graph_editor(graph).list_all_nodes()]
  data[path]=row
 (OUT/'graphs-before.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 if not(OUT/'before.json').exists():
  files={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()};files['VERSION']=sha(P/'VERSION')
  (OUT/'before.json').write_text(json.dumps(dict(targets=targets,hashes=files),indent=2),encoding='utf-8')
 unreal.log('BALANCE_AUDIT_COMPLETE '+str(OUT))
except Exception:(OUT/'inspect-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
