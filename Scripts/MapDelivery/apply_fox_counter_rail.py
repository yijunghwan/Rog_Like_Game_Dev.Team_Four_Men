"""Split only the fox's rear rail from the foreground counter geometry."""
from pathlib import Path
import json,os,sys,hashlib
import unreal
P=Path(unreal.Paths.project_dir());O=P/'Saved/FoxCounterRail_20261105'
spec=json.loads((P/'Saved/FacilityPropDepth_20261105/parts.json').read_text(encoding='utf-8'))['rooms']['Fox']['parts']
parts={v['name']:v for v in spec};verify=os.environ.get('AR_FOX_RAIL_VERIFY')=='1'
sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import V,put
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor;E=unreal.EditorAssetLibrary;T=unreal.AssetToolsHelpers.get_asset_tools()
S=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);L=unreal.SubobjectDataBlueprintFunctionLibrary
ROOT='/Game/Game/Maps';DEST=ROOT+'/FacilityRooms/PropDepth';bp=unreal.load_asset(ROOT+'/Facilities/BP_FoxRoomFacility')
def ck(v,label):assert v,label
def components():return {str(L.get_variable_name(L.get_data(h))):(h,L.get_object_for_blueprint(L.get_data(h),bp)) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
def snapshot():
 result={}
 for g in B.list_graphs(bp):
  if g.get_name()=='UpdateFacilityDepth':continue
  ed=G.get_graph_editor(g)
  result[g.get_path_name()]={'nodes':[{ 'id':n.get_name(),'xy':[n.get_node_pos().x,n.get_node_pos().y],
   'props':list(unreal.ARMapAuthoringLibrary.describe_properties(n)),'pins':[(str(p.get_pin_name()),str(p.get_pin_direction()),p.get_pin_type().export_text(),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins()]} for n in ed.list_all_nodes()],
   'comments':[[s for s in unreal.ARMapAuthoringLibrary.describe_properties(c) if not s.startswith('NodeGuid|')] for c in ed.list_comment_nodes()]}
 return json.loads(json.dumps(result))
def geometry(part):
 geo=unreal.SpriteGeometryCollection();geo.set_editor_property('geometry_type',unreal.SpritePolygonMode.FULLY_CUSTOM);shapes=[]
 for x0,y0,x1,y1 in part['geometry']:
  shape=unreal.SpriteGeometryShape();ck(shape.import_text(f'(ShapeType=Polygon,BoxPosition=(X=0,Y=0),Vertices=((X={x0},Y={y0}),(X={x1},Y={y0}),(X={x1},Y={y1}),(X={x0},Y={y1})))'),'geometry');shapes.append(shape)
 geo.set_editor_property('shapes',shapes);return geo
before=O/'graphs_before.json'
if not before.exists():before.write_text(json.dumps(snapshot(),ensure_ascii=False,indent=2),encoding='utf-8')
if not verify:
 ck(not (O/'applied.json').exists(),'already applied; use AR_FOX_RAIL_VERIFY=1')
 cdo=unreal.get_default_object(B.generated_class(bp));source=cdo.get_editor_property('PropsFront');tex=source.get_editor_property('source_texture')
 counter=unreal.load_asset(DEST+'/SPR_Fox_Counter');counter.set_editor_property('render_geometry',geometry(parts['Counter']));ck(E.save_loaded_asset(counter,False),'save counter')
 path=DEST+'/SPR_Fox_CounterRail';rail=T.create_asset('SPR_Fox_CounterRail',DEST,unreal.PaperSprite,unreal.PaperSpriteFactory()) if not E.does_asset_exist(path) else unreal.load_asset(path)
 for k,v in [('source_texture',tex),('source_uv',unreal.Vector2D()),('source_dimension',unreal.Vector2D(160,138)),('pixels_per_unreal_unit',.32),('sprite_collision_domain',unreal.SpriteCollisionMode.NONE),('pivot_mode',unreal.SpritePivotMode.CUSTOM),('custom_pivot_point',unreal.Vector2D()),('default_material',unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')),('render_geometry',geometry(parts['CounterRail']))]:rail.set_editor_property(k,v)
 ck(E.save_loaded_asset(rail,False),'save rail')
 c=components();h,why=S.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=c['BackSprite'][0],new_class=unreal.PaperSpriteComponent,blueprint_context=bp));ck(h is not None,str(why));ck(S.rename_subobject(h,unreal.Text('Prop_CounterRail')),'name rail');ck(S.attach_subobject(components()['BackSprite'][0],h),'attach rail')
 comp=L.get_object_for_blueprint(L.get_data(h),bp);comp.set_sprite(rail);comp.set_editor_property('relative_location',unreal.Vector());comp.set_editor_property('cast_shadow',False);comp.set_editor_property('can_ever_affect_navigation',False);comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
 ck(B.compile_blueprint(bp),'compile new component')
 graph=B.find_graph(bp,'UpdateFacilityDepth');ed=G.get_graph_editor(graph);result=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionResult')
 entry=result.find_input_pin('execute');links=list(entry.list_connected_pins());ck(len(links)==1,'one return predecessor');prev=links[0];pos=result.get_node_pos()
 call=ed.add_call_function_node(B.generated_class(bp).get_path_name()+'.ApplyPropDepth');getter=ed.add_get_member_variable_node('Prop_CounterRail')
 for k,v in [('Target',V(getter,'Prop_CounterRail')),('GroundY',213),('Order',863),('TerrainOverlay',False)]:put(call,k,v)
 ck(prev.break_single_pin_link(entry),'break return');ck(prev.try_create_connection(call.find_input_pin('execute')),'rail call');ck(call.find_output_pin('then').try_create_connection(entry),'return')
 call.set_node_pos(unreal.IntPoint(pos.x,pos.y));getter.set_node_pos(unreal.IntPoint(pos.x,pos.y+384));result.set_node_pos(unreal.IntPoint(pos.x+704,pos.y))
 ed.add_comment_node('여우 뒤 가로 판자 · 탁상 전경은 유지',unreal.Vector2D(pos.x-64,pos.y-96),unreal.Vector2D(680,620))
 ck(B.compile_blueprint(bp),'compile rail graph');ck(E.save_loaded_asset(bp,False),'save fox BP')
 (O/'applied.json').write_text(json.dumps({'success':True,'new_call':call.get_name(),'new_getter':getter.get_name(),'rail_pixels':parts['CounterRail']['pixels']},indent=2),encoding='utf-8')
ck(snapshot()==json.loads(before.read_text(encoding='utf-8')),'other graph nodes/values/positions/comments preserved')
cs=components();ck('Prop_CounterRail' in cs,'saved rail component');rail=cs['Prop_CounterRail'][1].get_editor_property('source_sprite')
ck(rail.get_path_name()==DEST+'/SPR_Fox_CounterRail.SPR_Fox_CounterRail','saved rail sprite')
for name in ['Counter','CounterRail']:
 a=unreal.load_asset(DEST+'/SPR_Fox_'+name);ck(abs(a.get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'32px/m');ck(len(a.get_editor_property('render_geometry').get_editor_property('shapes'))==len(parts[name]['geometry']),'geometry saved')
for p in spec:ck(hashlib.sha256((P/p['source_file']).read_bytes()).hexdigest()==p['source_sha256'],'source art preserved')
ck(bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,'compiled');ck(all(not G.get_graph_editor(g).list_nodes_with_errors() for g in B.list_graphs(bp)),'no node errors')
(O/('verify.json' if verify else 'apply.json')).write_text(json.dumps({'success':True,'source_art_unchanged':True,'other_graphs_unchanged':True,'rail_pixels':parts['CounterRail']['pixels']}),encoding='utf-8');print('FOX_RAIL','verified' if verify else 'saved')
