"""UE Editor Python. Import losslessly packed v22 winds after exporting/packing them."""
from pathlib import Path
import json,traceback
import unreal as u
P=Path(u.Paths.project_dir()).resolve();SRC=P/'Saved/WeaponRework063_20261115/WindSheets';ROOT='/Game/Game/Objects/Items/Weapons/Excalibur/Effects'
E=u.EditorAssetLibrary;T=u.AssetToolsHelpers.get_asset_tools();M=u.MaterialEditingLibrary
def save(a):assert E.save_loaded_asset(a,False),a
def asset(folder,name,cls,factory):
 return u.load_asset(folder+'/'+name) if E.does_asset_exist(folder+'/'+name) else T.create_asset(name,folder,cls,factory)
def material():
 mat=asset(ROOT+'/Materials','M_WindDepth',u.Material,u.MaterialFactoryNew());M.delete_all_material_expressions(mat)
 for k,v in dict(blend_mode=u.BlendMode.BLEND_TRANSLUCENT,shading_model=u.MaterialShadingModel.MSM_UNLIT,two_sided=True).items():mat.set_editor_property(k,v)
 def node(cls):return M.create_material_expression(mat,cls)
 tex=node(u.MaterialExpressionSpriteTextureSampler);vertex=node(u.MaterialExpressionVertexColor)
 rgb=node(u.MaterialExpressionMultiply);alpha=node(u.MaterialExpressionMultiply)
 pos=node(u.MaterialExpressionWorldPosition);normal=node(u.MaterialExpressionVectorParameter);normal.set_editor_property('parameter_name','ClipNormal');normal.set_editor_property('default_value',u.LinearColor(1,0,0,0))
 distance=node(u.MaterialExpressionScalarParameter);distance.set_editor_property('parameter_name','ClipDistance')
 side=node(u.MaterialExpressionScalarParameter);side.set_editor_property('parameter_name','ClipSide');side.set_editor_property('default_value',1)
 clip=node(u.MaterialExpressionCustom);clip.set_editor_property('code','return Alpha * (Side < 0 ? step(0, dot(Pos.xyz, Normal.xyz)-Distance) : step(dot(Pos.xyz, Normal.xyz)-Distance, 0));');clip.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT1)
 inputs=[]
 for name in ['Alpha','Pos','Normal','Distance','Side']:
  i=u.CustomInput();i.set_editor_property('input_name',name);inputs.append(i)
 clip.set_editor_property('inputs',inputs)
 for a,ap,b,bp in [(tex,'RGB',rgb,'A'),(vertex,'',rgb,'B'),(tex,'A',alpha,'A'),(vertex,'A',alpha,'B'),(alpha,'',clip,'Alpha'),(pos,'',clip,'Pos'),(normal,'',clip,'Normal'),(distance,'',clip,'Distance'),(side,'',clip,'Side')]:assert M.connect_material_expressions(a,ap,b,bp),(a,ap,b,bp)
 assert M.connect_material_property(rgb,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
 assert M.connect_material_property(clip,'',u.MaterialProperty.MP_OPACITY)
 M.layout_material_expressions(mat);M.recompile_material(mat);save(mat);return mat
try:
 mat=material();base=u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial');profile=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation');winds={}
 for row in json.loads((SRC/'manifest.json').read_text(encoding='utf-8'))['rows']:
  name='Wind_'+row['id'];task=u.AssetImportTask()
  for k,v in dict(filename=str(SRC/row['sheet']),destination_path=ROOT+'/Textures',destination_name='T_'+name,automated=True,replace_existing=True,save=False).items():task.set_editor_property(k,v)
  T.import_asset_tasks([task]);tex=u.load_asset(ROOT+'/Textures/T_'+name);assert tex
  for k,v in dict(filter=u.TextureFilter.TF_NEAREST,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=u.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True,srgb=True).items():tex.set_editor_property(k,v)
  save(tex);keys=[];w,h=row['cell'];px,py=row['pivot']
  for i in range(row['frames']):
   spr=asset(ROOT+'/Sprites','S_'+name+'_'+str(i),u.PaperSprite,u.PaperSpriteFactory());x,y=(i%8)*w,(i//8)*h
   for k,v in dict(source_texture=tex,source_uv=u.Vector2D(x,y),source_dimension=u.Vector2D(w,h),pixels_per_unreal_unit=.32,sprite_collision_domain=u.SpriteCollisionMode.NONE,default_material=mat,pivot_mode=u.SpritePivotMode.CUSTOM,custom_pivot_point=u.Vector2D(x+px,y+py),bSnapPivotToPixelGrid=False).items():spr.set_editor_property(k,v)
   geo=spr.get_editor_property('render_geometry');geo.set_editor_property('geometry_type',u.SpritePolygonMode.SOURCE_BOUNDING_BOX);spr.set_editor_property('render_geometry',geo);save(spr)
   key=u.PaperFlipbookKeyFrame();key.set_editor_property('sprite',spr);key.set_editor_property('frame_run',1);keys.append(key)
  fb=asset(ROOT+'/Flipbooks','FB_'+name,u.PaperFlipbook,u.PaperFlipbookFactory());fb.set_editor_property('key_frames',keys);fb.set_editor_property('frames_per_second',30);fb.set_editor_property('default_material',mat);save(fb)
  wind=u.ARPresentationWind();wind.set_editor_property('animation',fb);wind.set_editor_property('generation_seconds',row['generationSeconds']);wind.set_editor_property('lead_seconds',{'A':.085,'AA':.085,'AAA':.11,'1S':.11,'A1S':.08,'AA1S':.09}[row['id']]);winds[row['pattern']]=wind
 profile.set_editor_property('pattern_winds',winds)
 profile.set_editor_property('legacy_wind_fields',['Trail','SecondTrail','TrailSprite','DetachedWind','ApprovedThrust','AA1SSlash','ThrustWindBack','ThrustWindFront','ThrustWind','RetreatPath','ApprovedThrustBack','ApprovedThrustFront'])
 sounds=profile.get_editor_property('sounds')
 for id in ['W07a','W07b','W09a']:sounds[id].set_editor_property('retain_handle',True)
 profile.set_editor_property('sounds',sounds);save(profile)
 (SRC.parent/'wind-import-result.json').write_text(json.dumps({'success':True,'patterns':list(winds),'material':mat.get_path_name()}),encoding='utf-8')
 if (SRC.parent/'wind-import-error.txt').exists():(SRC.parent/'wind-import-error.txt').unlink()
except Exception:
 (SRC.parent/'wind-import-error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
