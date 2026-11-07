"""Apply approved positions/comments; verify original logic through visual reroutes."""
from pathlib import Path
import json,os,unreal
P=Path(unreal.Paths.project_dir());O=P/'Saved/BlueprintLayout_20261105';B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor;E=unreal.EditorAssetLibrary
plan=json.loads((O/'plan.json').read_text(encoding='utf-8'));audit=json.loads((O/'audit.json').read_text(encoding='utf-8'));verify=os.environ.get('AR_BP_LAYOUT_MODE')=='verify';selected=os.environ.get('AR_BP_LAYOUT_ASSET');reports=[]
allowed={'/Game/Game/Maps/Rooms/'+n for n in ['BP_RoomBase_XY','BP_Room_Shop','BP_Room_Evolution','BP_Room_Shrine']}|{'/Game/Game/Maps/Facilities/BP_'+n+'RoomFacility' for n in ['Fox','Lake','Stag']}|{'/Game/Game/Maps/Rendering/BP_RoomVisualOcclusion'}
assert set(plan)==set(audit)==allowed,'layout scope must remain the approved eight map/facility Blueprints'
def props(o,exclude=()):return {s.split('|',2)[0]:s.split('|',2)[1:] for s in unreal.ARMapAuthoringLibrary.describe_properties(o) if s.split('|',2)[0] not in exclude}
def semantics(bp):
 result={}
 original_graphs=audit[bp.get_path_name().split('.')[0]]['graphs']
 for graph in B.list_graphs(bp):
  nodes={};current=G.get_graph_editor(graph).list_all_nodes();old={n['id'] for n in original_graphs[graph.get_path_name()]['nodes']};extra={n.get_name() for n in current if n.get_name() not in old}
  assert all(n.get_class().get_name()=='K2Node_Knot' for n in current if n.get_name() in extra),'only visual reroutes may be added'
  def endpoints(pin):
   queue=list(pin.list_connected_pins());seen=set();ends=[]
   while queue:
    q=queue.pop();node=q.get_owning_node();key=node.get_name()+'.'+str(q.get_pin_name())
    if key in seen:continue
    seen.add(key)
    if node.get_name() not in extra:ends.append(key);continue
    opposite=node.list_output_pins() if 'EGPD_INPUT' in str(q.get_pin_direction()) else node.list_input_pins()
    queue.extend(t for v in opposite for t in v.list_connected_pins())
   return sorted(ends)
  for n in current:
   if n.get_name() in extra:continue
   nodes[n.get_name()]={'type':n.get_class().get_name(),'props':props(n,['NodePosX','NodePosY','NodeWidth','NodeHeight']),'pins':[(str(p.get_pin_name()),str(p.get_pin_direction()),p.get_pin_type().export_text(),str(p.get_pin_value()),endpoints(p)) for p in n.list_all_pins()]}
  result[graph.get_path_name()]=nodes
 cdo=unreal.get_default_object(B.generated_class(bp));result['defaults']=props(cdo)
 L=unreal.SubobjectDataBlueprintFunctionLibrary;S=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
 result['components']={str(L.get_variable_name(L.get_data(h))):props(L.get_object_for_blueprint(L.get_data(h),bp)) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
 return json.loads(json.dumps(result))
def equal(a,b,label):
 if a==b:return
 def diff(a,b,path=''):
  if type(a)!=type(b):return path+': types differ'
  if isinstance(a,dict):
   if set(a)!=set(b):return path+': keys '+str(set(a)^set(b))
   return next((d for k in a if (d:=diff(a[k],b[k],path+'/'+k))),None)
  if isinstance(a,list):
   if len(a)!=len(b):return path+': counts differ'
   return next((d for i in range(len(a)) if (d:=diff(a[i],b[i],path+'/'+str(i)))),None)
  return path+': '+str(a)[:160]+' != '+str(b)[:160] if a!=b else None
 raise AssertionError(label+' '+str(diff(a,b)))
for path,graphs in plan.items():
 name=path.rsplit('/',1)[1]
 if selected and name!=selected:continue
 bp=unreal.load_asset(path);assert bp;file=O/(name+'_semantic.json');current=semantics(bp)
 if file.exists():original=json.loads(file.read_text(encoding='utf-8'));equal(original,current,name+' before/loaded')
 else:
  assert not verify,'missing before snapshot '+name
  original=current;file.write_text(json.dumps(original,ensure_ascii=False,indent=2),encoding='utf-8')
 prior=O/(name+'_layout.json');previous=json.loads(prior.read_text(encoding='utf-8')) if prior.exists() else {};row={'asset':path,'graphs':[],'comments':{},'success':False}
 for graph in B.list_graphs(bp):
  key=graph.get_path_name()
  if key not in graphs:continue
  spec=graphs[key];ed=G.get_graph_editor(graph);allnodes={n.get_name():n for n in ed.list_all_nodes()};nodes={k:n for k,n in allnodes.items() if k in spec['positions']};assert set(nodes)==set(spec['positions']);assert all(n.get_class().get_name()=='K2Node_Knot' for k,n in allnodes.items() if k not in nodes)
  if verify:
   for n,xy in spec['positions'].items():p=nodes[n].get_node_pos();assert [p.x,p.y]==xy,(name,key,n)
   assert len(ed.list_comment_nodes())==len(spec['comments']),(name,key,'comments')
  else:
   for c in list(ed.list_comment_nodes()):
    assert c.get_name() in previous.get('comments',{}).get(key,[]),'preserve unknown comment '+c.get_path_name()
    ed.remove_comment_node(c)
   for n,xy in spec['positions'].items():nodes[n].set_node_pos(unreal.IntPoint(*xy))
   made=[]
   for c in spec['comments']:
    node=ed.add_comment_node(c['text'],unreal.Vector2D(c['x'],c['y']),unreal.Vector2D(c['width'],c['height']));assert node;made.append(node.get_name())
    node.set_editor_property('comment_color',unreal.LinearColor(.07,.13,.17,1));node.set_editor_property('font_size',20)
   row['comments'][key]=made
  row['graphs'].append(key)
 if not verify:
  assert B.compile_blueprint(bp),name
  equal(original,semantics(bp),name+' after compile')
  assert E.save_loaded_asset(bp,False),name
 if verify and name in ['BP_Room_Shop','BP_Room_Evolution','BP_Room_Shrine']:
  routefile=O/(name.removeprefix('BP_Room_')+'_reroutes.json')
  if routefile.exists():
   route=json.loads(routefile.read_text(encoding='utf-8'));graph=B.find_graph(bp,'SetDoorEnabled');nodes={n.get_name():n for n in G.get_graph_editor(graph).list_all_nodes()};expected={n['id'] for n in route['reroutes']};old={n['id'] for n in audit[path]['graphs'][graph.get_path_name()]['nodes']};assert set(nodes)-old==expected
   for spec in route['reroutes']:
    n=nodes[spec['id']];p=n.get_node_pos();assert [p.x,p.y]==spec['xy'];assert n.get_class().get_name()=='K2Node_Knot';assert len(n.list_input_pins())==len(n.list_output_pins())==1;assert len(n.list_input_pins()[0].list_connected_pins())==1 and n.list_output_pins()[0].list_connected_pins();assert not any(v.get_pin_type().export_text().startswith('(PinCategory="exec"') for v in n.list_all_pins())
 assert bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,name
 for graph in B.list_graphs(bp):assert not G.get_graph_editor(graph).list_nodes_with_errors(),graph.get_path_name()
 row['success']=True;reports.append(row)
 if not verify:prior.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8')
(O/('verify.json' if verify else 'apply.json')).write_text(json.dumps({'success':True,'assets':reports},ensure_ascii=False,indent=2),encoding='utf-8');print('MAP_GRAPH_LAYOUT', 'verified' if verify else 'saved',len(reports))
