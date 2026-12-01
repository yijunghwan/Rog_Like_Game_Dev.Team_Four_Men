"""Unreal Editor Python (editor closed), 2026-11-26 user '난도질 검흔느낌나게 고쳐서 그거로 고쳐줘'.
The slash storm active art was redrawn as a ground sword mark (ArtSource .../Phase{1,2}/Effects/SlashGrid/Active, manifests
world_runtime_crop_px [32, 0, 32, 64]). 1) re-import both Active folders with import_enemy_fx_folder.py (same asset names).
2) rebuild FB_Arthur_P{1,2}_GridActiveWorldOne: one sprite per frame = the crop of each re-imported texture (x 32, 32x64, centre
pivot), frame timing copied from the re-imported FB_Arthur_P{1,2}_GridActiveWorld. Evt_SlashLine already uses the One flipbooks
through BP_ArthurBeam.SetBeamArtPx(32) (fix_1126b_arthur_core.py).
"""
import json
import os
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
D = P / 'Scripts/EnemyArt'
FX = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
for ph in ('1', '2'):
    os.environ['FX_SRC'] = f'Final/Arthur/Phase{ph}/Effects/SlashGrid/Active'
    os.environ['FX_DEST'] = FX + 'P' + ph
    exec(compile((D / 'import_enemy_fx_folder.py').read_text(encoding='utf-8'), 'import_enemy_fx_folder.py', 'exec'), {'__name__': '__main__'})
out = []
for ph in ('P1', 'P2'):
    mf = json.loads((P / f'ArtSource/Characters/Enemies/Final/Arthur/Phase{ph[1]}/Effects/SlashGrid/Active/WorldPlane/Asset_Manifest.json')
                    .read_text(encoding='utf-8'))
    cx, cy, cw, chh = mf.get('world_runtime_crop_px', [32, 0, 32, 64])
    src = u.load_asset(f'{FX}{ph}/FB_Arthur_{ph}_GridActiveWorld')
    assert src, ph
    old = f'{FX}{ph}/FB_Arthur_{ph}_GridActiveWorldOne'
    keys = []
    for i, k in enumerate(src.get_editor_property('key_frames')):
        s0 = k.get_editor_property('sprite')
        name = f'SPR_Arthur_{ph}_GridActiveWorldOne_{i:02}'
        path = f'{FX}{ph}/{name}'
        s1 = u.load_asset(path) if A.does_asset_exist(path) else T.create_asset(name, f'{FX}{ph}', u.PaperSprite, u.PaperSpriteFactory())
        for kk, v in (('source_texture', s0.get_editor_property('source_texture')), ('source_uv', u.Vector2D(cx, cy)),
                      ('source_dimension', u.Vector2D(cw, chh)), ('pixels_per_unreal_unit', s0.get_editor_property('pixels_per_unreal_unit')),
                      ('sprite_collision_domain', u.SpriteCollisionMode.NONE), ('default_material', s0.get_editor_property('default_material')),
                      ('pivot_mode', u.SpritePivotMode.CUSTOM), ('custom_pivot_point', u.Vector2D(cw / 2, chh / 2))):
            s1.set_editor_property(kk, v)
        assert A.save_loaded_asset(s1, False)
        nk = u.PaperFlipbookKeyFrame()
        nk.set_editor_property('sprite', s1)
        nk.set_editor_property('frame_run', k.get_editor_property('frame_run'))
        keys.append(nk)
    fb = u.load_asset(old)
    assert fb, old
    fb.set_editor_property('key_frames', keys)
    fb.set_editor_property('frames_per_second', src.get_editor_property('frames_per_second'))
    assert A.save_loaded_asset(fb, False)
    out.append(f'{ph} {len(keys)} frames crop {cx},{cy},{cw},{chh} total {fb.get_total_duration():.2f}s')
u.log_warning('[GridOne] ' + ' | '.join(out))
