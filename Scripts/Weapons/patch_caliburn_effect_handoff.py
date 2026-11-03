"""An old instance must not detach the shared owner effects already claimed by a replacement."""
import json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/CaliburnFamily_20261029'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT;R={'success':False}
try:
    rt=a.bp('Runtime');a.declare(rt,'DetachOwnedFamilyEffects');a.compile_bp(rt)
    g=a.Graph(rt,'DetachOwnedFamilyEffects');g.branch(g.valid(g.get('Effects')));g.branch(g.same(g.get('Runtime',g.get('Effects'),'OwnerEffects'),g.fn_self()));g.set('Runtime','None',g.get('Effects'),'OwnerEffects');g.result()
    ed=a.G.get_graph_editor_by_name(rt,'UnregisterWeapon');old=next((n for n in ed.list_all_nodes() if n.get_name()=='K2Node_VariableSet_3'),None)
    if old:
        incoming=list(old.find_input_pin('execute').list_connected_pins());a.need(len(incoming)==1,'Old effect detachment');old.find_input_pin('execute').break_pin_links();call=ed.add_call_function_node(a.function_path('Runtime','DetachOwnedFamilyEffects'));a.need(incoming[0].try_create_connection(call.find_input_pin('execute')),'Guarded detachment');ed.remove_nodes([old])
    # A reused effects actor must be rebound as fully as a freshly spawned one.
    g=a.Graph(rt,'ApplyFamilyBlade');g.branch(g.valid(g.get('Effects')));g.set('Player',g.owner(),g.get('Effects'),'OwnerEffects');g.set('Runtime',g.fn_self(),g.get('Effects'),'OwnerEffects')
    g.branch(g.valid(g.get('Visual')));blade=a.V(g.method('Visual','Read_Blade',target=g.get('Visual')),'Value');g.engine('PaperSpriteComponent.SetSprite',self=blade,NewSprite=g.get('FamilyBlade'));g.result()
    a.compile_bp(rt);a.save(rt)
    R.update(success=True,reason='Native acquisition/evolution registers the replacement before unregistering the old instance',scope='Register helper explicitly rebinds Effects.Player/Runtime; unregister detaches only the current owner')
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
(OUT/'handoff.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
