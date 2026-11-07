"""Fresh-process saved asset checks; no mutation or saves."""
from pathlib import Path
import json,unreal
P=Path(unreal.Paths.project_dir());O=P/'Saved/FacilityPanels_20261105';R=P/'ArtSource/Production/20261105/FacilityRooms_ReviewFix_v2'
M=json.loads((R/'Layout/manifest.json').read_text(encoding='utf-8'));checks=[]
def ck(v,label):assert v,label;checks.append(label)
B=unreal.BlueprintEditorLibrary;L=unreal.SubobjectDataBlueprintFunctionLibrary;S=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);K=unreal.ARMapRuntimeTestLibrary
occluder=unreal.load_asset('/Game/Game/Maps/FacilityRooms/M_FacilityOccluder')
ck(isinstance(occluder,unreal.Material) and occluder.get_editor_property('disable_depth_test') and occluder.get_editor_property('blend_mode')==unreal.BlendMode.BLEND_TRANSLUCENT,'facility-only masked player occlusion material')
for name,d in M['rooms'].items():
 room=d['room'];root='/Game/Game/Maps';ts=unreal.load_asset(root+'/FacilityRooms/'+room+'/TS_'+room);tm=unreal.load_asset(root+'/Authoring/Tilemaps/TM_Facility'+room)
 ck(tm.get_editor_property('map_width')==15 and tm.get_editor_property('map_height')==15 and tm.get_editor_property('tile_width')==32 and abs(tm.get_editor_property('pixels_per_unreal_unit')-.32)<.00001,room+' native32px/m')
 ck(len(tm.get_editor_property('tile_layers'))==2,room+' original two layer source')
 for t in d['tiles']:
  c=K.read_template_tile(tm,14-t['y'],t['x'],0);ck(c.get_editor_property('tile_set')==ts and c.get_editor_property('packed_tile_index')==t['index'],room+' saved panel '+str(t['index']))
  g=ts.get_editor_property('per_tile_data')[t['index']].get_editor_property('collision_data');ck(len(g.get_editor_property('shapes'))==len(t['collision_rects']),room+' saved collision '+str(t['index']))
 host=unreal.load_asset(root+'/Rooms/BP_Room_'+room);da=unreal.load_asset(root+'/Data/Rooms/DA_Room_'+room+'_01')
 ck(da.get_editor_property('RoomHostClass')==B.generated_class(host),room+' DA host')
 ck(da.get_editor_property('TemplateTileMap')==tm,room+' DA tilemap')
 ck(host.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,room+' compiled host')
 hc=unreal.get_default_object(B.generated_class(host));runtime=hc.get_editor_property('TileSet');doors=hc.get_editor_property('DoorTileSet')
 ck(runtime.get_path_name().endswith('TS_'+room+'_Runtime.TS_'+room+'_Runtime'),room+' room-only door frame skin')
 ck(doors.get_path_name().endswith('TS_'+room+'_Doors.TS_'+room+'_Doors'),room+' room-only passage skin')
 ck(len(runtime.get_editor_property('per_tile_data'))==257,room+' runtime palette offsets')
 for t in d['tiles']:
  g=runtime.get_editor_property('per_tile_data')[32+t['index']].get_editor_property('collision_data');ck(len(g.get_editor_property('shapes'))==len(t['collision_rects']),room+' runtime collision '+str(t['index']))
 ck(ts.get_editor_property('border_margin').left==2 and ts.get_editor_property('per_tile_spacing').x==4,room+' extruded atlas')
 closed=unreal.load_asset(root+'/FacilityRooms/'+room+'/TS_'+room+'_Closed')
 ck(isinstance(closed,unreal.PaperTileSet),room+' separate continuous wall palette')
 for t in d['closed_tiles']:
  g=closed.get_editor_property('per_tile_data')[t['index']].get_editor_property('collision_data')
  ck(len(g.get_editor_property('shapes'))==len(t['collision_rects']),room+' closed wall collision '+str(t['index']))
 ck(B.find_graph(host,'SetDoorEnabled') is not None,room+' full entrance patch override')
 layout=unreal.load_asset(root+'/Layouts/BP_Layout_'+room)
 placement=next(L.get_object_for_blueprint(L.get_data(h),layout) for h in S.k2_gather_subobject_data_for_blueprint(layout) if str(L.get_variable_name(L.get_data(h)))=='FacilityNPC')
 ck(str(placement.get_editor_property('PlacementId'))=='Facility_'+room,room+' stable placement ID')
 npc=unreal.load_asset(root+'/Facilities/BP_'+name+'RoomFacility');n=unreal.get_default_object(B.generated_class(npc));old=unreal.get_default_object(unreal.load_class(None,root+'/Facilities/BP_'+name+'Facility.BP_'+name+'Facility_C'))
 ck(npc.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE,room+' compiled facility')
 ck(B.find_graph(npc,'UpdateFacilityDepth') is not None,room+' facility depth function')
 pivot=next(L.get_object_for_blueprint(L.get_data(h),npc) for h in S.k2_gather_subobject_data_for_blueprint(npc) if str(L.get_variable_name(L.get_data(h)))=='FacilityDepthPivot')
 ck(abs(pivot.get_editor_property('relative_location').x-(240-d['depth_anchor_native_y'])*3.125)<.001,room+' physical front depth anchor')
 import struct
 for field,key in [('PropsBack','back'),('PropsFront','front')]:
  width,height=struct.unpack('>II',(R/d[key]).read_bytes()[16:24]);dim=n.get_editor_property(field).get_editor_property('source_dimension')
  ck(dim.x==width and dim.y==height,room+' '+field+' native dimensions')
 ck(placement.get_editor_property('ActorClass')==B.generated_class(npc),room+' NPC layout')
 for field in ['Idle','PromptFrames','PromptHeightPixels','ScreenClass']:
  ck(n.get_editor_property(field)==old.get_editor_property(field),room+' preserve '+field)
 for field in ['Services','Dialogue']:
  props=lambda o:{s.split('|')[0]:s.split('|',2)[2] for s in unreal.ARMapAuthoringLibrary.describe_properties(o) if not s.split('|')[0] in ['CreationMethod','UCSModifiedProperties']}
  current,previous=props(n.get_editor_property(field)),props(old.get_editor_property(field))
  ck(current==previous,room+' original '+field)
 boxes=list(set(L.get_object_for_blueprint(L.get_data(h),npc) for h in S.k2_gather_subobject_data_for_blueprint(npc) if str(L.get_variable_name(L.get_data(h))).startswith('FacilityFootprint_')))
 ck(len(boxes)==len(d['facility_collision_px']),room+' saved facility footprints')
 for box in boxes:
  ck(box.get_collision_object_type()==unreal.CollisionChannel.cast(0),room+' footprint WorldStatic')
  ck(box.get_collision_response_to_channel(unreal.CollisionChannel.cast(2))==unreal.CollisionResponseType.ECR_BLOCK,room+' footprint blocks Pawn')
(O/'saved_verify.json').write_text(json.dumps({'success':True,'checks':len(checks),'details':checks},ensure_ascii=False,indent=2),encoding='utf-8')
print('FACILITY_PANELS_SAVED_VERIFIED',len(checks))
