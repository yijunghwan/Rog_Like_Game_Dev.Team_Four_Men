"""A one-pixel rendering primitive and approved v22 palette; no source-art edits."""
from pathlib import Path
import unreal as u
P=Path(u.Paths.project_dir()).resolve();ROOT='/Game/Game/Art/Shared/FX/Common';E=u.EditorAssetLibrary;T=u.AssetToolsHelpers.get_asset_tools()
task=u.AssetImportTask()
for k,v in dict(filename=str(P/'Saved/WeaponRework063_20261115/mote_pixel.png'),destination_path=ROOT+'/Textures',destination_name='T_MotePixel',automated=True,replace_existing=True,save=False).items():task.set_editor_property(k,v)
T.import_asset_tasks([task]);tex=u.load_asset(ROOT+'/Textures/T_MotePixel');assert tex
for k,v in dict(filter=u.TextureFilter.TF_NEAREST,mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS,compression_settings=u.TextureCompressionSettings.TC_EDITOR_ICON,lod_group=u.TextureGroup.TEXTUREGROUP_PIXELS2D,never_stream=True,srgb=True).items():tex.set_editor_property(k,v)
assert E.save_loaded_asset(tex,False)
s=u.load_asset(ROOT+'/Sprites/S_MotePixel') or T.create_asset('S_MotePixel',ROOT+'/Sprites',u.PaperSprite,u.PaperSpriteFactory())
for k,v in dict(source_texture=tex,source_uv=u.Vector2D(0,0),source_dimension=u.Vector2D(1,1),pixels_per_unreal_unit=.32,sprite_collision_domain=u.SpriteCollisionMode.NONE,default_material=u.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial'),pivot_mode=u.SpritePivotMode.CENTER_CENTER).items():s.set_editor_property(k,v)
g=s.get_editor_property('render_geometry');g.set_editor_property('geometry_type',u.SpritePolygonMode.SOURCE_BOUNDING_BOX);s.set_editor_property('render_geometry',g);assert E.save_loaded_asset(s,False)
profile=u.load_asset('/Game/Game/Foundation/Data/DA_CombatPresentation');profile.set_editor_property('mote_pixel',s)
for key,values in [('mana_mote_colors',['8AE3FF','78D8F7','438AB8']),('gold_mote_colors',['EADDB9','D9C184','A58D64'])]:
 profile.set_editor_property(key,[u.MathLibrary.conv_color_to_linear_color(u.Color(int(h[:2],16),int(h[2:4],16),int(h[4:6],16),255)) for h in values])
assert E.save_loaded_asset(profile,False)
