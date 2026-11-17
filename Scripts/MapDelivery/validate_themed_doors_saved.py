"""Fresh-process inspection of approved art and unchanged native door/room contracts. No saves."""
from pathlib import Path
import sys,json
import unreal as u
P=Path(u.Paths.project_dir());O=P/'Saved/DoorsV4_20261117';sys.path.insert(0,str(P/'Scripts/MapDelivery'))
from layout_map_blueprints import size
ROOT='/Game/PixelArt/Tiles/Doors/Themed';HOST='/Game/Game/Maps/Rooms/BP_RoomBase_XY';checks=[]
def ck(v,label):assert v,label;checks.append(label)
def signature(rows):return sorted([{'id':r['id'],'type':r['type'],'title':r['title'],'pins':r['pins']} for r in rows],key=lambda r:r['id'])
def main():
 E,B=u.EditorAssetLibrary,u.BlueprintEditorLibrary
 legacy=u.load_asset('/Game/PixelArt/Tiles/Doors/dungeon_door_closedref_wallblend_v20_split_open_8frames_all_directions_32px')
 legacy_set=u.load_asset(legacy.get_path_name().split('.')[0]+'_TileSet')
 for label in ['Shrine','Shop','Lake','Boss']:
  ts=u.load_asset(ROOT+'/TS_Door_'+label+'_Dungeon');ck(ts is not None,'Saved themed tile set '+label)
  for field in ['tile_size','border_margin','per_tile_spacing']:
   ck(ts.get_editor_property(field).export_text()==legacy_set.get_editor_property(field).export_text(),'Exact existing tile metadata '+label+field)
  ck([v.export_text() for v in ts.get_editor_property('per_tile_data')]==[v.export_text() for v in legacy_set.get_editor_property('per_tile_data')],'Exact original per-tile data '+label)
 for path in E.list_assets(ROOT,True,False):
  a=u.load_asset(path)
  if isinstance(a,u.Texture2D):
   for field in ['filter','compression_settings','mip_gen_settings','srgb','lod_group','never_stream','virtual_texture_streaming']:ck(a.get_editor_property(field)==legacy.get_editor_property(field),'Copy texture setting '+a.get_name()+field)
 for label in ['Shrine','Shop','Lake']:
  for direction in ['N','S','E','W']:
   fb=u.load_asset(ROOT+'/FB_Door_'+label+'Room_'+direction);keys=fb.get_editor_property('key_frames')
   ck(len(keys)==8 and abs(fb.get_editor_property('frames_per_second')-12.5)<.0001,'Eight authored frames '+label+direction)
   w,h=(96,32) if direction in ['N','S'] else (32,96);row=0 if direction in ['N','E'] else 1
   for i,k in enumerate(keys):
    sp=k.get_editor_property('sprite');ck(k.get_editor_property('frame_run')==1,'Single frame key '+sp.get_name())
    ck(sp.get_editor_property('source_dimension')==u.Vector2D(w,h),'Three-cell source dimensions '+sp.get_name())
    ck(sp.get_editor_property('source_uv')==u.Vector2D(i*w,row*h),'Exact supplied sheet crop '+sp.get_name())
    ck(sp.get_editor_property('custom_pivot_point')==u.Vector2D(i*w,row*h),'Source top-left pivot '+sp.get_name())
    ck(abs(sp.get_editor_property('pixels_per_unreal_unit')-.32)<.00001 and sp.get_editor_property('sprite_collision_domain')==u.SpriteCollisionMode.NONE,'32px/m and no new collision '+sp.get_name())
 before=json.loads((O/'saved.json').read_text(encoding='utf-8'))['assets'][HOST]['graphs'];bp=u.load_asset(HOST)
 for name,rows in before.items():
  graph=B.find_graph(bp,name);ed=u.BlueprintGraphEditor.get_graph_editor(graph)
  current=[{'id':n.get_name(),'type':n.get_class().get_name(),'title':str(n.get_node_title()),'pins':[{'name':str(p.get_pin_name()),'dir':str(p.get_pin_direction()),'value':str(p.get_pin_value()),'links':[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]} for p in n.list_all_pins()]} for n in ed.list_all_nodes() if n.get_class().get_name()!='EdGraphNode_Comment']
  ck(signature(current)==signature(rows),'Original graph pins, clocks and collision unchanged '+name)
 S=u.get_engine_subsystem(u.SubobjectDataSubsystem);L=u.SubobjectDataBlueprintFunctionLibrary
 cs={str(L.get_variable_name(L.get_data(h))):L.get_object_for_blueprint(L.get_data(h),bp) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
 ck(cs['ThemedDoors'].get_editor_property('child_actor_class')==u.load_class(None,ROOT+'/BP_ThemedDoorPresenter.BP_ThemedDoorPresenter_C'),'Presenter inherited from existing room')
 bp=u.load_asset(ROOT+'/BP_ThemedDoorPresenter');ck(bp.get_editor_property('status')==u.BlueprintStatus.BS_UP_TO_DATE,'Presenter saved compiled')
 for graph in B.list_graphs(bp):
  ed=u.BlueprintGraphEditor.get_graph_editor(graph);ck(not ed.list_nodes_with_errors(),'No BP errors '+graph.get_name());rects=[]
  for n in ed.list_all_nodes():
   if n.get_class().get_name()=='EdGraphNode_Comment':continue
   node=dict(type=n.get_class().get_name(),title=str(n.get_node_title()),pins=[dict(name=str(p.get_pin_name()),direction=str(p.get_pin_direction()),type=p.get_pin_type().export_text(),value=str(p.get_pin_value()),links=[str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()])
   w,h=size(node);at=n.get_node_pos();rects.append((n.get_name(),at.x,at.y,at.x+w,at.y+h))
  overlap=[(a[0],b[0]) for i,a in enumerate(rects) for b in rects[i+1:] if a[1]<b[3] and b[1]<a[3] and a[2]<b[4] and b[2]<a[4]]
  ck(not overlap,'Readable node spacing '+graph.get_name())
 (O/'saved-validation.json').write_text(json.dumps({'success':True,'checks':checks},ensure_ascii=False,indent=2),encoding='utf-8');print('THEMED_DOOR_SAVED_OK',len(checks))
main()
import gc;gc.collect()
