"""Read-only snapshot required before replacing legacy map graph entry points."""
import json
from pathlib import Path
import unreal

OUT = Path(unreal.Paths.project_saved_dir()) / 'MapImplementation_20261027'
OUT.mkdir(parents=True, exist_ok=True)
B, G = unreal.BlueprintEditorLibrary, unreal.BlueprintGraphEditor
paths = ['/Game/Map/BP_RoomManager', '/Game/Map/BP_RoomBase',
         '/Game/Map/BP_RoomBase_XY', '/Game/Map/Door/BP_Door', '/Game/Map/BP_DebugEnemy']
report = {}
for path in paths:
    bp = unreal.load_asset(path)
    assert bp, path
    cdo = unreal.get_default_object(B.generated_class(bp))
    defaults = {}
    for key in dir(cdo):
        if key.startswith('_'):
            continue
        try:
            value = cdo.get_editor_property(key)
            if isinstance(value, unreal.Object):
                value = value.get_path_name()
            defaults[key] = str(value)
        except Exception:
            pass
    graphs = {}
    for graph in B.list_graphs(bp):
        graphs[graph.get_name()] = [
            {'id': node.get_name(), 'type': node.get_class().get_name(),
             'title': str(node.get_node_title()),
             'pins': [{'name': str(pin.get_pin_name()), 'value': str(pin.get_pin_value()),
                       'links': [other.get_owning_node().get_name()+'.'+str(other.get_pin_name())
                                 for other in pin.list_connected_pins()]}
                      for pin in node.list_all_pins()]}
            for node in G.get_graph_editor(graph).list_all_nodes()]
    report[path] = {'defaults': defaults, 'graphs': graphs}
(OUT/'legacy_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
unreal.log('MAP_RUNTIME_AUDIT_OK assets=5 saved=0')
