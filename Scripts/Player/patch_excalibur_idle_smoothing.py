"""Targeted display-only smoothing for Excalibur idle grip; does not touch gameplay."""
import sys,json,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import B,G,A,Graph,V,pin,need,compile_bp,save,declare,variable
O=P/'Saved/ExcaliburIdleSmoothing_20261029';O.mkdir(parents=True,exist_ok=True)
result={'success':False}
try:
 bp=A.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual');need(bp,'Visual')
 existing=set(str(x) for x in B.list_member_variable_names(bp,False))
 for name,typ,default in [('IdleSmoothAngle','real','0'),('IdleSmoothTime','real','0'),('IdleSmoothReady','bool','false'),('IdleTurnSpeed','real','900')]:
  need(name not in existing,'Already present '+name);variable(bp,name,typ,default)
 B.set_blueprint_variable_instance_editable(bp,'IdleTurnSpeed',True)
 declare(bp,'UpdateSmoothedIdleAngle',{'TargetAngle':'real'},{'DisplayedAngle':'real'});compile_bp(bp)
 g=Graph(bp,'UpdateSmoothedIdleAngle');elapsed=g.sub(g.now(),g.get('IdleSmoothTime'))
 snap=g.either(g.no(g.get('IdleSmoothReady')),g.gt(elapsed,.20))
 normal=g.branch(snap)
 g.set('IdleSmoothAngle',g.input('TargetAngle'));g.set('IdleSmoothTime',g.now());g.set('IdleSmoothReady',True);g.result(DisplayedAngle=g.get('IdleSmoothAngle'))
 g.at(normal)
 step=g.mul(g.get('IdleTurnSpeed'),g.math('FClamp',Value=elapsed,Min=0,Max=.20))
 diff=g.math('NormalizeAxis',Angle=g.sub(g.input('TargetAngle'),g.get('IdleSmoothAngle')))
 movement=g.math('FClamp',Value=diff,Min=g.mul(step,-1),Max=step)
 g.set('IdleSmoothAngle',g.math('NormalizeAxis',Angle=g.add(g.get('IdleSmoothAngle'),movement)))
 g.set('IdleSmoothTime',g.now());g.result(DisplayedAngle=g.get('IdleSmoothAngle'));compile_bp(bp)
 ed=G.get_graph_editor_by_name(bp,'ResetIdle')
 sel=next(n for n in ed.list_all_nodes() if n.get_name()=='K2Node_CallFunction_27')
 out=pin(sel,'ReturnValue',True);original=list(out.list_connected_pins());need(len(original)==3,'Expected angle consumers')
 n=ed.add_call_function_node(B.generated_class(bp).get_path_name()+'.UpdateSmoothedIdleAngle');need(n,'smooth function call')
 for dest in original:
  dest.break_pin_links();need(pin(n,'DisplayedAngle',True).try_create_connection(dest),'smooth angle to existing consumer')
 need(out.try_create_connection(pin(n,'TargetAngle')),'original target angle')
 hand=next(x for x in ed.list_all_nodes() if x.get_class().get_name()=='K2Node_VariableSet' and str(x.get_node_title()).replace(' ','')=='SetHandOffset')
 d=pin(hand,'execute');old=list(d.list_connected_pins());need(len(old)==1,'hand execution path');d.break_pin_links();need(old[0].try_create_connection(pin(n,'execute')),'smooth before grip');need(pin(n,'then',True).try_create_connection(d),'continue grip')
 compile_bp(bp);save(bp);result.update(success=True,rateDegPerPlayerSecond=900,maxInactiveGap=.2,scope='ResetIdle and new presentation helper only',gameplayChanged=False)
except Exception:result['error']=traceback.format_exc()
(O/'patch.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
