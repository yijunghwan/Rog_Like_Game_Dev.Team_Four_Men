"""Read-only inspection for the passive-capacity stat migration."""
import unreal, json
from pathlib import Path
P=Path(unreal.Paths.project_dir()).resolve()
O=P/'Saved/PassiveCapacity_20261117'; O.mkdir(exist_ok=True)
B=unreal.BlueprintEditorLibrary; G=unreal.BlueprintGraphEditor
R={}
for path in ['/Game/Game/Maps/System/BP_RoomManager','/Game/Game/Objects/Characters/Player/BP_Player_Pixel']:
    bp=unreal.load_asset(path)
    if not bp: continue
    cdo=unreal.get_default_object(B.generated_class(bp))
    rows=[]
    for gr in B.list_graphs(bp):
        ed=G.get_graph_editor(gr)
        rows.append({'graph':gr.get_name(),'nodes':[{'class':n.get_class().get_name(),'name':n.get_name()} for n in ed.list_all_nodes()]})
    R[path]={'graphs':rows,'components':[c.get_path_name() for c in cdo.get_components_by_class(unreal.ActorComponent)]}
    if 'Player_Pixel' in path:
        R[path]['stats']={str(k):v for k,v in cdo.get_stats_component().get_editor_property('base_stats').items()}
        R[path]['current_limit']=cdo.get_max_passive_relic_count()
R['graph_api']=[x for x in dir(G) if not x.startswith('_')]
R['editor_api']=[x for x in dir(G.get_graph_editor(B.find_event_graph(bp))) if not x.startswith('_')]
(O/'authoring-inspection.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('PASSIVE_CAPACITY_INSPECTION_COMPLETE')
