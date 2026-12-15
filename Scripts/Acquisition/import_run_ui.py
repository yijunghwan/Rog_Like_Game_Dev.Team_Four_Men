"""Import the approved local components; never overwrite existing Designer layouts.

Run inside UE5.8 Python. Source art stays in ArtSource; only imported Content assets
and the font license are shared. New balance/service examples belong in later steps.
"""
from pathlib import Path
import hashlib,json,os,shutil,traceback
import unreal

P=Path(unreal.Paths.project_dir()).resolve()
context=(P/'Docs/History/작업_기록_검증.md').read_text(encoding='utf-8-sig').splitlines()[:7]
O=P/'Saved/AcquisitionUI_20261102';O.mkdir(parents=True,exist_ok=True)
S=P/'ArtSource/UI/UI_Asset_Pack_20261102'
DEST='/Game/Game/UI'
E=unreal.EditorAssetLibrary
T=unreal.AssetToolsHelpers.get_asset_tools()
B=unreal.BlueprintEditorLibrary
R={'created':[],'saved':[],'sources':{},'success':False,'context':context}

def save(asset):
    path=asset.get_path_name()
    assert path.startswith(DEST+'/') or path=='/Game/Game/Objects/Characters/Player/BP_Player_Pixel.BP_Player_Pixel',path
    assert E.save_loaded_asset(asset,False),path
    R['saved'].append(path)

def import_file(source,path,factory=None):
    assert path.startswith(DEST+'/')
    R['sources'][str(source.relative_to(P))]=hashlib.sha256(source.read_bytes()).hexdigest()
    if not E.does_asset_exist(path):
        task=unreal.AssetImportTask()
        task.filename=str(source);task.destination_path=path.rsplit('/',1)[0];task.destination_name=path.rsplit('/',1)[1]
        task.automated=True;task.replace_existing=False;task.save=False
        if factory:task.factory=factory
        T.import_asset_tasks([task]);R['created']+=list(task.imported_object_paths)
    asset=unreal.load_asset(path)
    assert asset,path
    return asset

try:
    catalog=json.loads((S/'catalog.json').read_text(encoding='utf-8'))
    images={}
    for data in catalog['assets']:
        source=S/data['file']
        assert hashlib.sha256(source.read_bytes()).hexdigest()==data['sha256'],source
        name='T_'+data['id'].replace('.','_').replace('-','_')
        texture=import_file(source,DEST+'/Art/'+name)
        assert isinstance(texture,unreal.Texture2D)
        for key,value in [('filter',unreal.TextureFilter.TF_NEAREST),('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                          ('lod_group',unreal.TextureGroup.TEXTUREGROUP_UI),('compression_settings',unreal.TextureCompressionSettings.TC_EDITOR_ICON),('srgb',True)]:
            texture.set_editor_property(key,value)
        save(texture);images[data['id']]=texture
    font_map={}
    for family in ('Galmuri11','Galmuri9','Galmuri14'):
        factory=unreal.FontFileImportFactory()
        factory.set_editor_property('batch_create_font_asset',unreal.BatchCreateFontAsset.CREATE_IF_NO_FONT_EXISTS)
        face=import_file(S/('07_Fonts/Galmuri/'+family+'.ttf'),DEST+'/Fonts/FF_'+family,factory)
        assert isinstance(face,unreal.FontFace)
        face.set_editor_property('hinting',unreal.FontHinting.MONOCHROME)
        face.set_editor_property('loading_policy',unreal.FontLoadingPolicy.INLINE)
        save(face)
        font=unreal.load_asset(DEST+'/Fonts/FF_'+family+'_Font');assert isinstance(font,unreal.Font)
        save(font);font_map[family]=font
    fonts=[font_map['Galmuri11']]
    license_dir=P/'Docs/Licenses';license_dir.mkdir(parents=True,exist_ok=True)
    shutil.copy2(S/'07_Fonts/Galmuri/LICENSE.txt',license_dir/'Galmuri_OFL.txt')
    style_path=DEST+'/Styles/DA_RunUIStyle'
    if E.does_asset_exist(style_path):style=unreal.load_asset(style_path)
    else:
        factory=unreal.DataAssetFactory();factory.set_editor_property('data_asset_class',unreal.ARRunUIStyle)
        style=T.create_asset('DA_RunUIStyle',DEST+'/Styles',unreal.ARRunUIStyle,factory)
        R['created'].append(style_path)
    assert isinstance(style,unreal.ARRunUIStyle)
    if not style.get_editor_property('font'):style.set_editor_property('font',fonts[0])
    if not style.get_editor_property('small_font'):style.set_editor_property('small_font',font_map['Galmuri9'])
    if not style.get_editor_property('heading_font'):style.set_editor_property('heading_font',font_map['Galmuri14'])
    existing=dict(style.get_editor_property('images'))
    for key,value in images.items():
        if unreal.Name(key) not in existing:existing[unreal.Name(key)]=value
    style.set_editor_property('images',existing)
    margins=dict(style.get_editor_property('slice_margins'))
    for item in catalog['assets']:
        if 'slice_normalized_ltrb' in item and unreal.Name(item['id']) not in margins:
            l,t,r,b=item['slice_normalized_ltrb'];margins[unreal.Name(item['id'])]=unreal.Margin(left=l,top=t,right=r,bottom=b)
    style.set_editor_property('slice_margins',margins)
    labels='''MAX_HEALTH 최대 체력
RECOVERY_POWER 회복 효율
PHYSICAL_DEFENSE 물리 방어력
FIRE_DEFENSE 화염 방어력
MAGIC_DEFENSE 마법 방어력
OVERALL_DAMAGE_REDUCTION 전체 피해 감소
DIRECT_DAMAGE_REDUCTION 직접 피해 감소
DAMAGE_OVER_TIME_REDUCTION 지속 피해 감소
PHYSICAL_DAMAGE_REDUCTION 물리 피해 감소
FIRE_DAMAGE_REDUCTION 화염 피해 감소
MAGIC_DAMAGE_REDUCTION 마법 피해 감소
EVASION 회피율
ATTACK_POWER 공격력
SPELL_POWER 주문력
STAGGER_POWER 경직 피해 증가
MOVE_SPEED 이동 속도
ATTACK_SPEED 공격 속도
RANGE 사거리
CRITICAL_CHANCE 치명타 확률
CRITICAL_DAMAGE 치명타 피해량
DEFENSE_PENETRATION 방어 관통
ABSORPTION 흡수율
OVERALL_DAMAGE_AMPLIFICATION 전체 피해 증가
DIRECT_DAMAGE_AMPLIFICATION 직접 피해 증가
DAMAGE_OVER_TIME_AMPLIFICATION 지속 피해 증가
PHYSICAL_DAMAGE_AMPLIFICATION 물리 피해 증가
FIRE_DAMAGE_AMPLIFICATION 화염 피해 증가
MAGIC_DAMAGE_AMPLIFICATION 마법 피해 증가
GROGGY_DAMAGE_AMPLIFICATION 그로기 피해 증가
OVERALL_DAMAGE_TAKEN_INCREASE 전체 받는 피해 증가
DIRECT_DAMAGE_TAKEN_INCREASE 직접 받는 피해 증가
DAMAGE_OVER_TIME_TAKEN_INCREASE 지속 받는 피해 증가
PHYSICAL_DAMAGE_TAKEN_INCREASE 물리 받는 피해 증가
FIRE_DAMAGE_TAKEN_INCREASE 화염 받는 피해 증가
MAGIC_DAMAGE_TAKEN_INCREASE 마법 받는 피해 증가
TENACITY 강인함
STAGGER_RESISTANCE 경직 저항
GROGGY_DAMAGE_RESISTANCE 그로기 피해 저항
MAX_GROGGY 최대 그로기
GROGGY_RECOVERY_DELAY 그로기 회복 지연
GROGGY_RECOVERY_PER_SECOND 초당 그로기 회복
LUCK 행운
MAX_STAMINA 최대 스태미나
STAMINA_RECOVERY_PER_SECOND 초당 스태미나 회복
STAMINA_RECOVERY_DELAY 스태미나 회복 지연
ROLL_STAMINA_COST 구르기 스태미나 비용
ROLL_DISTANCE 구르기 거리
ROLL_SPEED 구르기 속도
ROLL_EVASION_DURATION 구르기 확정 회피 시간
MAX_MANA 최대 마나
MANA_RECOVERY_PER_SECOND 초당 마나 회복
MAX_CONSUMABLE_SLOTS 소모품 최대 칸
COOLDOWN_REDUCTION 재사용 대기시간 감소
MONEY 골드'''
    names=dict(style.get_editor_property('stat_names'))
    for row in labels.splitlines():
        key,label=row.split(' ',1);enum=getattr(unreal.ARStatType,key)
        if enum not in names:names[enum]=unreal.Text(label)
    style.set_editor_property('stat_names',names)
    save(style)
    assert unreal.ARRunUIAuthoringLibrary.build_widget_assets()
    roots={}
    for stem in ('WBP_RunUIRoot','WBP_RunHUD'):
        asset=unreal.load_asset(DEST+'/Widgets/'+stem);assert asset
        assert B.compile_blueprint(asset)
        default=unreal.get_default_object(B.generated_class(asset));default.set_editor_property('style',style)
        save(asset);roots[stem]=B.generated_class(asset)
    pixel_path='/Game/Game/Objects/Characters/Player/BP_Player_Pixel'
    source=P/'Content/Game/Objects/Characters/Player/BP_Player_Pixel.uasset'
    backup=O/'BeforeUI/BP_Player_Pixel.uasset';backup.parent.mkdir(parents=True,exist_ok=True)
    if not backup.exists():shutil.copy2(source,backup)
    pixel=unreal.load_asset(pixel_path);assert pixel and B.compile_blueprint(pixel)
    default=unreal.get_default_object(B.generated_class(pixel))
    connection=default.get_component_by_class(unreal.ARRunUIComponent);assert connection
    if not connection.get_editor_property('root_class'):
        for key,value in [('enabled',True),('style',style),('root_class',roots['WBP_RunUIRoot']),('hud_class',roots['WBP_RunHUD'])]:
            connection.set_editor_property(key,value)
        acquisition=default.get_component_by_class(unreal.ARAcquisitionComponent);assert acquisition
        # Capacity is authored in the player's normal Base Stats. Never reset a
        # designer's saved capacity or layer a second C++ floor table over it.
    inventory=default.get_editor_property('inventory_action')
    if not inventory:
        inventory=unreal.load_asset('/Game/Game/Tests/Player/Basic_Input/IA_Inventory');assert inventory
        default.set_editor_property('inventory_action',inventory)
    save(pixel)
    R.update(success=True,textures=len(images),font=fonts[0].get_path_name(),player=pixel.get_path_name(),
             inventory_action=inventory.get_path_name(),layout_policy='create missing only; existing Designer layouts preserved')
except Exception:
    R['error']=traceback.format_exc()
    raise
finally:
    (O/'import_ui_result.json').write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    (O/(os.environ.get('AR_UI_RUN_NAME','AssetImport')+'-result.json')).write_text(json.dumps(R,ensure_ascii=False,indent=2),encoding='utf-8')
    unreal.log(json.dumps({k:v for k,v in R.items() if k not in ('sources','context','saved','created')},ensure_ascii=False))
    unreal.EditorPythonScripting.set_keep_python_script_alive(False)
