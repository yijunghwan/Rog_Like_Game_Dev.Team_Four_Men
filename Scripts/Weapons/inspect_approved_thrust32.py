import json,hashlib,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_Thrust32_20261025';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def graph(gr):return [dict(name=n.get_name(),title=str(n.get_node_title()),type=n.get_class().get_name(),pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()])for p in n.list_all_pins()])for n in a.G.get_graph_editor(gr).list_all_nodes()]
try:
 data=dict(graphs={},components=[],variables={})
 for role in ['Visual','Attack']:
  bp=a.bp(role);data['graphs'][role]={gr.get_name():graph(gr)for gr in a.B.list_graphs(bp)};file=P/'Content'/Path(a.PATHS[role].removeprefix('/Game/')).with_suffix('.uasset');target=OUT/'Before'/file.relative_to(P);target.parent.mkdir(parents=True,exist_ok=True)
  if not target.exists():shutil.copy2(file,target)
  data['variables'][role]=list(a.B.list_member_variable_names(bp,False))
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
 for h in sub.k2_gather_subobject_data_for_blueprint(a.bp('Visual')):
  c=lib.get_associated_object(lib.get_data(h));row=dict(name=str(lib.get_variable_name(lib.get_data(h))),type=c.get_class().get_name())
  if isinstance(c,unreal.SceneComponent):row.update(location=str(c.get_editor_property('relative_location')),rotation=str(c.get_editor_property('relative_rotation')),scale=str(c.get_editor_property('relative_scale3d')))
  if isinstance(c,unreal.PrimitiveComponent):row['sort']=c.get_editor_property('translucency_sort_priority')
  data['components'].append(row)
 (OUT/'inspect.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 if not(OUT/'before-files.json').exists():(OUT/'before-files.json').write_text(json.dumps({str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}|{'VERSION':sha(P/'VERSION')},indent=2),encoding='utf-8')
 (OUT/'inspect-ok.json').write_text(json.dumps(dict(success=True,graphs={r:len(v)for r,v in data['graphs'].items()},components=len(data['components']))),encoding='utf-8')
except Exception:(OUT/'inspect-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
