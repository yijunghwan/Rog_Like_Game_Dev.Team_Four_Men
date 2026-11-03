"""Import the approved wing pixels at the player's 32-pixel-per-metre scale."""
from pathlib import Path
import traceback
import unreal

P = Path(unreal.Paths.project_dir())
SRC = P / 'ArtSource/Items/Weapons/Excalibur/07_DragonWings_20261029'
ROOT = '/Game/Game/Art/Items/Weapons/Excalibur/DragonWings'
OUT = P / 'Saved/ExcaliburInheritanceWings_20261029'
A = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()

try:
    material = unreal.load_asset('/Paper2D/TranslucentUnlitSpriteMaterial')
    assert material
    for name in ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW', 'Mote']:
        stem = 'DragonWings_' + name if name != 'Mote' else 'DragonMote'
        filename = 'wing_' + name + '.png' if name != 'Mote' else 'mote.png'
        width, height = (40, 32) if name != 'Mote' else (8, 8)
        tp, sp = ROOT + '/Textures/T_' + stem, ROOT + '/Sprites/S_' + stem
        tex = unreal.load_asset(tp) if A.does_asset_exist(tp) else None
        if not tex:
            task = unreal.AssetImportTask()
            for k, v in dict(filename=str(SRC / filename), destination_path=ROOT+'/Textures', destination_name='T_'+stem, automated=True, replace_existing=False, save=False).items():
                task.set_editor_property(k, v)
            tools.import_asset_tasks([task])
            tex = unreal.load_asset(tp)
        assert tex, tp
        for k, v in dict(filter=unreal.TextureFilter.TF_NEAREST, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS, compression_settings=unreal.TextureCompressionSettings.TC_EDITOR_ICON, lod_group=unreal.TextureGroup.TEXTUREGROUP_PIXELS2D, never_stream=True, srgb=True).items():
            tex.set_editor_property(k, v)
        assert A.save_loaded_asset(tex, only_if_is_dirty=False)
        sprite = unreal.load_asset(sp) if A.does_asset_exist(sp) else tools.create_asset('S_'+stem, ROOT+'/Sprites', unreal.PaperSprite, unreal.PaperSpriteFactory())
        assert sprite, sp
        for k, v in dict(source_texture=tex, source_uv=unreal.Vector2D(), source_dimension=unreal.Vector2D(width,height), pixels_per_unreal_unit=.32, sprite_collision_domain=unreal.SpriteCollisionMode.NONE, default_material=material, pivot_mode=unreal.SpritePivotMode.CUSTOM, bSnapPivotToPixelGrid=False, custom_pivot_point=unreal.Vector2D(width/2,height/2)).items():
            sprite.set_editor_property(k, v)
        geo=sprite.get_editor_property('render_geometry'); geo.set_editor_property('geometry_type',unreal.SpritePolygonMode.SOURCE_BOUNDING_BOX); sprite.set_editor_property('render_geometry',geo)
        assert A.save_loaded_asset(sprite, only_if_is_dirty=False)
    (OUT/'import_ok.txt').write_text('9 sprites imported',encoding='utf-8')
except Exception:
    (OUT/'import_failed.txt').write_text(traceback.format_exc(),encoding='utf-8')
    raise
finally:
    unreal.SystemLibrary.quit_editor()
