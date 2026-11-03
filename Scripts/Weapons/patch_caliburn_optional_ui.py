"""Do not publish inheritance/recoil state when the weapon DA does not register it."""
import sys,json,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/CaliburnFamily_20261029'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
R={'success':False}
try:
    bp=a.bp('Runtime');ed=a.G.get_graph_editor_by_name(bp,'PublishUIState');call=next(n for n in ed.list_all_nodes() if n.get_name()=='K2Node_CallFunction_7');q=call.find_input_pin('execute');incoming=list(q.list_connected_pins());a.need(len(incoming)==1,'Original inheritance UI chain');q.break_pin_links()
    flag=ed.add_get_member_variable_node('HasInheritance');branch=ed.add_branch_node();a.need(flag.find_output_pin('HasInheritance').try_create_connection(branch.find_input_pin('Condition')),'Availability');a.need(incoming[0].try_create_connection(branch.find_input_pin('execute')),'Guard optional states');a.need(branch.find_output_pin('then').try_create_connection(q),'Keep Excalibur UI')
    a.compile_bp(bp);a.save(bp);R.update(success=True,scope='PublishUIState inheritance and recoil only')
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
(OUT/'optional_ui.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
