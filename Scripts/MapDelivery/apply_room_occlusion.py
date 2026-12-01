"""Render the room once, with the physical tile map kept for collision."""
from pathlib import Path
import json,sys,os,unreal
P=Path(unreal.Paths.project_dir());O=P/'Saved/MapOcclusion_20261105';R=P/'ArtSource/Production/20261105/MapOcclusion'
sys.path.insert(0,str(P/'Scripts/Player'))
from blueprint_tools import Graph,V,pin,variable
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor;E=unreal.EditorAssetLibrary;T=unreal.AssetToolsHelpers.get_asset_tools()
L=unreal.SubobjectDataBlueprintFunctionLibrary;S=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
ROOT='/Game/Game/Maps/Rendering';PATH=ROOT+'/BP_RoomVisualOcclusion';report={'saved':[],'hooks':[]}
def stage(name):(O/'stage.txt').write_text(name);print('OCCLUSION_STAGE',name)
def save(a):
 assert a.get_path_name().startswith('/Game/Game/Maps/');assert E.save_loaded_asset(a,False);report['saved'].append(a.get_path_name())
def create(path,cls,factory):return unreal.load_asset(path) if E.does_asset_exist(path) else T.create_asset(path.rsplit('/',1)[1],path.rsplit('/',1)[0],cls,factory)
def compile_save(bp):
 assert B.compile_blueprint(bp);assert bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,bp.get_path_name();save(bp)
def texture(path,file):
 task=unreal.AssetImportTask();task.filename=str(file);task.destination_path=path.rsplit('/',1)[0];task.destination_name=path.rsplit('/',1)[1];task.automated=True;task.save=False;task.replace_existing=True;T.import_asset_tasks([task]);a=unreal.load_asset(path)
 for k,v in [('filter',unreal.TextureFilter.TF_NEAREST),('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',unreal.TextureGroup.TEXTUREGROUP_PIXELS2D),('compression_settings',unreal.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:a.set_editor_property(k,v)
 save(a);return a
def component(bp,name,cls):
 handles=S.k2_gather_subobject_data_for_blueprint(bp);found=[h for h in handles if str(L.get_variable_name(L.get_data(h)))==name]
 if found:return L.get_object_for_blueprint(L.get_data(found[0]),bp)
 root=next(h for h in handles if isinstance(L.get_object_for_blueprint(L.get_data(h),bp),unreal.SceneComponent) and not L.get_object_for_blueprint(L.get_data(h),bp).get_attach_parent())
 h,reason=S.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root,new_class=cls,blueprint_context=bp));assert h,str(reason);assert S.rename_subobject(h,unreal.Text(name));assert S.attach_subobject(root,h)
 return L.get_object_for_blueprint(L.get_data(h),bp)
def declare(bp,name,inputs={},outputs={}):
 graph=B.find_graph(bp,name) or B.add_function_graph(bp,name);ed=G.get_graph_editor(graph)
 entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry')
 for key,typ in inputs.items():
  if not entry.find_output_pin(key).is_valid():assert ed.add_graph_input_parameter(key,typ).is_valid()
 returns=[n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionResult']
 for key,typ in outputs.items():
  if not returns or not returns[0].find_input_pin(key).is_valid():assert ed.add_graph_output_parameter(key,typ)
 ed.set_function_is_public()
class F(Graph):
 def __init__(self,bp,name):
  self.bp,self.name,self.used_result=bp,name,False;self.ed=G.get_graph_editor(B.find_graph(bp,name));nodes=self.ed.list_all_nodes()
  self.entry=next(n for n in nodes if n.get_class().get_name()=='K2Node_FunctionEntry');keep=[self.entry]+[n for n in nodes if n.get_class().get_name()=='K2Node_FunctionResult'][:1]
  self.ed.remove_nodes([n for n in nodes if n not in keep])
  for n in keep:
   for p in n.list_all_pins():p.break_pin_links()
  self.cursor=V(self.entry,'then')
 def loop(self,last):
  n=self.node(self.ed.add_macro_node('/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForLoop'),FirstIndex=0,LastIndex=last);self.at(V(n,'LoopBody'));return n,V(n,'Index'),V(n,'Completed')
tile_type=B.get_struct_type(unreal.load_object(None,'/Script/Paper2D.PaperTileInfo'));integer=B.get_basic_type_by_name('int');source_type=B.get_object_reference_type(unreal.PaperTileMapComponent)
if os.environ.get('AR_OCCLUSION_STAGE')=='assets':
 M=json.loads((R/'manifest.json').read_text(encoding='utf-8'))
 stage('textures')
 for s in M['sources']:
  ts=create(s['destination'],unreal.PaperTileSet,unreal.PaperTileSetFactory());left,top,right,bottom=s['margin'];sx,sy=s['spacing']
  for k,v in [('tile_size',unreal.IntPoint(32,32)),('tile_sheet',texture(s['destination'].replace('/TS_','/T_'),R/s['file'])),('border_margin',unreal.IntMargin(left,top,right,bottom)),('per_tile_spacing',unreal.IntPoint(sx,sy)),('per_tile_data',[unreal.PaperTileMetadata() for _ in range(s['count'])])]:ts.set_editor_property(k,v)
  save(ts)
 black=create(ROOT+'/TS_ExteriorBlack',unreal.PaperTileSet,unreal.PaperTileSetFactory());black.set_editor_property('tile_size',unreal.IntPoint(32,32));black.set_editor_property('tile_sheet',texture(ROOT+'/T_ExteriorBlack',R/'Atlases/Black32.png'));black.set_editor_property('per_tile_data',[unreal.PaperTileMetadata()]);save(black)
 stage('helper.declare');factory=unreal.BlueprintFactory();factory.set_editor_property('parent_class',unreal.Actor);bp=create(PATH,unreal.Blueprint,factory);compile_save(bp)
 tiles=component(bp,'Tiles',unreal.PaperTileMapComponent);tiles.set_editor_property('relative_location',unreal.Vector(-1600,.5,1600));tiles.set_editor_property('cast_shadow',False);tiles.set_editor_property('can_ever_affect_navigation',False)
 body=tiles.get_editor_property('body_instance');assert body.import_text('(CollisionEnabled=NoCollision,CollisionProfileName="NoCollision")');tiles.set_editor_property('body_instance',body)
 ed=G.get_graph_editor(B.find_event_graph(bp))
 known={p.split('|')[0] for p in unreal.ARMapAuthoringLibrary.describe_properties(unreal.get_default_object(B.generated_class(bp)))}
 for name in ['CachedWidth','CachedHeight']:
  if name not in known:variable(bp,name,'int','0')
 declare(bp,'RemapTile',{'Source':tile_type},{'Result':tile_type});declare(bp,'EnsureExterior',{'Width':integer,'Height':integer});declare(bp,'Refresh',{'Source':source_type});compile_save(bp)
 stage('helper.remap');g=F(bp,'RemapTile');parts=g.call('/Script/Paper2D.TileMapBlueprintLibrary.BreakTile',Tile=g.input('Source'))
 for s in M['sources']:
  other=g.branch(g.math('EqualEqual_ObjectObject',A=V(parts,'TileSet'),B=unreal.load_asset(s['source'])))
  made=V(g.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',TileIndex=V(parts,'TileIndex'),TileSet=unreal.load_asset(s['destination']),bFlipH=V(parts,'bFlipH'),bFlipV=V(parts,'bFlipV'),bFlipD=V(parts,'bFlipD')))
  g.result(Result=made);g.at(other)
 g.result(Result=V(g.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',TileIndex=0)));compile_save(bp)
elif os.environ.get('AR_OCCLUSION_STAGE')=='exterior':
 bp=unreal.load_asset(PATH);black=unreal.load_asset(ROOT+'/TS_ExteriorBlack')
 # 2026-11-26: the black exterior is its own tile map, EXTERIOR_LIFT cm above the floor so floor telegraphs
 # (about 10-25 cm) are hidden behind it. The game camera is orthographic straight down (pitch -90), so the
 # lift does not move it on screen. Bodies and anything drawn higher than the lift stay in front of it.
 # Walls/floor/doors remain in Tiles at 0.5 cm.
 EXTERIOR_LIFT=50.
 ext=component(bp,'ExteriorTiles',unreal.PaperTileMapComponent);ext.set_editor_property('relative_location',unreal.Vector(-1600,EXTERIOR_LIFT,1600))
 ext.set_editor_property('cast_shadow',False);ext.set_editor_property('can_ever_affect_navigation',False);ext.set_material(0,unreal.load_asset('/Paper2D/MaskedUnlitSpriteMaterial'))
 body=ext.get_editor_property('body_instance');assert body.import_text('(CollisionEnabled=NoCollision,CollisionProfileName="NoCollision")');ext.set_editor_property('body_instance',body);compile_save(bp)
 stage('helper.exterior');g=F(bp,'EnsureExterior');w,h=g.input('Width'),g.input('Height');room=g.get('Tiles');target=g.get('ExteriorTiles')
 other=g.branch(g.yes(g.math('EqualEqual_IntInt',A=w,B=g.get('CachedWidth')),g.math('EqualEqual_IntInt',A=h,B=g.get('CachedHeight'))));g.result();g.at(other)
 pw=g.math('Add_IntInt',A=w,B=32);ph=g.math('Add_IntInt',A=h,B=32)
 for t in [room,target]:g.engine('PaperTileMapComponent.CreateNewTileMap',self=t,MapWidth=pw,MapHeight=ph,TileWidth=32,TileHeight=32,PixelsPerUnrealUnit=.32,bCreateLayer=True);g.engine('PaperTileMapComponent.AddNewLayer',self=t)
 _,y,done=g.loop(g.math('Subtract_IntInt',A=ph,B=1));_,x,_=g.loop(g.math('Subtract_IntInt',A=pw,B=1))
 exterior=g.either(g.either(g.math('Less_IntInt',A=x,B=16),g.math('GreaterEqual_IntInt',A=x,B=g.math('Add_IntInt',A=w,B=16))),g.either(g.math('Less_IntInt',A=y,B=16),g.math('GreaterEqual_IntInt',A=y,B=g.math('Add_IntInt',A=h,B=16))))
 g.branch(exterior);tile=V(g.call('/Script/Paper2D.TileMapBlueprintLibrary.MakeTile',TileIndex=0,TileSet=black));g.engine('PaperTileMapComponent.SetTile',self=target,X=x,Y=y,Layer=0,NewValue=tile)
 g.at(done);g.set('CachedWidth',w);g.set('CachedHeight',h);g.result();compile_save(bp)
elif os.environ.get('AR_OCCLUSION_STAGE')=='refresh':
 bp=unreal.load_asset(PATH)
 component(bp,'Tiles',unreal.PaperTileMapComponent).set_editor_property('relative_location',unreal.Vector(-1600,.5,1600))
 stage('helper.refresh');g=F(bp,'Refresh');source=g.input('Source');missing=g.branch(g.valid(source));target=g.get('Tiles')
 size=g.engine('PaperTileMapComponent.GetMapSize',self=source);w,h=V(size,'MapWidth'),V(size,'MapHeight');g.own('EnsureExterior',Width=w,Height=h)
 tr=V(g.engine('SceneComponent.K2_GetComponentToWorld',self=source));g.engine('Actor.K2_SetActorTransform',NewTransform=tr,bSweep=False,bTeleport=True)
 offset=V(g.engine('KismetMathLibrary.MakeVector',X=-1600.,Y=.5,Z=1600.))
 g.engine('SceneComponent.K2_SetRelativeLocation',self=target,NewLocation=offset,bSweep=False,bTeleport=True)
 _,y,done=g.loop(g.math('Subtract_IntInt',A=h,B=1));_,x,_=g.loop(g.math('Subtract_IntInt',A=w,B=1))
 for layer in range(2):
  tile=V(g.engine('PaperTileMapComponent.GetTile',self=source,X=x,Y=y,Layer=layer))
  g.engine('PaperTileMapComponent.SetTile',self=target,X=g.math('Add_IntInt',A=x,B=16),Y=g.math('Add_IntInt',A=y,B=16),Layer=layer,NewValue=tile)
 # The source still supplies physical collision; only the aligned copy is drawn.
 g.at(done)
 g.engine('SceneComponent.SetVisibility',self=source,bNewVisibility=False,bPropagateToChildren=False)
 g.result();g.at(missing);g.result();compile_save(bp)
elif os.environ.get('AR_OCCLUSION_STAGE')=='hosts':
 helper=unreal.load_asset(PATH);tiles=component(helper,'Tiles',unreal.PaperTileMapComponent);tiles.set_material(0,unreal.load_asset('/Paper2D/MaskedUnlitSpriteMaterial'));compile_save(helper)
 base=unreal.load_asset('/Game/Game/Maps/Rooms/BP_RoomBase_XY');stage('hosts.component')
 child=component(base,'RoomOcclusion',unreal.ChildActorComponent);child.set_editor_property('child_actor_class',B.generated_class(helper))
 declare(base,'UpdateRoomOcclusion');compile_save(base)
 g=F(base,'UpdateRoomOcclusion');child_actor=V(g.node(g.ed.add_get_member_variable_node('ChildActor','/Script/Engine.ChildActorComponent'),self=g.get('RoomOcclusion')),'ChildActor');missing=g.branch(g.valid(child_actor))
 cast=g.ed.create_node_from_name('Utilities|Casting|CastToActor',unreal.Vector2D(),[]);assert cast
 assert g.ed.retarget_node_class(cast,unreal.Actor,B.generated_class(helper));g.node(cast,Object=child_actor)
 output=next(str(p.get_pin_name()) for p in cast.list_all_pins() if str(p.get_pin_name()).startswith('As'))
 g.call(B.generated_class(helper).get_path_name()+'.Refresh',self=V(cast,output),Source=g.get('TileMap'));g.result();g.at(V(cast,'CastFailed'));g.result();g.at(missing);g.result();compile_save(base)
 update=B.generated_class(base).get_path_name()+'.UpdateRoomOcclusion'
 for name in ['BP_RoomBase_XY','BP_Room_Shop','BP_Room_Evolution','BP_Room_Shrine']:
  bp=unreal.load_asset('/Game/Game/Maps/Rooms/'+name);stage('hooks.'+name)
  names=['SetDoorEnabled'] if name!='BP_RoomBase_XY' else ['GenerateRoomTiles','SetDoorEnabled','ApplyDoorOpening','CloseDoorTile','ApplyDoorAnimationFrame','OpenStageExitTiles','ApplyStageExitAnimationFrame']
  for graph_name in names:
   graph=B.find_graph(bp,graph_name);assert graph,graph_name;ed=G.get_graph_editor(graph)
   # Re-running replaces only this delivery's tail calls, preserving old logic.
   for node in list(ed.list_all_nodes()):
    if 'UpdateRoomOcclusion' in str(node.get_node_title()).replace(' ',''):
     a=node.find_input_pin('execute');b=node.find_output_pin('then');incoming=list(a.list_connected_pins());outgoing=list(b.list_connected_pins());a.break_pin_links();b.break_pin_links()
     for s in incoming:
      for t in outgoing:assert s.try_create_connection(t)
     ed.remove_nodes([node])
   original={n.get_name():str(n.get_node_title()) for n in ed.list_all_nodes()};entry=next(n for n in ed.list_all_nodes() if n.get_class().get_name()=='K2Node_FunctionEntry');queue=[entry];seen=set();tails=[];returns=[]
   while queue:
    n=queue.pop()
    if n.get_name() in seen:continue
    seen.add(n.get_name())
    if n.get_class().get_name()=='K2Node_FunctionResult':returns.append(n);continue
    for p in n.list_all_pins():
     if not p.get_pin_type().export_text().startswith('(PinCategory="exec"') or str(p.get_pin_name())=='execute':continue
     links=list(p.list_connected_pins())
     if links:queue.extend(q.get_owning_node() for q in links)
     else:tails.append(V(n,str(p.get_pin_name())))
   adapter=object.__new__(Graph);adapter.bp=bp;adapter.name=graph_name;adapter.ed=ed;adapter.cursor=None
   for tail in tails:adapter.at(tail);adapter.call(update)
   for node in returns:
    target=node.find_input_pin('execute');incoming=list(target.list_connected_pins());target.break_pin_links()
    for source in incoming:
     adapter.at(V(source.get_owning_node(),str(source.get_pin_name())));call=adapter.call(update);assert call.find_output_pin('then').try_create_connection(target)
   assert all(n.get_name() in original and original[n.get_name()]==str(n.get_node_title()) for n in ed.list_all_nodes() if n.get_name() in original)
   report['hooks'].append({'bp':name,'graph':graph_name,'exits':len(tails)+len(returns),'original_nodes':len(original)})
  compile_save(bp)
else:raise RuntimeError('Set AR_OCCLUSION_STAGE=assets, exterior, refresh or hosts; use a fresh editor for each')
report['success']=True;(O/('apply_'+os.environ['AR_OCCLUSION_STAGE']+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8');print('ROOM_OCCLUSION_SAVED',len(report['saved']))
