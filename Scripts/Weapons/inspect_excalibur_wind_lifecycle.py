"""Read-only saved BP/flipbook inventory before detached-wind content patch."""
import hashlib,json,sys,traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/Excalibur_WindLifecycle_20261024';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
a.OUT=OUT
def graph(role,name):
 ed=a.G.get_graph_editor_by_name(a.bp(role),name)
 return []if not ed else [dict(name=n.get_name(),title=str(n.get_node_title()),pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name())for q in p.list_connected_pins()])for p in n.list_all_pins()])for n in ed.list_all_nodes()]
try:
 result={'graphs':{},'clips':{},'variables':{},'components':{}}
 for role,names in {'Attack':['InitializeExecution','TickMelee','UpdateVisual','CancelExecution','EndExecution','TickBalanceGold'],'Visual':['TickVisual','InitializeDetachedWind','TickDetachedWind','EmitDetachedWinds','Read_Player','Read_Runtime','Read_Execution','Write_DetachedWind','Write_EffectOnly','ResetIdle','ClearPoseTrails','UpdateThrustWind','UpdateAA1SSlash','UpdateApprovedHTML','InitializeEffect','TickBalanceGold'],'Runtime':['OnItemUnregistered']}.items():
  result['graphs'][role]={name:graph(role,name)for name in names};result['variables'][role]=list(a.B.list_member_variable_names(a.bp(role),False))
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
 for h in sub.k2_gather_subobject_data_for_blueprint(a.bp('Visual')):
  c=lib.get_associated_object(lib.get_data(h));name=str(lib.get_variable_name(lib.get_data(h)))
  if isinstance(c,unreal.PaperFlipbookComponent):result['components'][name]=dict(clip=str(c.get_flipbook()),scale=str(c.get_editor_property('relative_scale3d')),material=str(c.get_material(0)))
 for path in a.A.list_assets(a.ART,recursive=True,include_folder=False):
  if '/Flipbooks/'not in path:continue
  clip=unreal.load_asset(path)
  if not isinstance(clip,unreal.PaperFlipbook):continue
  keys=clip.get_editor_property('key_frames');result['clips'][path]=dict(fps=clip.get_editor_property('frames_per_second'),frames=[dict(sprite=str(k.get_editor_property('sprite')),run=k.get_editor_property('frame_run'))for k in keys])
 (OUT/'inspect.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');unreal.log('WIND_INSPECT_OK')
except Exception:(OUT/'inspect-error.txt').write_text(traceback.format_exc(),encoding='utf-8');unreal.log_error(traceback.format_exc())
finally:unreal.SystemLibrary.quit_editor()
