"""Reload saved relic visual references and compile owned Blueprints without saving."""
import json,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import bind_relic_vfx as v
registry=unreal.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(synchronous_search=True)
bindings=[];blueprints=[]
for data in registry.get_assets_by_path('/Game/Game/Objects/Items/Relics',recursive=True):
    if str(data.asset_class_path.asset_name)!='Blueprint':continue
    bp=data.get_asset();v.base.require(v.B.compile_blueprint(bp),'Saved compile '+bp.get_path_name());blueprints.append(bp.get_path_name())
    for graph in v.B.list_graphs(bp):
        for node in v.G.get_graph_editor(graph).list_all_nodes():
            if not all(v.has(node,k) for k in ['Flipbook','Id','Key','Loop','Target','Center']):continue
            name=v.pin(node,'Id').get_pin_value()
            if name not in v.ASSETS:continue
            v.base.require(bool(v.pin(node,'execute').list_connected_pins()),'Unconnected visual '+name)
            ref=v.pin(node,'Flipbook').get_pin_value();v.base.require(v.ASSETS[name]['flipbook'] in ref,'Visual reference '+name)
            v.base.require(bool(v.pin(node,'Rotation').list_connected_pins()),'Explicit XY visual rotation '+name)
            bindings.append(dict(asset=bp.get_path_name(),graph=graph.get_name(),id=v.pin(node,'Key').get_pin_value().split(':')[0],visual=name))
used={b['visual'] for b in bindings}|{'FX_Shared_shieldBreak'}
replaced={a['name'] for a in v.PACK['assets'] if a['kind'] in ['보호막 유지','보호막 파괴'] and not a['shared']}
missing=[dict(name=a['name'],kind=a['kind'],uses=[u['id'] for u in a['uses']]) for a in v.PACK['assets'] if a['name'] not in used|replaced]
report=dict(success=not missing,blueprints_compiled=len(blueprints),bindings=bindings,used_assets=len(used),shield_variants_replaced=sorted(replaced),missing=missing)
(v.OUT/'saved_bindings.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('RELIC_VFX_COVERAGE '+json.dumps(dict(used=len(used),missing=missing),ensure_ascii=False))
v.base.require(not missing,'Unbound approved visual assets '+str(missing))
if '--all' in sys.argv:
    import runpy,create_relic_vfx
    v.base.CHECK_ONLY=True;create_relic_vfx.main()
    runpy.run_path(str(v.base.PROJECT/'Scripts/Relics/check_relic_catalog.py'))
