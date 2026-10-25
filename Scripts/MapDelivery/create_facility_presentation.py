"""Import approved final art and attach the presentation NPCs to generated rooms."""
import hashlib
import json
from pathlib import Path
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve()
OUT=ROOT/'Saved/FacilityPresentation_20261024'
UI=ROOT/'ArtSource/UI/Production/20261024/shop-evolution-split-v1'
NPC=ROOT/'ArtSource/Production/20261024/npc-idle-interaction-v1'
DEST='/Game/Map/Facilities'
E=unreal.EditorAssetLibrary
B=unreal.BlueprintEditorLibrary
G=unreal.BlueprintGraphEditor
TOOLS=unreal.AssetToolsHelpers.get_asset_tools()
layout=json.loads((UI/'Specs/layout.json').read_text(encoding='utf-8'))
manifest=json.loads((NPC/'Specs/animation_manifest.json').read_text(encoding='utf-8'))
report={'saved':[],'sources':{},'created':[]}

def save(asset):
    assert asset.get_path_name().startswith(DEST) or asset.get_path_name().startswith('/Game/Map/BP_RoomBase_XY.')
    assert E.save_loaded_asset(asset,False),asset.get_path_name()
    report['saved'].append(asset.get_path_name())

def create(path,cls,factory):
    if E.does_asset_exist(path):
        asset=unreal.load_asset(path)
        assert isinstance(asset,cls),path
        return asset
    parent,name=path.rsplit('/',1)
    asset=TOOLS.create_asset(name,parent,cls,factory)
    assert asset is not None,path
    report['created'].append(path)
    return asset

def texture(path,source,ui=False):
    report['sources'][str(source.relative_to(ROOT))]=hashlib.sha256(source.read_bytes()).hexdigest()
    if not E.does_asset_exist(path):
        task=unreal.AssetImportTask()
        task.filename=str(source);task.destination_path=path.rsplit('/',1)[0];task.destination_name=path.rsplit('/',1)[1]
        task.automated=True;task.save=False;task.replace_existing=False
        TOOLS.import_asset_tasks([task])
        report['created'].append(path)
    asset=unreal.load_asset(path)
    assert isinstance(asset,unreal.Texture2D),path
    for key,value in [('filter',unreal.TextureFilter.TF_NEAREST),('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),('lod_group',unreal.TextureGroup.TEXTUREGROUP_UI if ui else unreal.TextureGroup.TEXTUREGROUP_PIXELS2D),('compression_settings',unreal.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:asset.set_editor_property(key,value)
    save(asset)
    return asset

def sprite(path,t,uv,size,pivot):
    asset=create(path,unreal.PaperSprite,unreal.PaperSpriteFactory())
    for key,value in [('source_texture',t),('source_uv',unreal.Vector2D(*uv)),('source_dimension',unreal.Vector2D(*size)),('pixels_per_unreal_unit',.32),('sprite_collision_domain',unreal.SpriteCollisionMode.NONE),('default_material',unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')),('pivot_mode',unreal.SpritePivotMode.CUSTOM),('custom_pivot_point',unreal.Vector2D(*pivot))]:asset.set_editor_property(key,value)
    save(asset)
    return asset

images={}
for name,data in layout['assets'].items():
    source=UI/data['file']
    assert hashlib.sha256(source.read_bytes()).hexdigest()==data['sha256'],name
    images[name]=texture(DEST+'/UI/T_'+name,source,True)

prompt=[]
for i,frame in enumerate(manifest['animations']['F_Key']['frames']):
    source=NPC/frame['file']
    assert hashlib.sha256(source.read_bytes()).hexdigest()==frame['sha256']
    prompt.append(texture(DEST+'/UI/T_F_Key_'+str(i).zfill(2),source,True))

screens={}
for name in ('Shop','Evolution'):
    factory=unreal.WidgetBlueprintFactory();factory.set_editor_property('parent_class',unreal.MapFacilityWidget)
    bp=create(DEST+'/UI/WBP_Map'+name,unreal.WidgetBlueprint,factory)
    assert B.compile_blueprint(bp)
    save(bp)
    screens[name]=B.generated_class(bp)

classes={}
for name,kind,screen in [('Fox',unreal.MapFacilityKind.SHOP,'Shop'),('Lake',unreal.MapFacilityKind.EVOLUTION,'Evolution'),('Stag',unreal.MapFacilityKind.SHRINE,None)]:
    data=manifest['animations'][name]
    source=NPC/data['sheet']['file']
    assert hashlib.sha256(source.read_bytes()).hexdigest()==data['sheet']['sha256']
    t=texture(DEST+'/Art/T_'+name+'_Idle',source)
    frames=[sprite(DEST+'/Art/SPR_'+name+'_'+str(i).zfill(2),t,(i*96,0),(96,96),(i*96+48,88)) for i in range(8)]
    fb=create(DEST+'/Art/FB_'+name+'_Idle',unreal.PaperFlipbook,unreal.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second',8)
    keys=[]
    for s in frames:
        key=unreal.PaperFlipbookKeyFrame();key.set_editor_property('sprite',s);key.set_editor_property('frame_run',1);keys.append(key)
    fb.set_editor_property('key_frames',keys)
    fb.set_editor_property('default_material',unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'))
    save(fb)
    props=manifest['static_props'][name]
    parts={}
    for side in ('back','front'):
        stem=name+'_'+side.title()
        pt=texture(DEST+'/Art/T_'+stem,NPC/props[side])
        parts[side]=sprite(DEST+'/Art/SPR_'+stem,pt,(0,0),props['size'],(0,0))
    factory=unreal.BlueprintFactory();factory.set_editor_property('parent_class',unreal.MapFacilityNPC)
    bp=create(DEST+'/BP_'+name+'Facility',unreal.Blueprint,factory)
    assert B.compile_blueprint(bp)
    default=unreal.get_default_object(B.generated_class(bp))
    for key,value in [('Kind',kind),('Idle',fb),('PropsBack',parts['back']),('PropsFront',parts['front']),('PropsTopLeftPixels',unreal.Vector2D(*props['offset_from_npc_foot_px'])),('PromptHeightPixels',data['prompt_bottom_above_feet_cm']*.32),('PromptFrames',prompt),('UIImages',images if screen else {})]:default.set_editor_property(key,value)
    if screen:default.set_editor_property('ScreenClass',screens[screen])
    save(bp)
    classes[name]=B.generated_class(bp)

bp=unreal.load_asset('/Game/Map/BP_RoomBase_XY')
graph=B.find_graph(bp,'GenerateRoomTiles')
editor=G.get_graph_editor(graph)
nodes=list(editor.list_all_nodes())
def pin(node,name):return next(p for p in node.list_all_pins() if str(p.get_pin_name())==name)
existing=[n for n in nodes if 'AttachPresentation' in str(B.get_node_title(n)).replace(' ','')]
assert len(existing)<=1
if existing:call=existing[0]
else:
    entry=next(n for n in nodes if n.get_class().get_name()=='K2Node_FunctionEntry')
    tail=next(n for n in nodes if n.get_name()=='K2Node_CallFunction_1')
    assert not pin(tail,'then').list_connected_pins()
    call=editor.add_call_function_node('/Script/Action_RogueLike.MapFacilityNPC:AttachPresentation')
    assert call is not None
    B.set_node_pos(call,unreal.IntPoint(1600,0))
    assert pin(tail,'then').try_create_connection(pin(call,'execute'))
    assert pin(entry,'Room Type').try_create_connection(pin(call,'RoomType'))
for name,source in [('ShopClass','Fox'),('EvolutionClass','Lake'),('ShrineClass','Stag')]:
    assert pin(call,name).set_pin_value(classes[source].get_path_name()),name
assert B.compile_blueprint(bp)
assert bp.get_editor_property('status')==unreal.BlueprintStatus.BS_UP_TO_DATE
save(bp)
(OUT/'assets.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('FACILITY_ASSETS_OK '+str(len(report['created'])))
