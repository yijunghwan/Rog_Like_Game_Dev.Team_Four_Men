"""Unreal Editor Python (editor closed), 2026-12-04 user '원형이면 원형 충격파로 너가 그려 실제 판정 범위대로'.
Parry hitbox = BP_EnemyHitbox sphere, GuardAttack MaxRange 150 cm, HalfAngle 0 (TryHit skips the angle test -> full circle).
ArtSource .../GolemGuardFX_20261204/Build_GolemGuardFX.py redrew ParryWaveWorld: 104 x 104, outer edge 48 px = 150 cm at 32 px/m
(was 200 x 200, reach 92 px = 2.88 m). Reimport only that clip into the same FB_GiantGolemKnight_ParryWaveWorld (same 9 frames,
same names) so Evt_ParryStrike SpawnGroundFX (Scale 1.0, at the golem) keeps its reference. Sprite 0.32 px/uu -> 1 px = 3.125 cm.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fximport as fi  # noqa: E402
import unreal as u  # noqa: E402

P = Path(u.Paths.project_dir()).resolve()
A = u.EditorAssetLibrary
SRC = P / 'ArtSource/Characters/Enemies/Production/GolemGuardFX_20261204'
DST = '/Game/Game/Art/Characters/Enemies/Ch3/GiantGolemKnight/FX'
bk = P / ('Saved/ParryWaveBackup_' + time.strftime('%Y%m%d_%H%M%S'))
bk.mkdir(parents=True, exist_ok=True)
fxdir = P / 'Content/Game/Art/Characters/Enemies/Ch3/GiantGolemKnight/FX'
for f in fxdir.glob('*ParryWaveWorld*.uasset'):
    shutil.copy2(f, bk)
m = json.loads((SRC / 'GolemGuardFX_Manifest.json').read_text(encoding='utf-8'))['ParryWaveWorld']
assert m['size'] == [104, 104] and m['frames'] == 9, m
fb = u.load_asset(DST + '/FB_GiantGolemKnight_ParryWaveWorld')
assert fb, 'fb'
mat = fb.get_editor_property('default_material')
pngs = [SRC / 'ParryWaveWorld' / f'ParryWaveWorld_{i:02}.png' for i in range(9)]
fb = fi.import_flipbook(pngs, DST, 'GiantGolemKnight_ParryWaveWorld', m['size'], m['pivot'], m['frame_ms'], mat)
out = []
for kf in fb.get_editor_property('key_frames'):
    s = kf.get_editor_property('sprite')
    out.append(f"{s.get_name()} dim {s.get_editor_property('source_dimension')} pivot {s.get_editor_property('custom_pivot_point')}")
out.append('backup ' + str(bk))
u.log_warning('[ParryWave] DONE\n' + '\n'.join(out))
