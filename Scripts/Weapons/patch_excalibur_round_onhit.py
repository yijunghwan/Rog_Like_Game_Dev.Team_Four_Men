"""User-approved 13 on-hits, King 6/6 and first-X/recoil skill charges only."""
import sys,json,shutil,hashlib,traceback,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Weapons/Excalibur'))
from bp_authoring import *
OUT=P/'Saved/ExcaliburRoundOnHit_20261016';OUT.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def signature(gr):
 return sorted(json.dumps({'name':n.get_name(),'class':n.get_class().get_name(),'pins':sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(l.get_owning_node().get_name()+'.'+str(l.get_pin_name()) for l in p.list_connected_pins())) for p in n.list_all_pins())},sort_keys=True) for n in G.get_graph_editor(gr).list_all_nodes())
def insert_after(asset,fn,var,extra,count,truth=None):
 ed=G.get_graph_editor_by_name(asset,fn)
 nodes=[n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_VariableSet' and n.find_input_pin(var).is_valid() and (truth is None or str(n.find_input_pin(var).get_pin_value()).lower()==truth)]
 need(len(nodes)==1,'Unique state commit '+fn+':'+var)
 end=nodes[0].find_output_pin('then');old=list(end.list_connected_pins());need(bool(old),'Existing state continuation '+fn)
 end.break_pin_links();call=ed.add_call_function_node(function_path('OwnerEffects',extra));put(call,'Count',count)
 need(end.try_create_connection(call.find_input_pin('execute')),'Post commit '+fn)
 for pin in old:need(call.find_output_pin('then').try_create_connection(pin),'Preserve '+fn)
def request_node(asset,fn):
 nodes=[n for n in G.get_graph_editor_by_name(asset,fn).list_all_nodes() if n.find_input_pin('bApplyOnHitEffects').is_valid()]
 need(len(nodes)==1,'Unique request '+fn);return nodes[0]
try:
 need(not (OUT/'patch.json').exists(),'Completed patch exists')
 assets={role:bp(role) for role in ['Runtime','OwnerEffects','Attack']}
 targets={role:P/'Content'/Path(obj.get_path_name().split('.')[0].removeprefix('/Game/')).with_suffix('.uasset') for role,obj in assets.items()}
 protected={str(p):sha(p) for d in ['Source','Config','Content'] for p in (P/d).rglob('*') if p.is_file() and p not in targets.values()}
 for p in [P/'VERSION',P/'유물_작업검증.md']:protected[str(p)]=sha(p)
 before={role:{gr.get_name():signature(gr) for gr in B.list_graphs(obj)} for role,obj in assets.items()}
 for role,p in targets.items():
  dest=OUT/'Before'/p.relative_to(P);dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists():need(sha(dest)==sha(p),'Existing backup differs '+role)
  else:shutil.copy2(p,dest)
 rt,fx,attack=assets['Runtime'],assets['OwnerEffects'],assets['Attack']
 for fn in ['PlayRoundStage','FireKingsStrike']:
  n=request_node(attack,fn);pin=n.find_input_pin('bApplyOnHitEffects');need(not pin.list_connected_pins() and str(pin.get_pin_value()).lower()=='false','Existing on-hit false '+fn);put(n,'bApplyOnHitEffects',True)
  if fn=='FireKingsStrike':
   for key in ['AttackPowerCoefficient','SpellPowerCoefficient']:
    pin=n.find_input_pin(key);need(not pin.list_connected_pins() and float(str(pin.get_pin_value()))==5,'Existing King coefficient '+key);put(n,key,6)
 declare(rt,'SetLiberationSkillCharges',{'Count':'int'});compile_bp(rt)
 g=Graph(rt,'SetLiberationSkillCharges');g.branch(V(g.api('ARLoadoutItemInstance.IsRegistered')))
 g.set('Charges',g.math('Max',A=0,B=g.math('Min',A=g.input('Count'),B=3)))
 period=V(g.api('ARStatsBlueprintLibrary.CalculateSkillCooldown',Target=g.owner(),BaseCooldown=10,MinimumCooldown=.001,bScaleWithAttackSpeed=False,bApplyCooldownReduction=True))
 g.set('ChargeDeadline',g.add(g.now(),period));g.method('Runtime','PublishUIState');compile_bp(rt)
 declare(fx,'SetLiberationSkillCharges',{'Count':'int'});compile_bp(fx)
 g=Graph(fx,'SetLiberationSkillCharges');g.branch(g.valid(g.get('Runtime')));runtime=g.cast(g.get('Runtime'),'Runtime');g.method('Runtime','SetLiberationSkillCharges',target=runtime,Count=g.input('Count'))
 insert_after(fx,'ActivateInheritance','Inherited','SetLiberationSkillCharges',3,'true')
 # RecoilDeadline is set only behind Inherited + Recoil guards. Death/unregister
 # without recoil never enters this call; X recast never enters ActivateInheritance.
 insert_after(fx,'EndInheritance','RecoilDeadline','SetLiberationSkillCharges',0)
 allowed={'Runtime':['SetLiberationSkillCharges'],'OwnerEffects':['ActivateInheritance','EndInheritance','SetLiberationSkillCharges'],'Attack':['PlayRoundStage','FireKingsStrike']}
 for role,obj in assets.items():
  compile_bp(obj);bad=[gr.get_name() for gr in B.list_graphs(obj) if gr.get_name() in before[role] and gr.get_name() not in allowed[role] and signature(gr)!=before[role][gr.get_name()]];need(not bad,'Unexpected graph change '+role+str(bad))
 for obj in assets.values():save(obj)
 need(all(sha(Path(p))==h for p,h in protected.items()),'Protected file changes')
 report={'success':True,'changed_graphs':allowed,'hashes':{str(p.relative_to(P)):sha(p) for p in targets.values()},'protected_files':protected,'on_hit':True,'king':[6,6],'charges':{'first_activation':3,'recast_refill':False,'recoil_start':0,'recharge':'fresh 10 Player seconds, CDR applied; not locked during recoil'},'other_graphs_preserved':{role:sum(n not in allowed[role] for n in before[role]) for role in assets}}
 (OUT/'patch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');unreal.log('EXCALIBUR_ROUND_ONHIT_PATCH_OK')
except Exception:
 (OUT/'patch_error.txt').write_text(traceback.format_exc(),encoding='utf8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
