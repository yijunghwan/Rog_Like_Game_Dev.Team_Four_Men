"""Approved lightning redesign; preserve source IDs, damage paths and other on-hit effects."""
import json,sys,traceback,hashlib
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
OUT=P/'Saved/Lightning45_20261029';OUT.mkdir(parents=True,exist_ok=True);a.OUT=OUT
def signature(gr):
    return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins())),sort_keys=True) for n in a.G.get_graph_editor(gr).list_all_nodes())
def editor(bp,fn):return a.G.get_graph_editor_by_name(bp,fn)
def node(bp,fn,name):return next(n for n in editor(bp,fn).list_all_nodes() if n.get_name()==name)
def change(bp,fn,name,pin,before,after):
    p=node(bp,fn,name).find_input_pin(pin);a.need(p.is_valid() and not p.list_connected_pins() and abs(float(p.get_pin_value())-before)<1e-6,'Original '+fn+'/'+name+'.'+pin);a.need(p.set_pin_value(str(after)),'Change '+fn)
r={'success':False}
try:
    a.need(not(OUT/'patch.json').exists(),'Already attempted; inspect receipt')
    rt,fx=a.bp('Runtime'),a.bp('OwnerEffects');before={bp.get_name():{gr.get_name():signature(gr) for gr in a.B.list_graphs(bp)} for bp in [rt,fx]}
    targets={P/'Content/Game/Objects/Items/Weapons/Excalibur/RunTime/BP_Excalibur_W.uasset',P/'Content/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_OwnerEffects.uasset'}
    protected={str(q.relative_to(P)):hashlib.sha256(q.read_bytes()).hexdigest() for root in ['Content','Source','Config'] for q in (P/root).rglob('*') if q.is_file() and q not in targets}
    (OUT/'protected.json').write_text(json.dumps(protected,indent=2),encoding='utf8')
    a.declare(rt,'GainLightningFromWeaponHit',{'Result':'ARCombatDamageResult'});a.compile_bp(rt)
    g=a.Graph(rt,'GainLightningFromWeaponHit');g.branch(g.valid(g.owner()));ex=g.get('Execution');g.branch(g.valid(ex));g.branch(g.no(g.get('Finished',ex,'Attack')))
    result=g.split('ARCombatDamageResult',g.input('Result'));ctx=g.split('ARDamageHitContext',result('HitContext'));src=g.split('ARSourceInfo',ctx('SourceSnapshot'))
    g.branch(result('bOnHitEffectsTriggered'));g.branch(g.math('EqualEqual_ByteByte',A=result('Outcome'),B=2));g.branch(g.same(ctx('Attacker'),g.owner()))
    g.branch(g.math('EqualEqual_NameName',A=src('SourceId'),B='Excalibur.Main'));g.branch(g.math('EqualEqual_ByteByte',A=ctx('Attribute'),B=0))
    kind=g.get('Kind',ex,'Attack');basic=g.yes(g.ge(kind,1),g.le(kind,3));skill=g.yes(g.ge(kind,11),g.le(kind,14));g.branch(g.math('BooleanOR',A=basic,B=skill))
    # Only the synchronous main Physical hit is eligible. AAA1S's later Magic
    # burst, orbit/throw swords, burn, field, torch and relic on-hits cannot enter.
    g.set('LightningDeadline',g.add(g.now(),10));g.branch(g.no(g.get('Inherited',g.get('Effects'),'OwnerEffects')));g.branch(g.lt(g.get('Lightning'),45))
    gain=g.math('SelectInt',A=3,B=1,bPickA=skill);g.method('Runtime','SetLightningStacks',Count=g.math('Min',A=g.math('Add_IntInt',A=g.get('Lightning'),B=gain),B=45));g.result()
    a.compile_bp(rt)
    # Replace only the lightning branch. Preserve charge recovery and lake damage.
    ed=editor(rt,'HandleCombatHit');sequence=node(rt,'HandleCombatHit','K2Node_ExecutionSequence_1');out=sequence.find_output_pin('then_1');old=list(out.list_connected_pins());a.need(len(old)==1 and old[0].get_owning_node().get_name()=='K2Node_IfThenElse_13','Original lightning branch')
    entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry');out.break_pin_links();call=ed.add_call_function_node(a.function_path('Runtime','GainLightningFromWeaponHit'));a.need(out.try_create_connection(call.find_input_pin('execute')),'New lightning hit route');a.need(entry.find_output_pin('Result').try_create_connection(call.find_input_pin('Result')),'Original combat snapshot')
    ed.remove_nodes([node(rt,'HandleCombatHit',n) for n in ['K2Node_IfThenElse_13','K2Node_VariableSet_4','K2Node_VariableSet_5','K2Node_CallFunction_19']])
    # A missed skill neither creates a gain budget nor refreshes stack duration.
    ed=editor(rt,'StartKnightSwordsmanship');first=node(rt,'StartKnightSwordsmanship','K2Node_VariableSet_2');last=node(rt,'StartKnightSwordsmanship','K2Node_VariableSet_3');left=list(first.find_input_pin('execute').list_connected_pins());right=list(last.find_output_pin('then').list_connected_pins());a.need(len(left)==len(right)==1,'Skill budget/deadline chain');ed.remove_nodes([first,last]);a.need(left[0].try_create_connection(right[0]),'Preserve skill dispatch')
    change(rt,'SetLightningStacks','K2Node_CallFunction_4','Max',30,45)
    for ident,old,new in [('K2Node_CallFunction_21',10,15),('K2Node_CallFunction_23',20,30),('K2Node_CallFunction_25',30,45)]:change(rt,'RefreshLightning',ident,'Value',old,new)
    change(rt,'HandleCombatReceived','K2Node_CallFunction_9','Value',5,9)
    change(rt,'TickWeapon','K2Node_CallFunction_6','Value',10,15)
    change(fx,'ActivateInheritance','K2Node_CallFunction_29','Count',30,45)
    allowed={rt.get_name():{'HandleCombatHit','StartKnightSwordsmanship','SetLightningStacks','RefreshLightning','HandleCombatReceived','TickWeapon'},fx.get_name():{'ActivateInheritance'}}
    for bp in [rt,fx]:
        a.compile_bp(bp);unexpected=[gr.get_name() for gr in a.B.list_graphs(bp) if gr.get_name() in before[bp.get_name()] and gr.get_name() not in allowed[bp.get_name()] and signature(gr)!=before[bp.get_name()][gr.get_name()]];a.need(not unexpected,'Unexpected '+str(unexpected))
    for bp in [rt,fx]:a.save(bp)
    a.need(all(hashlib.sha256((P/q).read_bytes()).hexdigest()==h for q,h in protected.items()),'Protected files changed')
    r.update(success=True,cap=45,gain={'basic':1,'skill1':3,'AAA1S':'physical plant only'},penetrationThresholds=[15,30,45],penetrationValues=[20,30,40],decay={'seconds':10,'loss':15,'healthHitLoss':9},inheritance=45,protectedFiles=len(protected),protectedGraphs=sum(len(v)-len(allowed[k]) for k,v in before.items()),sourceIDsUnchanged=True)
except Exception:r['error']=traceback.format_exc();unreal.log_error(r['error'])
(OUT/'patch.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
