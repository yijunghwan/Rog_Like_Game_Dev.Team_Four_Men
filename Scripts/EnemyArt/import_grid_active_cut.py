"""Unreal Editor Python (editor closed), 2026-11-28 user '아서 난도질 … 공격 범위 그림이 안보이는거 같던데'.
Imports the 32x64 crops written by make_grid_active_cut.py as textures T_Arthur_P{n}_GridActiveCut_NN and full-texture sprites
SPR_Arthur_P{n}_GridActiveCut_NN (uv 0,0, 32x64, pivot 16,32, ppu 0.32, MaskedUnlit - the projectile import path, which renders),
then points FB_Arthur_P{n}_GridActiveWorldOne key i at frame i (frame_run kept). The old crop sprites (…WorldOne_NN, …WorldCut_NN)
are left unused.
"""
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
F = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
E = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
MAT = u.load_asset('/Paper2D/MaskedUnlitSpriteMaterial')
out = []


def texture(folder, name, src):
    task = u.AssetImportTask()
    for k, v in (('filename', str(src)), ('destination_path', folder), ('destination_name', name), ('automated', True),
                 ('replace_existing', True), ('save', False)):
        task.set_editor_property(k, v)
    T.import_asset_tasks([task])
    t = u.load_asset(f'{folder}/{name}')
    assert t, name
    for k, v in (('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                 ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D), ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON),
                 ('srgb', True)):
        t.set_editor_property(k, v)
    assert E.save_loaded_asset(t, False)
    return t


for ph in ('P1', 'P2'):
    src = P / f'ArtSource/Characters/Enemies/Final/Arthur/Phase{ph[1]}/Effects/SlashGrid/Active/WorldPlane/RuntimeCut'
    folder = F + ph
    fb = u.load_asset(f'{folder}/FB_Arthur_{ph}_GridActiveWorldOne')
    assert fb, ph
    keys = []
    for i, k in enumerate(fb.get_editor_property('key_frames')):
        name = f'Arthur_{ph}_GridActiveCut_{i:02}'
        tex = texture(folder, 'T_' + name, src / f'{name}.png')
        path = f'{folder}/SPR_{name}'
        spr = u.load_asset(path) if E.does_asset_exist(path) else T.create_asset('SPR_' + name, folder, u.PaperSprite, u.PaperSpriteFactory())
        for kk, v in (('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(32, 64)),
                      ('pixels_per_unreal_unit', 0.32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE), ('default_material', MAT),
                      ('pivot_mode', u.SpritePivotMode.CUSTOM), ('custom_pivot_point', u.Vector2D(16, 32))):
            spr.set_editor_property(kk, v)
        assert E.save_loaded_asset(spr, False)
        nk = u.PaperFlipbookKeyFrame()
        nk.set_editor_property('sprite', spr)
        nk.set_editor_property('frame_run', k.get_editor_property('frame_run'))
        keys.append(nk)
    fb.set_editor_property('key_frames', keys)
    assert E.save_loaded_asset(fb, False)
    out.append(f'{ph} {len(keys)} frames {fb.get_total_duration():.2f}s')
u.log_warning('[GridCut] ' + ' | '.join(out))
