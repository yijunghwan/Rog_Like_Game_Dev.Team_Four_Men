"""Read current player, weapons, enemies and thrust layering without saving assets."""
import json,traceback,sys,unreal
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/BalanceThrust_20261101';O.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(P.parent/'제작툴/엑스칼리버/Excalibur_Production_Tools'));import bp_authoring as a
r={'success':False,'classes':{},'da':{},'graphs':{},'components':[]}
try:
 for name,path in [('Player','/Game/Game/Objects/Characters/Player/BP_Player_Pixel'),('Goblin','/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin'),('Archer','/Game/Game/Objects/Characters/Enemies/Blueprints/Ch1/BP_Goblin_Archer')]:
  bp=unreal.load_asset(path);cdo=unreal.get_default_object(bp.generated_class());s=cdo.get_stats_component();r['classes'][name]=list(unreal.ARMapAuthoringLibrary.describe_properties(s))
 for key in ['SealedCaliburn','Caliburn','Excalibur']:
  da=unreal.load_asset('/Game/Game/Objects/Items/Weapons/'+key+'/DA/DA_'+key);r['da'][key]=list(unreal.ARMapAuthoringLibrary.describe_properties(da))
 for role in ['Runtime','Attack','MagicSword','Visual']:
  bp=a.bp(role);r['graphs'][role]={}
  for gr in a.B.list_graphs(bp):
   nodes=[]
   for n in a.G.get_graph_editor(gr).list_all_nodes():
    pins=[dict(name=str(p.get_pin_name()),value=str(p.get_pin_value()),links=[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()]
    if gr.get_name() in ['CacheFamilyConfiguration','PerformHit','ApplyPlayerDepthLayer'] or any(k in str(n.get_node_title()) for k in ['Stagger','Sort Priority','SortPriority']) or any(x['name'] in ['BaseStaggerDamage','StaggerMultiplier','TranslucencySortPriority'] for x in pins):nodes.append(dict(name=n.get_name(),title=str(n.get_node_title()),pins=pins))
   if nodes:r['graphs'][role][gr.get_name()]=nodes
 sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
 for h in sub.k2_gather_subobject_data_for_blueprint(a.bp('Visual')):
  c=lib.get_associated_object(lib.get_data(h));n=str(lib.get_variable_name(lib.get_data(h)))
  if isinstance(c,unreal.PrimitiveComponent) and any(x in n for x in ['Blade','Approved','Trail']):r['components'].append(dict(name=n,sort=c.get_editor_property('translucency_sort_priority')))
 r['success']=True
except Exception:r['error']=traceback.format_exc();unreal.log_error(r['error'])
(O/'inspect.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
