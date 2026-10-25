"""Approved content-only timing/radius/cooldown patch. DOT/shared code untouched."""
import json,sys,hashlib,traceback,math
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_BalanceVFX_20261023';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT;changes=[]
def ed(role,fn):return a.G.get_graph_editor_by_name(a.bp(role),fn)
def change(role,fn,node,pin,old,new):
 n=next(n for n in ed(role,fn).list_all_nodes()if n.get_name()==node);p=n.find_input_pin(pin);a.need(abs(float(str(p.get_pin_value()))-old)<1e-7,fn+'.'+node+' baseline');a.put(n,pin,new);changes.append([role,fn,node,pin,old,new])
def raw_graph(role,fn):
 g=object.__new__(a.Graph);g.asset=a.bp(role);g.name=fn;g.ed=ed(role,fn);g.used_result=False;return g
def prefix(role,fn,helper,helper_role=None,kind_gate=False):
 g=raw_graph(role,fn);entry=g.ed.find_graph_entry_pin();old=list(entry.list_connected_pins());entry.break_pin_links();g.cursor=a.V(entry.get_owning_node(),str(entry.get_pin_name()))
 if kind_gate:
  tail=g.branch(g.eq(g.get('Kind'),21));invalid=g.branch(g.valid(g.get('Runtime')));rt=g.cast(g.get('Runtime'),'Runtime');g.method('Runtime',helper,target=rt);end=g.cursor
  for p in old:a.need(end.handle().try_create_connection(p),'Continue true '+fn);a.need(tail.handle().try_create_connection(p),'Continue false '+fn);a.need(invalid.handle().try_create_connection(p),'Continue invalid '+fn)
 else:
  g.method(helper_role or role,helper)
  for p in old:a.need(g.cursor.handle().try_create_connection(p),'Continue '+fn)
def append_to(role,fn,node,helper,helper_role,target=None):
 g=raw_graph(role,fn);n=next(n for n in g.ed.list_all_nodes()if n.get_name()==node);pin=n.find_output_pin('then');old=list(pin.list_connected_pins());pin.break_pin_links();g.cursor=a.V(n,'then');g.method(helper_role,helper,target=target(g)if target else None)
 for p in old:a.need(g.cursor.handle().try_create_connection(p),'Append '+fn)
try:
 a.need((OUT/'before.json').exists()and not(OUT/'balance.json').exists(),'Audit required; do not replay')
 for node,pin,old,new in [('K2Node_VariableSet_138','EndTime',1.5,1.2),('K2Node_VariableSet_139','HitAt',1,.7),('K2Node_VariableSet_140','HitUntil',1.2,.9),('K2Node_VariableSet_146','MoveStart',1,.7),('K2Node_VariableSet_147','MoveEnd',1.2,.9),('K2Node_MakeStruct_19','AttackPowerCoefficient',1.6,1.3),('K2Node_VariableSet_153','EndTime',1.48,1.2),('K2Node_VariableSet_154','HitAt',.8,.7),('K2Node_VariableSet_155','HitUntil',.98,.9),('K2Node_VariableSet_161','MoveStart',.8,.7),('K2Node_VariableSet_162','MoveEnd',.98,.9),('K2Node_CallFunction_31','Value',.18,.2),('K2Node_CallFunction_18','Value',200,250),('K2Node_VariableSet_195','HitAt',.6,.5),('K2Node_VariableSet_196','HitUntil',.7,.6)]:change('Attack','InitializeExecution',node,pin,old,new)
 change('Runtime','StartBasicThird','K2Node_CallFunction_4','Value',150,120)
 for fn in ['CommitTorchFullAttack']:
  for n in ed('Attack',fn).list_all_nodes():
   p=n.find_input_pin('Value')
   if p.is_valid()and str(p.get_pin_value())=='350':a.put(n,'Value',400);changes.append(['Attack',fn,n.get_name(),'Value',350,400])
 # Keep the actual hand/weapon poses aligned using piecewise time remapping.
 v=a.bp('Visual');cdo=unreal.get_default_object(a.cls('Visual'))
 for kind,points,end in [(3,[(0,0),(.7,1),(.9,1.2),(1.2,1.5)],1.2),(11,[(0,0),(.7,.8),(.9,.98),(1.2,1.48)],1.2),(14,[(0,0),(.5,.6),(.6,.7),(1.5,1.5)],1.5)]:
  old=list(cdo.get_editor_property('Curve'+str(kind)));new=[]
  for f in range(round(end*30)+1):
   t=f/30;i=next((i for i in range(len(points)-1)if t<=points[i+1][0]),len(points)-2);x,y=points[i];xx,yy=points[i+1];pos=min(len(old)-1,(y+(yy-y)*(t-x)/(xx-x))*30);lo=int(pos);hi=min(len(old)-1,lo+1);u=pos-lo;new.append(old[lo]*(1-u)+old[hi]*u)
  cdo.set_editor_property('Curve'+str(kind),new)
 for fn in ['UpdateApprovedHTML']:
  for n in ed('Visual',fn).list_all_nodes():
   p=n.find_input_pin('Value')
   if p.is_valid()and str(p.get_pin_value())=='0.6':a.put(n,'Value',.5)
 change('Visual','UpdateApprovedHTML','K2Node_CallFunction_32','Value',1,.9)
 change('Visual','UpdateRunes','K2Node_CallFunction_6','Value',.6,.5)
 change('Visual','UpdateRunes','K2Node_PromotableOperator_6','B',.9,1)
 change('Visual','UpdateActionGripHand','K2Node_CallFunction_17','Value',.6,.5)
 change('Visual','UpdateBladeMaterial','K2Node_CallFunction_38','Value',.6,.5)
 for n in ed('Attack','SyncOwnerBodyPose').list_all_nodes():
  for pn in ['Value','B','Duration']:
   pin=n.find_input_pin(pn)
   if pin.is_valid()and not pin.list_connected_pins()and str(pin.get_pin_value())=='0.7':a.put(n,pn,.6)
 # Correct the ordinary wind phase literals together with the gameplay hit times.
 for n in ed('Attack','UpdateVisual').list_all_nodes():
  for pin in n.list_all_pins():
   if pin.list_connected_pins():continue
   pn=str(pin.get_pin_name());val=str(pin.get_pin_value())
   if pn not in ['Value','A','B']:continue
   if val=='0.8':a.put(n,pn,.7)
   elif val=='0.98':a.put(n,pn,.9)
 # Clock waiting is weapon-local. The native registered cooldown is kept full
 # during charging, not cleared: this also protects remembered drop cooldowns.
 rt=a.bp('Runtime')
 for name,kind in [('TorchCooldownPending','bool'),('TorchCooldownSeconds','real'),('TorchReleaseDeadline','real')]:a.variable(rt,name,kind)
 for fn in ['BeginTorchCooldownWait','MaintainTorchCooldownWait','CompleteTorchCooldown','CommitTorchCooldown']:a.declare(rt,fn)
 a.compile_bp(rt)
 g=a.Graph(rt,'BeginTorchCooldownWait');g.set('TorchCooldownPending',True);g.set('TorchReleaseDeadline',0);g.set('TorchCooldownSeconds',a.V(g.api('ARStatsBlueprintLibrary.CalculateSkillCooldown',Target=g.owner(),BaseCooldown=20,MinimumCooldown=.001,bScaleWithAttackSpeed=False,bApplyCooldownReduction=True)));g.method('Runtime','MaintainTorchCooldownWait')
 g=a.Graph(rt,'MaintainTorchCooldownWait');g.branch(g.get('TorchCooldownPending'));g.branch(a.V(g.api('ARLoadoutItemInstance.IsRegistered')));remaining=g.math('FMax',A=g.sub(g.get('TorchReleaseDeadline'),g.now()),B=0);g.api('ARLoadoutItemInstance.SetItemSkillCooldown',SkillId='TorchLight',CooldownSeconds=g.add(g.get('TorchCooldownSeconds'),remaining))
 g=a.Graph(rt,'CompleteTorchCooldown');g.branch(g.get('TorchCooldownPending'));g.branch(a.V(g.api('ARLoadoutItemInstance.IsRegistered')));g.set('TorchCooldownPending',False);g.api('ARLoadoutItemInstance.SetItemSkillCooldown',SkillId='TorchLight',CooldownSeconds=g.get('TorchCooldownSeconds'))
 g=a.Graph(rt,'CommitTorchCooldown');g.branch(g.get('TorchCooldownPending'));g.set('TorchReleaseDeadline',g.add(g.now(),.24));g.method('Runtime','MaintainTorchCooldownWait')
 prefix('Runtime','StartTorchLight','BeginTorchCooldownWait');prefix('Runtime','TickWeapon','MaintainTorchCooldownWait')
 for fn in ['FireTorchNormal','FireTorchFullAttack']:prefix('Attack',fn,'CompleteTorchCooldown',kind_gate=False,helper_role='Attack')if False else None
 # Attack wrappers ensure target Runtime rather than accidentally calling self.
 for helper,method in [('CompleteTorchCooldownForOwner','CompleteTorchCooldown'),('CommitTorchCooldownForOwner','CommitTorchCooldown')]:
  a.declare(a.bp('Attack'),helper)
 a.compile_bp(a.bp('Attack'))
 for helper,method in [('CompleteTorchCooldownForOwner','CompleteTorchCooldown'),('CommitTorchCooldownForOwner','CommitTorchCooldown')]:
  g=a.Graph(a.bp('Attack'),helper);g.branch(g.valid(g.get('Runtime')));target=g.cast(g.get('Runtime'),'Runtime');g.method('Runtime',method,target=target)
 for fn in ['FireTorchNormal','FireTorchFullAttack']:prefix('Attack',fn,'CompleteTorchCooldownForOwner')
 prefix('Attack','CommitTorchFullAttack','CommitTorchCooldownForOwner');prefix('Attack','CancelExecution','CompleteTorchCooldown',kind_gate=True)
 for role in ['Runtime','Attack','Visual']:a.compile_bp(a.bp(role))
 for role in ['Runtime','Attack','Visual']:a.save(a.bp(role))
 hashes={str(f.relative_to(P)):hashlib.sha256(f.read_bytes()).hexdigest()for role in ['Runtime','Attack','Visual']for f in[P/'Content'/Path(a.PATHS[role].removeprefix('/Game/')).with_suffix('.uasset')]}
 (OUT/'balance.json').write_text(json.dumps(dict(success=True,changes=changes,hashes=hashes,sharedCodeChanged=False,fieldQuarterSecondChangeDeferred=True,cooldown='native full cooldown held during charge; detonation/cancel starts countdown; committed launch reserved across drop'),indent=2),encoding='utf-8')
except Exception:(OUT/'balance-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
