"""Correct the two swapped dimensions in the owned map parent's corner tests.

Preserve every other graph, pin value, room size, random tile variant and door.
"""
from pathlib import Path
import json,sys
import unreal as u
P=Path(u.Paths.project_dir());O=P/'Saved/WallAudit_20261113';O.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import pin,compile_bp
B=u.BlueprintEditorLibrary;G=u.BlueprintGraphEditor;E=u.EditorAssetLibrary
bp=u.load_asset('/Game/Game/Maps/Rooms/BP_RoomBase')
def snapshot():
    return {g.get_name():[dict(id=n.get_name(),type=n.get_class().get_name(),xy=[n.get_node_pos().x,n.get_node_pos().y],
        pins=[(str(p.get_pin_name()),str(p.get_pin_direction()),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins()])
        for n in G.get_graph_editor(g).list_all_nodes()] for g in B.list_graphs(bp) if g.get_name() not in ['Cond2','Cond3']}
before=snapshot();changes=[]
for name,wrong,right in [('Cond2','Map Height','Map Width'),('Cond3','Map Width','Map Height')]:
    graph=B.find_graph(bp,name);assert graph
    ed=G.get_graph_editor(graph)
    old=next((n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_VariableGet' and n.find_output_pin(wrong).is_valid()),None)
    if old is None:
        assert any(n.find_output_pin(right).is_valid() for n in ed.list_all_nodes()),name
        continue
    pos=old.get_node_pos();source=pin(old,wrong,True);targets=list(source.list_connected_pins());assert len(targets)==1,name
    replacement=ed.add_get_member_variable_node(right);assert replacement
    source.break_pin_links()
    for target in targets:assert pin(replacement,right,True).try_create_connection(target)
    ed.remove_nodes([old]);replacement.set_node_pos(pos)
    changes.append(dict(graph=name,old=wrong,new=right))
compile_bp(bp);assert snapshot()==before,'Unrelated parent graph changed'
assert E.save_loaded_asset(bp,False)
(O/'applied.json').write_text(json.dumps(dict(success=True,asset=bp.get_path_name(),changes=changes,other_graphs_unchanged=True),ensure_ascii=False,indent=2),encoding='utf-8')
print('RECTANGULAR_WALL_CORNERS_FIXED',len(changes))
