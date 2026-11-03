"""Snapshot sealed-stage stagger while preserving later weapon stages."""
import sys,json,traceback,hashlib,shutil,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/BalanceThrust_20261101';B=P.parent/'_Backups/SealedStaggerThrust_20261101'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=O;r={'success':False}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def raw(bp,fn):
 g=object.__new__(a.Graph);g.asset=bp;g.name=fn;g.ed=a.G.get_graph_editor_by_name(bp,fn);g.entry=next(n for n in g.ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry');g.cursor=None;g.used_result=False;return g
def node(ed,name):return next(n for n in ed.list_all_nodes() if n.get_name()==name)
try:
 atk=a.bp('Attack');visual=a.bp('Visual')
 for bp in [atk,visual]:
  src=P/'Content'/Path(bp.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset');dst=B/src.relative_to(P);dst.parent.mkdir(parents=True,exist_ok=True)
  if not dst.exists():shutil.copy2(src,dst)
  assert sha(src)==sha(dst),'Preexisting backup differs: '+str(src)
 assert 'StageBaseStagger' not in a.B.list_member_variable_names(atk,False)
 a.variable(atk,'StageBaseStagger','real','1','무기 단계|실행');a.compile_bp(atk)
 g=raw(atk,'CacheFamilyConfiguration');cast=node(g.ed,'K2Node_DynamicCast_1');ready=node(g.ed,'K2Node_VariableSet_5');pin=ready.find_input_pin('execute');prev=list(pin.list_connected_pins());assert len(prev)==1
 stage=g.get('FamilyStage',a.V(cast,'AsBP Excalibur W'),'Runtime');selected=g.math('SelectFloat',A=10,B=1,bPickA=g.eq(stage,1));setter=g.ed.add_set_member_variable_node('StageBaseStagger','');a.put(setter,'StageBaseStagger',selected)
 pin.break_pin_links();assert prev[0].try_create_connection(setter.find_input_pin('execute'));assert setter.find_output_pin('then').try_create_connection(pin)
 g=raw(atk,'PerformHit');hit=node(g.ed,'K2Node_CallFunction_2');target=hit.find_input_pin('BaseStaggerDamage');assert not target.list_connected_pins() and float(target.get_pin_value())==1
 get=g.get('StageBaseStagger');assert get.handle().try_create_connection(target);a.compile_bp(atk)
 a.save(atk);r.update(success=True,backup=str(B),sealed_base=10,other_stages_base=1)
except Exception:r['error']=traceback.format_exc();unreal.log_error(r['error'])
(O/'stagger_patch.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
