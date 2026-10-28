"""Install HTML status layers onto the existing pixel player. Runs in UE editor."""
import json, sys, traceback
from pathlib import Path
import unreal
P=Path(unreal.Paths.project_dir())
O=P/'Saved/PlayerStatusVisual_20261028';O.mkdir(parents=True,exist_ok=True)
ROOT='/Game/Game/Art/Characters/Player/StatusVisual'
SRC=P.parent/'HTML/플레이어_현재검토/assets/completion-v01'
PLAYER='/Game/Game/Objects/Characters/Player/BP_Player_Pixel'
A=unreal.EditorAssetLibrary
B=unreal.BlueprintEditorLibrary

def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def save(obj):
    need(A.save_loaded_asset(obj,only_if_is_dirty=False),'Save '+str(obj))
def make_assets():
    assets={}
    translucent=unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
    need(translucent,'Paper translucent material')
    for name in ['cc','armor','shield','root','stun']:
        texpath=f'{ROOT}/Textures/T_Status_{name}'
        tex=A.load_asset(texpath)
        if not tex:
            task=unreal.AssetImportTask()
            for k,v in dict(filename=str(SRC/f'layer_{name}.png'),destination_path=ROOT+'/Textures',destination_name=f'T_Status_{name}',automated=True,replace_existing=False,save=False).items():task.set_editor_property(k,v)
            unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);tex=A.load_asset(texpath);need(tex,texpath)
            for k,v in dict(filter=unreal.TextureFilter.TF_NEAREST,mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True,srgb=True).items():tex.set_editor_property(k,v)
            save(tex)
        keys=[]
        for f in range(16):
            spname=f'S_Status_{name}_{f:02}';sp=A.load_asset(ROOT+'/Sprites/'+spname)
            if not sp:
                sp=unreal.AssetToolsHelpers.get_asset_tools().create_asset(spname,ROOT+'/Sprites',unreal.PaperSprite,unreal.PaperSpriteFactory());need(sp,spname)
                for k,v in dict(source_texture=tex,source_uv=unreal.Vector2D(f*48,0),source_dimension=unreal.Vector2D(48,48),pixels_per_unreal_unit=.32,sprite_collision_domain=unreal.SpriteCollisionMode.NONE,default_material=translucent,pivot_mode=unreal.SpritePivotMode.CUSTOM,bSnapPivotToPixelGrid=False,custom_pivot_point=unreal.Vector2D(f*48+24,24)).items():sp.set_editor_property(k,v)
                save(sp)
            key=unreal.PaperFlipbookKeyFrame();key.set_editor_property('sprite',sp);key.set_editor_property('frame_run',1);keys.append(key)
        fbname=f'FB_Status_{name}';fb=A.load_asset(ROOT+'/Flipbooks/'+fbname)
        if not fb:
            fb=unreal.AssetToolsHelpers.get_asset_tools().create_asset(fbname,ROOT+'/Flipbooks',unreal.PaperFlipbook,unreal.PaperFlipbookFactory());need(fb,fbname)
            fb.set_editor_property('key_frames',keys);fb.set_editor_property('frames_per_second',12.);fb.set_editor_property('default_material',translucent);save(fb)
        assets[name]=fb
    matpath=ROOT+'/Materials/M_Status_GoldSilhouette';mat=A.load_asset(matpath)
    if not mat:
        mat=unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_Status_GoldSilhouette',ROOT+'/Materials',unreal.Material,unreal.MaterialFactoryNew());need(mat,'material')
    mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
    E=unreal.MaterialEditingLibrary;E.delete_all_material_expressions(mat)
    texture=A.load_asset(ROOT+'/Textures/T_Status_cc')
    sample=E.create_material_expression(mat,unreal.MaterialExpressionTextureSampleParameter2D,-750,-100)
    sample.set_editor_property('parameter_name','SpriteTexture');sample.set_editor_property('texture',texture)
    other=E.create_material_expression(mat,unreal.MaterialExpressionTextureSampleParameter2D,-250,100)
    other.set_editor_property('parameter_name','SpriteTexture');other.set_editor_property('texture',texture)
    uv=E.create_material_expression(mat,unreal.MaterialExpressionTextureCoordinate,-1000,200)
    offset=E.create_material_expression(mat,unreal.MaterialExpressionVectorParameter,-1000,350);offset.set_editor_property('parameter_name','UVOffset')
    mask=E.create_material_expression(mat,unreal.MaterialExpressionComponentMask,-750,350);mask.set_editor_property('r',True);mask.set_editor_property('g',True);mask.set_editor_property('b',False);mask.set_editor_property('a',False)
    add=E.create_material_expression(mat,unreal.MaterialExpressionAdd,-500,250)
    inv=E.create_material_expression(mat,unreal.MaterialExpressionOneMinus,0,100)
    mult=E.create_material_expression(mat,unreal.MaterialExpressionMultiply,250,0)
    color=E.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector,-250,450);color.set_editor_property('constant',unreal.LinearColor(1.0,.70,.23,1.0))
    for a,ap,b,bp in [(offset,'',mask,''),(uv,'',add,'A'),(mask,'',add,'B'),(add,'',other,''),(other,'A',inv,''),(sample,'A',mult,'A'),(inv,'',mult,'B')]:need(E.connect_material_expressions(a,ap,b,bp),'material expression connection '+bp)
    need(E.connect_material_property(mult,'',unreal.MaterialProperty.MP_OPACITY_MASK),'mask connection')
    need(E.connect_material_property(color,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR),'gold connection')
    E.recompile_material(mat);save(mat)
    assets['gold']=mat;assets['translucent']=translucent
    return assets

def attach(assets):
    bp=A.load_asset(PLAYER);need(bp,'Player blueprint')
    sub=unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem);lib=unreal.SubobjectDataBlueprintFunctionLibrary
    handles=sub.k2_gather_subobject_data_for_blueprint(bp);component=None
    for h in handles:
        data=lib.get_data(h)
        if str(lib.get_variable_name(data))=='PlayerStatusVisual': component=lib.get_associated_object(data)
    if not component:
        h,error=sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0],new_class=unreal.ARPlayerStatusVisualComponent,blueprint_context=bp));need(not str(error),'Add component: '+str(error))
        need(sub.rename_subobject(h,'PlayerStatusVisual'),'Rename component');component=lib.get_associated_object(lib.get_data(h));need(component,'component')
    for key,asset in [('cc_visual','cc'),('armor_visual','armor'),('shield_visual','shield'),('root_visual','root'),('stun_visual','stun'),('gold_material','gold'),('transparent_material','translucent')]:component.set_editor_property(key,assets[asset])
    B.compile_blueprint(bp);save(bp)
try:
    assets=make_assets();attach(assets)
    (O/'install.json').write_text(json.dumps({'success':True,'assets':{k:v.get_path_name() for k,v in assets.items()}},ensure_ascii=False,indent=2),encoding='utf8')
except Exception:
    (O/'install.json').write_text(json.dumps({'success':False,'error':traceback.format_exc()},ensure_ascii=False,indent=2),encoding='utf8')
finally:unreal.SystemLibrary.quit_editor()
