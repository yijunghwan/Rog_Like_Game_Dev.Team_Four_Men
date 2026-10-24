"""Read-only fresh-process verification of the saved facility assets and dependencies."""
import json
from collections import Counter
from pathlib import Path
import unreal

OUT=Path(unreal.Paths.project_dir())/'Saved/FacilityPresentation_20261024'
E=unreal.EditorAssetLibrary
B=unreal.BlueprintEditorLibrary
paths=E.list_assets('/Game/Map/Facilities',True,False)
checks=[]
def check(ok,message):
    assert ok,message
    checks.append(message)

assets=[E.load_asset(p) for p in paths]
check(len(assets)==107 and all(assets),'All 107 facility assets reload')
counts=Counter(a.get_class().get_name() for a in assets)
check(dict(counts)=={'Texture2D':69,'PaperSprite':30,'PaperFlipbook':3,'Blueprint':3,'WidgetBlueprint':2},'Exact final asset types and counts')
for a in assets:
    if isinstance(a,unreal.Texture2D):
        check(a.get_editor_property('filter')==unreal.TextureFilter.TF_NEAREST and a.get_editor_property('mip_gen_settings')==unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,a.get_name()+' nearest without mipmaps')
    if isinstance(a,unreal.PaperSprite):
        uv=a.get_editor_property('source_uv');pivot=a.get_editor_property('custom_pivot_point')
        check(abs(a.get_editor_property('pixels_per_unreal_unit')-.32)<.0001 and a.get_editor_property('sprite_collision_domain')==unreal.SpriteCollisionMode.NONE,a.get_name()+' 32px/m and no sprite collision')
        if a.get_name()[-2:].isdigit():
            check(abs(pivot.x-uv.x-48)<.01 and abs(pivot.y-uv.y-88)<.01,a.get_name()+' foot pivot remains frame-local 48/88')
    if isinstance(a,unreal.PaperFlipbook):
        check(len(a.get_editor_property('key_frames'))==8 and abs(a.get_total_duration()-1)<.001,a.get_name()+' eight frames in one second')
for name,kind in [('Fox',unreal.MapFacilityKind.SHOP),('Lake',unreal.MapFacilityKind.EVOLUTION),('Stag',unreal.MapFacilityKind.SHRINE)]:
    bp=E.load_asset('/Game/Map/Facilities/BP_'+name+'Facility')
    check(B.compile_blueprint(bp),name+' NPC compiles')
    cdo=unreal.get_default_object(B.generated_class(bp))
    check(cdo.get_editor_property('kind')==kind and len(cdo.get_editor_property('prompt_frames'))==8,name+' kind and F frames retained')
    check(len(cdo.get_editor_property('ui_images'))==(0 if name=='Stag' else 52),name+' final UI references')
for name in ('Shop','Evolution'):
    check(B.compile_blueprint(E.load_asset('/Game/Map/Facilities/UI/WBP_Map'+name)),name+' screen compiles')
bp=E.load_asset('/Game/Map/BP_RoomBase_XY')
check(B.compile_blueprint(bp),'Existing room BP compiles after attach call')
g=B.find_graph(bp,'GenerateRoomTiles')
editor=unreal.BlueprintGraphEditor.get_graph_editor(g)
nodes=list(editor.list_all_nodes())
calls=[n for n in nodes if 'AttachPresentation' in str(B.get_node_title(n)).replace(' ','')]
check(len(calls)==1,'One attach call reuses room generation')
pins={str(p.get_pin_name()):p for p in calls[0].list_all_pins()}
check(bool(pins['RoomType'].list_connected_pins()) and bool(pins['execute'].list_connected_pins()),'Room type and execution are connected')
check(all('BP_'+name+'Facility' in str(pins[key].get_pin_value()) for key,name in [('ShopClass','Fox'),('EvolutionClass','Lake'),('ShrineClass','Stag')]),'Three NPC classes are hard references for cooking')
dirty=unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()
check(not dirty,'Fresh compile requires no additional asset save')
(OUT/'reload.json').write_text(json.dumps({'success':True,'counts':dict(counts),'checks':checks},ensure_ascii=False,indent=2),encoding='utf-8')
unreal.log('FACILITY_RELOAD_OK '+str(len(checks)))
