import unreal,json,sys
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/LocalPatch_0_3_3_3';O.mkdir(parents=True,exist_ok=True)
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor
ROOT='/Game/Game/Objects/Items/Weapons/Excalibur/Actors/';paths={'Player':'/Game/Game/Objects/Characters/Player/BP_Player_Pixel',**{n:ROOT+'BP_Excalibur_'+n for n in ['Visual','OwnerEffects','MagicSword','GroundField','Attack']}}
after='DepthAfter' in unreal.SystemLibrary.get_command_line();target=O/('inspect-after.json' if after else 'inspect.json');assert not target.exists(),'Preserve prior inspection '+str(target)
report={};sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
for role,path in paths.items():
 bp=unreal.load_asset(path);data={'graphs':{},'components':{},'variables':[str(x) for x in B.list_member_variable_names(bp,False)]};cdo=unreal.get_default_object(B.generated_class(bp))
 if role=='Player':data['defaults']={n:cdo.get_editor_property(n) for n in ['RunStrideDistance','GroundDustEnabled','bUseRollSpeedStat']+(['RunAnimationSpeedScale','RunAnimationMaxFPS'] if after else [])}
 for h in sub.k2_gather_subobject_data_for_blueprint(bp):
  obj=lib.get_associated_object(lib.get_data(h));name=str(lib.get_variable_name(lib.get_data(h)))
  if isinstance(obj,unreal.PrimitiveComponent):data['components'][name]=dict(type=obj.get_class().get_name(),priority=obj.get_editor_property('translucency_sort_priority'),location=str(obj.get_editor_property('relative_location')),rotation=str(obj.get_editor_property('relative_rotation')))
 for graph in B.list_graphs(bp):
  name=graph.get_name();nodes=[]
  for n in G.get_graph_editor(graph).list_all_nodes():
   pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()]
   nodes.append(dict(id=n.get_name(),type=n.get_class().get_name(),title=str(n.get_node_title()),pins=pins))
  data['graphs'][name]=nodes
 report[role]=data
target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print('0333 inspection ready')
