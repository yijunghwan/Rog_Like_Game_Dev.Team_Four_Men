"""UE Editor Python. Import approved v22 hit frames, damage glyphs and 57 temporary WAVs.

Uses the external development bundle; no ArtSource originals are copied into Git.
Run after a full Editor build. Re-running updates the same presentation assets.
"""
from pathlib import Path
import hashlib,json,traceback,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from combat_asset_paths import import_folder
import unreal as u

P=Path(u.Paths.project_dir()).resolve()
SRC=P.parent/'개발용_에셋'
ROOT='/Game/Game/Objects/Items/Weapons/Excalibur/Effects'
OUT=P/'Saved/WeaponRework063_20261115'
E=u.EditorAssetLibrary;T=u.AssetToolsHelpers.get_asset_tools()
MAT=u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
made=[];provenance=[]

def save(a):
    assert a.get_path_name().startswith('/Game/Game/'),a
    assert E.save_loaded_asset(a,False),a
    made.append(a.get_path_name())

def asset(folder,name,cls,factory):
    folder=import_folder(folder,name)
    a=u.load_asset(folder+'/'+name) if E.does_asset_exist(folder+'/'+name) else T.create_asset(name,folder,cls,factory)
    assert a,name
    return a

def imported(source,folder,name):
    folder=import_folder(folder,name)
    task=u.AssetImportTask()
    for k,v in dict(filename=str(source),destination_path=folder,destination_name=name,automated=True,replace_existing=True,save=False).items():task.set_editor_property(k,v)
    T.import_asset_tasks([task]);a=u.load_asset(folder+'/'+name);assert a,str(source)
    provenance.append(dict(source=str(source.relative_to(SRC)),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),asset=a.get_path_name()))
    return a

def texture(source,name):
    a=imported(source,ROOT+'/Textures','T_'+name)
    for k,v in dict(filter=u.TextureFilter.TF_NEAREST,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=u.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True,srgb=True).items():a.set_editor_property(k,v)
    save(a);return a

def sprite(name,tex,uv,size,pivot):
    a=asset(ROOT+'/Sprites','S_'+name,u.PaperSprite,u.PaperSpriteFactory())
    for k,v in dict(source_texture=tex,source_uv=u.Vector2D(*uv),source_dimension=u.Vector2D(*size),pixels_per_unreal_unit=.32,sprite_collision_domain=u.SpriteCollisionMode.NONE,default_material=MAT,pivot_mode=u.SpritePivotMode.CUSTOM,custom_pivot_point=u.Vector2D(uv[0]+pivot[0],uv[1]+pivot[1]),bSnapPivotToPixelGrid=False).items():a.set_editor_property(k,v)
    geo=a.get_editor_property('render_geometry');geo.set_editor_property('geometry_type',u.SpritePolygonMode.SOURCE_BOUNDING_BOX);a.set_editor_property('render_geometry',geo)
    save(a);return a

def main():
    profile_factory=u.DataAssetFactory();profile_factory.set_editor_property('data_asset_class',u.ARCombatPresentationProfile)
    profile=asset(ROOT,'DA_CombatPresentation',u.ARCombatPresentationProfile,profile_factory)
    sounds={}
    sound_root=SRC/'0.6.3_개발용_임시사운드'
    rows=json.loads((sound_root/'manifest.json').read_text(encoding='utf-8'))['content'];assert len(rows)==57
    for row in rows:
        source=sound_root/row['path'];assert hashlib.sha256(source.read_bytes()).hexdigest()==row['sha256'],source
        a=imported(source,ROOT+'/Audio',source.stem);a.set_editor_property('looping',row['loop']);save(a)
        cue=u.ARPresentationSound();cue.set_editor_property('sound',a);cue.set_editor_property('loop',row['loop']);cue.set_editor_property('minimum_interval',.09 if row['id']=='P11' else .045)
        sounds[row['id']]=cue
    profile.set_editor_property('sounds',sounds)
    profile.set_editor_property('phase_sounds',{
        'Primary.1':'W01-1','Primary.2':'W01-2','Primary.3':'W02',
        'Primary.11':'W15','Primary.12':'W15','Primary.13':'W15','Primary.14':'W04',
        'Second.12':'W15','Second.14':'W06',
        'Initialize.14':'W05a','Initialize.21':'W07b','Initialize.31':'W11a',
        'TorchNormal.21':'W08','TorchFull.22':'W09b',
        'Activate.0':'W11b','Recoil.0':'W13','Round.0':'W12a',
        'Knight.0':'W12b-1','Knight.1':'W12b-2','Knight.2':'W12b-3','King.0':'W12c',
        'SwordSpawn.0':'W10c','SwordLaunch.0':'W10a'})
    profile.set_editor_property('pattern_hit_styles',{1:'silver',2:'silver',3:'silver',11:'gold',12:'gold',13:'gold',14:'plant',21:'fire',42:'royal_cut',60:'royal_cut'})
    number_root=SRC/'0.6.3/02_데미지_숫자_v01';n=json.loads((number_root/'manifest.json').read_text(encoding='utf-8'))
    styles={}
    attrs={'physical':u.ARDamageAttribute.PHYSICAL,'magic':u.ARDamageAttribute.MAGIC,'fire':u.ARDamageAttribute.FIRE,'void':u.ARDamageAttribute.VOID}
    for row in n['atlases']:
        key=row['type'];s=styles.setdefault(key,u.ARDamageGlyphStyle());s.set_editor_property('attribute',attrs[key])
        name=Path(row['file']).stem;tex=texture(number_root/row['file'],'Damage_'+name);digits=[]
        for g in row['glyphs'][:10]:
            x,y,w,h=g['rect'];digits.append(sprite('Damage_'+name+'_'+g['character'],tex,(x,y),(w,h),(8,8)))
        s.set_editor_property('critical' if row['critical'] else 'normal',digits)
    for row in n['criticalIcons']:
        tex=texture(number_root/row['file'],'Critical_'+row['type']);w,h=row['size'];s=sprite('Critical_'+row['type'],tex,(0,0),(w,h),(w/2,h/2));styles[row['type']].set_editor_property('critical_icon',s)
    profile.set_editor_property('glyphs',list(styles.values()))
    hits={};hit_root=SRC/'0.6.3/01_무기_리워크/02_검풍_피격_v22/피격_에셋';h=json.loads((hit_root/'manifest.json').read_text(encoding='utf-8'))
    for style in sorted({r['style'] for r in h['frames']}):
        rows=[r for r in h['frames'] if r['style']==style];size=rows[0]['size'];tex=texture(hit_root/(style+'_sheet.png'),'Hit_'+style);keys=[]
        duration=h['durationByStyle'].get(style,h['duration'])
        for i,row in enumerate(rows):
            spr=sprite('Hit_'+style+'_'+str(i),tex,(i*size,0),(size,size),row['pivot']);key=u.PaperFlipbookKeyFrame();key.set_editor_property('sprite',spr)
            end=rows[i+1]['seconds'] if i+1<len(rows) else duration;key.set_editor_property('frame_run',max(1,round((end-row['seconds'])*1000)));keys.append(key)
        fb=asset(ROOT+'/Flipbooks','FB_Hit_'+style,u.PaperFlipbook,u.PaperFlipbookFactory());fb.set_editor_property('key_frames',keys);fb.set_editor_property('frames_per_second',1000);fb.set_editor_property('default_material',MAT);save(fb);hits[style]=fb
    profile.set_editor_property('hit_effects',hits);save(profile)
    # A separate, minimal enemy fixture. Production enemy classes are untouched.
    factory=u.BlueprintFactory();factory.set_editor_property('parent_class',u.ARCombatTestDummy)
    dummy=asset(ROOT+'/Tests','BP_CombatTestDummy',u.Blueprint,factory);u.BlueprintEditorLibrary.compile_blueprint(dummy)
    cdo=u.get_default_object(u.BlueprintEditorLibrary.generated_class(dummy))
    cdo.get_component_by_class(u.ARDamageNumberComponent).set_editor_property('profile',profile)
    save(dummy)
    (OUT/'import-result.json').write_text(json.dumps(dict(success=True,assets=made,source_files=provenance,sounds=len(sounds),hit_styles=len(hits),glyph_styles=len(styles),dummy=dummy.get_path_name()),ensure_ascii=False,indent=2),encoding='utf-8')
    print('PRESENTATION_IMPORT_OK',len(made))
    if (OUT/'import-error.txt').exists():(OUT/'import-error.txt').unlink()

try:main()
except Exception:
    (OUT/'import-error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
