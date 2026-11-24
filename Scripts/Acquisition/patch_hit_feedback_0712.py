"""UE Python: scoped 0.7.1.2 art import, shared materials and component/HUD authoring.
Original PNGs are read only; every existing package changed here is backed up in Saved.
"""
from pathlib import Path
import json, shutil, hashlib, traceback
import unreal as u

P=Path(u.Paths.project_dir()).resolve(); O=P/'Saved/HUDHitPatch_0712'; O.mkdir(exist_ok=True)
SRC=P.parent/'디자인_시안/디자인_데미지_숫자'
E=u.EditorAssetLibrary; A=u.AssetToolsHelpers.get_asset_tools(); M=u.MaterialEditingLibrary
ART='/Game/Game/Art/Shared/UI/DamageNumbers'; MAT='/Game/Game/Art/Shared/Materials'
made=[]; provenance=[]

def backup(path):
    disk=P/('Content/'+path.removeprefix('/Game/').split('.')[0]+'.uasset')
    dest=O/'before'/disk.relative_to(P)
    if disk.exists() and not dest.exists():dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(disk,dest)

def save(obj):
    assert obj.get_path_name().startswith('/Game/Game/')
    assert E.save_loaded_asset(obj,False),obj
    made.append(obj.get_path_name())

def asset(path,cls,factory):
    backup(path)
    return u.load_asset(path) if E.does_asset_exist(path) else A.create_asset(path.rsplit('/',1)[1],path.rsplit('/',1)[0],cls,factory)

def texture(src,name):
    path=ART+'/Textures/'+name;backup(path)
    t=u.AssetImportTask();t.filename=str(src);t.destination_path=ART+'/Textures';t.destination_name=name
    t.automated=True;t.replace_existing=True;t.save=False;A.import_asset_tasks([t]);tex=u.load_asset(path);assert tex
    for k,v in dict(filter=u.TextureFilter.TF_NEAREST,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=u.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True,srgb=True).items():tex.set_editor_property(k,v)
    save(tex);provenance.append(dict(file=str(src),sha256=hashlib.sha256(src.read_bytes()).hexdigest(),asset=path));return tex

def sprite(name,tex,x,w,pivot):
    a=asset(ART+'/Sprites/'+name,u.PaperSprite,u.PaperSpriteFactory())
    for k,v in dict(source_texture=tex,source_uv=u.Vector2D(x,0),source_dimension=u.Vector2D(w,16),pixels_per_unreal_unit=.32,sprite_collision_domain=u.SpriteCollisionMode.NONE,default_material=u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'),pivot_mode=u.SpritePivotMode.CUSTOM,custom_pivot_point=u.Vector2D(x+pivot[0],pivot[1]),bSnapPivotToPixelGrid=False).items():a.set_editor_property(k,v)
    geo=a.get_editor_property('render_geometry');geo.set_editor_property('geometry_type',u.SpritePolygonMode.SOURCE_BOUNDING_BOX);a.set_editor_property('render_geometry',geo)
    save(a);return a

def material(path,translucent=False,vignette=False):
    mat=asset(path,u.Material,u.MaterialFactoryNew());M.delete_all_material_expressions(mat)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT if translucent or vignette else u.BlendMode.BLEND_MASKED)
    mat.set_editor_property('two_sided',True)
    if vignette:mat.set_editor_property('material_domain',u.MaterialDomain.MD_UI)
    else:mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    def expr(cls):return M.create_material_expression(mat,cls)
    def scalar(name,value):
        e=expr(u.MaterialExpressionScalarParameter);e.set_editor_property('parameter_name',name);e.set_editor_property('default_value',value);return e
    def vector(name,color):
        e=expr(u.MaterialExpressionVectorParameter);e.set_editor_property('parameter_name',name);e.set_editor_property('default_value',u.LinearColor(*color));return e
    def link(a,out,b,pin):assert M.connect_material_expressions(a,out,b,pin),(a,b,pin)
    if vignette:
        uv=expr(u.MaterialExpressionTextureCoordinate)
        edge=expr(u.MaterialExpressionCustom);edge.set_editor_property('code','float2 d=min(UV,1-UV)*float2(Aspect,1)/min(Aspect,1); return pow(saturate(1-min(d.x,d.y)/0.20),2);')
        edge.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1)
        inputs=[]
        for name in ('UV','Aspect'):
            i=u.CustomInput();i.set_editor_property('input_name',name);inputs.append(i)
        edge.set_editor_property('inputs',inputs)
        link(uv,'',edge,'UV');link(scalar('Aspect',1.777778),'',edge,'Aspect')
        opacity=expr(u.MaterialExpressionMultiply);link(edge,'',opacity,'A');link(scalar('PulseAlpha',0),'',opacity,'B')
        color=vector('PulseColor',(.65,.015,.025,1))
        assert M.connect_material_property(color,'RGB',u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert M.connect_material_property(opacity,'',u.MaterialProperty.MP_OPACITY)
    else:
        tex=expr(u.MaterialExpressionSpriteTextureSampler)
        tex.set_editor_property('texture',u.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
        vertex=expr(u.MaterialExpressionVertexColor);rgb=expr(u.MaterialExpressionMultiply)
        link(tex,'RGB',rgb,'A');link(vertex,'',rgb,'B')
        blend=expr(u.MaterialExpressionLinearInterpolate);link(rgb,'',blend,'A');link(vector('FlashColor',(1,1,1,1)),'RGB',blend,'B');link(scalar('FlashAmount',0),'',blend,'Alpha')
        alpha=expr(u.MaterialExpressionMultiply);link(tex,'A',alpha,'A')
        link(vertex,'A',alpha,'B')
        assert M.connect_material_property(blend,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
        assert M.connect_material_property(alpha,'',u.MaterialProperty.MP_OPACITY if translucent else u.MaterialProperty.MP_OPACITY_MASK)
    M.recompile_material(mat);save(mat);return mat

def components(bp):
    sub=u.get_engine_subsystem(u.SubobjectDataSubsystem);lib=u.SubobjectDataBlueprintFunctionLibrary
    handles=sub.k2_gather_subobject_data_for_blueprint(bp)
    return sub,handles,[(h,lib.get_object_for_blueprint(lib.get_data(h),bp)) for h in handles]

def attach(path,cls):
    bp=u.load_asset(path);assert bp,path;sub,handles,rows=components(bp)
    if any(isinstance(obj,cls) for _,obj in rows if obj):return False
    backup(path)
    params=u.AddNewSubobjectParams();params.set_editor_property('parent_handle',handles[0]);params.set_editor_property('new_class',cls);params.set_editor_property('blueprint_context',bp)
    handle,reason=sub.add_new_subobject(params);assert not str(reason),str(reason)
    u.BlueprintEditorLibrary.compile_blueprint(bp);save(bp);return True

def main():
    pt=texture(SRC/'플레이어_피해숫자_시안_v01/atlases/player_damage_red_208x16.png','T_PlayerDamage_Red')
    names=['0','1','2','3','4','5','6','7','8','9','dot','comma','minus']
    # Cell order follows the inspected manifest; digits are not spaced by the padded 16px cell width.
    glyphs={name:sprite('S_PlayerDamage_'+name,pt,i*16,16,(4.5,7)) for i,name in enumerate(names)}
    et=texture(SRC/'적_회피_무적_표시_v01/enemy_hit_result_64x16.png','T_EnemyHitResult')
    miss=sprite('S_Enemy_Miss',et,0,32,(16,14));immune=sprite('S_Enemy_Invulnerable',et,32,32,(16,14))
    masked=material(MAT+'/M_CombatHitFlash_Masked');trans=material(MAT+'/M_CombatHitFlash_Translucent',translucent=True)
    vignette=material('/Game/Game/UI/Art/CompactHUD/M_UI_EdgeVignette',vignette=True)
    factory=u.DataAssetFactory();factory.set_editor_property('data_asset_class',u.ARHitFeedbackProfile)
    profile=asset('/Game/Game/Foundation/Data/DA_HitFeedback',u.ARHitFeedbackProfile,factory)
    for k,v in dict(player_digits=[glyphs[str(i)] for i in range(10)],minus=glyphs['minus'],miss=miss,invulnerable=immune,masked_flash=masked,translucent_flash=trans,vignette_material=vignette).items():profile.set_editor_property(k,v)
    save(profile)
    attach('/Game/Game/Objects/Characters/Player/BP_Player_Pixel',u.ARPlayerHitFeedbackComponent)
    # Shared BP first; inherited components are detected before touching derived classes.
    base='/Game/Game/Objects/Characters/Enemies/Blueprints/Base/BP_EnemyBase'
    paths=[base]+[str(x).split('.')[0] for x in E.list_assets('/Game/Game/Objects/Characters/Enemies/Blueprints',True,False) if '/BP_' in str(x) and str(x).split('.')[0]!=base]
    attached=[]
    for path in paths:
        bp=u.load_asset(path)
        if not isinstance(bp,u.Blueprint):continue
        cls=u.BlueprintEditorLibrary.generated_class(bp)
        if cls and isinstance(u.get_default_object(cls),u.ARBaseEnemy):
            if attach(path,u.ARDamageNumberComponent):attached.append(path)
    dummy=u.load_asset('/Game/Game/Tests/Blueprints/BP_CombatTestDummy');backup(dummy.get_path_name())
    for _,obj in components(dummy)[2]:
        if isinstance(obj,u.ARDamageNumberComponent):obj.set_editor_property('bFlashSprite',False)
    u.BlueprintEditorLibrary.compile_blueprint(dummy);save(dummy)
    assert u.ARRunUIAuthoringLibrary.patch_shield_hud(), 'Shield HUD migration'
    return dict(success=True,assets=made,provenance=provenance,enemy_components_added=attached)

try:result=main()
except Exception:result=dict(success=False,error=traceback.format_exc(),assets=made)
(O/'asset-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
if not result['success']:raise RuntimeError(result['error'])
