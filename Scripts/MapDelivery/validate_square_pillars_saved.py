"""Fresh-process inspection of saved pillar art, layout and graph spacing. No saves."""
from pathlib import Path
import sys,json,os
import unreal as u
P=Path(u.Paths.project_dir());O=P/os.environ.get('AR_PILLAR_VALIDATION_OUT','Saved/PillarPlacement_20261113');O.mkdir(parents=True,exist_ok=True)
sys.path[:0]=[str(P/'Scripts/MapDelivery')]
from room_variant_layouts import layouts,tiles,world_point
from layout_map_blueprints import size
ROOT='/Game/Game/Maps/Variants';ART=ROOT+'/Art/Pillars';checks=[];graphs=[]
def ck(ok,label):assert ok,label;checks.append(label)
B=u.BlueprintEditorLibrary;S=u.get_engine_subsystem(u.SubobjectDataSubsystem);L=u.SubobjectDataBlueprintFunctionLibrary
def comps(bp):
    return {str(L.get_variable_name(L.get_data(h))):L.get_object_for_blueprint(L.get_data(h),bp) for h in S.k2_gather_subobject_data_for_blueprint(bp)}
# 2026-11-26: sizes come from the runtime layout (same folder as apply_square_pillars.py) and room_variant_layouts.
spec=json.loads((P/'ArtSource/Production/20261113/SquarePillar_Runtime_v3/layout.json').read_text())
fw,fd=spec.get('footprint',[3,3])
tm=u.load_asset(ART+'/TM_SquarePillar_%dx%d'%(fw,fd));ts=u.load_asset(ART+'/TS_SquarePillar32')
ck((tm.map_width,tm.map_height)==(len(spec['grid'][0]),len(spec['grid'])),'Saved pillar tile grid%d×%d'%(len(spec['grid'][0]),len(spec['grid'])))
visual=comps(u.load_asset(ART+'/BP_SquarePillar'))['PillarTiles']
ck(visual.get_editor_property('tile_map')==tm,'Pillar BP uses the %d×%d template'%(fw,fd))
local=visual.get_editor_property('relative_location')
ck(abs(local.x+(1+fd)/2*100)<.01 and abs(local.y+(1+fw)/2*100)<.01 and abs(local.z-200)<.01,'Pillar art offset centres the footprint')
ck(abs(tm.get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'Saved32px/m')
for y,row in enumerate(spec['grid']):
    for x,index in enumerate(row):
        info=u.ARMapRuntimeTestLibrary.read_template_tile(tm,x,y,0)
        ck(info.get_editor_property('tile_set')==ts and info.get_editor_property('packed_tile_index')==index,'Saved pillar tile '+str((x,y)))
texture=ts.get_editor_property('tile_sheet');ck(texture.get_editor_property('filter')==u.TextureFilter.TF_NEAREST,'Nearest filtering')
ck(texture.get_editor_property('mip_gen_settings')==u.TextureMipGenSettings.TMGS_NO_MIPMAPS,'No mipmaps')
room=layouts()['Cliff_0']
bp=u.load_asset(ROOT+'/BP_Room_Cliff_0');cdo=u.get_default_object(B.generated_class(bp))
ck(list(cdo.get_editor_property('VariantCells'))==tiles(room),'Stored room floor matches generator')
template=u.load_asset('/Game/Game/Maps/Authoring/Tilemaps/TM_Variant_Cliff_0')
for y in range(33):
    for x in range(19):
        if (x,y) in room['doors'].values():continue
        ck(u.ARMapRuntimeTestLibrary.read_template_tile(template,x,y,0).get_editor_property('packed_tile_index')==tiles(room)[y*19+x],'Authoring terrain '+str((x,y)))
layout=u.load_asset(ROOT+'/BP_Layout_Cliff_0');cs=comps(layout)
placements=[o for n,o in cs.items() if n.startswith('SquarePillar')]
ck(len(placements)==8,'Saved eight placements')
boxes=[o for n,o in cs.items() if isinstance(o,u.BoxComponent) and o.get_collision_enabled()!=u.CollisionEnabled.NO_COLLISION]
ck(all((w,h)==(fd,fw) for x,y,w,h in room['pillars']),'Room footprints match the pillar art')
pillars=[o for o in boxes if abs(o.get_editor_property('box_extent').x-fd*50)<.01 and abs(o.get_editor_property('box_extent').y-fw*50)<.01]
ck(len(pillars)==8,'Saved eight %d×%dm navigation blockers'%(fd,fw))
for b in pillars:
    ck(b.get_collision_object_type()==u.CollisionChannel.cast(20),'Pillar blocker is ARWorldObstacle (projectiles)')
    ck(b.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN)==u.CollisionResponseType.ECR_BLOCK and b.get_collision_response_to_channel(u.CollisionChannel.ECC_WORLD_DYNAMIC)==u.CollisionResponseType.ECR_BLOCK,'Pillar blocker blocks Pawn and WorldDynamic projectiles')
    ck(b.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY)==u.CollisionResponseType.ECR_IGNORE,'Pillar blocker ignores cursor Visibility')
for i,(x,y,w,h) in enumerate(room['pillars']):
    at=u.Vector(*world_point(room,(x+(w-1)/2,y+(h-1)/2),0));placement=cs['SquarePillar'+str(i).zfill(2)]
    ck((placement.get_editor_property('relative_location')-at).length()<.01,'Saved pillar location '+str(i))
    ck(any(abs(b.get_editor_property('relative_location').x-at.x)<.01 and abs(b.get_editor_property('relative_location').y-at.y)<.01 for b in pillars),'Saved blocker centered without foot correction '+str(i))
ck('PillarDepth' not in cs,'No room-local character depth controller placement')
ck(not u.EditorAssetLibrary.does_asset_exist(ART+'/BP_PillarDepthManager'),'Retired character depth controller removed')
for path in [ROOT+'/BP_Room_Cliff_0',ROOT+'/BP_Layout_Cliff_0',ART+'/BP_SquarePillar']:
    bp=u.load_asset(path);ck(bp.get_editor_property('status')==u.BlueprintStatus.BS_UP_TO_DATE,'Compiled '+path)
    for graph in B.list_graphs(bp):
        ed=u.BlueprintGraphEditor.get_graph_editor(graph);ck(not ed.list_nodes_with_errors(),'No graph errors '+graph.get_name())
        nodes=[n for n in ed.list_all_nodes() if n.get_class().get_name()!='EdGraphNode_Comment'];rects=[]
        for n in nodes:
            fields=dict(type=n.get_class().get_name(),title=str(n.get_node_title()),pins=[dict(name=str(p.get_pin_name()),direction=str(p.get_pin_direction()),type=p.get_pin_type().export_text(),value=str(p.get_pin_value()),links=[str(q.get_pin_name()) for q in p.list_connected_pins()]) for p in n.list_all_pins()])
            width,height=size(fields);at=n.get_node_pos();rects.append((n.get_name(),at.x,at.y,at.x+width,at.y+height))
        overlaps=[(a[0],b[0]) for i,a in enumerate(rects) for b in rects[i+1:] if a[1]<b[3] and b[1]<a[3] and a[2]<b[4] and b[2]<a[4]]
        ck(not overlaps,'No node overlap '+path+':'+graph.get_name())
        graphs.append(dict(asset=path,graph=graph.get_name(),nodes=len(nodes),comments=len(ed.list_comment_nodes())))
(O/'saved-validation.json').write_text(json.dumps(dict(success=True,checks=len(checks),graphs=graphs),ensure_ascii=False,indent=2),encoding='utf-8')
print('PILLAR_SAVED_VALIDATION_OK',len(checks))
