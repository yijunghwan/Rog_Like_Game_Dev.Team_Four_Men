"""Apply approved six-group layouts and native32px/m art; default is reload verification."""
from pathlib import Path
import json,sys
import unreal as u

P=Path(u.Paths.project_dir()).resolve()
O=P/'Saved/SpikePlacement_20261114'
ROOT='/Game/Game/Maps/Variants'
ART=ROOT+'/Art/Spikes3x3'
SOURCE=P/'ArtSource/Production/20261114/SpikeHoles_Raised_v4/Assemblies/Holes_Spikes_Strip_128x64.png'
B,E=u.BlueprintEditorLibrary,u.EditorAssetLibrary
SUB=u.get_engine_subsystem(u.SubobjectDataSubsystem)
L=u.SubobjectDataBlueprintFunctionLibrary
sys.path.insert(0,str(Path(__file__).parent))
from room_variant_layouts import layouts,world_point,spike_visual_height
from room_variant_layouts import SPIKE_CYCLE_SECONDS, SPIKE_FPS, SPIKE_FRAME_RUNS
APPLY='-ApplySpikePlacement' in u.SystemLibrary.get_command_line()
checks=[]

def ck(value,label):
    assert value,label
    checks.append(label)

def components(bp):
    return {str(L.get_variable_name(L.get_data(h))):(h,L.get_object_for_blueprint(L.get_data(h),bp))
            for h in SUB.k2_gather_subobject_data_for_blueprint(bp)}

def graph_state(bp):
    result={}
    for graph in B.list_graphs(bp):
        ed=u.BlueprintGraphEditor.get_graph_editor(graph)
        ck(not ed.list_nodes_with_errors(),'Graph errors: '+graph.get_path_name())
        result[graph.get_name()]={n.get_name():dict(type=n.get_class().get_name(),
            position=[n.get_node_pos().x,n.get_node_pos().y],
            pins=[dict(name=str(p.get_pin_name()),direction=str(p.get_pin_direction()),
                value=str(p.get_pin_value()),links=sorted((q.get_owning_node().get_name(),str(q.get_pin_name())) for q in p.list_connected_pins()))
                for p in n.list_all_pins()]) for n in ed.list_all_nodes()}
    return result

def save(asset):
    ck(E.save_loaded_asset(asset,False),'Saved '+asset.get_name())

def make(name,cls,factory):
    asset=u.load_asset(ART+'/'+name) if E.does_asset_exist(ART+'/'+name) else u.AssetToolsHelpers.get_asset_tools().create_asset(name,ART,cls,factory)
    ck(isinstance(asset,cls),'Class '+name)
    return asset

def import_art():
    task=u.AssetImportTask()
    for k,v in [('filename',SOURCE.as_posix()),('destination_path',ART),('destination_name','T_FloorSpikes32'),('automated',True),('replace_existing',True),('save',False)]:
        task.set_editor_property(k,v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture=u.load_asset(ART+'/T_FloorSpikes32')
    for k,v in [('filter',u.TextureFilter.TF_NEAREST),('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',u.TextureGroup.TEXTUREGROUP_PIXELS2D),('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:
        texture.set_editor_property(k,v)
    save(texture)
    frames=[]
    for i in range(4):
        sprite=make(f'SPR_FloorSpikes_{i:02}',u.PaperSprite,u.PaperSpriteFactory())
        # Custom Paper2D pivots use atlas coordinates; bottom32px is the floor.
        for k,v in [('source_texture',texture),('source_uv',u.Vector2D(i*32,0)),('source_dimension',u.Vector2D(32,64)),('pixels_per_unreal_unit',.32),('sprite_collision_domain',u.SpriteCollisionMode.NONE),('default_material',u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial')),('pivot_mode',u.SpritePivotMode.CUSTOM),('custom_pivot_point',u.Vector2D(i*32+16,48))]:
            sprite.set_editor_property(k,v)
        save(sprite);frames.append(sprite)
    flipbook=make('FB_FloorSpikes_Cycle',u.PaperFlipbook,u.PaperFlipbookFactory())
    keys=[]
    for index,run in zip((0,1,2,3,2,1,0), SPIKE_FRAME_RUNS):
        key=u.PaperFlipbookKeyFrame();key.set_editor_property('sprite',frames[index]);key.set_editor_property('frame_run',run);keys.append(key)
    flipbook.set_editor_property('key_frames',keys)
    flipbook.set_editor_property('frames_per_second',float(SPIKE_FPS))
    flipbook.set_editor_property('default_material',u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial'))
    save(flipbook)

def main():
    O.mkdir(exist_ok=True)
    paths=[ROOT+'/BP_FloorSpikes']+[ROOT+'/BP_Layout_Spikes_'+str(i) for i in range(2)]
    bps=[u.load_asset(p) for p in paths]
    if APPLY:
        baseline={bp.get_name():graph_state(bp) for bp in bps}
        (O/'graphs-before.json').write_text(json.dumps(baseline,indent=2),encoding='utf-8')
        if not E.does_asset_exist(ART+'/FB_FloorSpikes_Cycle'):
            import_art()
        for i in range(11):
            visual = components(bps[0])['SpikeVisual'+str(i)][1]
            visual.set_flipbook(u.load_asset(ART+'/FB_FloorSpikes_Cycle'))
            visual.set_editor_property('relative_location',u.Vector(i*100-500,0,spike_visual_height(i)))
        for bp in bps[1:]:
            room=layouts()[bp.get_name().removeprefix('BP_Layout_')]
            for i,point in enumerate(room['hazards']):
                entries=components(bp);name='FloorSpikes'+str(i)
                if name not in entries:
                    root=next(h for h,_ in entries.values() if L.is_root_component(L.get_data(h)))
                    handle,reason=SUB.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root,new_class=u.ARMapPlacementComponent,blueprint_context=bp))
                    ck(bool(handle),str(reason));ck(SUB.rename_subobject(handle,u.Text(name)),'Rename '+name)
                placement=components(bp)[name][1]
                for k,v in [('placement_id','FloorSpikes_'+str(i)),('actor_class',B.generated_class(bps[0])),('role',u.ARMapActorRole.ENVIRONMENT),('relative_location',u.Vector(*world_point(room,point,0))),('relative_rotation',u.Rotator(pitch=0,yaw=90*room['hazard_axis'],roll=0))]:
                    placement.set_editor_property(k,v)
        for bp in bps:
            ck(B.compile_blueprint(bp),'Compile '+bp.get_name());save(bp)
    baseline=json.loads((O/'graphs-before.json').read_text(encoding='utf-8'))
    for bp in bps:
        ck(B.compile_blueprint(bp),'Reload compile '+bp.get_name())
        state=json.loads(json.dumps(graph_state(bp)))
        ck(state==baseline[bp.get_name()],'Preserve all graph nodes, positions, pins '+bp.get_name())
    flipbook=u.load_asset(ART+'/FB_FloorSpikes_Cycle')
    ck(abs(flipbook.get_total_duration()-SPIKE_CYCLE_SECONDS)<1e-5,'Spike cycle duration')
    ck(tuple(key.get_editor_property('frame_run') for key in flipbook.get_editor_property('key_frames'))
       == SPIKE_FRAME_RUNS,'Spike frame durations')
    ck(len(E.list_assets(ART,True,False))==6,'Exactly6 new art assets')
    texture=u.load_asset(ART+'/T_FloorSpikes32')
    ck(texture.get_editor_property('filter')==u.TextureFilter.TF_NEAREST,'Nearest texture')
    ck(texture.get_editor_property('mip_gen_settings')==u.TextureMipGenSettings.TMGS_NO_MIPMAPS,'No mipmaps')
    for i in range(4):
        sprite=u.load_asset(ART+f'/SPR_FloorSpikes_{i:02}')
        ck(sprite.get_editor_property('source_dimension')==u.Vector2D(32,64),'Sprite32x64 '+str(i))
        ck(sprite.get_editor_property('custom_pivot_point')==u.Vector2D(i*32+16,48),'Floor center pivot '+str(i))
        ck(abs(sprite.get_editor_property('pixels_per_unreal_unit')-.32)<1e-6,'32px/m '+str(i))
    for i in range(11):
        c=components(bps[0])['SpikeVisual'+str(i)][1]
        ck(c.get_flipbook()==flipbook,'Newest art visual '+str(i))
        ck(c.get_editor_property('relative_location')==u.Vector(i*100-500,0,spike_visual_height(i)),
           'Tile center and ordered visual depth '+str(i))
    ck(components(bps[0])['DamageArea'][1].get_editor_property('box_extent')==u.Vector(550,50,180),'Original11x1m damage area')
    placements={}
    for bp in bps[1:]:
        room=layouts()[bp.get_name().removeprefix('BP_Layout_')]
        entries=[c for _,c in components(bp).values() if isinstance(c,u.ARMapPlacementComponent) and c.get_editor_property('actor_class')==B.generated_class(bps[0])]
        ck(len(entries)==6,'Six groups '+bp.get_name())
        positions=[]
        for i,point in enumerate(room['hazards']):
            c=next(c for c in entries if str(c.get_editor_property('placement_id'))=='FloorSpikes_'+str(i))
            ck(c.get_editor_property('relative_location')==u.Vector(*world_point(room,point,0)),'Saved group position '+str(i))
            ck(c.get_editor_property('relative_rotation')==u.Rotator(pitch=0,yaw=90*room['hazard_axis'],roll=0),'Saved group rotation '+str(i))
            positions.append(str(c.get_editor_property('relative_location')))
        placements[bp.get_name()]=positions
    report=dict(success=True,mode='apply' if APPLY else 'reload',checks=checks,placements=placements)
    (O/('apply.json' if APPLY else 'reload.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('SPIKE_PLACEMENT_OK',len(checks))

main()
