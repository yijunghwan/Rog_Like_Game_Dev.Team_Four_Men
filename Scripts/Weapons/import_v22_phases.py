"""Editor Python: approved effect frames, phase mapping and persistent cook references."""
from pathlib import Path
import json,traceback
import unreal as u
P=Path(u.Paths.project_dir()).resolve();SRC=P/'Saved/WeaponRework063_20261115/PhaseSheets';ROOT='/Game/Game/Objects/Items/Weapons/Excalibur/Effects'
E=u.EditorAssetLibrary;T=u.AssetToolsHelpers.get_asset_tools()
def asset(folder,name,cls,factory):
 return u.load_asset(folder+'/'+name) if E.does_asset_exist(folder+'/'+name) else T.create_asset(name,folder,cls,factory)
def save(a):assert E.save_loaded_asset(a,False)
try:
 mat=u.load_asset('/Game/Game/Objects/Items/Weapons/Excalibur/Effects/Materials/M_WindDepth');assert mat
 profile=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation');effects={}
 for row in json.loads((SRC/'manifest.json').read_text(encoding='utf-8'))['rows']:
  name='Phase_'+row['id'];task=u.AssetImportTask()
  for k,v in dict(filename=str(SRC/row['sheet']),destination_path=ROOT+'/Textures',destination_name='T_'+name,automated=True,replace_existing=True,save=False).items():task.set_editor_property(k,v)
  T.import_asset_tasks([task]);tex=u.load_asset(ROOT+'/Textures/T_'+name);assert tex
  for k,v in dict(filter=u.TextureFilter.TF_NEAREST,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=u.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True,srgb=True).items():tex.set_editor_property(k,v)
  save(tex);w,h=row['cell'];px,py=row['pivot'];keys=[]
  for i in range(row['frames']):
   s=asset(ROOT+'/Sprites','S_'+name+'_'+str(i),u.PaperSprite,u.PaperSpriteFactory());x,y=i%8*w,i//8*h
   for k,v in dict(source_texture=tex,source_uv=u.Vector2D(x,y),source_dimension=u.Vector2D(w,h),pixels_per_unreal_unit=.32,sprite_collision_domain=u.SpriteCollisionMode.NONE,default_material=mat,pivot_mode=u.SpritePivotMode.CUSTOM,custom_pivot_point=u.Vector2D(x+px,y+py),bSnapPivotToPixelGrid=False).items():s.set_editor_property(k,v)
   geometry=s.get_editor_property('render_geometry');geometry.set_editor_property('geometry_type',u.SpritePolygonMode.SOURCE_BOUNDING_BOX);s.set_editor_property('render_geometry',geometry);save(s)
   key=u.PaperFlipbookKeyFrame();key.set_editor_property('sprite',s);key.set_editor_property('frame_run',1);keys.append(key)
  fb=asset(ROOT+'/Flipbooks','FB_'+name,u.PaperFlipbook,u.PaperFlipbookFactory());fb.set_editor_property('key_frames',keys);fb.set_editor_property('frames_per_second',30);fb.set_editor_property('default_material',mat);save(fb)
  phase=u.ARPresentationPhase()
  for k,v in dict(animation=fb,anchor=row['anchor'],follow=row.get('follow',False),screen_aligned=row.get('screen',False),end_with_source=row['id']=='Crown').items():phase.set_editor_property(k,v)
  # The full sweep starts at commit; damage/audio still occur at the native strike.
  # A staged knight's contact comes from its child's real damage result.
  # These three renders are available for review, not parent-centred fake hits.
  if not row['id'].startswith('Knight'):
   effects['FullPrepare.21' if row['id']=='TorchFull' else row['key']]=phase
 profile.set_editor_property('phase_effects',effects)
 styles=profile.get_editor_property('pattern_hit_styles')
 # 2S / royal named hits are emitted by OwnerEffects, not a duplicate on Attack.
 for kind in [21,42,60]:
  if kind in styles:del styles[kind]
 profile.set_editor_property('pattern_hit_styles',styles);save(profile)
 (SRC.parent/'phase-import-result.json').write_text(json.dumps(dict(success=True,keys=list(effects)),ensure_ascii=False,indent=2),encoding='utf-8')
except Exception:
 (SRC.parent/'phase-import-error.txt').write_text(traceback.format_exc(),encoding='utf-8');raise
