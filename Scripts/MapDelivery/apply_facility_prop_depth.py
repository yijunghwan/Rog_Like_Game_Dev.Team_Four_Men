"""Room-local per-prop rendering over unchanged art; no common-system changes."""
from pathlib import Path
import json, sys, os, hashlib, re
import unreal

P=Path(unreal.Paths.project_dir());O=P/'Saved/FacilityPropDepth_20261105'
spec=json.loads((O/'parts.json').read_text(encoding='utf-8'))
sys.path.insert(0,str(P/'Scripts/Player'));sys.path.insert(0,str(P/'Scripts/MapDelivery'))
from blueprint_tools import Graph,V,pin
from layout_map_blueprints import plan_graph
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor;E=unreal.EditorAssetLibrary
T=unreal.AssetToolsHelpers.get_asset_tools();S=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);L=unreal.SubobjectDataBlueprintFunctionLibrary
ROOT='/Game/Game/Maps';DEST=ROOT+'/FacilityRooms/PropDepth';verify=os.environ.get('AR_PROP_VERIFY')=='1'
report={'success':False,'assets':[]};checks=[]
def ck(v,label):assert v,label;checks.append(label)
def save(a):
 ck(a.get_path_name().startswith(ROOT+'/'),'save scope');ck(E.save_loaded_asset(a,False),'save '+a.get_name())
def create(path,cls,factory):
 return unreal.load_asset(path) if E.does_asset_exist(path) else T.create_asset(path.rsplit('/',1)[1],path.rsplit('/',1)[0],cls,factory)
def components(bp):
 return {str(L.get_variable_name(L.get_data(h))):(h,L.get_object_for_blueprint(L.get_data(h),bp)) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
def component(bp,name,cls,parent):
 c=components(bp)
 if name not in c:
  h,why=S.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=c[parent][0],new_class=cls,blueprint_context=bp));ck(h is not None,str(why));ck(S.rename_subobject(h,unreal.Text(name)),'name '+name)
 else:h=c[name][0]
 ck(S.attach_subobject(components(bp)[parent][0],h),'attach '+name)
 return L.get_object_for_blueprint(L.get_data(h),bp)
def graph_snapshot(bp):
 result={}
 for graph in B.list_graphs(bp):
  if graph.get_name() in ['UpdateFacilityDepth','ApplyPropDepth']:continue
  ed=G.get_graph_editor(graph)
  result[graph.get_path_name()]={'nodes':[{ 'id':n.get_name(),'type':n.get_class().get_name(),'xy':[n.get_node_pos().x,n.get_node_pos().y],
   'pins':[(str(p.get_pin_name()),str(p.get_pin_direction()),p.get_pin_type().export_text(),str(p.get_pin_value()),sorted(q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins())) for p in n.list_all_pins()]} for n in ed.list_all_nodes()],
   'comments':[str(c.get_editor_property('node_comment')) for c in ed.list_comment_nodes()]}
 return json.loads(json.dumps(result))
def props(o):return {s.split('|',2)[0]:s.split('|',2)[1:] for s in unreal.ARMapAuthoringLibrary.describe_properties(o) if s.split('|',2)[0] not in ['CreationMethod','UCSModifiedProperties']}
def stable(value):return re.sub(r'\(0x[0-9a-fA-F]+\)', '(address omitted)', str(value))
def tidy(bp,name):
 graph=B.find_graph(bp,name);ed=G.get_graph_editor(graph)
 data={'name':name,'nodes':[{'id':n.get_name(),'type':n.get_class().get_name(),'title':str(n.get_node_title()),'x':n.get_node_pos().x,'y':n.get_node_pos().y,
  'pins':[{'name':str(p.get_pin_name()),'direction':str(p.get_pin_direction()),'type':p.get_pin_type().export_text(),'value':str(p.get_pin_value()),'links':[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]} for p in n.list_all_pins()]} for n in ed.list_all_nodes()]}
 plan=plan_graph(data);nodes={n.get_name():n for n in ed.list_all_nodes()}
 for c in ed.list_comment_nodes():ed.remove_comment_node(c)
 for n,xy in plan['positions'].items():nodes[n].set_node_pos(unreal.IntPoint(*xy))
 for i,c in enumerate(plan['comments']):
  text=('각 소품의 바닥 접점으로 가림 갱신' if name=='UpdateFacilityDepth' else '플레이어 유효성 · 개별 접점 · 앞뒤 재질/순서') if i==0 else c['text']
  ed.add_comment_node(text,unreal.Vector2D(c['x'],c['y']),unreal.Vector2D(c['width'],c['height']))

for kind,data in spec['rooms'].items():
 if not verify and kind != os.environ.get('AR_PROP_ROOM'):
  continue
 path=ROOT+'/Facilities/BP_'+kind+'RoomFacility';bp=unreal.load_asset(path);ck(bp is not None,path)
 beforefile=O/(kind+'_before.json');cdo=unreal.get_default_object(B.generated_class(bp))
 if not beforefile.exists():
  beforefile.write_text(json.dumps({'graphs':graph_snapshot(bp),'fields':{k:str(cdo.get_editor_property(k)) for k in ['Idle','PropsBack','PropsFront','PropsTopLeftPixels','PromptFrames','PromptHeightPixels','ScreenClass']},'services':props(cdo.get_editor_property('Services')),'dialogue':props(cdo.get_editor_property('Dialogue'))},ensure_ascii=False,indent=2),encoding='utf-8')
 before=json.loads(beforefile.read_text(encoding='utf-8'))
 if not verify:
  for part in data['parts']:
   file=P/part['source_file'];ck(hashlib.sha256(file.read_bytes()).hexdigest()==part['source_sha256'],'source unchanged '+part['name'])
   if part['source']=='Terrain':
    tp=DEST+'/T_'+kind+'_Native';tex=unreal.load_asset(tp)
    if tex is None:
     task=unreal.AssetImportTask();task.filename=str(file);task.destination_path=DEST;task.destination_name='T_'+kind+'_Native';task.automated=True;task.save=False;T.import_asset_tasks([task]);tex=unreal.load_asset(tp)
     for k,v in [('filter',unreal.TextureFilter.TF_NEAREST),('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',unreal.TextureGroup.TEXTUREGROUP_PIXELS2D),('compression_settings',unreal.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:tex.set_editor_property(k,v)
     save(tex)
   else:tex=cdo.get_editor_property('Props'+part['source']).get_editor_property('source_texture')
   sprite=create(DEST+'/SPR_'+kind+'_'+part['name'],unreal.PaperSprite,unreal.PaperSpriteFactory());ck(sprite is not None,'sprite')
   for k,v in [('source_texture',tex),('source_uv',unreal.Vector2D()),('source_dimension',unreal.Vector2D(*part['size'])),('pixels_per_unreal_unit',.32),('sprite_collision_domain',unreal.SpriteCollisionMode.NONE),('pivot_mode',unreal.SpritePivotMode.CUSTOM),('custom_pivot_point',unreal.Vector2D()),('default_material',unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'))]:sprite.set_editor_property(k,v)
   geo=unreal.SpriteGeometryCollection();geo.set_editor_property('geometry_type',unreal.SpritePolygonMode.FULLY_CUSTOM);shapes=[]
   for x0,y0,x1,y1 in part['geometry']:
    shape=unreal.SpriteGeometryShape();ck(shape.import_text(f'(ShapeType=Polygon,BoxPosition=(X=0,Y=0),Vertices=((X={x0},Y={y0}),(X={x1},Y={y0}),(X={x1},Y={y1}),(X={x0},Y={y1})))'),'geometry')
    shapes.append(shape)
   geo.set_editor_property('shapes',shapes);sprite.set_editor_property('render_geometry',geo);save(sprite)
   comp=component(bp,'Prop_'+part['name'],unreal.PaperSpriteComponent,'BackSprite');comp.set_sprite(sprite);ck(comp.get_editor_property('source_sprite')==sprite,'assign sprite')
   # BackSprite is positioned/billboarded by the existing native presentation.
   off=part['offset'];base=[160,137] if kind=='Fox' else [200,164] if kind=='Lake' else [168,190]
   comp.set_editor_property('relative_location',unreal.Vector((off[0]-base[0])*3.125,0,(base[1]-off[1])*3.125))
   comp.set_editor_property('cast_shadow',False);comp.set_editor_property('can_ever_affect_navigation',False)
   body=comp.get_editor_property('body_instance');ck(body.import_text('(CollisionEnabled=NoCollision,CollisionProfileName="NoCollision")'),'visual no collision');comp.set_editor_property('body_instance',body)
  for field in ['BackSprite','FrontSprite']:components(bp)[field][1].set_visibility(False,False)
  for extra in data['extra_collision']:
   x0,y0,x1,y1=extra['rect'];box=component(bp,'PropFootprint_'+extra['name'],unreal.BoxComponent,'DefaultSceneRoot' if 'DefaultSceneRoot' in components(bp) else next(k for k,(_,c) in components(bp).items() if isinstance(c,unreal.SphereComponent)))
   box.set_editor_property('relative_location',unreal.Vector((240-(y0+y1)/2)*3.125,((x0+x1)/2-240)*3.125,45));box.set_editor_property('box_extent',unreal.Vector((y1-y0)*3.125/2,(x1-x0)*3.125/2,95))
   box.set_collision_profile_name('Custom');box.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS);box.set_collision_object_type(unreal.CollisionChannel.cast(0));box.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE);box.set_collision_response_to_channel(unreal.CollisionChannel.cast(2),unreal.CollisionResponseType.ECR_BLOCK);box.set_editor_property('generate_overlap_events',False);box.set_editor_property('hidden_in_game',True)
  graph=B.find_graph(bp,'ApplyPropDepth') or B.add_function_graph(bp,'ApplyPropDepth');ed=G.get_graph_editor(graph);entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
  for name,typ in [('Target',B.get_object_reference_type(unreal.PrimitiveComponent)),('GroundY',B.get_basic_type_by_name('int')),('Order',B.get_basic_type_by_name('int')),('TerrainOverlay',B.get_basic_type_by_name('bool'))]:
   if not entry.find_output_pin(name).is_valid():ck(ed.add_graph_input_parameter(name,typ).is_valid(),'parameter '+name)
  ck(B.compile_blueprint(bp),'compile new member variables')
  g=Graph(bp,'ApplyPropDepth');player=V(g.engine('GameplayStatics.GetPlayerPawn',PlayerIndex=0));missing=g.branch(g.valid(player))
  px=V(g.engine('KismetMathLibrary.BreakVector',InVec=V(g.engine('Actor.K2_GetActorLocation',self=player))),'X');ax=V(g.engine('KismetMathLibrary.BreakVector',InVec=V(g.engine('Actor.K2_GetActorLocation'))),'X')
  anchor=g.add(ax,g.mul(g.sub(240,g.input('GroundY')),3.125));behind=g.ge(px,anchor)
  g.engine('SceneComponent.SetVisibility',self=g.input('Target'),bNewVisibility=g.either(g.no(g.input('TerrainOverlay')),behind),bPropagateToChildren=False)
  front=g.branch(behind)
  for cursor,mat,order in [(g.cursor,unreal.load_asset(ROOT+'/FacilityRooms/M_FacilityOccluder'),g.input('Order')),(front,unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'),g.math('Subtract_IntInt',A=g.input('Order'),B=3000))]:
   g.at(cursor);g.engine('PrimitiveComponent.SetMaterial',self=g.input('Target'),ElementIndex=0,Material=mat);g.engine('PrimitiveComponent.SetTranslucentSortPriority',self=g.input('Target'),NewTranslucentSortPriority=order);g.result()
  g.at(missing);g.result()
  g=Graph(bp,'UpdateFacilityDepth')
  g.own('ApplyPropDepth',Target=g.get('NPCSprite'),GroundY=240,Order=960,TerrainOverlay=False)
  for i,part in enumerate(data['parts']):g.own('ApplyPropDepth',Target=g.get('Prop_'+part['name']),GroundY=part['ground_y'],Order=part['ground_y']*4+i+1,TerrainOverlay=part['overlay'])
  g.result();tidy(bp,'ApplyPropDepth');tidy(bp,'UpdateFacilityDepth');ck(B.compile_blueprint(bp),'compile '+kind);save(bp)
 cdo=unreal.get_default_object(B.generated_class(bp));cs=components(bp)
 ck(graph_snapshot(bp)==before['graphs'],kind+' untouched graph positions/pins/comments')
 ck(all(stable(cdo.get_editor_property(k))==stable(v) for k,v in before['fields'].items()),kind+' presentation defaults preserved')
 ck(props(cdo.get_editor_property('Services'))==before['services'] and props(cdo.get_editor_property('Dialogue'))==before['dialogue'],kind+' services/dialogue preserved')
 ck(not cs['BackSprite'][1].is_visible() and not cs['FrontSprite'][1].is_visible(),kind+' replaced original render components hidden')
 for part in data['parts']:
  comp=cs['Prop_'+part['name']][1];a=comp.get_editor_property('source_sprite');ck(a is not None,part['name']+' sprite saved');ck(abs(a.get_editor_property('pixels_per_unreal_unit')-.32)<.00001,part['name']+' 32px/m');ck(comp.get_attach_parent() is None or comp.get_attach_parent()==cs['BackSprite'][1],part['name']+' template attachment; runtime checked in PIE');ck(comp.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION,part['name']+' render only');ck(len(a.get_editor_property('render_geometry').get_editor_property('shapes'))==len(part['geometry']),part['name']+' geometry saved')
 for extra in data['extra_collision']:ck(cs['PropFootprint_'+extra['name']][1].get_collision_response_to_channel(unreal.CollisionChannel.cast(2))==unreal.CollisionResponseType.ECR_BLOCK,extra['name']+' solid')
 ck(bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,kind+' up to date')
 ck(all(not G.get_graph_editor(g).list_nodes_with_errors() for g in B.list_graphs(bp)),kind+' no graph errors')
 report['assets'].append({'asset':path,'parts':len(data['parts']),'extra_footprints':len(data['extra_collision'])});print('PROP_DEPTH',kind,'verified' if verify else 'saved')
ck(bool(report['assets']),'AR_PROP_ROOM must select Fox, Lake, or Stag for apply')
report.update(success=True,checks=len(checks));(O/('verify.json' if verify else 'apply_'+os.environ['AR_PROP_ROOM']+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
