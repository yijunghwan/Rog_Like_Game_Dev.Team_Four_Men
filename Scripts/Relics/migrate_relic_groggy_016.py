"""Keep relic DOT groggy disabled when upgrading to the independent 0.1.6 switch."""
import json,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import bind_relic_vfx as v
OUT=v.base.PROJECT/'Saved/Relics/main_sync_20261007'
registry=unreal.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(synchronous_search=True)
nodes=[];changed=[];compiled=0
for data in registry.get_assets_by_path('/Game/Game/Objects/Items/Relics',recursive=True):
    if str(data.asset_class_path.asset_name)!='Blueprint':continue
    bp=data.get_asset()
    if not bp.get_name().startswith('BP_Relic_'):continue
    dirty=False
    for graph in v.B.list_graphs(bp):
        g=v.G.get_graph_editor(graph)
        for node in g.list_all_nodes():
            if not all(v.has(node,p) for p in ['ARCombatDamageRequest','Delivery','bApplyGroggyDamage']):continue
            if v.pin(node,'Delivery').get_pin_value()!='DamageOverTime':continue
            flag=v.pin(node,'bApplyGroggyDamage');old=flag.get_pin_value()
            v.base.require(not flag.list_connected_pins(),'Unexpected dynamic DOT groggy '+bp.get_name())
            if '--apply' in sys.argv and old.lower()!='false':v.value(node,'bApplyGroggyDamage','false');dirty=True
            if '--check' in sys.argv:v.base.require(flag.get_pin_value().lower()=='false','DOT groggy must remain disabled '+bp.get_name())
            nodes.append(dict(asset=str(data.package_name),graph=graph.get_name(),before=old,after=flag.get_pin_value()))
    v.base.require(v.B.compile_blueprint(bp),'Groggy split compile '+bp.get_name());compiled+=1
    if dirty:v.base.save(bp);changed.append(str(data.package_name))
report=dict(success=True,compiled=compiled,dot_nodes=nodes,changed=changed)
(OUT/('dot_apply.json' if '--apply' in sys.argv else 'dot_check.json' if '--check' in sys.argv else 'dot_audit.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
unreal.log('RELIC_SPLIT_016 '+str(len(nodes))+' DOT nodes; '+str(len(changed))+' updated assets')
