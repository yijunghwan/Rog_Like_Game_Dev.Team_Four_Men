"""Fresh-editor saved shop checks. No mutations or saves."""
from pathlib import Path
import json,os,re,traceback,unreal as u
P=Path(u.Paths.project_dir());spec=Path(os.environ.get('AR_FACILITY_SPEC',str(P/'ArtSource/Production/20261115/Shop_CenteredGroup_v12/Engine/integration.json')));data=json.loads(spec.read_text(encoding='utf-8'));facility=data.get('facility','Shop');npc_kind=data.get('npc_kind','Fox');O=P/('Saved/'+data.get('run_name',facility+'Integration_20261115'));paint='Paint'+facility+'Terrain'
B=u.BlueprintEditorLibrary;S=u.get_engine_subsystem(u.SubobjectDataSubsystem);L=u.SubobjectDataBlueprintFunctionLibrary;G=u.BlueprintGraphEditor;ROOT='/Game/Game/Maps';DEST=ROOT+'/FacilityRooms/'+facility+'/Modular';checks=[]
def ck(v,label):assert v,label;checks.append(label)
def props(o):return {s.split('|',2)[0]:s.split('|',2)[1:] for s in u.ARMapAuthoringLibrary.describe_properties(o) if s.split('|',2)[0] not in ['CreationMethod','UCSModifiedProperties']}
def cs(bp):return {str(L.get_variable_name(L.get_data(h))):L.get_object_for_blueprint(L.get_data(h),bp) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
try:
    host=u.load_asset(ROOT+'/Rooms/BP_Room_'+facility);npc=u.load_asset(ROOT+'/Facilities/BP_'+npc_kind+'RoomFacility');layout=u.load_asset(ROOT+'/Layouts/BP_Layout_'+facility);occ=u.load_asset(DEST+'/BP_'+facility+'VisualOcclusion')
    for bp in [host,npc,layout,occ]:
        ck(bp.get_editor_property('status')==u.BlueprintStatus.BS_UP_TO_DATE,'compiled '+bp.get_name())
        for g in B.list_graphs(bp):ck(not G.get_graph_editor(g).list_nodes_with_errors(),'no errors '+bp.get_name()+'.'+g.get_name())
    for bp,names in [(host,['ConfigureRoomSize','GetTileIndexByPosition','GenerateRoomTiles','SetDoorEnabled',paint]),(npc,['ApplyPropDepth','UpdateFacilityDepth']),(occ,['RemapTile'])]:
        for name in names:
            ed=G.get_graph_editor(B.find_graph(bp,name));nodes=[n for n in ed.list_all_nodes() if n.get_class().get_name()!='EdGraphNode_Comment'];xy=[(n.get_node_pos().x,n.get_node_pos().y) for n in nodes]
            ck(len(xy)==len(set(xy)),'distinct node positions '+name);ck(bool(ed.list_comment_nodes()),'flow comments '+name)
    main=u.load_asset(DEST+'/TS_Main');meta=main.get_editor_property('per_tile_data')
    for n,i in data['tile_indices'].items():ck(bool(meta[i].get_editor_property('collision_data').get_editor_property('shapes'))==(not n.startswith(('Floor','Ivy'))),'tile collision '+n)
    tm=u.load_asset(ROOT+'/Authoring/Tilemaps/TM_Facility'+facility);ck((tm.map_width,tm.map_height)==(13,23),'saved template13x23')
    ck(abs(tm.get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'saved32px/m');ck(len(tm.get_editor_property('tile_layers'))==2,'two layers')
    cells=data['cells_closed'][:]
    for p in data['door_patches']:cells[p['cell']]=p['open']
    for i,want in enumerate(cells):
        c=u.ARMapRuntimeTestLibrary.read_template_tile(tm,i%13,i//13,0);ck(c.get_editor_property('tile_set')==main and c.get_editor_property('packed_tile_index')==want,'saved tile '+str(i))
    n=u.get_default_object(B.generated_class(npc));before=json.loads((O/'npc_before.json').read_text(encoding='utf-8'))
    ck(props(n.get_editor_property('Services'))==before['services'],'services preserved');ck(props(n.get_editor_property('Dialogue'))==before['dialogue'],'dialogue preserved')
    stable=lambda v:re.sub(r'\(0x[0-9a-fA-F]+\)','(address omitted)',str(v))
    ck({k:stable(n.get_editor_property(k)) for k in before['preserved']}=={k:stable(v) for k,v in before['preserved'].items()},'idle/prompt/screen/UI fields preserved')
    parts=cs(npc)
    for part in data['parts']:
        c=parts[part['component']];sp=c.get_editor_property('source_sprite');ck(sp.get_path_name().startswith(DEST+'/SPR_'+part['name']),'sprite '+part['name']);ck(abs(sp.get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'sprite density '+part['name'])
        if data.get('render_full_source'):
            size=sp.get_editor_property('source_dimension');baked=props(sp)['BakedRenderData'][1]
            verts=[tuple(map(float,v)) for v in re.findall(r'\(X=([^,()]+),Y=([^,()]+),Z=([^,()]+),W=([^,()]+)\)',baked)];ck(bool(verts),'saved render vertices '+part['name'])
            ck(abs(max(v[0] for v in verts)-min(v[0] for v in verts)-size.x/.32)<.01,'full native width '+part['name'])
            ck(abs(max(v[1] for v in verts)-min(v[1] for v in verts)-size.y/.32)<.01,'full native height '+part['name'])
            ck(abs(max(v[2] for v in verts)-1)<.001 and abs(max(v[3] for v in verts)-1)<.001,'full texture UV '+part['name'])
    for i in range(len(data['footprints'])):ck(parts['FacilityFootprint_'+str(i)].get_collision_response_to_channel(u.CollisionChannel.cast(2))==u.CollisionResponseType.ECR_BLOCK,'pawn footprint '+str(i))
    for name in data.get('removed_wall_props',[]):
        ck(parts[name].get_editor_property('source_sprite') is None and not parts[name].is_visible(),'wall decoration removed '+name)
    for name in data.get('removed_footprints',[]):ck(parts[name].get_collision_enabled()==u.CollisionEnabled.NO_COLLISION,'removed decoration collision disabled '+name)
    p=cs(layout)['FacilityNPC'];ck(str(p.get_editor_property('PlacementId'))=='Facility_'+facility,'stable NPC placement ID');ck(p.get_editor_property('relative_location')==u.Vector(*data['npc_world_offset_cm']),'NPC anchor saved')
    report={'success':True,'checks':checks,'unreal_assets_fresh_loaded':True}
except Exception:report={'success':False,'checks':checks,'error':traceback.format_exc()}
(O/'saved_verify.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print('SAVED_SHOP_VERIFY',report['success'],report.get('error',''))
u.SystemLibrary.quit_editor()
