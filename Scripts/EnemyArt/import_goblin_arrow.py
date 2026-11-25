"""Unreal Editor Python: import the goblin archer flight arrow (16x8, faces E/right) as Texture + Sprite.

Run in the editor Output Log (Python):
  py "<project>/Scripts/EnemyArt/import_goblin_arrow.py"

Reads ArtSource/Characters/Enemies/Ch1/GoblinArcher/Projectiles/GoblinArrow/GoblinArrow_Flight_E.png (read only).
Writes only /Game/Game/Art/Characters/Enemies/Ch1/GoblinArcher/Projectiles/.
32px/m (0.32), nearest filter, pivot = arrow centre (8,4) so it can be rotated in place.
"""
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
PNG = P / 'ArtSource/Characters/Enemies/Ch1/GoblinArcher/Projectiles/GoblinArrow/GoblinArrow_Flight_E.png'
DEST = '/Game/Game/Art/Characters/Enemies/Ch1/GoblinArcher/Projectiles'
E = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
MAT = u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial')

assert PNG.exists(), str(PNG)
task = u.AssetImportTask()
for key, value in [('filename', str(PNG)), ('destination_path', DEST), ('destination_name', 'T_GoblinArrow'),
                   ('automated', True), ('replace_existing', True), ('save', False)]:
    task.set_editor_property(key, value)
T.import_asset_tasks([task])
tex = u.load_asset(DEST + '/T_GoblinArrow')
for key, value in [('filter', u.TextureFilter.TF_NEAREST),
                   ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                   ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D),
                   ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON),
                   ('srgb', True)]:
    tex.set_editor_property(key, value)
assert E.save_loaded_asset(tex, False)

path = DEST + '/SPR_GoblinArrow'
spr = u.load_asset(path) if E.does_asset_exist(path) else T.create_asset('SPR_GoblinArrow', DEST, u.PaperSprite, u.PaperSpriteFactory())
# 2026-11-20: art enlarged 2x by the art side (ArrowVisibility_20261120) -> 32x16, centre pivot (16,8). Size from the texture.
W, H = tex.blueprint_get_size_x(), tex.blueprint_get_size_y()
for key, value in [('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(W, H)),
                   ('pixels_per_unreal_unit', .32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE),
                   ('default_material', MAT), ('pivot_mode', u.SpritePivotMode.CUSTOM),
                   ('custom_pivot_point', u.Vector2D(W / 2, H / 2))]:
    spr.set_editor_property(key, value)
assert E.save_loaded_asset(spr, False)
u.log('[EnemyAnim] GoblinArrow sprite done: ' + path)
