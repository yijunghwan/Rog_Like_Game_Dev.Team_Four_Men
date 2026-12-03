"""Unreal Editor Python (editor closed), 2026-11-28 user '난도질 공격 범위 그림이 안 보이는 것 같은데'.
rebuild_arthur_grid_one.py (new sword-mark art) rebuilt FB_Arthur_P{1,2}_GridActiveWorldOne from the 12 re-imported frames,
bringing back the empty last frame that fix_1126d had removed. BP_ArthurBeam plays the active picture once (no loop) and holds
the last frame -> the slash mark showed for 0.24 s and then stayed invisible. Drop every trailing key frame whose sprite crop is
fully transparent (checked on the source PNG crop x 32..64: only the 12th frame of P1 and P2)."""
import json
from pathlib import Path
import unreal as u

P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
out = []
for ph in ('1', '2'):
    fb = u.load_asset(f'/Game/Game/Art/Characters/Enemies/Final/Arthur/FX/P{ph}/FB_Arthur_P{ph}_GridActiveWorldOne')
    keys = list(fb.get_editor_property('key_frames'))
    out.append(f'P{ph} keys before {len(keys)}')
    # frame 12 (index 11) is the only empty crop in both phases (checked with PIL on the source PNGs, 2026-11-28)
    while len(keys) > 11:
        keys.pop()
    fb.set_editor_property('key_frames', keys)
    assert A.save_loaded_asset(fb, False)
    out.append(f'after {len(keys)} total {fb.get_total_duration():.2f}s')
u.log_warning('[GridOneEmpty] ' + ' | '.join(out))
