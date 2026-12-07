"""Shared pixel-FX importer (2026-12-04): PNG frames -> T_/SPR_/FB_ (nearest, no mips, ppu 0.32 = 32 px per m, custom pivot,
fps 100 with frame_run = ms / 10)."""
import unreal as u

A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()


def material_of(fb_path):
    fb = u.load_asset(fb_path)
    return fb.get_editor_property('key_frames')[0].get_editor_property('sprite').get_editor_property('default_material')


def import_flipbook(pngs, dst, asset, size, pivot, frame_ms, mat):
    keys = []
    w, h = size
    for i, png in enumerate(pngs):
        nm = f'{asset}_{i:02}'
        task = u.AssetImportTask()
        for k, v in (('filename', str(png)), ('destination_path', dst), ('destination_name', 'T_' + nm),
                     ('automated', True), ('replace_existing', True), ('save', False)):
            task.set_editor_property(k, v)
        T.import_asset_tasks([task])
        tex = u.load_asset(f'{dst}/T_{nm}')
        assert tex, nm
        for k, v in (('filter', u.TextureFilter.TF_NEAREST), ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS),
                     ('lod_group', u.TextureGroup.TEXTUREGROUP_PIXELS2D),
                     ('compression_settings', u.TextureCompressionSettings.TC_EDITOR_ICON), ('srgb', True)):
            tex.set_editor_property(k, v)
        A.save_loaded_asset(tex, False)
        sp_path = f'{dst}/SPR_{nm}'
        spr = u.load_asset(sp_path) if A.does_asset_exist(sp_path) else T.create_asset('SPR_' + nm, dst, u.PaperSprite, u.PaperSpriteFactory())
        for k, v in (('source_texture', tex), ('source_uv', u.Vector2D(0, 0)), ('source_dimension', u.Vector2D(w, h)),
                     ('pixels_per_unreal_unit', 0.32), ('sprite_collision_domain', u.SpriteCollisionMode.NONE),
                     ('default_material', mat), ('pivot_mode', u.SpritePivotMode.CUSTOM),
                     ('custom_pivot_point', u.Vector2D(pivot[0], pivot[1]))):
            spr.set_editor_property(k, v)
        A.save_loaded_asset(spr, False)
        kf = u.PaperFlipbookKeyFrame()
        kf.set_editor_property('sprite', spr)
        kf.set_editor_property('frame_run', max(1, int(round(frame_ms[i] / 10))))
        keys.append(kf)
    fp = f'{dst}/FB_{asset}'
    fb = u.load_asset(fp) if A.does_asset_exist(fp) else T.create_asset('FB_' + asset, dst, u.PaperFlipbook, u.PaperFlipbookFactory())
    fb.set_editor_property('frames_per_second', 100.0)
    fb.set_editor_property('key_frames', keys)
    try:
        fb.set_editor_property('default_material', mat)
    except Exception:
        pass
    assert A.save_loaded_asset(fb, False), 'save ' + asset
    return fb
