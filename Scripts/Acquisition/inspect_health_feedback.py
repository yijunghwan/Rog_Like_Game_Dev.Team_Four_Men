"""Read saved player/item BP and definitions only. No compile/save/play/mutation."""
from pathlib import Path
import unreal as u,json,hashlib,traceback,os
P=Path(u.Paths.project_dir()).resolve();O=P/'Saved/HealthFeedbackInspection_20261117';O.mkdir(exist_ok=True)
R=dict(success=False,blueprints={},max_health_items=[],definitions_checked=0)
files={}
def asset(path):
    package=path.split('.')[0];f=P/('Content/'+package.removeprefix('/Game/')+'.uasset')
    if f.exists():files.setdefault(str(f),hashlib.sha256(f.read_bytes()).hexdigest())
    value=u.load_asset(path);assert value,path;return value
def inspect_bp(path):
    bp=asset(path);graphs=[]
    for graph in u.BlueprintEditorLibrary.list_graphs(bp):
        nodes=[]
        for node in u.BlueprintGraphEditor.get_graph_editor(graph).list_all_nodes():
            row=dict(name=node.get_name(),type=node.get_class().get_name(),fields={})
            for field in ['function_reference','event_reference','custom_function_name','delegate_property_name','component_property_name']:
                try:
                    v=node.get_editor_property(field);row['fields'][field]=v.export_text() if hasattr(v,'export_text') else str(v)
                except Exception:pass
            row['pins']=[dict(name=str(pin.get_pin_name()),value=pin.get_pin_value(),links=[p.get_owning_node().get_name()+'.'+str(p.get_pin_name()) for p in pin.list_connected_pins()]) for pin in node.list_all_pins()]
            nodes.append(row)
        graphs.append(dict(name=graph.get_name(),nodes=nodes))
    R['blueprints'][path]=dict(graphs=graphs)
    return bp
try:
    path='/Game/Game/Objects/Characters/Player/BP_Player_Pixel';bp=inspect_bp(path)
    cdo=u.get_default_object(u.BlueprintEditorLibrary.generated_class(bp));health=cdo.get_health_component()
    R['player_health']=dict(class_name=health.get_class().get_path_name(),start_at_full_health=health.get_editor_property('start_at_full_health'))
    rows=json.loads((P/'Scripts/Relics/relic_manifest.json').read_text(encoding='utf-8'))['relics']
    for e in rows:
        da=asset(e['definition_asset']);R['definitions_checked']+=1
        specs=[s for s in da.get_editor_property('default_stat_modifiers') if s.stat_type==u.ARStatType.MAX_HEALTH]
        if specs:
            runtime=da.get_editor_property('runtime_behavior_class')
            R['max_health_items'].append(dict(id=e['id'],name=str(da.get_editor_property('display_name')),definition=e['definition_asset'],
                runtime=runtime.get_path_name(),description=str(da.get_editor_property('detailed_description')),
                modifiers=[dict(operation=str(s.operation),value=s.value) for s in specs]))
            inspect_bp(e['pickup_asset'])
            if runtime.get_path_name().startswith('/Game/'):
                inspect_bp(runtime.get_path_name().split('.')[0])
    inspect_bp('/Game/Game/Maps/System/BP_RoomManager')
    interesting=['Health','Damage','Heal','Flash','CameraFade','PostProcess']
    R['health_related_nodes']=[dict(asset=path,graph=g['name'],node=n['name'],fields=n['fields'])
        for path,info in R['blueprints'].items() for g in info['graphs'] for n in g['nodes']
        if any(token.lower() in json.dumps(n['fields']).lower() for token in interesting)]
    R['inspected_asset_hashes_unchanged']=all(Path(f).exists() and hashlib.sha256(Path(f).read_bytes()).hexdigest()==sha for f,sha in files.items())
    assert R['inspected_asset_hashes_unchanged']
    R.update(success=True,inspected_files=len(files))
except Exception:R['error']=traceback.format_exc();u.log_error(R['error'])
finally:
    (O/'report.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    (P/'Saved/AcquisitionUI_20261102'/(os.environ['AR_UI_RUN_NAME']+'-result.json')).write_text(json.dumps(dict(success=R['success'],error=R.get('error')),ensure_ascii=False),encoding='utf-8')
if not R['success']:raise RuntimeError(R.get('error'))
