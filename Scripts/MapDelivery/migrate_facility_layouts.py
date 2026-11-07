"""Move the three facility placements out of the shared room template.

Existing NPC classes, service settings and native gameplay code are untouched.
Use -VerifyNpcLayouts to reload/check without saving any asset.
"""
from pathlib import Path
import json
import unreal

P=Path(unreal.Paths.project_dir()).resolve();O=P/'Saved/NpcRelic_20261104'
O.mkdir(parents=True,exist_ok=True)
B,G,E=unreal.BlueprintEditorLibrary,unreal.BlueprintGraphEditor,unreal.EditorAssetLibrary
A=unreal.ARMapAuthoringLibrary
VERIFY='-VerifyNpcLayouts' in unreal.SystemLibrary.get_command_line()
RESUME='-ResumeNpcLayouts' in unreal.SystemLibrary.get_command_line()
ROOT='/Game/Game/Maps'
ENTRIES=[('Shop','Fox'),('Evolution','Lake'),('Shrine','Stag')]

def properties(obj):
    return {v.split('|',2)[0]:v.split('|',2)[2] for v in A.describe_properties(obj)}

def graph_snapshot(bp):
    return {g.get_name():sorted((n.get_name(),str(n.get_node_title())) for n in G.get_graph_editor(g).list_all_nodes()) for g in B.list_graphs(bp)}

def component(bp,name):
    sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
    matches=[lib.get_object(lib.get_data(h)) for h in sub.k2_gather_subobject_data_for_blueprint(bp) if str(lib.get_variable_name(lib.get_data(h)))==name]
    assert len(matches)==1,(bp.get_path_name(),name,len(matches))
    return matches[0]

def save(asset):
    assert asset.get_path_name().startswith(ROOT+'/')
    assert E.save_loaded_asset(asset,False),asset.get_path_name()

report={'success':False,'verify_only':VERIFY,'placements':[]}
host=unreal.load_asset(ROOT+'/Rooms/BP_RoomBase_XY');assert host
graph=B.find_graph(host,'GenerateRoomTiles');editor=G.get_graph_editor(graph)
calls=[n for n in editor.list_all_nodes() if 'AttachPresentation' in str(n.get_node_title()).replace(' ','')]
if VERIFY:
    assert not calls,'Legacy auto-placement remains'
else:
    assert len(calls)==1,'Expected exactly one legacy facility attachment call'
    assert (O/'before.json').is_file(),'Run the protected-file backup first'
    common=unreal.load_asset(ROOT+'/Layouts/BP_Layout_Common');parent=B.generated_class(common)
    for room,kind in ENTRIES:
        path=ROOT+'/Layouts/BP_Layout_'+room
        if E.does_asset_exist(path):
            assert RESUME,'Refuse to overwrite an existing layout'
            bp=unreal.load_asset(path);placement=component(bp,'FacilityNPC')
            assert str(placement.get_editor_property('PlacementId'))=='Facility_'+room
            assert placement.get_editor_property('ActorClass')==unreal.load_class(None,ROOT+'/Facilities/BP_'+kind+'Facility.BP_'+kind+'Facility_C')
        else:
            factory=unreal.BlueprintFactory();factory.set_editor_property('parent_class',parent)
            bp=unreal.AssetToolsHelpers.get_asset_tools().create_asset(path.rsplit('/',1)[1],path.rsplit('/',1)[0],unreal.Blueprint,factory)
            assert bp,path
            placement=A.ensure_map_component(bp,unreal.ARMapPlacementComponent,'FacilityNPC')
            assert placement,path
            placement.set_editor_property('PlacementId','Facility_'+room)
            placement.set_editor_property('ActorClass',unreal.load_class(None,ROOT+'/Facilities/BP_'+kind+'Facility.BP_'+kind+'Facility_C'))
            placement.set_editor_property('Role',unreal.ARMapActorRole.NPC)
            placement.set_editor_property('bPersistentState',True)
            placement.set_editor_property('relative_location',unreal.Vector(0,0,0))
            assert A.attach_layout_markers_to_origin(bp)
            assert B.compile_blueprint(bp) and bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE
            save(bp)
        da=unreal.load_asset(ROOT+'/Data/Rooms/DA_Room_'+room+'_01');before=properties(da)
        assert da.get_editor_property('LayoutClass')==parent or (RESUME and da.get_editor_property('LayoutClass')==B.generated_class(bp))
        da.set_editor_property('LayoutClass',B.generated_class(bp));after=properties(da)
        assert {k:v for k,v in before.items() if k!='LayoutClass'}=={k:v for k,v in after.items() if k!='LayoutClass'}
        save(da)
    before=graph_snapshot(host);removed=calls[0].get_name()
    execute=next(p for p in calls[0].list_all_pins() if str(p.get_pin_name())=='execute')
    then=next(p for p in calls[0].list_all_pins() if str(p.get_pin_name())=='then')
    incoming=list(execute.list_connected_pins());outgoing=list(then.list_connected_pins())
    assert len(incoming)==1 and len(outgoing)<=1,'Unexpected execution flow'
    execute.break_pin_links();then.break_pin_links()
    for source in incoming:
        for target in outgoing:assert source.try_create_connection(target)
    editor.remove_nodes(calls)
    assert B.compile_blueprint(host) and host.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE
    expected={k:[v for v in ns if k!='GenerateRoomTiles' or v[0]!=removed] for k,ns in before.items()}
    assert graph_snapshot(host)==expected,'Other room graph nodes changed'
    save(host)
    (O/'npc_graph_change.json').write_text(json.dumps({'removed_node':removed,'before':before,'after':graph_snapshot(host)},ensure_ascii=False,indent=2),encoding='utf-8')

for room,kind in ENTRIES:
    da=unreal.load_asset(ROOT+'/Data/Rooms/DA_Room_'+room+'_01')
    bp=unreal.load_asset(ROOT+'/Layouts/BP_Layout_'+room);assert bp
    assert da.get_editor_property('LayoutClass')==B.generated_class(bp)
    p=component(bp,'FacilityNPC')
    assert str(p.get_editor_property('PlacementId'))=='Facility_'+room
    assert p.get_editor_property('Role')==unreal.ARMapActorRole.NPC and p.get_editor_property('bPersistentState')
    assert p.get_editor_property('ActorClass')==unreal.load_class(None,ROOT+'/Facilities/BP_'+kind+'Facility.BP_'+kind+'Facility_C')
    location=p.get_editor_property('relative_location');assert location.is_nearly_zero()
    report['placements'].append({'room':da.get_path_name(),'layout':bp.get_path_name(),'placement_id':str(p.get_editor_property('PlacementId')),'npc':str(p.get_editor_property('ActorClass'))})
report['success']=True
(O/('npc_reload.json' if VERIFY else 'npc_apply.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('FACILITY_LAYOUTS_OK',len(report['placements']),'verify_only',VERIFY)
