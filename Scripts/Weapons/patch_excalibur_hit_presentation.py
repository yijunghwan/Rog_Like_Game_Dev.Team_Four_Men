"""Presentation only: remove duplicate King hit; show AAA1S burst's red hit VFX."""
import hashlib,json,shutil,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/ExcaliburHitPresentation_20261021';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
def signature(graph):
 return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(v.get_owning_node().get_name()+'.'+str(v.get_pin_name())for v in p.list_connected_pins()))for p in n.list_all_pins())),sort_keys=True)for n in a.G.get_graph_editor(graph).list_all_nodes())
try:
 a.need(not(OUT/'patch.json').exists(),'Patch already completed; do not repeat')
 assets={r:a.bp(r)for r in ['Attack','OwnerEffects']}
 targets={r:P/'Content'/Path(bp.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset')for r,bp in assets.items()}
 protected={str(f.relative_to(P)):sha(f)for root in ['Content','Source','Config']for f in(P/root).rglob('*')if f.is_file()and f not in targets.values()}
 for f in [P/'VERSION',P/'유물_작업검증.md']:protected[str(f.relative_to(P))]=sha(f)
 before={r:{gr.get_name():signature(gr)for gr in a.B.list_graphs(bp)}for r,bp in assets.items()}
 for r,f in targets.items():
  dest=OUT/'Before'/f.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():a.need(sha(dest)==sha(f),'Existing backup differs '+r)
  else:shutil.copy2(f,dest)
 # Remove only the unconditional Kind8 impact call. Native hit reporting and
 # Kind11 ground wave/Kind12 aura remain untouched, including their exec chain.
 attack=assets['Attack'];ed=a.G.get_graph_editor_by_name(attack,'FireKingsStrike')
 calls=[]
 for node in ed.list_all_nodes():
  pins={str(p.get_pin_name()):p for p in node.list_all_pins()}
  if 'PlayHitEffect'in str(node.get_node_title()).replace(' ','')and'Kind'in pins and str(pins['Kind'].get_pin_value())=='8':calls.append(node)
 a.need(len(calls)==1,'Unique unconditional King hit call');call=calls[0]
 previous=list(call.find_input_pin('execute').list_connected_pins());following=list(call.find_output_pin('then').list_connected_pins())
 a.need(len(previous)==1,'Single King call predecessor');call.find_input_pin('execute').break_pin_links();call.find_output_pin('then').break_pin_links()
 for p in previous:
  for q in following:a.need(p.try_create_connection(q),'Preserve King continuation')
 ed.remove_nodes([call])
 # Presentation reads the result snapshot only. AAA1S's burst is currently the
 # unique Excalibur.Main Magic hit; physical plant and Burn/Ground are separate.
 fx=assets['OwnerEffects'];a.need('PresentAAA1SBurstHit'not in before['OwnerEffects'],'Unexpected existing burst handler')
 a.declare(fx,'PresentAAA1SBurstHit',{'Result':'ARCombatDamageResult'});a.compile_bp(fx)
 g=a.Graph(fx,'PresentAAA1SBurstHit');r=g.split('ARCombatDamageResult',g.input('Result'));ctx=g.split('ARDamageHitContext',r('HitContext'));src=g.split('ARSourceInfo',ctx('SourceSnapshot'))
 g.branch(g.valid(g.owner()));g.branch(g.math('EqualEqual_ByteByte',A=r('Outcome'),B=2));g.branch(g.same(ctx('Attacker'),g.owner()))
 g.branch(g.math('EqualEqual_NameName',A=src('SourceId'),B='Excalibur.Main'));g.branch(g.math('EqualEqual_ByteByte',A=ctx('Attribute'),B=2))
 g.method('OwnerEffects','EmitEffect',Kind=2,Location=ctx('TargetLocationSnapshot'),Direction='1,0,0',Scale=3.125,Lifetime=.7,WorldClock=False)
 for i,node in enumerate(g.ed.list_all_nodes()):node.set_node_pos(unreal.IntPoint((i//4)*420,(i%4)*240))
 ed=a.G.get_graph_editor_by_name(fx,'PresentHit');entry=ed.find_graph_entry_pin();old=list(entry.list_connected_pins());a.need(len(old)==1,'Original presentation entry preserved');entry.break_pin_links()
 node=ed.add_call_function_node(a.function_path('OwnerEffects','PresentAAA1SBurstHit'));fn=next(n for n in ed.list_all_nodes()if n.get_class().get_name()=='K2Node_FunctionEntry')
 a.need(fn.find_output_pin('Result').try_create_connection(node.find_input_pin('Result')),'Actual result snapshot');a.need(entry.try_create_connection(node.find_input_pin('execute')),'Burst presentation prefix')
 for p in old:a.need(node.find_output_pin('then').try_create_connection(p),'All existing hit presentation follows')
 allowed={'Attack':['FireKingsStrike'],'OwnerEffects':['PresentHit','PresentAAA1SBurstHit']}
 for role,bp in assets.items():
  a.compile_bp(bp)
  bad=[gr.get_name()for gr in a.B.list_graphs(bp)if gr.get_name()in before[role]and gr.get_name()not in allowed[role]and signature(gr)!=before[role][gr.get_name()]]
  a.need(not bad,'Unexpected graph change '+role+str(bad))
 for bp in assets.values():a.save(bp)
 a.need(all((P/k).exists()and sha(P/k)==v for k,v in protected.items()),'Protected files changed')
 report=dict(success=True,changedGraphs=allowed,hashes={str(f.relative_to(P)):sha(f)for f in targets.values()},protectedFiles=len(protected),unchangedGraphs={r:sum(n not in allowed[r]for n in before[r])for r in assets},gameplayChanged=False,king='Actual hit Kind8 only; ground wave/aura preserved',aaa='Only applied Excalibur.Main Magic result shows red hit at actual 1.5 second burst; physical plant unchanged')
 (OUT/'patch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:
 (OUT/'patch_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
