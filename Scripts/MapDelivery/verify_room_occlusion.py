"""Read saved occlusion assets in a fresh editor; never compile or save."""
from pathlib import Path
import json,struct,unreal
P=Path(unreal.Paths.project_dir());O=P/'Saved/MapOcclusion_20261105';R=P/'ArtSource/Production/20261105/MapOcclusion'
M=json.loads((R/'manifest.json').read_text(encoding='utf-8'));A=json.loads((O/'audit.json').read_text(encoding='utf-8'));checks=[]
B=unreal.BlueprintEditorLibrary;G=unreal.BlueprintGraphEditor;L=unreal.SubobjectDataBlueprintFunctionLibrary;S=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
def ck(value,name):
 assert value,name
 checks.append(name)
def components(bp):return {str(L.get_variable_name(L.get_data(h))):L.get_object_for_blueprint(L.get_data(h),bp) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
for spec in M['sources']+[dict(destination='/Game/Game/Maps/Rendering/TS_ExteriorBlack',count=1,file='Atlases/Black32.png')]:
 path=spec['destination'];tile=unreal.load_asset(path);texture=unreal.load_asset(path.replace('/TS_','/T_'))
 ck(isinstance(tile,unreal.PaperTileSet) and isinstance(texture,unreal.Texture2D),path+' saved pair')
 ck(tile.get_editor_property('tile_sheet')==texture,path+' texture reference')
 ck(tile.get_editor_property('tile_size')==unreal.IntPoint(32,32),path+' 32px tile')
 metadata=tile.get_editor_property('per_tile_data');ck(len(metadata)==spec['count'],path+' tile count')
 ck(all(not m.get_editor_property('collision_data').get_editor_property('shapes') for m in metadata),path+' no collision geometry')
 ck(texture.get_editor_property('filter')==unreal.TextureFilter.TF_NEAREST and texture.get_editor_property('mip_gen_settings')==unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,path+' pixel filtering')
 w,h=struct.unpack('>II',(R/spec['file']).read_bytes()[16:24]);ck(texture.blueprint_get_size_x()==w and texture.blueprint_get_size_y()==h,path+' atlas dimensions')
root='/Game/Game/Maps/Rendering/BP_RoomVisualOcclusion';helper=unreal.load_asset(root)
ck(helper.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,'compiled helper')
for name in ['RemapTile','EnsureExterior','Refresh']:ck(B.find_graph(helper,name) is not None,'helper '+name)
tiles=components(helper)['Tiles'];ck(isinstance(tiles,unreal.PaperTileMapComponent),'dedicated tile component')
ck(tiles.get_collision_enabled()==unreal.CollisionEnabled.NO_COLLISION,'visual component NoCollision')
ck(not tiles.get_editor_property('cast_shadow') and not tiles.get_editor_property('can_ever_affect_navigation'),'no shadows or navigation')
ck(tiles.get_material(0)==unreal.load_asset('/Paper2D/MaskedUnlitSpriteMaterial'),'masked depth-writing material')
for host in ['BP_RoomBase_XY','BP_Room_Shop','BP_Room_Evolution','BP_Room_Shrine']:
 path='/Game/Game/Maps/Rooms/'+host;bp=unreal.load_asset(path);ck(bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,host+' compiled')
 child=components(bp)['RoomOcclusion'];ck(isinstance(child,unreal.ChildActorComponent) and child.get_editor_property('child_actor_class')==B.generated_class(helper),host+' child helper')
 ck(len([c for c in components(bp).values() if isinstance(c,unreal.PaperTileMapComponent)])==1,host+' original main TileMap remains unique')
 # Audit names for nested collapsed graphs are not unique (several are 'Up').
 # Compare the exact top-level functions touched by this delivery.
 touched=['GenerateRoomTiles','SetDoorEnabled','ApplyDoorOpening','CloseDoorTile','ApplyDoorAnimationFrame','OpenStageExitTiles','ApplyStageExitAnimationFrame'] if host=='BP_RoomBase_XY' else ['SetDoorEnabled']
 oldgraphs={name:A[path]['graphs'][name] for name in touched}
 for name,oldnodes in oldgraphs.items():
  graph=B.find_event_graph(bp) if name=='EventGraph' else B.find_graph(bp,name)
  ck(graph is not None,host+' original graph '+name)
  nodes=G.get_graph_editor(graph).list_all_nodes();current={n.get_name():n for n in nodes};new={k:n for k,n in current.items() if k not in {v['id'] for v in oldnodes}}
  for old in oldnodes:
   node=current.get(old['id']);ck(node is not None and node.get_class().get_name()==old['type'],host+' original node '+name+'.'+old['id'])
   for oldpin in old['pins']:
    pin=next((p for p in node.list_all_pins() if str(p.get_pin_name())==oldpin['name']),None)
    ck(pin is not None,host+' original pin '+name+'.'+old['id']+'.'+oldpin['name'])
    for link in oldpin['links']:
     queue=list(pin.list_connected_pins());seen=set();found=False
     while queue:
      p=queue.pop();n=p.get_owning_node();key=n.get_name()+'.'+str(p.get_pin_name())
      if key==link:found=True;break
      if key in seen:continue
      seen.add(key)
      if n.get_name() in new and 'UpdateRoomOcclusion' in str(n.get_node_title()).replace(' ',''):
       queue.extend(q for v in n.list_all_pins() for q in v.list_connected_pins())
     ck(found,host+' original link '+name+'.'+old['id']+'.'+oldpin['name']+' -> '+link)
 for name in (['GenerateRoomTiles','SetDoorEnabled','ApplyDoorOpening','CloseDoorTile','ApplyDoorAnimationFrame','OpenStageExitTiles','ApplyStageExitAnimationFrame'] if host=='BP_RoomBase_XY' else ['SetDoorEnabled']):
  nodes=G.get_graph_editor(B.find_graph(bp,name)).list_all_nodes();ck(any('UpdateRoomOcclusion' in str(n.get_node_title()).replace(' ','') for n in nodes),host+' refresh hook '+name)
(O/'saved_verify.json').write_text(json.dumps({'success':True,'checks':len(checks),'details':checks},ensure_ascii=False,indent=2),encoding='utf-8')
print('ROOM_OCCLUSION_SAVED_VERIFIED',len(checks))
