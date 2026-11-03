from pathlib import Path
import json,sys,unreal
P=Path(unreal.Paths.project_dir()).resolve();sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
data={}
for role in ('Runtime','Visual','OwnerEffects','Attack'):
    bp=a.bp(role);default=unreal.get_default_object(a.cls(role))
    data[role]={'variables':{str(n):str(default.get_editor_property(str(n))) for n in a.B.list_member_variable_names(bp,False)},'graphs':{}}
    for graph in a.B.list_graphs(bp):
        if any(t in graph.get_name().lower() for t in ('ui','initializeexecution','torch','inheritance')):
            data[role]['graphs'][graph.get_name()]=[{'title':str(a.B.get_node_title(n)),'pins':{str(p.get_pin_name()):str(p.get_pin_value()) for p in n.list_all_pins()}} for n in a.G.get_graph_editor(graph).list_all_nodes()]
(P/'Saved/AcquisitionUI_20261102/left_hud_weapon_inspection.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.EditorPythonScripting.set_keep_python_script_alive(False)
