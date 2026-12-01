"""Unreal Editor Python (editor closed), 2026-11-28 (slash storm mark still invisible in renders although every sprite value was
right). The one-period crop sprites SPR_Arthur_P{1,2}_GridActiveWorldOne_NN (left unused) were created empty by the factory and filled by
property sets; new SPR_Arthur_P{n}_GridActiveWorldCut_NN are duplicated from the working full sprites (SPR_Arthur_P{n}_GridActiveWorld_NN) and changing only the
crop (source UV 32,0 / size 32x64 / centre pivot), so the sprite render data is regenerated from a valid sprite.
The flipbook keeps its timing (frame_run) and frame count (11)."""
import unreal as u
A = u.EditorAssetLibrary
F = '/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/'
out = []
for ph in ('P1', 'P2'):
    fb = u.load_asset(f'{F}{ph}/FB_Arthur_{ph}_GridActiveWorldOne')
    keys = list(fb.get_editor_property('key_frames'))
    runs = [k.get_editor_property('frame_run') for k in keys]
    new_keys = []
    for i, run in enumerate(runs):
        dst = f'{F}{ph}/SPR_Arthur_{ph}_GridActiveWorldCut_{i:02}'
        src = f'{F}{ph}/SPR_Arthur_{ph}_GridActiveWorld_{i:02}'
        s = u.load_asset(dst) if A.does_asset_exist(dst) else A.duplicate_asset(src, dst)
        assert s, dst
        s.set_editor_property('source_uv', u.Vector2D(32, 0))
        s.set_editor_property('source_dimension', u.Vector2D(32, 64))
        s.set_editor_property('pivot_mode', u.SpritePivotMode.CUSTOM)
        s.set_editor_property('custom_pivot_point', u.Vector2D(16, 32))
        assert A.save_loaded_asset(s, False)
        k = u.PaperFlipbookKeyFrame()
        k.set_editor_property('sprite', s)
        k.set_editor_property('frame_run', run)
        new_keys.append(k)
    fb.set_editor_property('key_frames', new_keys)
    assert A.save_loaded_asset(fb, False)
    out.append(f'{ph} {len(new_keys)} frames {fb.get_total_duration():.2f}s')
u.log_warning('[GridOneDup] ' + ' | '.join(out))
