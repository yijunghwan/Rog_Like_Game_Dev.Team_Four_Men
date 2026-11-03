"""Keep the initial sigils through cast; give seven-second owner-clock protection."""
import sys, json, traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve()
sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import *
import integrate_player_actions as integration
OUT=P/'Saved/ExcaliburCastProtection_20261029';OUT.mkdir(parents=True,exist_ok=True)
ROOT='/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_'
def signature(graph):
    return sorted(json.dumps(dict(name=n.get_name(),type=n.get_class().get_name(),pins=sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins())),sort_keys=True) for n in G.get_graph_editor(graph).list_all_nodes())
def make(g,typ,**kwargs):return V(g.action('Utilities|Struct|Make'+typ,**kwargs),typ)
report={'success':False}
try:
    need(not(OUT/'patch.json').exists(),'Already attempted; inspect receipt before reapplying')
    visual=A.load_asset(ROOT+'Visual');fx=A.load_asset(ROOT+'OwnerEffects')
    before={bp.get_name():{gr.get_name():signature(gr) for gr in B.list_graphs(bp)} for bp in [visual,fx]}
    ed=G.get_graph_editor(B.find_graph(visual,'ShowRoyalSigils'));candidates=[]
    for n in ed.list_all_nodes():
        for p in n.list_all_pins():
            if str(p.get_pin_name()) not in ['Value','B'] or p.list_connected_pins():continue
            try:
                if abs(float(str(p.get_pin_value()))-.3)<1e-6:candidates.append((n,p))
            except ValueError:pass
    need(len(candidates)==1,'Unique original initial-sigil duration: '+str(len(candidates)))
    need(candidates[0][1].set_pin_value('1.4'),'Extend initial sigils to end of cast')
    for name,typ in [('InheritanceArmorHandle','ARSuperArmorHandle'),('InheritanceCCHandle','ARCCImmunityHandle')]:
        integration.field(fx,name,typ)
        B.set_blueprint_variable_category(fx,name,'Excalibur|Inheritance')
    for name in ['ApplyInheritanceProtection','RemoveInheritanceProtection']:integration.function(fx,name)
    compile_bp(fx)
    g=Graph(fx,'ApplyInheritanceProtection');g.branch(g.valid(g.get('Player')))
    source=make(g,'ARSourceInfo',Category='Weapon',SourceId='Excalibur.InheritanceProtection',DisplayName='계승 보호')
    armor=make(g,'ARSuperArmorSpec',Duration=7,Source=source)
    result=g.api('ARStaggerComponent.AddSuperArmor',self=V(g.api('ARBaseCharacter.GetStaggerComponent',self=g.get('Player'))),Spec=armor)
    g.set('InheritanceArmorHandle',V(result))
    immunity=make(g,'ARCCImmunitySpec',Duration=7,Source=source)
    result=g.api('ARStatusEffectComponent.AddCCImmunity',self=V(g.api('ARBaseCharacter.GetStatusEffectComponent',self=g.get('Player'))),Spec=immunity)
    g.set('InheritanceCCHandle',V(result));g.result()
    g=Graph(fx,'RemoveInheritanceProtection');g.branch(g.valid(g.get('Player')))
    g.api('ARStaggerComponent.RemoveSuperArmor',self=V(g.api('ARBaseCharacter.GetStaggerComponent',self=g.get('Player'))),Handle=g.get('InheritanceArmorHandle'))
    g.api('ARStatusEffectComponent.RemoveCCImmunity',self=V(g.api('ARBaseCharacter.GetStatusEffectComponent',self=g.get('Player'))),Handle=g.get('InheritanceCCHandle'));g.result()
    compile_bp(fx)
    ed=G.get_graph_editor(B.find_graph(fx,'ActivateInheritance'))
    setter=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_VariableSet' and n.find_input_pin('Inherited').is_valid() and str(n.find_input_pin('Inherited').get_pin_value())=='true')
    call=ed.add_call_function_node(B.generated_class(fx).get_path_name()+'.ApplyInheritanceProtection')
    integration.insert_after(None,setter,call)
    integration.prepend(fx,'EndInheritance','RemoveInheritanceProtection')
    allowed={visual.get_name():{'ShowRoyalSigils'},fx.get_name():{'ActivateInheritance','EndInheritance'}}
    for bp in [visual,fx]:
        compile_bp(bp)
        changed=[gr.get_name() for gr in B.list_graphs(bp) if gr.get_name() in before[bp.get_name()] and gr.get_name() not in allowed[bp.get_name()] and signature(gr)!=before[bp.get_name()][gr.get_name()]]
        need(not changed,'Unexpected graph changes '+str(changed))
    for bp in [visual,fx]:save(bp)
    report.update(success=True,sigilSeconds=1.4,protectionSeconds=7,cleanup='exact handles; EndInheritance',protectedGraphs=sum(len(v) for v in before.values())-3)
except Exception:
    report['error']=traceback.format_exc();unreal.log_error(report['error'])
(OUT/'patch.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
unreal.SystemLibrary.quit_editor()
