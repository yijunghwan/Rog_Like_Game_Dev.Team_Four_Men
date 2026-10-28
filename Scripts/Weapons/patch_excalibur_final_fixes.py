"""Narrow, guarded content patch. Never modifies shared code, art, characters or maps."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_FinalFixes_20261023';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
ROLES=['Runtime','Attack','Visual','GroundField'];ALLOWED={'Runtime':['RecordAvalonKill'],'Attack':['PerformHit','ApplyAAAGroundBurn'],'Visual':[],'GroundField':['TickField']}
def ed(role,fn):return a.G.get_graph_editor_by_name(a.bp(role),fn)
def nodes(role,fn):return ed(role,fn).list_all_nodes()
def snapshot(role):
 return {gr.get_name():sorted([dict(name=n.get_name(),title=str(n.get_node_title()),pins=sorted([dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()))for p in n.list_all_pins()],key=lambda p:p['name']))for n in a.G.get_graph_editor(gr).list_all_nodes()],key=lambda n:n['name'])for gr in a.B.list_graphs(a.bp(role))}
def raw(role,fn):
 g=object.__new__(a.Graph);g.asset=a.bp(role);g.name=fn;g.ed=ed(role,fn);g.cursor=None;g.used_result=False;return g
try:
 a.need(not(OUT/'patch.json').exists(),'Already patched; do not replay')
 files={r:P/'Content'/Path(a.PATHS[r].removeprefix('/Game/')).with_suffix('.uasset')for r in ROLES}
 before={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()}
 before['VERSION']=sha(P/'VERSION');before['유물_작업검증.md']=sha(P/'유물_작업검증.md')
 for r,f in files.items():
  dest=OUT/'Before'/f.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():a.need(sha(dest)==sha(f),'Backup differs '+r)
  else:shutil.copy2(f,dest)
 graphs={r:snapshot(r)for r in ROLES}
 (OUT/'before.json').write_text(json.dumps(dict(files=before,graphs=graphs),ensure_ascii=False,indent=2),encoding='utf-8')
 # Both application sites must enter the same new matching domain together.
 converted=[]
 for fn in ['PerformHit','ApplyAAAGroundBurn']:
  candidates=[n for n in nodes('Attack',fn)if str(n.get_node_title()).replace(' ','')=='ApplyDamageOverTime']
  a.need(len(candidates)==1,'One legacy DOT call '+fn);old=candidates[0];links={str(p.get_pin_name()):list(p.list_connected_pins())for p in old.list_all_pins()}
  g=raw('Attack',fn);options=g.make('ARDotApplyOptions',ReapplyPolicy='RefreshDuration',bResetTickOnRefresh=False,MaxStacks=1)
  new=g.ed.add_call_function_node(a.LIB+'ARCombatBlueprintLibrary.ApplyDamageOverTimeWithOptions');a.put(new,'Options',options)
  for p in old.list_all_pins():
   name=str(p.get_pin_name());inp=old.find_input_pin(name);target=new.find_input_pin(name)if inp.is_valid()else new.find_output_pin(name)
   a.need(target.is_valid(),'Same DOT pin '+name)
   if not links[name]and inp.is_valid()and str(p.get_pin_value()):a.need(target.set_pin_value(str(p.get_pin_value())),'DOT default '+name)
   for q in links[name]:a.need(target.try_create_connection(q),'DOT transfer '+name)
  g.ed.remove_nodes([old]);converted.append(fn)
 # Keep all previous growth modifiers. Append only this kill's seven deltas.
 g=raw('Runtime','RecordAvalonKill');remove=[n for n in g.ed.list_all_nodes()if str(n.get_node_title()).replace(' ','')=='RemoveStatModifiersBySource']
 a.need(len(remove)==1,'Avalon one old removal');remove=remove[0];a.need(str(remove.find_input_pin('SourceId').get_pin_value())=='Excalibur.Avalon.Growth','Growth-only removal')
 left=list(remove.find_input_pin('execute').list_connected_pins());right=list(remove.find_output_pin('then').list_connected_pins());a.need(len(left)==len(right)==1,'Avalon execution chain')
 g.ed.remove_nodes([remove]);a.need(left[0].try_create_connection(right[0]),'Bypass growth deletion')
 increments={'AttackPower':1,'SpellPower':1,'MaxMana':1,'MaxStamina':.5,'PhysicalDefense':.5,'FireDefense':.5,'MagicDefense':.5};changed={}
 for n in g.ed.list_all_nodes():
  pin=n.find_input_pin('Source')
  if not pin.is_valid()or not pin.list_connected_pins():continue
  src=pin.list_connected_pins()[0].get_owning_node();key=src.find_input_pin('SourceId')
  if not key.is_valid()or str(key.get_pin_value())!='Excalibur.Avalon.Growth':continue
  kind=str(n.find_input_pin('StatType').get_pin_value());a.need(kind in increments and kind not in changed,'Growth stat '+kind)
  a.need(float(str(n.find_input_pin('Duration').get_pin_value()))==-1,'Infinite duration');v=n.find_input_pin('Value');a.need(len(v.list_connected_pins())==1,'Old aggregate value');v.break_pin_links();a.put(n,'Value',increments[kind]);changed[kind]=increments[kind]
 a.need(changed==increments,'Seven growth deltas')
 # Phase remains an integer pulse count. Thresholds .25,.50,...,3; twelve checks.
 g=raw('GroundField','TickField');byname={n.get_name():n for n in g.ed.list_all_nodes()};threshold=byname['K2Node_PromotableOperator_7'].find_input_pin('B');source=list(threshold.list_connected_pins());a.need(len(source)==1 and source[0].get_owning_node().get_name()=='K2Node_PromotableOperator_6','Original Phase+1 threshold');threshold.break_pin_links();a.put(byname['K2Node_PromotableOperator_7'],'B',g.mul(a.V(source[0].get_owning_node(),str(source[0].get_pin_name())),.25))
 cap=byname['K2Node_CallFunction_10'];a.need(float(str(cap.find_input_pin('Value').get_pin_value()))==3,'Old three checks');a.put(cap,'Value',12)
 # Actual inherited component templates, not a temporary spawned actor.
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary;material=unreal.load_asset(a.ART+'/Materials/M_Excalibur_PixelExposureStable');a.need(material,'Existing stable material');materials={}
 for h in sub.k2_gather_subobject_data_for_blueprint(a.bp('Visual')):
  c=lib.get_associated_object(lib.get_data(h))
  if c and c.get_name()in ['Trail_GEN_VARIABLE','SecondTrail_GEN_VARIABLE']:
   old=c.get_material(0);old_path=old.get_path_name()if old else None;materials.setdefault(c.get_name(),old_path)
   # A null override uses each runtime flipbook's default MaskedUnlit material.
   a.need(old_path in [None,'/Paper2D/MaskedUnlitSpriteMaterial.MaskedUnlitSpriteMaterial',material.get_path_name()],'Old masked/default override '+c.get_name()+' '+str(old_path));c.set_material(0,material)
 a.need(len(materials)==2,'Both wind templates')
 for r in ROLES:a.compile_bp(a.bp(r))
 after={r:snapshot(r)for r in ROLES}
 for r in ROLES:
  a.need(set(graphs[r])==set(after[r]),'No functions added/removed '+r)
  for fn in graphs[r]:
   if fn not in ALLOWED[r]:a.need(graphs[r][fn]==after[r][fn],'Unrelated graph changed '+r+'.'+fn)
 for r in ROLES:a.save(a.bp(r))
 allowed={str(f.relative_to(P))for f in files.values()};unexpected=[k for k,v in before.items()if k not in allowed and(not(P/k).exists()or sha(P/k)!=v)]
 a.need(not unexpected,'Protected changes '+str(unexpected))
 result=dict(success=True,convertedDOT=converted,options=dict(policy='RefreshDuration',resetTick=False,maxStacks=1),growth=changed,fieldChecks=dict(interval=.25,count=12,duration=3),material=material.get_path_name(),oldMaterials=materials,allowedGraphs=ALLOWED,unchangedGraphs=sum(fn not in ALLOWED[r]for r in ROLES for fn in graphs[r]),protectedFiles=len(before)-len(allowed),hashes={str(f.relative_to(P)):sha(f)for f in files.values()},graphs=after)
 (OUT/'patch.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(OUT/'patch-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
