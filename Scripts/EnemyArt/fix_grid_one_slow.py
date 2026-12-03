"""Unreal Editor Python (editor closed), 2026-11-28 (slash storm mark invisible, root cause).
The new sword-mark frames fade out (alpha 130..255 at frame 1 -> 6..17 at frame 11); at 20 ms per frame the whole fade took 0.22 s
and the beam then held the nearly transparent last frame (masked sprite material drops it) for the rest of the hit + linger time.
FB_Arthur_P{1,2}_GridActiveWorldOne key frame_run x4 -> 11 frames over ~0.88 s = hit 0.25 s + linger 0.6 s: the mark appears strong
and fades out as the beam ends."""
import unreal as u
A = u.EditorAssetLibrary
out = []
for ph in ('P1', 'P2'):
    fb = u.load_asset(f'/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/{ph}/FB_Arthur_{ph}_GridActiveWorldOne')
    keys = list(fb.get_editor_property('key_frames'))
    before = fb.get_total_duration()
    for k in keys:
        k.set_editor_property('frame_run', k.get_editor_property('frame_run') * 4)
    fb.set_editor_property('key_frames', keys)
    assert A.save_loaded_asset(fb, False)
    out.append(f'{ph} {before:.2f}s -> {fb.get_total_duration():.2f}s')
u.log_warning('[GridOneSlow] ' + ' | '.join(out))
