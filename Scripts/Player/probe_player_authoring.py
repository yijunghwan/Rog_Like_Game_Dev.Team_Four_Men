"""Read-only project probe; scratch Blueprint objects are never saved."""
import json, traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve(); OUT=P/'Saved/PlayerPixel_20261018';OUT.mkdir(parents=True,exist_ok=True)
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor;A=unreal.EditorAssetLibrary
report={'blueprint_api':[n for n in dir(B) if 'interface' in n or 'component' in n], 'types':[n for n in dir(unreal) if 'Interface' in n or 'Blueprint' in n and 'Editor' in n]}
try:
 old=A.load_asset('/Game/Game/Tests/Player/BP_test_Player');cdo=unreal.get_default_object(B.generated_class(old));report['test_parent']=B.get_blueprint_parent_class(old).get_path_name();report['test_defaults']={}
 for name in ['move_action','roll_action','mouse_roll_action','interact_action','skill_input_bindings','consumable_slot_actions','active_relic_slot_input_bindings','inventory_action','ui_back_action','roll_duration','post_hit_invulnerability_duration','auto_possess_player']:
  try:report['test_defaults'][name]=str(cdo.get_editor_property(name))
  except Exception as e:report['test_defaults'][name]=str(e)
 report['components']=[{'name':x.get_name(),'class':x.get_class().get_name(),'location':str(x.get_editor_property('relative_location')),'rotation':str(x.get_editor_property('relative_rotation')),'scale':str(x.get_editor_property('relative_scale3d'))}for x in cdo.get_components_by_class(unreal.SceneComponent)]
 report['sprite_props']={name:str(cdo.get_editor_property('sprite').get_editor_property(name))for name in ['source_flipbook','relative_location','relative_rotation','relative_scale3d','translucency_sort_priority']}
 report['interface_struct']=hasattr(unreal,'BPInterfaceDescription')
 f=unreal.BlueprintInterfaceFactory()
 inter=unreal.AssetToolsHelpers.get_asset_tools().create_asset('BPI_ProbePlayer','/Game/Game/Objects/Characters/Player/Animation',unreal.Blueprint,f)
 report['interface_object']=str(inter);assert inter,'Interface factory returned no asset'
 g=G.create_and_edit_function_graph(inter,'RequestBodyAnimation');g.add_graph_input_parameter('Motion',B.get_basic_type_by_name('name'));g.add_graph_output_parameter('Accepted',B.get_basic_type_by_name('bool'));g.set_function_is_public()
 report['bpi_compile']=B.compile_blueprint(inter)
 bp=B.create_blueprint_asset_with_parent('/Game/Game/Objects/Characters/Player/_AuthoringScratch/BP_ProbePlayer',unreal.ARPlayerCharacter)
 report['implement_set']=unreal.ARPlayerPixelAuthoringLibrary.implement_body_animation_interface(bp,inter)
 graph=B.add_function_override(bp,'RequestBodyAnimation');report['override_graph']=str(graph)
 report['bp_compile']=B.compile_blueprint(bp)
 report['functions']=[str(x)for x in B.list_functions(bp)]
 report['success']=True
except Exception:report['error']=traceback.format_exc();report['success']=False
(OUT/'probe.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('PLAYER_PROBE '+json.dumps(report,ensure_ascii=False))
