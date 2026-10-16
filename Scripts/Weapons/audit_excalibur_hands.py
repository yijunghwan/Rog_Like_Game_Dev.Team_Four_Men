"""Read-only saved graph/curve audit for held versus released blade phases."""
import json, traceback, unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/ExcaliburHands_20261016';OUT.mkdir(parents=True,exist_ok=True)
try:
 B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor
 asset=unreal.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_Visual')
 report={'graphs':{},'curves':{},'read_only':True,'all_graphs':[g.get_name() for g in B.list_graphs(asset)]}
 for graph in B.list_graphs(asset):
  if graph.get_name() not in ['UpdateKingMotion','UpdatePixelKing','ShowTorchGiant','UpdateExtraVisuals','SetMotion','UpdateIdleGripHand','BeginReturn']:continue
  report['graphs'][graph.get_name()]=[{'name':n.get_name(),'title':str(n.get_node_title()),'pins':[{'name':str(p.get_pin_name()),'value':str(p.get_pin_value()),'links':[l.get_owning_node().get_name()+'.'+str(l.get_pin_name()) for l in p.list_connected_pins()]} for p in n.list_all_pins()]} for n in G.get_graph_editor(graph).list_all_nodes()]
 cdo=unreal.get_default_object(B.generated_class(asset))
 for code in [1,2,3,11,12,13,14,21,31,32]:
  rows=cdo.get_editor_property('Curve'+str(code))
  report['curves'][str(code)]={'count':len(rows),'samples':[{'t':round(i/30,4),'xyz':[v.x,v.y,v.z]} for i,v in enumerate(rows) if i%3==0 or i==len(rows)-1]}
 (OUT/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');unreal.log('EXCALIBUR_HANDS_AUDIT_OK')
except Exception:
 (OUT/'audit_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
