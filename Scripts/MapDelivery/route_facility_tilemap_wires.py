"""Visual pass-through buses for the three facility entrance graphs."""
from pathlib import Path
from collections import defaultdict
import json,os,sys,unreal
P=Path(unreal.Paths.project_dir());O=P/'Saved/BlueprintLayout_20261105';sys.path.insert(0,str(P/'Scripts/MapDelivery'));os.environ['AR_BP_LAYOUT_MODE']='verify'
import apply_map_blueprint_layout as layout
B,G,E=layout.B,layout.G,layout.E;plan=layout.plan;reports=[]
cls=unreal.load_class(None,'/Script/BlueprintGraph.K2Node_Knot');actions=json.loads((O/'reroute_actions.json').read_text(encoding='utf-8'));menu=next(s for s in actions if s.startswith('|') and '경유' in s)
for room in ['Shop','Evolution','Shrine']:
 path='/Game/Game/Maps/Rooms/BP_Room_'+room;bp=unreal.load_asset(path);graph=B.find_graph(bp,'SetDoorEnabled');ed=G.get_graph_editor(graph);key=graph.get_path_name();nodes=ed.list_all_nodes();original=json.loads((O/(bp.get_name()+'_semantic.json')).read_text(encoding='utf-8'))
 assert not any(n.get_class().get_name()=='K2Node_Knot' for n in nodes),'routing stage must only run once'
 source=next(n for n in nodes if str(n.get_node_title()).replace(' ','')=='GetTileMap');output=source.find_output_pin('TileMap');targets=list(output.list_connected_pins());assert len(targets)==114
 rows=defaultdict(list)
 for pin in targets:
  n=pin.get_owning_node();pos=n.get_node_pos();rows[pos.y].append((pos.x,n.get_name(),pin))
 created=[]
 def knot(x,y):
  node=ed.create_node_from_name(menu,unreal.Vector2D(x,y),[],cls);assert node is not None,'reroute spawn';created.append({'id':node.get_name(),'xy':[x,y]});return node
 def connect(a,b):assert a.try_create_connection(b),'reroute connection'
 miny=min(rows);source.set_node_pos(unreal.IntPoint(-768,miny-400));root=knot(-400,miny-352);connect(output,root.list_input_pins()[0]);spine=root.list_output_pins()[0]
 for y,ts in sorted(rows.items()):
  hub=knot(-400,y-72);connect(spine,hub.list_input_pins()[0]);spine=hub.list_output_pins()[0];bus=spine
  for x,_,target in sorted(ts,key=lambda v:(v[0],v[1])):
   leaf=knot(x-64,y-72);connect(bus,leaf.list_input_pins()[0]);assert output.break_single_pin_link(target);connect(leaf.list_output_pins()[0],target);bus=leaf.list_output_pins()[0]
 assert B.compile_blueprint(bp),room;layout.equal(original,layout.semantics(bp),room+' normalized wiring')
 comment={'text':'공유 TileMap · 분기별 배선','x':-832,'y':miny-504,'width':600,'height':224};node=ed.add_comment_node(comment['text'],unreal.Vector2D(comment['x'],comment['y']),unreal.Vector2D(comment['width'],comment['height']));assert node;node.set_editor_property('comment_color',unreal.LinearColor(.07,.13,.17,1));node.set_editor_property('font_size',20)
 assert B.compile_blueprint(bp);layout.equal(original,layout.semantics(bp),room+' final normalized wiring');assert E.save_loaded_asset(bp,False)
 plan[path][key]['positions'][source.get_name()]=[-768,miny-400];plan[path][key]['comments'].append(comment);(O/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
 report={'asset':path,'graph':key,'source':source.get_name(),'original_destinations':114,'reroutes':created,'success':True};(O/(room+'_reroutes.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');reports.append(report);print('REROUTE_SAVED',room,len(created))
(O/'routing.json').write_text(json.dumps({'success':True,'assets':reports},ensure_ascii=False,indent=2),encoding='utf-8')
