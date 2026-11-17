"""Import only approved royal VFX layers, preserving gameplay graphs and original art."""
from pathlib import Path
import unreal as u,json,traceback
P=Path(u.Paths.project_dir()).resolve();D=P/'Saved/XPresentationPatch_20261116';SRC=D/'Sheets';ROOT='/Game/Game/Objects/Items/Weapons/Excalibur/Effects/RoyalX';E=u.EditorAssetLibrary;T=u.AssetToolsHelpers.get_asset_tools()
u.EditorPythonScripting.set_keep_python_script_alive(True)
def asset(folder,name,cls,factory):return u.load_asset(folder+'/'+name)if E.does_asset_exist(folder+'/'+name)else T.create_asset(name,folder,cls,factory)
def save(a):assert E.save_loaded_asset(a,False)
try:
 data=json.loads((SRC/'manifest.json').read_text(encoding='utf-8'));allframes={};saved=[];plain=u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial');depth=u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/Effects/Materials/M_WindDepth')
 for group,g in data['groups'].items():
  textures=[]
  for i,sheet in enumerate(g['sheets']):
   name='T_Royal_'+group+'_'+str(i);task=u.AssetImportTask()
   for k,v in dict(filename=sheet,destination_path=ROOT+'/Textures',destination_name=name,automated=True,replace_existing=True,save=False).items():task.set_editor_property(k,v)
   T.import_asset_tasks([task]);tex=u.load_asset(ROOT+'/Textures/'+name);assert tex
   for k,v in dict(filter=u.TextureFilter.TF_NEAREST,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=u.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True,srgb=True).items():tex.set_editor_property(k,v)
   save(tex);textures.append(tex);saved.append(tex.get_path_name())
  frames=[]
  for i,row in enumerate(g['frames']):
   if not row:frames.append(None);continue
   sprite=asset(ROOT+'/Sprites','S_Royal_'+group+'_'+str(i),u.PaperSprite,u.PaperSpriteFactory());mat=depth if group=='RecastCrown'else plain
   for k,v in dict(source_texture=textures[row['sheet']],source_uv=u.Vector2D(*row['uv']),source_dimension=u.Vector2D(*row['size']),pixels_per_unreal_unit=.32 if group=='RecastCrown'else 1.,sprite_collision_domain=u.SpriteCollisionMode.NONE,default_material=mat,pivot_mode=u.SpritePivotMode.CUSTOM,custom_pivot_point=u.Vector2D(*row['pivot']),bSnapPivotToPixelGrid=False).items():sprite.set_editor_property(k,v)
   geometry=sprite.get_editor_property('render_geometry');geometry.set_editor_property('geometry_type',u.SpritePolygonMode.SOURCE_BOUNDING_BOX);sprite.set_editor_property('render_geometry',geometry);save(sprite);frames.append(sprite);saved.append(sprite.get_path_name())
  allframes[group]=frames
 for role in ['Attack','Visual']:
  path='/Game/Game/Objects/Items/Weapons/Excalibur/Actors/BP_Excalibur_'+role;bp=u.load_asset(path);obj=u.get_default_object(u.load_class(None,path+'.BP_Excalibur_'+role+'_C'))
  if role=='Attack':
   for i in range(12):
    offset=round(data['stageStarts'][i//4]*30);frames=allframes['Knight'+str(i)];obj.set_editor_property('PixelKnightFrames'+str(i),(frames[offset:]+[None]*offset)[:len(frames)])
  else:obj.set_editor_property('PixelKingFrames',allframes['King'])
  u.BlueprintEditorLibrary.compile_blueprint(bp);save(bp)
 keys=[]
 for sprite in allframes['RecastCrown']:
  k=u.PaperFlipbookKeyFrame();k.set_editor_property('sprite',sprite);k.set_editor_property('frame_run',1);keys.append(k)
 fb=asset(ROOT+'/Flipbooks','FB_Royal_RecastCrown',u.PaperFlipbook,u.PaperFlipbookFactory());fb.set_editor_property('key_frames',keys);fb.set_editor_property('frames_per_second',30);fb.set_editor_property('default_material',depth);save(fb)
 profile=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation');phases={str(k).lower():v for k,v in profile.get_editor_property('phase_effects').items()};phases.pop('initialize.31',None)
 phase=u.ARPresentationPhase()
 for k,v in dict(animation=fb,anchor='Player',follow=True,screen_aligned=True,end_with_source=True).items():phase.set_editor_property(k,v)
 phases['initialize.32']=phase;profile.set_editor_property('phase_effects',phases);save(profile)
 (D/'import-result.json').write_text(json.dumps(dict(success=True,sprites=len(saved),phaseKeys=list(phases),frames={k:len(v)for k,v in allframes.items()}),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:(D/'import-result.json').write_text(json.dumps(dict(success=False,error=traceback.format_exc())),encoding='utf-8');raise

def wait_patch(dt):
 if (D/'RUN_TEST').exists():
  (D/'RUN_TEST').unlink();u.unregister_slate_post_tick_callback(callback);exec(compile((P/'Scripts/Weapons/test_royal_x_patch.py').read_text(encoding='utf-8-sig'),'test_royal_x_patch.py','exec'),globals())
callback=u.register_slate_post_tick_callback(wait_patch)
