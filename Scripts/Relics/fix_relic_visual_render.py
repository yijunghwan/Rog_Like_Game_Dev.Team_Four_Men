"""Fix saved VFX rotation parsing and guard target reads after death, within relic assets only."""
import json,sys
from pathlib import Path
import unreal
sys.path.insert(0,str(Path(unreal.Paths.project_dir())/'Scripts/Relics'))
import bind_relic_vfx as v
OUT=v.base.PROJECT/'Saved/Relics/vfx_n001_diagnosis_20261007'
OUT.mkdir(parents=True,exist_ok=True)
records=[];changed=[]
registry=unreal.AssetRegistryHelpers.get_asset_registry();registry.search_all_assets(synchronous_search=True)
for data in registry.get_assets_by_path('/Game/Game/Objects/Items/Relics',recursive=True):
    if str(data.asset_class_path.asset_name)!='Blueprint':continue
    bp=data.get_asset()
    if v.base.ASSETS.get_metadata_tag(bp,'RelicVisualEmitter')!='1' or v.base.ASSETS.get_metadata_tag(bp,'RelicRenderSafety')=='1':continue
    before=len(records)
    for graph in v.B.list_graphs(bp):
        g=v.G.get_graph_editor(graph)
        for node in list(g.list_all_nodes()):
            if not all(v.has(node,k) for k in ['Flipbook','Id','Target','Rotation','then','execute']):continue
            name=v.pin(node,'Id').get_pin_value()
            if name not in v.ASSETS:continue
            if not v.pin(node,'Rotation').list_connected_pins():
                rotation=v.call(g,'/Script/Engine.KismetMathLibrary.MakeRotator');v.value(rotation,'Roll',-90);v.wire(rotation,'ReturnValue',node,'Rotation');records.append(dict(asset=bp.get_path_name(),graph=graph.get_name(),visual=name,fix='rotation'))
            if not v.pin(node,'Target').list_connected_pins():continue
            target=v.input_ref(node,'Target');incoming=v.pin(node,'execute').list_connected_pins();outgoing=v.pin(node,'then',True).list_connected_pins()
            if len(incoming)==1:
                previous=incoming[0].get_owning_node()
                if v.has(previous,'Condition') and v.pin(previous,'Condition').list_connected_pins():
                    condition,_=v.input_ref(previous,'Condition')
                    if v.has(condition,'Object') and v.pin(condition,'Object').list_connected_pins() and v.same_ref(v.input_ref(condition,'Object'),target):continue
            valid=v.valid(g,*target);gate=v.branch(g,node,'then',valid)
            # The validity gate precedes evaluation of pure target-location inputs.
            v.pin(node,'execute').break_pin_links();v.pin(node,'then',True).break_pin_links();v.pin(gate,'execute').break_pin_links()
            for p in incoming:v.base.require(p.try_create_connection(v.pin(gate,'execute')),'Guard existing visual target')
            v.wire(gate,'then',node,'execute');v.link_outputs(gate,'else',outgoing);v.link_outputs(node,'then',outgoing)
            records.append(dict(asset=bp.get_path_name(),graph=graph.get_name(),visual=name,fix='target_validity'))
        v.tidy(g)
    v.base.require(v.B.compile_blueprint(bp),'Safe visual '+bp.get_name());v.base.ASSETS.set_metadata_tag(bp,'RelicRenderSafety','1');v.base.save(bp)
    if len(records)>before:changed.append(str(data.package_name))
if records or not (OUT/'render_fix.json').exists():(OUT/'render_fix.json').write_text(json.dumps(dict(success=True,changed=changed,fixes=records),ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('RELIC_RENDER_FIXED '+str(len(changed))+' assets '+str(len(records))+' corrections')
