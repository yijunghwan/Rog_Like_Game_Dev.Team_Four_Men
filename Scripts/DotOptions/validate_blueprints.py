"""Compile existing DOT consumers in memory and probe new BP pins. Never save assets."""
import json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/DotOptions_20261023'
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'))
import bp_authoring as a
a.OUT=OUT
report={'success':False,'scanned':0,'consumers':[],'errors':[]}
def dot_nodes(bp):
    result=[]
    for gr in a.B.list_graphs(bp):
        for node in a.G.get_graph_editor(gr).list_all_nodes():
            title=str(node.get_node_title()).replace(' ','')
            if 'ApplyDamageOverTime' in title or title=='MakeARDamageOverTimeSpec':
                result.append({'graph':gr.get_name(),'node':node.get_name(),'title':title,'pins':sorted([{'name':str(p.get_pin_name()),'value':str(p.get_pin_value()),'links':sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())} for p in node.list_all_pins()],key=lambda p:p['name'])})
    return result
try:
    registry=unreal.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(True)
    for asset in registry.get_assets_by_class(unreal.TopLevelAssetPath('/Script/Engine','Blueprint'),True):
        if not str(asset.package_name).startswith('/Game/'):continue
        bp=asset.get_asset()
        if not isinstance(bp,unreal.Blueprint):continue
        report['scanned']+=1;before=dot_nodes(bp)
        if not before:continue
        try:
            a.compile_bp(bp);after=dot_nodes(bp)
            a.need(before==after,'Legacy DOT node pins/defaults/links changed: '+bp.get_path_name())
            report['consumers'].append({'path':bp.get_path_name(),'nodes':len(before),'unchanged':True,'compiled':True})
        except Exception:report['errors'].append(traceback.format_exc())
    probe_path='/Game/__DotOptionsProbe_Unsaved_20261023'
    a.need(not a.A.does_asset_exist(probe_path),'Probe path already occupied')
    a.need(a.B.create_blueprint_asset_with_parent(probe_path,unreal.Actor),'Create unsaved probe')
    probe=unreal.load_asset(probe_path);a.declare(probe,'Probe');g=a.Graph(probe,'Probe')
    spec=g.make('ARDamageOverTimeSpec')
    options=g.make('ARDotApplyOptions')
    reset=options.node.find_input_pin('bResetTickOnRefresh')
    a.need(reset.is_valid()and str(reset.get_pin_value()).lower()=='false','BP default reset must be unchecked')
    a.need(str(options.node.find_input_pin('ReapplyPolicy').get_pin_value())=='RefreshDuration','BP default duration-only refresh')
    g.api('ARCombatBlueprintLibrary.ApplyDamageOverTime',Spec=spec)
    g.api('ARCombatBlueprintLibrary.ApplyDamageOverTimeWithOptions',Spec=spec,Options=options)
    a.compile_bp(probe)
    report['probe']={'compiled':True,'reset_default':str(reset.get_pin_value()),'new_and_old_nodes_connected':True,'saved':False}
    a.need(not report['errors'],'Existing consumers failed')
    report['success']=True
except Exception:
    report['errors'].append(traceback.format_exc());unreal.log_error(traceback.format_exc())
finally:
    (OUT/'blueprints.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log('DOT_OPTIONS_BP '+str(report['success'])+' consumers='+str(len(report['consumers'])))
    unreal.SystemLibrary.quit_editor()
