"""Restore the original X raise curve and its clamped raised pose through cast end."""
import json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import *
OUT=P/'Saved/ExcaliburRaisedHold_20261029';OUT.mkdir(parents=True,exist_ok=True)
def signature(graph):
    return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins())),sort_keys=True) for n in G.get_graph_editor(graph).list_all_nodes())
def number(p):
    links=p.list_connected_pins()
    if not links:return float(p.get_pin_value())
    return float(pin(links[0].get_owning_node(),'Value').get_pin_value())
r={'success':False}
try:
    need(not(OUT/'patch.json').exists(),'Already attempted; inspect receipt')
    bp=A.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual')
    before={gr.get_name():signature(gr) for gr in B.list_graphs(bp)}
    original_curve=[(v.x,v.y,v.z) for v in unreal.get_default_object(B.generated_class(bp)).get_editor_property('Curve31')]
    need(len(original_curve)>1,'Existing X raise curve')
    ed=G.get_graph_editor(B.find_graph(bp,'SetMotion'));entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
    first=pin(entry,'then',True).list_connected_pins();need(len(first)==1,'One motion entry');branch=first[0].get_owning_node();need(branch.get_class().get_name()=='K2Node_IfThenElse','Expected rejected idle bypass')
    condition=pin(branch,'Condition').list_connected_pins()[0].get_owning_node();need(number(pin(condition,'B'))==31,'Only initial X bypass')
    old=pin(branch,'else',True).list_connected_pins();need(len(old)==1,'Original curve continuation')
    cursor=pin(branch,'then',True);calls=[];terminal=None
    while cursor.list_connected_pins():
        n=cursor.list_connected_pins()[0].get_owning_node()
        if n.get_class().get_name()=='K2Node_FunctionResult':terminal=n;break
        need(n.get_class().get_name()=='K2Node_CallFunction' and len(calls)<2,'Expected only facing and ResetIdle calls')
        calls.append(n);cursor=pin(n,'then',True)
    need(len(calls)==2,'Two rejected idle helpers')
    remove=[branch,condition]+calls
    b_links=pin(condition,'B').list_connected_pins()
    if b_links:remove.append(b_links[0].get_owning_node())
    if terminal and len(pin(terminal,'execute').list_connected_pins())==1:remove.append(terminal)
    pin(entry,'then',True).break_pin_links();need(pin(entry,'then',True).try_create_connection(old[0]),'Restore original SetMotion entry');ed.remove_nodes(remove)
    ed=G.get_graph_editor(B.find_graph(bp,'ApplyPlayerDepthLayer'));matches=[]
    for n in ed.list_all_nodes():
        if n.get_class().get_name()!='K2Node_VariableGet' or not n.find_output_pin('MotionKind').is_valid():continue
        for link in pin(n,'MotionKind',True).list_connected_pins():
            c=link.get_owning_node()
            try:
                if number(pin(c,'B'))==31:matches.append((n,c))
            except Exception:pass
    need(len(matches)==1,'One rejected idle-X depth extension');getter,compare=matches[0]
    uses=pin(compare,'ReturnValue',True).list_connected_pins();need(len(uses)==1,'One OR consumer');or_node=uses[0].get_owning_node();need(str(uses[0].get_pin_name())=='B','Added X is OR B')
    original=pin(or_node,'A').list_connected_pins();need(len(original)==1,'Original idle-only condition')
    for consumer in list(pin(or_node,'ReturnValue',True).list_connected_pins()):consumer.break_pin_links();need(original[0].try_create_connection(consumer),'Restore original action depth')
    remove=[getter,compare,or_node];b_links=pin(compare,'B').list_connected_pins()
    if b_links:remove.append(b_links[0].get_owning_node())
    ed.remove_nodes(remove);compile_bp(bp)
    curve=[(v.x,v.y,v.z) for v in unreal.get_default_object(B.generated_class(bp)).get_editor_property('Curve31')];need(curve==original_curve,'Original raise pixels/curve preserved')
    unexpected=[gr.get_name() for gr in B.list_graphs(bp) if gr.get_name() not in ['SetMotion','ApplyPlayerDepthLayer'] and signature(gr)!=before.get(gr.get_name())]
    need(not unexpected,'Other graph changes '+str(unexpected))
    need(sum(abs(a-b) for a,b in zip(curve[0],curve[-1]))<2,'Old terminal frame is resting reset')
    need(sum(abs(a-b) for a,b in zip(curve[-2],curve[-1]))>10,'Raised peak precedes reset')
    held_curve=curve[:-1]+[curve[-2]]
    unreal.get_default_object(B.generated_class(bp)).set_editor_property('Curve31',[unreal.Vector(*v) for v in held_curve]);save(bp)
    r.update(success=True,changedGraphs=['SetMotion','ApplyPlayerDepthLayer'],protectedGraphs=len(before)-2,originalCurve31=curve,curve31=held_curve,raiseSeconds=(len(curve)-2)/30,raisedCurveAdjusted=True,hold='raised peak replaces old resting reset; final sample clamps until cast completion')
except Exception:r['error']=traceback.format_exc();unreal.log_error(r['error'])
(OUT/'patch.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
