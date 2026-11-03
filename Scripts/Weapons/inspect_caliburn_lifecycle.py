import sys,json
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/CaliburnFamily_20261029'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
result={}
for role,fn in [('Runtime','UnregisterWeapon'),('Runtime','RegisterWeapon'),('OwnerEffects','EventGraph'),('OwnerEffects','TickEffects')]:
    gr=next(x for x in a.B.list_graphs(a.bp(role)) if x.get_name()==fn)
    result[role+'.'+fn]=[dict(id=n.get_name(),title=str(n.get_node_title()),pins=[dict(name=str(q.get_pin_name()),value=str(q.get_pin_value()),links=[p.get_owning_node().get_name()+'.'+str(p.get_pin_name()) for p in q.list_connected_pins()]) for q in n.list_all_pins()]) for n in a.G.get_graph_editor(gr).list_all_nodes() if n.get_class().get_name() in ['K2Node_CallFunction','K2Node_Event']]
(OUT/'lifecycle.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
