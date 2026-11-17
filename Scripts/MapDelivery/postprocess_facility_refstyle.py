"""Approved Shop/Evolution overlay order and effect lifecycle; child BPs only."""
from pathlib import Path
import json,os,sys,traceback,gc,unreal as u
P=Path(u.Paths.project_dir());data=json.loads(Path(os.environ['AR_FACILITY_SPEC']).read_text(encoding='utf-8'))
assert data['facility'] in ['Shop','Evolution']
O=P/'Saved'/data['run_name'];ROOT='/Game/Game/Maps'
sys.path[:0]=[str(P/'Scripts/Player'),str(P/'Scripts/MapDelivery')]
from blueprint_tools import Graph,V
from layout_map_blueprints import plan_graph,TITLES
B=u.BlueprintEditorLibrary;G=u.BlueprintGraphEditor;S=u.get_engine_subsystem(u.SubobjectDataSubsystem);L=u.SubobjectDataBlueprintFunctionLibrary
def components(bp):return {str(L.get_variable_name(L.get_data(h))):L.get_object_for_blueprint(L.get_data(h),bp) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
def tidy(bp,name):
    ed=G.get_graph_editor(B.find_graph(bp,name));rows=[]
    for n in ed.list_all_nodes():
        if n.get_class().get_name()=='EdGraphNode_Comment':continue
        rows.append({'id':n.get_name(),'type':n.get_class().get_name(),'title':str(n.get_node_title()),'x':0,'y':0,'pins':[{'name':str(p.get_pin_name()),'direction':str(p.get_pin_direction()),'type':p.get_pin_type().export_text(),'value':str(p.get_pin_value()),'links':[q.get_owning_node().get_name()+'.'+str(q.get_pin_name()) for q in p.list_connected_pins()]} for p in n.list_all_pins()]})
    plan=plan_graph({'name':name,'nodes':rows})
    for c in list(ed.list_comment_nodes()):ed.remove_comment_node(c)
    for n in ed.list_all_nodes():
        if n.get_name() in plan['positions']:n.set_node_pos(u.IntPoint(*plan['positions'][n.get_name()]))
    for c in plan['comments']:ed.add_comment_node(c['text'],u.Vector2D(c['x'],c['y']),u.Vector2D(c['width'],c['height']))
try:
    bp=u.load_asset(ROOT+'/Facilities/BP_'+data['npc_kind']+'RoomFacility');cs=components(bp)
    overlay=u.load_asset(ROOT+'/FacilityRooms/M_FacilityOccluder')
    for part in data['parts']:
        if part['order']<0:
            c=cs[part['component']];c.set_translucent_sort_priority(part['order'])
            if part['name'].startswith('Lanterns'):c.set_material(0,overlay)
    effect_names=['Effect_'+name+'_'+str(i) for name,effect in data.get('effects',{}).items() for i in range(len(effect['px']))]
    g=Graph(bp,'UpdateFacilityDepth');g.own('ApplyPropDepth',Target=g.get('NPCSprite'),GroundY=data['npc_pixel'][1],Order=940,TerrainOverlay=False)
    for part in sorted(data['parts'],key=lambda p:p['order']):
        if part['order']>=0:g.own('ApplyPropDepth',Target=g.get(part['component']),GroundY=part['ground_y'],Order=part['order'],TerrainOverlay=False)
    if data['facility']=='Shop':
        camp=next(p for p in data['parts'] if p['name']=='Campfire')
        g.own('ApplyPropDepth',Target=g.get('Effect_CampfireFlame_0'),GroundY=camp['ground_y'],Order=camp['order']+1,TerrainOverlay=False)
    # Native facility deactivation hides the actor. Its existing tick keeps this in sync.
    active=g.branch(g.get('bHidden'));inactive=g.cursor
    for cursor,method,enabled in [(active,'Play',True),(inactive,'Stop',False)]:
        g.at(cursor)
        for name in effect_names:
            g.engine('ActorComponent.SetComponentTickEnabled',self=g.get(name),bEnabled=enabled)
            g.engine('PaperFlipbookComponent.'+method,self=g.get(name))
        g.result()
    TITLES.update(UpdateFacilityDepth='시설 소품·불꽃 앞뒤 정렬 · 비활성 효과 정지')
    assert B.compile_blueprint(bp)
    tidy(bp,'UpdateFacilityDepth')
    assert B.compile_blueprint(bp)
    assert u.EditorAssetLibrary.save_loaded_asset(bp,False)
    report={'success':True,'saved':[bp.get_path_name()],'effects':effect_names,'negative_orders_preserved':True,'wall_lanterns_depth_overlay':data['facility']=='Shop'}
except Exception:report={'success':False,'error':traceback.format_exc()}
(O/'apply_postprocess.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('FACILITY_POSTPROCESS',report)
for key in ['g','cs']:globals().pop(key,None)
gc.collect();u.SystemLibrary.quit_editor()
