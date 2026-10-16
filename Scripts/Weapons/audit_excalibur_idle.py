"""Read-only saved visual graph/component audit. Reports only; never saves assets."""
import json, traceback, unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve()
OUT=P/'Saved/ExcaliburIdleA_20261016'
OUT.mkdir(parents=True,exist_ok=True)
try:
 B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor
 base='/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_'
 report={'graphs':{},'components':{},'read_only':True}
 for role in ['Visual','OwnerEffects']:
  asset=unreal.load_asset(base+role)
  if not asset:raise RuntimeError('Missing '+role)
  if role=='Visual':
   for name in ['ResetIdle','TickVisual','UpdateBlade','ApplyPoseBlend']:
    ed=G.get_graph_editor_by_name(asset,name)
    report['graphs'][name]=[{'name':n.get_name(),'title':str(n.get_node_title()),'class':n.get_class().get_name(),'pins':[{'name':str(p.get_pin_name()),'value':str(p.get_pin_value()),'links':[l.get_owning_node().get_name()+'.'+str(l.get_pin_name()) for l in p.list_connected_pins()]} for p in n.list_all_pins()]} for n in ed.list_all_nodes()]
  sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
  rows=[]
  for h in sub.k2_gather_subobject_data_for_blueprint(asset):
   c=lib.get_associated_object(lib.get_data(h))
   if isinstance(c,unreal.SceneComponent):
    row={'name':str(lib.get_variable_name(lib.get_data(h))),'class':c.get_class().get_name(),'location':str(c.get_editor_property('relative_location')),'rotation':str(c.get_editor_property('relative_rotation')),'scale':str(c.get_editor_property('relative_scale3d'))}
    if isinstance(c,unreal.PrimitiveComponent):row.update(material=str(c.get_material(0)),priority=c.get_editor_property('translucency_sort_priority'),visible=c.get_editor_property('visible'))
    if isinstance(c,unreal.PaperSpriteComponent):row['sprite']=str(c.get_editor_property('source_sprite'))
    rows.append(row)
  report['components'][role]=rows
 (OUT/'before_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 unreal.log('IDLE_A_AUDIT_OK')
except Exception:
 (OUT/'audit_error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
