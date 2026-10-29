"""Finalize already-created assets: snapshot independent attacks and verify original-file boundaries."""
import sys,json,hashlib,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/CaliburnFamily_20261029'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
R={'success':False}
try:
    atk=a.bp('Attack');a.variable(atk,'StageConfigReady','bool','false','무기 단계|실행');a.compile_bp(atk)
    g=a.Graph(atk,'CacheFamilyConfiguration');g.branch(g.no(g.get('StageConfigReady')));g.branch(g.valid(g.get('Runtime')));runtime=g.cast(g.get('Runtime'),'Runtime')
    for name,src in [('StageChargedTorch','HasChargedTorch'),('StageAdvancedTorch','HasAdvancedTorch')]:g.set(name,g.get(src,runtime,'Runtime'))
    g.set('StageConfigReady',True);g.branch(g.yes(g.eq(g.get('Kind'),21),g.no(g.get('StageChargedTorch'))));g.set('Released',True);g.result()
    ed=a.G.get_graph_editor_by_name(atk,'TickExecution');entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry');out=entry.find_output_pin('then');old=list(out.list_connected_pins())
    a.need(len(old)==1,'One original tick entry');out.break_pin_links();call=ed.add_call_function_node(a.function_path('Attack','CacheFamilyConfiguration'));a.need(out.try_create_connection(call.find_input_pin('execute')),'Cache independent attack');a.need(call.find_output_pin('then').try_create_connection(old[0]),'Preserve tick');a.compile_bp(atk);a.save(atk)
    for key in ['SealedCaliburn','Caliburn']:
        for path in ['/RunTime/BP_'+key+'_W','/BP_'+key+'_Pickup']:a.compile_bp(unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+key+path))
    a.need(not unreal.ARItemCatalogBlueprintLibrary.validate_item_catalog(),'Catalog')
    snapshot=json.loads((OUT/'inspect.json').read_text(encoding='utf8'));allowed={a.PATHS[role].removeprefix('/Game/')+'.uasset' for role in ['Runtime','OwnerEffects','Attack','MagicSword']}
    allowed|={'Game/Objects/Items/Weapons/Excalibur/DA/DA_Excalibur.uasset','Game/Objects/Items/Weapons/Excalibur/UI/WBP_ExcaliburState.uasset'}
    changed=[rel.replace('\\','/') for rel,sha in snapshot['protected'].items() if hashlib.sha256((P/rel).read_bytes()).hexdigest()!=sha]
    a.need(set(changed)<={'Content/'+x for x in allowed},'Protected files '+str(changed))
    R.update(success=True,changed=changed,protected=len(snapshot['protected'])-len(changed),independent_attack_configuration='snapshot once, including Kind22 after weapon drop')
except Exception:R['error']=traceback.format_exc();unreal.log_error(R['error'])
(OUT/'finalize.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
