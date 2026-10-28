"""Bind spawned enemy effects to the original map encounter; no-op on legacy maps."""
import json,sys,traceback,shutil
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir()).resolve();OUT=P/'Saved/EnemyMerge_20261028';sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import *
from integrate_player_actions import insert_after
OUT=P/'Saved/EnemyMerge_20261028'
r={'success':False,'modified':[]};root='/Game/Game/Objects/Characters/Enemies/Blueprints'
try:
 paths=sorted(unreal.EditorAssetLibrary.list_assets(root,recursive=True,include_folder=False),key=lambda x:(0 if '/Base/' in x else 1,x))
 for path in paths:
  bp=unreal.load_asset(path)
  if not isinstance(bp,unreal.Blueprint) or bp.get_name() in ('BP_GroundZone','BP_PoisonGauge'):continue
  additions=[]
  for graph in B.list_graphs(bp):
   ed=G.get_graph_editor(graph)
   for n in list(ed.list_all_nodes()):
    if n.get_class().get_name()!='K2Node_SpawnActorFromClass':continue
    already=False
    for target in pin(n,'then',True).list_connected_pins():
     if any(label in str(target.get_owning_node().get_node_title()) for label in ('Track Enemy Effect','적 생성 전투 잔여물 등록')):already=True
    if already:continue
    if not additions:
     disk=P/'Content'/str(bp.get_path_name()).split('.')[0].removeprefix('/Game/')
     disk=disk.with_suffix('.uasset');backup=OUT/'EnemyBeforeCleanup'/disk.relative_to(P/'Content');backup.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(disk,backup)
    call=ed.add_call_function_node('/Script/Action_RogueLike.ARMapBlueprintLibrary.TrackEnemyEffect');need(call,'map cleanup node')
    selfnode=ed.create_node_from_name('Variables|셀프레퍼런스가져오기',unreal.Vector2D(0,0),[]);need(selfnode,'self node')
    need(pin(selfnode,'self',True).try_create_connection(pin(call,'Source')),'source pin')
    need(pin(n,'ReturnValue',True).try_create_connection(pin(call,'Effect')),'effect pin')
    insert_after(None,n,call);additions.append({'graph':graph.get_name(),'node':n.get_name()})
  if additions:
   compile_bp(bp);save(bp);r['modified'].append({'asset':path,'hooks':additions})
 r['success']=True
except Exception:r['error']=traceback.format_exc()
(OUT/'cleanup_patch.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8');unreal.SystemLibrary.quit_editor()
