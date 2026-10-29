"""Hide only the equipped Excalibur visual when its owner dies."""
import json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import B,G,A,Graph,V,pin,need,compile_bp,save,declare
OUT=P/'Saved/ExcaliburWingConcept_20261029';OUT.mkdir(parents=True,exist_ok=True)
def signature(graph):
 return sorted(json.dumps({'name':n.get_name(),'type':n.get_class().get_name(),'pins':sorted((str(p.get_pin_name()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins())},sort_keys=True) for n in G.get_graph_editor(graph).list_all_nodes())
r={'success':False}
try:
 bp=A.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_OwnerEffects');need(bp,'OwnerEffects');before={g.get_name():signature(g) for g in B.list_graphs(bp)}
 need('HideEquippedVisualForDeath' not in before,'Already patched')
 declare(bp,'HideEquippedVisualForDeath');compile_bp(bp)
 g=Graph(bp,'HideEquippedVisualForDeath');no=g.branch(g.valid(g.get('Visual')));g.engine('Actor.SetActorHiddenInGame',self=g.get('Visual'),bNewHidden=True);g.result();g.at(no);g.result();compile_bp(bp)
 ed=G.get_graph_editor_by_name(bp,'HandleOwnerDeath');setter=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_VariableSet' and n.find_input_pin('CleanupDone').is_valid())
 old=list(pin(setter,'then',True).list_connected_pins());need(len(old)==1,'Expected death continuation')
 call=ed.add_call_function_node(B.generated_class(bp).get_path_name()+'.HideEquippedVisualForDeath');need(call,'Hide call');pin(setter,'then',True).break_pin_links();need(pin(setter,'then',True).try_create_connection(pin(call,'execute')),'Enter hide');need(pin(call,'then',True).try_create_connection(old[0]),'Keep death cleanup')
 compile_bp(bp);unexpected=[gr.get_name() for gr in B.list_graphs(bp) if gr.get_name() in before and gr.get_name()!='HandleOwnerDeath' and signature(gr)!=before[gr.get_name()]];need(not unexpected,'Unexpected changes '+str(unexpected));save(bp)
 r.update(success=True,changed=['HandleOwnerDeath','HideEquippedVisualForDeath'],otherGraphsUnchanged=len(before)-1)
except Exception:r['error']=traceback.format_exc()
(OUT/'death_patch.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
